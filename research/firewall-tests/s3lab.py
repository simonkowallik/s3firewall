"""Minimal S3 lab harness: byte-exact raw requests with an independent SigV4 signer.

VENDORED COPY. This file is a verbatim copy of research/lab/s3lab.py, kept here so the
firewall-verification suite is fully self-contained and has no dependency on the
exploratory lab (t1-t8). If you change one copy, mirror the change in the other.


Every request is sent over a raw socket exactly as built, so malformed / ambiguous requests reach the
backend unchanged. The signer signs what is sent (it does not normalise the path).
"""
import hashlib, hmac, socket, datetime, http.client, urllib.parse, json, os, time, base64, zlib

ADMIN = ("AKADMIN0000000000001", "secretadmin000000000000000000000000000001")
RO = ("AKREADONLY000000001", "secretro0000000000000000000000000000000001")
RW = ("AKREADWRITE00000001", "secretrw0000000000000000000000000000000001")

# name -> (host, port, region)
BACKENDS = {
    "ceph-rgw":    ("127.0.0.1", 7480, "us-east-1"),
    "minio":       ("127.0.0.1", 9000, "us-east-1"),
    "silo":        ("127.0.0.1", 9010, "us-east-1"),
    "garage":      ("127.0.0.1", 3900, "garage"),
    "seaweedfs":   ("127.0.0.1", 8333, "us-east-1"),
    "rustfs":      ("127.0.0.1", 9100, "us-east-1"),
    "versitygw":   ("127.0.0.1", 7070, "us-east-1"),
    "cloudserver": ("127.0.0.1", 8000, "us-east-1"),
    "s3proxy":     ("127.0.0.1", 8080, "us-east-1"),
}
VERSIONS = {}  # filled by lab notes


def _load_config():
    """Override the built-in defaults so the harness can target other environments
    (remote backends, or an S3 firewall listener) without editing this file.

    Precedence: built-in defaults < JSON config file < environment variables.

    JSON config (path in $S3LAB_CONFIG, else ./s3lab.config.json beside this file):
        {"replace_backends": false,
         "backends": {"name": ["host", port, "region"], ...},
         "credentials": {"admin": ["AK", "secret"], "ro": [...], "rw": [...]}}

    Quick env overrides (handy for pointing every test at a firewall):
        S3LAB_TARGET = "host:port[:region]"   -> defines/overrides backend "target"
        S3LAB_ADMIN / S3LAB_RO / S3LAB_RW = "accesskey:secretkey"
    """
    global ADMIN, RO, RW
    cfgpath = os.environ.get("S3LAB_CONFIG")
    if not cfgpath:
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "s3lab.config.json")
        cfgpath = here if os.path.exists(here) else None
    if cfgpath:
        with open(cfgpath) as f:
            cfg = json.load(f)
        if cfg.get("replace_backends"):
            BACKENDS.clear()
        for name, spec in (cfg.get("backends") or {}).items():
            BACKENDS[name] = (spec[0], int(spec[1]), spec[2] if len(spec) > 2 else "us-east-1")
        creds = cfg.get("credentials") or {}
        if creds.get("admin"):
            ADMIN = tuple(creds["admin"])
        if creds.get("ro"):
            RO = tuple(creds["ro"])
        if creds.get("rw"):
            RW = tuple(creds["rw"])
    tgt = os.environ.get("S3LAB_TARGET")
    if tgt:
        p = tgt.split(":")
        BACKENDS["target"] = (p[0], int(p[1]), p[2] if len(p) > 2 else "us-east-1")
    for env, name in (("S3LAB_ADMIN", "admin"), ("S3LAB_RO", "ro"), ("S3LAB_RW", "rw")):
        v = os.environ.get(env)
        if v and ":" in v:
            ak, sk = v.split(":", 1)
            if name == "admin":
                ADMIN = (ak, sk)
            elif name == "ro":
                RO = (ak, sk)
            else:
                RW = (ak, sk)


_load_config()

EMPTY_SHA = hashlib.sha256(b"").hexdigest()


def _h(key, msg):
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def signing_key(secret, date, region, service="s3"):
    k = _h(("AWS4" + secret).encode(), date)
    k = _h(k, region)
    k = _h(k, service)
    return _h(k, "aws4_request")


def uri_encode(s, safe="-_.~"):
    return urllib.parse.quote(s, safe=safe)


def canonical_query(raw_query):
    """Canonical query string per SigV4: decode each name/value once, re-encode, sort."""
    if not raw_query:
        return ""
    pairs = []
    for part in raw_query.split("&"):
        if part == "":
            continue
        k, _, v = part.partition("=")
        k = urllib.parse.unquote(k)
        v = urllib.parse.unquote(v)
        pairs.append((uri_encode(k), uri_encode(v)))
    pairs.sort()
    return "&".join(f"{k}={v}" for k, v in pairs)


def amz_now(offset_seconds=0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=offset_seconds)
    return t.strftime("%Y%m%dT%H%M%SZ")


def sign_headers(method, raw_path, raw_query, headers, signed, creds, region, payload_hash,
                 amzdate, service="s3", canonical_path=None):
    """headers: list of (name, value). signed: list of lowercase names to sign.
    Returns Authorization value."""
    hmap = {}
    for n, v in headers:
        hmap.setdefault(n.lower(), []).append(" ".join(str(v).strip().split()))
    signed = sorted(set(signed))
    canon_headers = "".join(f"{n}:{','.join(hmap.get(n, ['']))}\n" for n in signed)
    cpath = canonical_path if canonical_path is not None else raw_path
    creq = "\n".join([method, cpath, canonical_query(raw_query), canon_headers, ";".join(signed), payload_hash])
    date = amzdate[:8]
    scope = f"{date}/{region}/{service}/aws4_request"
    sts = "\n".join(["AWS4-HMAC-SHA256", amzdate, scope, hashlib.sha256(creq.encode()).hexdigest()])
    sig = hmac.new(signing_key(creds[1], date, region, service), sts.encode(), hashlib.sha256).hexdigest()
    return f"AWS4-HMAC-SHA256 Credential={creds[0]}/{scope}, SignedHeaders={';'.join(signed)}, Signature={sig}"


def presign_query(method, raw_path, host_hdr, creds, region, expires=3600, amzdate=None,
                  extra_query="", signed_extra=(), extra_headers=()):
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
    creq = "\n".join([method, raw_path, canonical_query(q), canon_headers, ";".join(sorted(signed)), "UNSIGNED-PAYLOAD"])
    sts = "\n".join(["AWS4-HMAC-SHA256", amzdate, scope, hashlib.sha256(creq.encode()).hexdigest()])
    sig = hmac.new(signing_key(creds[1], amzdate[:8], region), sts.encode(), hashlib.sha256).hexdigest()
    return q + "&X-Amz-Signature=" + sig


class Resp:
    def __init__(self, status, headers, body, raw_head=""):
        self.status, self.headers, self.body = status, headers, body

    def header(self, n):
        for k, v in self.headers:
            if k.lower() == n.lower():
                return v
        return None

    def code(self):
        b = self.body.decode("utf-8", "replace")
        i = b.find("<Code>")
        if i >= 0:
            return b[i + 6:b.find("</Code>", i)]
        return None

    def short(self):
        c = self.code()
        return f"{self.status}" + (f" {c}" if c else "")

    def __repr__(self):
        return f"<Resp {self.short()} {self.body[:200]!r}>"


def raw(backend, data, timeout=15):
    host, port, _ = BACKENDS[backend]
    try:
        s = socket.create_connection((host, port), timeout=timeout)
    except OSError as e:
        return Resp(-1, [], repr(e).encode())
    try:
        s.sendall(data)
        r = http.client.HTTPResponse(s, method=data.split(b" ", 1)[0].decode())
        r.begin()
        body = r.read() if r.status not in (204, 304) else b""
        return Resp(r.status, r.getheaders(), body)
    except Exception as e:  # connection reset etc.
        return Resp(0, [], repr(e).encode())
    finally:
        s.close()


def req(backend, method, path, query="", headers=None, body=b"", creds=ADMIN, sign=True,
        signed=None, unsigned_headers=None, payload_hash=None, amzdate=None, host_hdr=None,
        region=None, raw_body=None, content_length=True, service="s3", http_version="HTTP/1.1"):
    """Build, sign and send one request. path and query are sent byte-exact.
    headers: extra signed headers [(n,v)]; unsigned_headers: added but not in SignedHeaders."""
    host, port, reg = BACKENDS[backend]
    region = region or reg
    host_hdr = host_hdr or f"{host}:{port}"
    amzdate = amzdate or amz_now()
    if isinstance(body, str):
        body = body.encode()
    payload_hash = payload_hash or hashlib.sha256(body).hexdigest()
    hdrs = [("Host", host_hdr)]
    if sign:
        hdrs += [("x-amz-date", amzdate), ("x-amz-content-sha256", payload_hash)]
    hdrs += list(headers or [])
    if content_length and (body or method in ("PUT", "POST")):
        hdrs.append(("Content-Length", str(len(raw_body if raw_body is not None else body))))
    if sign:
        if signed is None:
            signed = [n.lower() for n, _ in hdrs if n.lower() in ("host", "content-md5", "content-type")
                      or n.lower().startswith("x-amz-")]
        auth = sign_headers(method, path, query, hdrs, signed, creds, region, payload_hash, amzdate, service)
        hdrs.append(("Authorization", auth))
    hdrs += list(unsigned_headers or [])
    target = path + ("?" + query if query else "")
    head = f"{method} {target} {http_version}\r\n" + "".join(f"{n}: {v}\r\n" for n, v in hdrs) + "Connection: close\r\n\r\n"
    return raw(backend, head.encode("utf-8", "surrogateescape") + (raw_body if raw_body is not None else body))


def boto(backend, creds=ADMIN, **cfg):
    import boto3
    from botocore.config import Config
    host, port, region = BACKENDS[backend]
    c = Config(s3={"addressing_style": "path"}, request_checksum_calculation="when_required",
               response_checksum_validation="when_required", retries={"max_attempts": 1}, **cfg)
    return boto3.client("s3", endpoint_url=f"http://{host}:{port}", aws_access_key_id=creds[0],
                        aws_secret_access_key=creds[1], region_name=region, config=c)


def bucket_exists(backend, b):
    return req(backend, "HEAD", f"/{b}").status == 200


def object_body(backend, b, k):
    r = req(backend, "GET", f"/{b}/{k}")
    return r.body if r.status == 200 else None


def ensure_bucket(backend, b):
    r = req(backend, "PUT", f"/{b}")
    return r.status in (200, 409)


def put(backend, b, k, data=b"original"):
    return req(backend, "PUT", f"/{b}/{k}", body=data)


def aws_chunked_unsigned(data, chunk=65536, trailer=None):
    out = b""
    for i in range(0, len(data), chunk):
        c = data[i:i + chunk]
        out += f"{len(c):x}\r\n".encode() + c + b"\r\n"
    out += b"0\r\n"
    if trailer:
        out += f"{trailer[0]}:{trailer[1]}\r\n".encode()
    out += b"\r\n"
    return out


def crc32_b64(data):
    return base64.b64encode(zlib.crc32(data).to_bytes(4, "big")).decode()


def record(results_file, entry):
    with open(results_file, "a") as f:
        f.write(json.dumps(entry) + "\n")
