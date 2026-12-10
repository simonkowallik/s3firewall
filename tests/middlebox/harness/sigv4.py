"""SigV4 / SigV2 signer and aws-chunked body builders, independent of any SDK.

Vendored from tests/lab/s3lab.py (sign_headers, presign_query, canonical_query) and
tests/lab/t5_part2.py (streaming chunk / trailer signing, CRC64NVME). Kept standalone on purpose:
this suite must not import from tests/lab.

The signer signs exactly what it is given. It never normalises the path, so requests with
`//`, `..` or odd percent-encoding are signed the way S3 backends canonicalise them
(S3 does no path normalisation and no double URI-encoding).
"""
import base64
import datetime
import hashlib
import hmac
import urllib.parse
import zlib

EMPTY_SHA = hashlib.sha256(b"").hexdigest()
UNSIGNED = "UNSIGNED-PAYLOAD"
STREAMING_SIGNED = "STREAMING-AWS4-HMAC-SHA256-PAYLOAD"
STREAMING_SIGNED_TRAILER = "STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER"
STREAMING_UNSIGNED_TRAILER = "STREAMING-UNSIGNED-PAYLOAD-TRAILER"


# ------------------------------------------------------------------ primitives
def _h(key, msg):
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def signing_key(secret, date, region, service="s3"):
    k = _h(("AWS4" + secret).encode(), date)
    k = _h(k, region)
    k = _h(k, service)
    return _h(k, "aws4_request")


def uri_encode(s, safe="-_.~"):
    return urllib.parse.quote(s, safe=safe)


def canonical_uri(raw_path):
    """Canonical URI as AWS SDKs and S3 servers compute it: decode the path once, then URI-encode
    every byte except unreserved characters and '/'. S3 does no dot-segment removal and no
    double encoding."""
    return urllib.parse.quote(urllib.parse.unquote(raw_path), safe="/-_.~")


def canonical_query(raw_query):
    """Canonical query string per SigV4: decode each name/value once, re-encode, sort."""
    if not raw_query:
        return ""
    pairs = []
    for part in raw_query.split("&"):
        if part == "":
            continue
        k, _, v = part.partition("=")
        pairs.append((uri_encode(urllib.parse.unquote(k)), uri_encode(urllib.parse.unquote(v))))
    pairs.sort()
    return "&".join(f"{k}={v}" for k, v in pairs)


def amz_now(offset_seconds=0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=offset_seconds)
    return t.strftime("%Y%m%dT%H%M%SZ")


def http_date(offset_seconds=0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=offset_seconds)
    return t.strftime("%a, %d %b %Y %H:%M:%S GMT")


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def md5_b64(data):
    return base64.b64encode(hashlib.md5(data).digest()).decode()


def crc32_b64(data):
    return base64.b64encode(zlib.crc32(data).to_bytes(4, "big")).decode()


_POLY64 = 0x9A6C9329AC4BC9B5
_T64 = []
for _i in range(256):
    _c = _i
    for _ in range(8):
        _c = (_c >> 1) ^ _POLY64 if _c & 1 else _c >> 1
    _T64.append(_c)


def crc64nvme(data):
    crc = 0xFFFFFFFFFFFFFFFF
    for b in data:
        crc = _T64[(crc ^ b) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFFFFFFFFFF


def crc64_b64(data):
    return base64.b64encode(crc64nvme(data).to_bytes(8, "big")).decode()


# ------------------------------------------------------------------ SigV4
def sign_headers(method, raw_path, raw_query, headers, signed, creds, region, payload_hash,
                 amzdate, service="s3", canonical_path=None):
    """headers: list of (name, value); signed: lowercase names to sign. Returns the Authorization value.

    Duplicate headers are joined with ',' in the order given, as SigV4 specifies."""
    hmap = {}
    for n, v in headers:
        hmap.setdefault(n.lower(), []).append(" ".join(str(v).strip().split()))
    signed = sorted(set(signed))
    canon_headers = "".join(f"{n}:{','.join(hmap.get(n, ['']))}\n" for n in signed)
    cpath = canonical_path if canonical_path is not None else canonical_uri(raw_path)
    creq = "\n".join([method, cpath, canonical_query(raw_query), canon_headers, ";".join(signed), payload_hash])
    date = amzdate[:8]
    scope = f"{date}/{region}/{service}/aws4_request"
    sts = "\n".join(["AWS4-HMAC-SHA256", amzdate, scope, sha256_hex(creq.encode())])
    sig = hmac.new(signing_key(creds[1], date, region, service), sts.encode(), hashlib.sha256).hexdigest()
    return f"AWS4-HMAC-SHA256 Credential={creds[0]}/{scope}, SignedHeaders={';'.join(signed)}, Signature={sig}"


# ------------------------------------------------------------------ SigV4a (ECDSA P-256)
P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
V4A_ALG = "AWS4-ECDSA-P256-SHA256"


def v4a_private_int(creds):
    """SigV4a key derivation (as in aws-c-auth): NIST SP 800-108 counter-mode KDF with HMAC-SHA256
    over the secret, retried with an increasing counter until the candidate is below n-1."""
    import struct
    key = b"AWS4A" + creds[1].encode()
    for counter in range(1, 255):
        fixed = (struct.pack(">I", 1) + V4A_ALG.encode() + b"\x00" + creds[0].encode() + bytes([counter])
                 + struct.pack(">I", 256))
        c = int.from_bytes(hmac.new(key, fixed, hashlib.sha256).digest(), "big")
        if c <= P256_N - 2:
            return c + 1
    raise ValueError("SigV4a key derivation exhausted the counter")


def sign_headers_v4a(method, raw_path, raw_query, headers, signed, creds, payload_hash, amzdate,
                     service="s3", canonical_path=None):
    """SigV4a Authorization value. The region set travels in the signed X-Amz-Region-Set header;
    the credential scope has no region. Needs the `cryptography` package (ECDSA, DER signature)."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    hmap = {}
    for n, v in headers:
        hmap.setdefault(n.lower(), []).append(" ".join(str(v).strip().split()))
    signed = sorted(set(signed))
    canon_headers = "".join(f"{n}:{','.join(hmap.get(n, ['']))}\n" for n in signed)
    cpath = canonical_path if canonical_path is not None else canonical_uri(raw_path)
    creq = "\n".join([method, cpath, canonical_query(raw_query), canon_headers, ";".join(signed), payload_hash])
    scope = f"{amzdate[:8]}/{service}/aws4_request"
    sts = "\n".join([V4A_ALG, amzdate, scope, sha256_hex(creq.encode())])
    key = ec.derive_private_key(v4a_private_int(creds), ec.SECP256R1())
    sig = key.sign(sts.encode(), ec.ECDSA(hashes.SHA256())).hex()
    return f"{V4A_ALG} Credential={creds[0]}/{scope}, SignedHeaders={';'.join(signed)}, Signature={sig}"


def presign_query(method, raw_path, host_hdr, creds, region, expires=3600, amzdate=None,
                  extra_query="", signed_extra=(), extra_headers=()):
    """Return the query string (without '?') of a SigV4 pre-signed URL."""
    amzdate = amzdate or amz_now()
    scope = f"{amzdate[:8]}/{region}/s3/aws4_request"
    signed = ["host"] + list(signed_extra)
    q = (f"X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential={uri_encode(creds[0] + '/' + scope)}"
         f"&X-Amz-Date={amzdate}&X-Amz-Expires={expires}&X-Amz-SignedHeaders={uri_encode(';'.join(sorted(signed)))}")
    if extra_query:
        q += "&" + extra_query
    headers = [("Host", host_hdr)] + list(extra_headers)
    hmap = {n.lower(): v for n, v in headers}
    canon_headers = "".join(f"{n}:{hmap.get(n, '')}\n" for n in sorted(signed))
    creq = "\n".join([method, canonical_uri(raw_path), canonical_query(q), canon_headers, ";".join(sorted(signed)),
                      UNSIGNED])
    sts = "\n".join(["AWS4-HMAC-SHA256", amzdate, scope, sha256_hex(creq.encode())])
    sig = hmac.new(signing_key(creds[1], amzdate[:8], region), sts.encode(), hashlib.sha256).hexdigest()
    return q + "&X-Amz-Signature=" + sig


def post_policy_fields(bucket, key, creds, region, expires_in=3600, conditions=(), amzdate=None):
    """Form fields for a SigV4 browser POST upload (POST Object)."""
    import json
    amzdate = amzdate or amz_now()
    cred = f"{creds[0]}/{amzdate[:8]}/{region}/s3/aws4_request"
    exp = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=expires_in))
    policy = {"expiration": exp.strftime("%Y-%m-%dT%H:%M:%SZ"),
              "conditions": [{"bucket": bucket}, {"key": key}, {"x-amz-algorithm": "AWS4-HMAC-SHA256"},
                             {"x-amz-credential": cred}, {"x-amz-date": amzdate}] + list(conditions)}
    p64 = base64.b64encode(json.dumps(policy).encode()).decode()
    sig = hmac.new(signing_key(creds[1], amzdate[:8], region), p64.encode(), hashlib.sha256).hexdigest()
    return [("key", key), ("x-amz-algorithm", "AWS4-HMAC-SHA256"), ("x-amz-credential", cred),
            ("x-amz-date", amzdate), ("policy", p64), ("x-amz-signature", sig)]


# ------------------------------------------------------------------ SigV2
V2_SUBRESOURCES = {
    "acl", "cors", "delete", "lifecycle", "location", "logging", "notification", "partNumber", "policy",
    "requestPayment", "restore", "tagging", "torrent", "uploadId", "uploads", "versionId", "versioning",
    "versions", "website", "object-lock", "retention", "legal-hold", "replication", "encryption",
    "response-cache-control", "response-content-disposition", "response-content-encoding",
    "response-content-language", "response-content-type", "response-expires",
}


def v2_resource(raw_path, raw_query):
    subs = []
    for part in (raw_query or "").split("&"):
        if not part:
            continue
        k, eq, v = part.partition("=")
        k = urllib.parse.unquote(k)
        if k in V2_SUBRESOURCES:
            subs.append((k, urllib.parse.unquote(v) if eq else None))
    subs.sort()
    res = raw_path
    if subs:
        res += "?" + "&".join(k if v is None else f"{k}={v}" for k, v in subs)
    return res


def sign_v2(method, raw_path, raw_query, headers, creds, expires=None):
    """Return the SigV2 signature (base64) for header auth (expires=None) or query auth."""
    h = {}
    amz = {}
    for n, v in headers:
        ln = n.lower()
        if ln.startswith("x-amz-"):
            amz.setdefault(ln, []).append(str(v).strip())
        else:
            h[ln] = str(v)
    date = str(expires) if expires is not None else ("" if "x-amz-date" in amz else h.get("date", ""))
    canon_amz = "".join(f"{k}:{','.join(amz[k])}\n" for k in sorted(amz))
    sts = f"{method}\n{h.get('content-md5', '')}\n{h.get('content-type', '')}\n{date}\n{canon_amz}" \
          f"{v2_resource(raw_path, raw_query)}"
    return base64.b64encode(hmac.new(creds[1].encode(), sts.encode(), hashlib.sha1).digest()).decode()


def presign_v2_query(method, raw_path, creds, expires_in=3600, extra_query=""):
    import time
    exp = int(time.time()) + expires_in
    sig = sign_v2(method, raw_path, extra_query, [], creds, expires=exp)
    q = (extra_query + "&" if extra_query else "") + \
        f"AWSAccessKeyId={uri_encode(creds[0])}&Expires={exp}&Signature={uri_encode(sig)}"
    return q


# ------------------------------------------------------------------ aws-chunked bodies
def aws_chunked(data, amzdate, region, creds, seed_signature, mode, chunk=65536, trailer_alg=None,
                trailer_value=None, corrupt_chunk=None):
    """Build an aws-chunked body.

    mode: 'unsigned-trailer' | 'signed' | 'signed-trailer'. seed_signature is the signature of the
    request headers (the value after 'Signature=' in Authorization)."""
    scope = f"{amzdate[:8]}/{region}/s3/aws4_request"
    key = signing_key(creds[1], amzdate[:8], region)
    tname = f"x-amz-checksum-{trailer_alg}" if trailer_alg else None
    if trailer_alg and trailer_value is None:
        trailer_value = {"crc32": crc32_b64, "crc64nvme": crc64_b64}[trailer_alg](data)
    pieces = [data[i:i + chunk] for i in range(0, len(data), chunk)] + [b""]
    body = b""
    prev = seed_signature
    for idx, c in enumerate(pieces):
        if mode == "unsigned-trailer":
            body += f"{len(c):x}\r\n".encode() + c + (b"\r\n" if c else b"")
            continue
        sts = "\n".join(["AWS4-HMAC-SHA256-PAYLOAD", amzdate, scope, prev, EMPTY_SHA, sha256_hex(c)])
        sig = hmac.new(key, sts.encode(), hashlib.sha256).hexdigest()
        prev = sig
        wire_sig = sig if corrupt_chunk != idx else ("0" if sig[0] != "0" else "1") + sig[1:]
        body += f"{len(c):x};chunk-signature={wire_sig}\r\n".encode() + c + (b"\r\n" if c else b"")
    if mode == "signed":
        body += b"\r\n"
    elif mode == "unsigned-trailer":
        body += (f"{tname}:{trailer_value}\r\n".encode() if tname else b"") + b"\r\n"
    else:
        tl = f"{tname}:{trailer_value}\n"
        sts = "\n".join(["AWS4-HMAC-SHA256-TRAILER", amzdate, scope, prev, sha256_hex(tl.encode())])
        tsig = hmac.new(key, sts.encode(), hashlib.sha256).hexdigest()
        body += f"{tname}:{trailer_value}\r\nx-amz-trailer-signature:{tsig}\r\n\r\n".encode()
    return body


def http_chunked(body, size=16384, trailers=()):
    """Plain HTTP/1.1 Transfer-Encoding: chunked framing."""
    w = b""
    for i in range(0, len(body), size):
        p = body[i:i + size]
        w += f"{len(p):x}\r\n".encode() + p + b"\r\n"
    w += b"0\r\n" + b"".join(f"{n}: {v}\r\n".encode() for n, v in trailers) + b"\r\n"
    return w
