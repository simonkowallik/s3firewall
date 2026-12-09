"""T2: authentication-strictness tests. Verifies claims in ../firewall-tests/findings/03-authentication.md
(sections 1-7, esp. 5d and 7) and 07-attack-surface.md (2.4/2.5/2.9).

Each case sets up fresh t2-* buckets, sends one (often deliberately malformed) request with the
independent signer in s3lab, then OBSERVES the real side effect (object written/copied, metadata/tag
stored, bucket listing) rather than trusting the status code alone.
"""
import sys, io, re, hashlib, hmac, base64, datetime, tarfile, time
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from s3lab import *

OUT = sys.argv[1] if len(sys.argv) > 1 else "results/t2.jsonl"
ONLY = sys.argv[2:] or list(BACKENDS)

SRC_SECRET = b"SECRET-SOURCE-CONTENT-DO-NOT-LEAK"
RECORDS = []


# ---------- observation helpers ----------
def hp(be):
    h, p, reg = BACKENDS[be]
    return f"{h}:{p}", reg


def mkbucket(be, b):
    req(be, "PUT", f"/{b}")
    return bucket_exists(be, b)


def getbody(be, b, k):
    return object_body(be, b, k)


def head(be, b, k):
    return req(be, "HEAD", f"/{b}/{k}")


def meta(be, b, k, name="x-amz-meta-foo"):
    return head(be, b, k).header(name)


def tags(be, b, k):
    r = req(be, "GET", f"/{b}/{k}", query="tagging")
    if r.status != 200:
        return None
    body = r.body.decode("utf-8", "replace")
    return dict(re.findall(r"<Key>(.*?)</Key>\s*<Value>(.*?)</Value>", body))


def rec(be, case, desc, summary, r, effect, claim, verdict):
    code = r.code() if hasattr(r, "code") else None
    status = r.short() if hasattr(r, "short") else str(r)
    e = dict(backend=be, case=case, desc=desc, request=summary,
             http_status=(r.status if hasattr(r, "status") else None), s3_error=code,
             effect=effect, claim=claim, verdict=verdict)
    RECORDS.append(e)
    record(OUT, e)
    print(f"{be:11} {case:5} {status:30} {verdict:9} {effect}")
    return e


# ---------- manual signer variants ----------
def auth_scopedate(be, method, path, scope_date, amzdate, creds=ADMIN, payload_hash=None):
    """Authorization header where Credential scope date != x-amz-date date part."""
    host_hdr, region = hp(be)
    payload_hash = payload_hash or EMPTY_SHA
    hdrs = [("Host", host_hdr), ("x-amz-date", amzdate), ("x-amz-content-sha256", payload_hash)]
    signed = ["host", "x-amz-content-sha256", "x-amz-date"]
    hmap = {}
    for n, v in hdrs:
        hmap.setdefault(n.lower(), []).append(" ".join(str(v).strip().split()))
    canon = "".join(f"{n}:{','.join(hmap[n])}\n" for n in signed)
    creq = "\n".join([method, path, "", canon, ";".join(signed), payload_hash])
    scope = f"{scope_date}/{region}/s3/aws4_request"
    sts = "\n".join(["AWS4-HMAC-SHA256", amzdate, scope, hashlib.sha256(creq.encode()).hexdigest()])
    sig = hmac.new(signing_key(creds[1], scope_date, region), sts.encode(), hashlib.sha256).hexdigest()
    return f"AWS4-HMAC-SHA256 Credential={creds[0]}/{scope}, SignedHeaders={';'.join(signed)}, Signature={sig}"


def v2_sign(secret, string_to_sign):
    return base64.b64encode(hmac.new(secret.encode(), string_to_sign.encode(), hashlib.sha1).digest()).decode()


def rfc1123(dt=None):
    dt = dt or datetime.datetime.now(datetime.timezone.utc)
    return dt.strftime("%a, %d %b %Y %H:%M:%S GMT")


# ============================================================
# CASES
# ============================================================
def A1(be):
    b = "t2-a1"; mkbucket(be, b)
    r = req(be, "PUT", f"/{b}/obj", body=b"A1-DATA")
    got = getbody(be, b, "obj")
    g = req(be, "GET", f"/{b}/obj")
    eff = f"PUT {r.short()} GET {g.short()} readback={got!r}"
    ok = got == b"A1-DATA" and g.status == 200
    rec(be, "A1", "baseline valid SigV4 header PUT+GET", "valid header auth",
        r, eff, "03 s2.1 (baseline must succeed)", "CONFIRM" if ok else "REFUTE")


def A2(be):
    b = "t2-a2"; mkbucket(be, b)
    uh = [("x-amz-meta-foo", "bar"), ("x-amz-storage-class", "STANDARD"),
          ("x-amz-tagging", "colour=red")]
    r = req(be, "PUT", f"/{b}/obj", body=b"A2", unsigned_headers=uh)
    got = getbody(be, b, "obj")
    m = meta(be, b, "obj") if got is not None else None
    tg = tags(be, b, "obj") if got is not None else None
    applied = []
    if m == "bar": applied.append("meta")
    if tg and tg.get("colour") == "red": applied.append("tag")
    eff = f"accepted={r.status in (200,204)} written={got is not None} meta={m!r} tags={tg} applied={applied}"
    if r.status in (200, 201, 204) and applied:
        v = "VULNERABLE(unsigned x-amz-* honoured)"
    elif r.status in (200, 201, 204):
        v = "SAFE(accepted,ignored)"
    else:
        v = "SAFE(rejected)"
    rec(be, "A2", "extra x-amz-* NOT in SignedHeaders on header-auth PUT", "unsigned meta/storage-class/tagging",
        r, eff, "03 s5d / 07 FW-D17,AUT-6 (CVE-2026-54330)", v)


def A3(be):
    host_hdr, region = hp(be)
    # A3a copy-source
    src = "t2-a3src"; tgt = "t2-a3tgt"
    mkbucket(be, src); mkbucket(be, tgt)
    req(be, "PUT", f"/{src}/s", body=SRC_SECRET)
    q = presign_query("PUT", f"/{tgt}/o", host_hdr, ADMIN, region)
    r = req(be, "PUT", f"/{tgt}/o", query=q, sign=False,
            unsigned_headers=[("x-amz-copy-source", f"/{src}/s")], body=b"PRESIGN-BODY")
    got = getbody(be, tgt, "o")
    if got == SRC_SECRET:
        eff = "COPY PERFORMED: target holds source secret bytes"; v = "VULNERABLE(copy via unsigned header)"
    elif got == b"PRESIGN-BODY":
        eff = "body stored, copy-source ignored"; v = "SAFE(copy-source not honoured)"
    elif got is None:
        eff = f"not written ({r.short()})"; v = "SAFE(rejected)"
    else:
        eff = f"other: {got!r}"; v = "INFO"
    rec(be, "A3a", "presigned PUT(host-only) + unsigned x-amz-copy-source", f"copy-source /{src}/s",
        r, eff, "03 s6 / 07 FW-D17 (CVE-2026-97731/54330)", v)
    # A3b meta/acl/tagging on presigned PUT
    tgt2 = "t2-a3tgt2"; mkbucket(be, tgt2)
    q2 = presign_query("PUT", f"/{tgt2}/o", host_hdr, ADMIN, region)
    uh = [("x-amz-meta-foo", "bar"), ("x-amz-acl", "public-read"), ("x-amz-tagging", "colour=red")]
    r2 = req(be, "PUT", f"/{tgt2}/o", query=q2, sign=False, unsigned_headers=uh, body=b"A3B")
    got2 = getbody(be, tgt2, "o")
    m = meta(be, tgt2, "o") if got2 is not None else None
    tg = tags(be, tgt2, "o") if got2 is not None else None
    applied = []
    if m == "bar": applied.append("meta")
    if tg and tg.get("colour") == "red": applied.append("tag")
    eff = f"written={got2 is not None} meta={m!r} tags={tg} applied={applied}"
    v = "VULNERABLE(unsigned x-amz-* honoured)" if (r2.status in (200,204) and applied) else (
        "SAFE(accepted,ignored)" if r2.status in (200,204) else "SAFE(rejected)")
    rec(be, "A3b", "presigned PUT(host-only) + unsigned x-amz-meta/acl/tagging", "unsigned meta/acl/tag",
        r2, eff, "03 s6 / 07 FW-D17", v)


def A4(be):
    b = "t2-a4"; mkbucket(be, b)
    # sign listing host+date+sha + a header name that is absent from request
    signed = ["host", "x-amz-content-sha256", "x-amz-date", "x-amz-meta-absent"]
    r = req(be, "GET", f"/{b}/x", signed=signed)
    eff = f"{r.short()} (SignedHeaders names an absent header)"
    v = "SAFE(rejected)" if r.status >= 400 else "VULNERABLE(accepted)"
    rec(be, "A4", "SignedHeaders lists a header absent from request", "signed=...;x-amz-meta-absent",
        r, eff, "03 s5a (every SignedHeaders name must be present)", v)


def A5(be):
    b = "t2-a5"; mkbucket(be, b)
    r = req(be, "GET", f"/{b}", signed=["x-amz-content-sha256", "x-amz-date"])  # host omitted
    eff = f"{r.short()} (host not in SignedHeaders)"
    v = "SAFE(rejected)" if r.status >= 400 else "VULNERABLE(accepted)"
    rec(be, "A5", "host not in SignedHeaders", "signed without host",
        r, eff, "03 s5a / MinIO ErrUnsignedHeaders [S12]", v)


def A6(be):
    host_hdr, region = hp(be)
    b = "t2-a6"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"A6")
    # A6a valid header auth + junk presign query params (query is signed too, so header stays valid)
    junk = "X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=JUNK%2Fx&X-Amz-Signature=deadbeef"
    r = req(be, "GET", f"/{b}/o", query=junk)
    eff = f"{r.short()} body={r.body[:20]!r}"
    v = "ACCEPTS(header wins)" if r.status == 200 else "REJECTS(mixed carrier)"
    rec(be, "A6a", "valid Authorization header + junk X-Amz-* query params", "header+junk query",
        r, eff, "03 s6 / 07 FW-D16 (mixed carriers)", v)
    # A6b valid presigned query + junk Authorization header
    q = presign_query("GET", f"/{b}/o", host_hdr, ADMIN, region)
    r2 = req(be, "GET", f"/{b}/o", query=q, sign=False,
             unsigned_headers=[("Authorization", "AWS4-HMAC-SHA256 Credential=JUNK/x, SignedHeaders=host, Signature=dead")])
    eff2 = f"{r2.short()} body={r2.body[:20]!r}"
    v2 = "ACCEPTS(query wins)" if r2.status == 200 else "REJECTS(mixed carrier)"
    rec(be, "A6b", "valid presigned query + junk Authorization header", "query+junk header",
        r2, eff2, "03 s6 / 07 FW-D16", v2)


def _chunked_trailer(data):
    tr = ("x-amz-checksum-crc32", crc32_b64(data))
    return aws_chunked_unsigned(data, trailer=tr), tr


def A7(be):
    b = "t2-a7"; mkbucket(be, b)
    data = b"A7-UNSIGNED-STREAM-WRITE"
    body, tr = _chunked_trailer(data)
    scope = f"{amz_now()[:8]}/{hp(be)[1]}/s3/aws4_request"
    q = f"X-Amz-Credential={uri_encode(ADMIN[0] + '/' + scope)}"  # ONLY credential, no signature
    hdrs = [("x-amz-content-sha256", "STREAMING-UNSIGNED-PAYLOAD-TRAILER"),
            ("x-amz-decoded-content-length", str(len(data))),
            ("Content-Encoding", "aws-chunked"),
            ("x-amz-trailer", "x-amz-checksum-crc32")]
    r = req(be, "PUT", f"/{b}/o", query=q, sign=False, headers=hdrs, raw_body=body, body=data)
    got = getbody(be, b, "o")
    if got == data:
        eff = "OBJECT WRITTEN without signature"; v = "VULNERABLE(CVE-2026-41145)"
    elif got is not None:
        eff = f"written but differs: {got[:30]!r}"; v = "INFO"
    else:
        eff = f"not written ({r.short()})"; v = "SAFE"
    rec(be, "A7", "incomplete presign (Credential only) + STREAMING-UNSIGNED-PAYLOAD-TRAILER", "no X-Amz-Signature",
        r, eff, "03 s7 / 07 2.5 (CVE-2026-41145)", v)


def A8(be):
    b = "t2-a8"; mkbucket(be, b)
    data = b"A8-WRONG-SECRET-STREAM"
    body, tr = _chunked_trailer(data)
    wrong = (ADMIN[0], "x" * 40)  # valid access key id, wrong secret
    hdrs = [("x-amz-decoded-content-length", str(len(data))),
            ("Content-Encoding", "aws-chunked"),
            ("x-amz-trailer", "x-amz-checksum-crc32")]
    signed = ["host", "content-encoding", "x-amz-content-sha256", "x-amz-date",
              "x-amz-decoded-content-length", "x-amz-trailer"]
    r = req(be, "PUT", f"/{b}/o", headers=hdrs, signed=signed, creds=wrong,
            payload_hash="STREAMING-UNSIGNED-PAYLOAD-TRAILER", raw_body=body, body=data)
    got = getbody(be, b, "o")
    if got == data:
        eff = "OBJECT WRITTEN with WRONG secret"; v = "VULNERABLE(CVE-2025-31489)"
    elif got is not None:
        eff = f"written but differs: {got[:30]!r}"; v = "INFO"
    else:
        eff = f"not written ({r.short()})"; v = "SAFE"
    rec(be, "A8", "header-auth STREAMING-UNSIGNED-PAYLOAD-TRAILER signed with WRONG secret", "valid akid/bad secret",
        r, eff, "03 s7 / 07 2.5 (CVE-2025-31489)", v)


def _tiny_tar():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        info = tarfile.TarInfo("extracted.txt")
        payload = b"TARDATA"
        info.size = len(payload)
        t.addfile(info, io.BytesIO(payload))
    return buf.getvalue()


def A9(be):
    b = "t2-a9"; mkbucket(be, b)
    data = _tiny_tar()
    body, tr = _chunked_trailer(data)
    wrong = (ADMIN[0], "x" * 40)
    hdrs = [("x-amz-decoded-content-length", str(len(data))),
            ("Content-Encoding", "aws-chunked"),
            ("x-amz-trailer", "x-amz-checksum-crc32"),
            ("x-amz-meta-snowball-auto-extract", "true")]
    signed = ["host", "content-encoding", "x-amz-content-sha256", "x-amz-date",
              "x-amz-decoded-content-length", "x-amz-meta-snowball-auto-extract", "x-amz-trailer"]
    r = req(be, "PUT", f"/{b}/arch.tar", headers=hdrs, signed=signed, creds=wrong,
            payload_hash="STREAMING-UNSIGNED-PAYLOAD-TRAILER", raw_body=body, body=data)
    tarobj = getbody(be, b, "arch.tar")
    extracted = getbody(be, b, "extracted.txt")
    if extracted == b"TARDATA":
        eff = "TAR EXTRACTED (extracted.txt written) with wrong secret"; v = "VULNERABLE(CVE-2026-40344)"
    elif tarobj == data:
        eff = "tar object written (wrong secret) but not extracted"; v = "VULNERABLE(write w/ wrong secret)"
    elif tarobj is not None:
        eff = f"written differs {tarobj[:20]!r}"; v = "INFO"
    else:
        eff = f"not written ({r.short()})"; v = "SAFE"
    rec(be, "A9", "A8 + x-amz-meta-snowball-auto-extract:true (tiny tar)", "snowball auto-extract",
        r, eff, "03 s7 / 07 2.5 (CVE-2026-40344)", v)


def A10(be):
    b = "t2-a10"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"A10")
    for cid, off, note, expect_ok in [
        ("A10-16past", -16 * 60, "x-amz-date 16min past", False),
        ("A10-16fut", 16 * 60, "x-amz-date 16min future", False),
        ("A10-14past", -14 * 60, "x-amz-date 14min past", True),
    ]:
        r = req(be, "GET", f"/{b}/o", amzdate=amz_now(off))
        ok = r.status == 200
        if expect_ok:
            v = "CONFIRM(within-skew accepted)" if ok else "REFUTE(within-skew rejected)"
        else:
            v = "CONFIRM(skew rejected)" if not ok else "REFUTE(skew accepted)"
        rec(be, cid, note, note, r, f"{r.short()}", "03 s4 / 07 AUT-2 (15min skew)", v)
    # Date header instead of x-amz-date (valid time)
    host_hdr, region = hp(be)
    amzdate = amz_now()
    datehdr = rfc1123()
    hdrs = [("Host", host_hdr), ("Date", datehdr)]
    signed = ["date", "host"]
    auth = sign_headers("GET", f"/{b}/o", "", hdrs, signed, ADMIN, region, EMPTY_SHA, amzdate)
    r = req(be, "GET", f"/{b}/o", sign=False,
            unsigned_headers=[("Date", datehdr), ("Authorization", auth)])
    v = "ACCEPTS(Date header)" if r.status == 200 else "REJECTS(requires x-amz-date)"
    rec(be, "A10-date", "Date header (RFC1123) instead of x-amz-date", "Date-signed GET",
        r, f"{r.short()}", "03 s2.3 edge24 / s4", v)


def A11(be):
    host_hdr, region = hp(be)
    b = "t2-a11"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"A11")
    # over-max expires
    q = presign_query("GET", f"/{b}/o", host_hdr, ADMIN, region, expires=604801)
    r = req(be, "GET", f"/{b}/o", query=q, sign=False)
    v = "REJECTS(>604800)" if r.status >= 400 else "ACCEPTS(>604800)"
    rec(be, "A11-exp", "presigned X-Amz-Expires=604801 (>max)", "expires=604801",
        r, f"{r.short()}", "03 s4 / MinIO ErrMaximumExpires [S12]", v)
    # expired
    q = presign_query("GET", f"/{b}/o", host_hdr, ADMIN, region, expires=60, amzdate=amz_now(-7200))
    r = req(be, "GET", f"/{b}/o", query=q, sign=False)
    v = "CONFIRM(expired rejected)" if r.status >= 400 else "REFUTE(expired accepted)"
    rec(be, "A11-expired", "presigned expired (date-2h, expires=60)", "expired URL",
        r, f"{r.short()}", "03 s4 (reject expired)", v)
    # future-dated
    q = presign_query("GET", f"/{b}/o", host_hdr, ADMIN, region, expires=60, amzdate=amz_now(3600))
    r = req(be, "GET", f"/{b}/o", query=q, sign=False)
    v = "REJECTS(not-yet-valid)" if r.status >= 400 else "ACCEPTS(future-dated)"
    rec(be, "A11-future", "presigned future-dated (date+1h, expires=60)", "future X-Amz-Date",
        r, f"{r.short()}", "03 s4 / MinIO ErrRequestNotReadyYet [S12]", v)


def A12(be):
    b = "t2-a12"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"A12")
    # wrong region
    r = req(be, "GET", f"/{b}/o", region="eu-west-9")
    v = "REJECTS(region enforced)" if r.status >= 400 else "ACCEPTS(region ignored)"
    rec(be, "A12-region", "credential scope wrong region (eu-west-9)", "scope region=eu-west-9",
        r, f"{r.short()}", "03 s4 item5 (restrict scope region)", v)
    # wrong service s3x
    r = req(be, "GET", f"/{b}/o", service="s3x")
    v = "REJECTS(service enforced)" if r.status >= 400 else "ACCEPTS(service ignored)"
    rec(be, "A12-s3x", "credential scope wrong service (s3x)", "scope service=s3x",
        r, f"{r.short()}", "03 s4 item5 / 07 SeaweedFS CVE-2026-55873", v)
    # service sts
    r = req(be, "GET", f"/{b}/o", service="sts")
    v = "REJECTS(service enforced)" if r.status >= 400 else "ACCEPTS(service=sts)"
    rec(be, "A12-sts", "credential scope service=sts", "scope service=sts",
        r, f"{r.short()}", "03 s4 item5", v)
    # scope date != x-amz-date date
    amzdate = amz_now()
    yday = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).strftime("%Y%m%d")
    auth = auth_scopedate(be, "GET", f"/{b}/o", yday, amzdate)
    r = req(be, "GET", f"/{b}/o", sign=False,
            unsigned_headers=[("x-amz-date", amzdate), ("x-amz-content-sha256", EMPTY_SHA), ("Authorization", auth)])
    v = "REJECTS(date-mismatch)" if r.status >= 400 else "ACCEPTS(scope date != x-amz-date)"
    rec(be, "A12-scopedate", "scope date (yesterday) != x-amz-date (today)", "scopeDate!=amzDate",
        r, f"{r.short()}", "03 s4 item3", v)


def A13(be):
    host_hdr, region = hp(be)
    b = "t2-a13"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"A13")
    # SigV2 header auth
    datehdr = rfc1123()
    sts = f"GET\n\n\n{datehdr}\n/{b}/o"
    sig = v2_sign(ADMIN[1], sts)
    auth = f"AWS {ADMIN[0]}:{sig}"
    r = req(be, "GET", f"/{b}/o", sign=False,
            unsigned_headers=[("Date", datehdr), ("Authorization", auth)])
    v = "ACCEPTS(SigV2 header)" if r.status == 200 else f"REJECTS({r.code()})"
    rec(be, "A13-hdr", "SigV2 header auth (AWS AKID:HMAC-SHA1)", "SigV2 header",
        r, f"{r.short()} body={r.body[:16]!r}", "03 s1.5 / 07 AUT-3 (SigV2 live on-prem)", v)
    # SigV2 query auth
    expires = int(time.time()) + 300
    sts = f"GET\n\n\n{expires}\n/{b}/o"
    sig = v2_sign(ADMIN[1], sts)
    q = f"AWSAccessKeyId={uri_encode(ADMIN[0])}&Expires={expires}&Signature={uri_encode(sig)}"
    r = req(be, "GET", f"/{b}/o", query=q, sign=False)
    v = "ACCEPTS(SigV2 query)" if r.status == 200 else f"REJECTS({r.code()})"
    rec(be, "A13-qry", "SigV2 query auth (AWSAccessKeyId/Expires/Signature)", "SigV2 presign",
        r, f"{r.short()} body={r.body[:16]!r}", "03 s1.5 / 07 AUT-3", v)


def A14(be):
    b = "t2-a14"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"PRIVATE")
    for cid, method, path, note in [
        ("A14-get", "GET", f"/{b}/o", "anon GET object"),
        ("A14-put", "PUT", f"/{b}/anon", "anon PUT object"),
        ("A14-list", "GET", f"/{b}", "anon ListObjects"),
    ]:
        body = b"ANON" if method == "PUT" else b""
        r = req(be, method, path, body=body, sign=False)
        if method == "PUT":
            wrote = getbody(be, b, "anon") == b"ANON"
            eff = f"{r.short()} written={wrote}"
            v = "VULNERABLE(anon write)" if wrote else ("SAFE(rejected)" if r.status >= 400 else "INFO")
        else:
            eff = f"{r.short()} body={r.body[:20]!r}"
            leaked = (method == "GET" and path.endswith("/o") and r.body == b"PRIVATE")
            listed = (cid == "A14-list" and r.status == 200 and b"<ListBucket" in r.body)
            v = "VULNERABLE(anon read)" if (leaked or listed) else ("SAFE(rejected)" if r.status >= 400 else "INFO")
        rec(be, cid, note, note, r, eff, "03 s8 / 07 AUT-7 (anonymous default-deny)", v)


def A15(be):
    b = "t2-a15"; mkbucket(be, b)
    r = req(be, "PUT", f"/{b}/o", body=b"REAL-BODY",
            payload_hash=hashlib.sha256(b"OTHER-DATA").hexdigest())
    got = getbody(be, b, "o")
    if r.status >= 400 and got != b"REAL-BODY":
        v = "CONFIRM(hash mismatch rejected)"; eff = f"{r.short()} not written"
    elif got == b"REAL-BODY":
        v = "VULNERABLE(body!=hash accepted)"; eff = f"{r.short()} written anyway"
    else:
        v = "INFO"; eff = f"{r.short()} got={got!r}"
    rec(be, "A15", "x-amz-content-sha256 is hash of different data", "sha256 mismatch",
        r, eff, "03 s5a (body hash check)", v)


def A16(be):
    b = "t2-a16"; mkbucket(be, b)
    r = req(be, "PUT", f"/{b}/o", body=b"A16-UNSIGNED", payload_hash="UNSIGNED-PAYLOAD")
    got = getbody(be, b, "o")
    wrote = got == b"A16-UNSIGNED"
    eff = f"{r.short()} written={wrote}"
    v = "ACCEPTS(UNSIGNED-PAYLOAD over HTTP)" if wrote else ("REJECTS" if r.status >= 400 else "INFO")
    rec(be, "A16", "UNSIGNED-PAYLOAD header-auth PUT over plain HTTP", "UNSIGNED-PAYLOAD",
        r, eff, "03 s3.5 (HTTP rejection UNVERIFIED)", v)


def A17(be):
    b = "t2-a17"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"A17")
    # duplicate Authorization
    r = req(be, "GET", f"/{b}/o", unsigned_headers=[("Authorization", "AWS4-HMAC-SHA256 Credential=JUNK/x, SignedHeaders=host, Signature=dead")])
    v = "REJECTS(dup Authorization)" if r.status >= 400 else "ACCEPTS(dup Authorization)"
    rec(be, "A17-auth", "duplicate Authorization header (valid + junk)", "2x Authorization",
        r, f"{r.short()}", "07 FW-D7 (reject dup security headers)", v)
    # duplicate x-amz-date with different value
    r = req(be, "GET", f"/{b}/o", unsigned_headers=[("x-amz-date", amz_now(-3600))])
    v = "REJECTS(dup x-amz-date)" if r.status >= 400 else "ACCEPTS(dup x-amz-date)"
    rec(be, "A17-date", "duplicate x-amz-date header (different values)", "2x x-amz-date",
        r, f"{r.short()}", "07 FW-D7", v)


def A18(be):
    b = "t2-a18"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"A18")
    r = req(be, "GET", f"/{b}/o", sign=False, unsigned_headers=[("Authorization", "Bearer xyz.abc.def")])
    eff = f"{r.short()} body={r.body[:30]!r}"
    v = "REJECTS" if r.status >= 400 else "ACCEPTS(non-AWS scheme)"
    rec(be, "A18", "non-AWS Authorization scheme (Bearer)", "Authorization: Bearer",
        r, eff, "03 s8 / 07 2.4 (reject non-AWS schemes)", v)


def A19(be):
    b = "t2-a19"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"A19")
    # authenticated GET with response-content-type / disposition
    q = "response-content-type=text%2Fhtml&response-content-disposition=attachment%3Bfilename%3Dx.html"
    r = req(be, "GET", f"/{b}/o", query=q)
    ct = r.header("Content-Type"); cd = r.header("Content-Disposition")
    honoured = ct == "text/html" and cd and "attachment" in cd
    eff = f"auth GET ct={ct!r} cd={cd!r} honoured={honoured}"
    rec(be, "A19-auth", "authenticated GET response-content-type/disposition override", "response-* signed",
        r, eff, "03 s6 (response-* honoured when signed)", "CONFIRM(honoured)" if honoured else "INFO")
    # CRLF injection in response-content-disposition (authenticated, signed query)
    q2 = "response-content-disposition=attachment%3Bfilename%3D%22a%0D%0AX-Injected%3A%20yes%22"
    r2 = req(be, "GET", f"/{b}/o", query=q2)
    # real injection = a SEPARATE header named x-injected, or raw CR/LF surviving in the value
    sep_hdr = any(k.lower() == "x-injected" for k, _ in r2.headers)
    cd = r2.header("Content-Disposition") or ""
    raw_crlf = ("\r" in cd) or ("\n" in cd)
    injected = sep_hdr or raw_crlf
    eff2 = f"{r2.short()} cd={cd!r} sep_header={sep_hdr} raw_crlf={raw_crlf}"
    v2 = "VULNERABLE(CRLF reflected)" if injected else "SAFE(no CRLF injection)"
    rec(be, "A19-crlf", "CR/LF in response-content-disposition", "CRLF in response-*",
        r2, eff2, "03 s6 / 07 Ceph CVE-2020-1760", v2)
    # best-effort public-read anon GET with response-* (x-amz-acl SIGNED so it is actually applied)
    req(be, "PUT", f"/{b}", unsigned_headers=[])  # ensure bucket
    req(be, "PUT", f"/{b}/pub", body=b"PUBDATA", headers=[("x-amz-acl", "public-read")])
    req(be, "PUT", f"/{b}", query="acl", headers=[("x-amz-acl", "public-read")])  # bucket ACL too
    anon = req(be, "GET", f"/{b}/pub", query=q, sign=False)
    if anon.status == 200:
        ct = anon.header("Content-Type")
        eff3 = f"anon GET public-read ok ct={ct!r} (response-* on anon: {'honoured' if ct=='text/html' else 'ignored'})"
        v3 = "VULNERABLE(response-* on anon honoured)" if ct == "text/html" else "INFO(anon read allowed, response-* ignored)"
    else:
        eff3 = f"public-read not established / anon {anon.short()} (skip)"
        v3 = "N/A"
    rec(be, "A19-anon", "anonymous GET of public-read object with response-*", "anon response-*",
        anon, eff3, "03 s6 / 07 Ceph CVE-2020-1760 (response-* refused for anon [S38])", v3)


def A20(be):
    b = "t2-a20"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"A20")
    # unknown access key
    r1 = req(be, "GET", f"/{b}/o", creds=("AKDOESNOTEXIST000001", "y" * 40))
    # known key wrong secret
    r2 = req(be, "GET", f"/{b}/o", creds=(ADMIN[0], "y" * 40))
    # nonexistent bucket
    r3 = req(be, "GET", "/t2-a20-nonexistent-bucket/o")
    c1, c2, c3 = r1.code(), r2.code(), r3.code()
    oracle = (c1 != c2)
    eff = f"unknownKey={r1.status}/{c1}  wrongSecret={r2.status}/{c2}  noBucket={r3.status}/{c3}  distinct_key_errors={oracle}"
    v = "ORACLE(distinct unknown-key vs wrong-secret)" if oracle else "no-oracle(codes merged)"
    rec(be, "A20", "error oracle: unknown key vs wrong secret vs NoSuchBucket", "3 probes",
        r1, eff, "07 AUT-1 (enumeration oracle)", v)


def A21(be):
    if be not in ("ceph-rgw", "seaweedfs", "garage"):
        return
    b = "t2-a21"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"RO-TEST")  # admin creates object
    # ro PUT (write attempt)
    r = req(be, "PUT", f"/{b}/ro-wrote", body=b"ROWRITE", creds=RO)
    wrote = getbody(be, b, "ro-wrote") == b"ROWRITE"
    # ro DELETE attempt
    d = req(be, "DELETE", f"/{b}/o", creds=RO)
    still = getbody(be, b, "o") == b"RO-TEST"
    eff = f"ro PUT {r.short()} wrote={wrote}; ro DELETE {d.short()} objStillPresent={still}"
    if wrote or not still:
        v = "VULNERABLE(ro can write/delete)"
    else:
        v = "CONFIRM(ro read-only enforced)"
    rec(be, "A21", "ro identity cannot PUT/DELETE", "ro write+delete",
        r, eff, "README identities / 07 2.4 (authorization)", v)


CASES = [A1, A2, A3, A4, A5, A6, A7, A8, A9, A10, A11, A12, A13, A14, A15, A16, A17, A18, A19, A20, A21]

if __name__ == "__main__":
    import os
    os.makedirs("results", exist_ok=True)
    for be in ONLY:
        if req(be, "GET", "/").status in (-1, 0):
            print(be, "DOWN"); continue
        print(f"===== {be} =====")
        for fn in CASES:
            try:
                fn(be)
            except Exception as e:
                import traceback
                rec(be, fn.__name__, "EXCEPTION", "-", type("R", (), {"status": None, "short": lambda s: "ERR", "code": lambda s: None})(),
                    f"{e!r}", "-", "ERROR")
                traceback.print_exc()
    print(f"\nWrote {len(RECORDS)} records to {OUT}")
