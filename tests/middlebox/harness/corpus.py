"""Dialect and edge-case corpus.

Each Case reproduces how a specific client (or class of clients) phrases an S3 request on the wire,
or an edge of the protocol that implementations read differently. Sources: the recorded client
traffic of the lab run (tests/lab/results/t5logs, summarised in t5-summary.md) and the dialect
research (findings 01-addressing, 05-data-transfer, 06-dialects). Every case runs in every
addressing style that applies (harness/addressing.py), direct and through the middlebox.

A backend that does not support a dialect is a FINDING (BACKEND-DEFECT), not a failure. A
middlebox that treats a dialect differently from the backend is a failure (MB-DEFECT/DIVERGENT).
"""
import re
import urllib.parse

from . import rawhttp, sigv4
from .cases import Case
from .s3 import xml_find_all

DATA = b"mbtest-object-data-0123456789-" * 40          # 1,200 bytes
DATA2 = b"second-object-" * 50


# ------------------------------------------------------------------ check helpers
def status_in(*codes):
    def chk(resp, s3d, b, ctx):
        return resp.status in codes, resp.short()
    return chk


def all_of(*checks):
    def chk(resp, s3d, b, ctx):
        notes = []
        for c in checks:
            ok, n = c(resp, s3d, b, ctx)
            notes.append(str(n))
            if not ok:
                return False, "; ".join(notes)
        return True, "; ".join(notes)
    return chk


def lists_bucket(expect_keys=None, v1=None):
    """Response is a ListBucketResult for this bucket (not ListBuckets / another op)."""
    def chk(resp, s3d, b, ctx):
        if resp.status != 200:
            return False, resp.short()
        if b"<ListBucketResult" not in resp.body:
            return False, "200 but not a ListBucketResult: " + resp.body[:80].decode("latin1")
        names = [e.text for e in xml_find_all(resp.body, "Name")]
        if names != [b]:
            return False, f"Name={names}"
        if expect_keys is not None:
            keys = sorted(urllib.parse.unquote_plus(e.text or "") for e in xml_find_all(resp.body, "Key"))
            if keys != sorted(expect_keys):
                return False, f"keys={keys}"
        if v1 is not None:
            is_v2 = b"<KeyCount>" in resp.body
            if v1 == is_v2:
                return False, "answered as ListObjects" + ("V2" if is_v2 else "V1")
        return True, "ListBucketResult ok"
    return chk


def body_is(data):
    def chk(resp, s3d, b, ctx):
        return resp.status in (200, 206) and resp.body == data, f"{resp.short()} len={len(resp.body)}"
    return chk


def stored(key, data, raw=False):
    """Post-state: the object is readable direct (path-style) with exactly these bytes."""
    def chk(resp, s3d, b, ctx):
        if not (200 <= resp.status < 300):
            return False, resp.short()
        r = s3d.req("GET", f"/{b}/{key if raw else rawhttp_quote(key)}")
        return r.status == 200 and r.body == data, f"{resp.short()}; read-back {r.short()} len={len(r.body)}"
    return chk


def absent(*keys):
    def chk(resp, s3d, b, ctx):
        bad = [k for k in keys if s3d.head(b, k).status != 404]
        return (200 <= resp.status < 300) and not bad, f"{resp.short()}; still present={bad}"
    return chk


def not_stored(*keys):
    """Keys do not exist afterwards, whatever the response (for negative cases)."""
    def chk(resp, s3d, b, ctx):
        bad = [k for k in keys if s3d.head(b, k).status != 404]
        return not bad, f"{resp.short()}; stored={bad}"
    return chk


def bucket_exists(want=True):
    def chk(resp, s3d, b, ctx):
        name = ctx.get("newbucket", b)
        st = s3d.head_bucket(name).status
        return (200 <= resp.status < 300) and ((st == 200) == want), f"{resp.short()}; HeadBucket={st}"
    return chk


def rawhttp_quote(k):
    return urllib.parse.quote(k, safe="/-_.~")


def seed(*pairs):
    def setup(s3d, b):
        for k, d in pairs:
            r = s3d.put(b, k, d)
            assert r.status == 200, f"seed {k}: {r}"
        return {}
    return setup


def seed_keys(keys):
    return seed(*[(k, DATA) for k in keys])


# ------------------------------------------------------------------ request helpers
def presigned(s3, method, b, k, expires=3600, extra_query="", v2=False, body=b"", headers=(), amzdate=None,
              signed_headers=()):
    host, target = s3.presign(method, b, k, expires, extra_query, v2, amzdate, signed_headers=signed_headers)
    return rawhttp.build(s3.ep, method, target, "", headers, body, sign=False, host_hdr=host)


def post_object(s3, b, key, data, extra_fields=(), conditions=()):
    fields = sigv4.post_policy_fields(b, key, s3.creds, s3.ep.region, conditions=list(conditions))
    fields += list(extra_fields)
    boundary = "----mbtestboundary7MA4YWxkTrZu0gW"
    body = b""
    for n, v in fields:
        body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{n}\"\r\n\r\n{v}\r\n".encode()
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"f.bin\"\r\n"
             f"Content-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
    loc = s3.at(b)
    return rawhttp.build(s3.ep, "POST", loc.target or (loc.path if loc.path.endswith("/") else loc.path + "/"),
                         "", [("Content-Type", f"multipart/form-data; boundary={boundary}")], body, sign=False,
                         host_hdr=loc.host)


def delete_objects_body(keys, quiet=False):
    return ("<Delete>" + ("<Quiet>true</Quiet>" if quiet else "") +
            "".join(f"<Object><Key>{k}</Key></Object>" for k in keys) + "</Delete>").encode()


# ------------------------------------------------------------------ the corpus
def policy_cases():
    """Cases that test a firewall policy rather than transparency (tests/test_policy.py)."""
    return [c for c in _all_cases() if "policy" in c.tags]


def cases():
    """Transparency corpus: every case a pass-through middlebox must forward unchanged."""
    return [c for c in _all_cases() if "policy" not in c.tags]


def _all_cases():
    C = []
    add = C.append

    # --- service / bucket level --------------------------------------------------------------
    add(Case("listbuckets", lambda s, b, c: s.build_at("GET"), check=all_of(
        status_in(200), lambda r, *a: (b"<ListAllMyBucketsResult" in r.body, "ListAllMyBucketsResult")),
        source="all clients", desc="GET / (service)", bucket=False,
        compare_body=False))   # the bucket list is shared with concurrent runs; the check validates the shape
    add(Case("headbucket", lambda s, b, c: s.build_at("HEAD", b), check=status_in(200),
             source="rclone, restic, s5cmd", desc="HEAD bucket"))
    add(Case("headbucket-slash", lambda s, b, c: s.build_at("HEAD", b, bucket_slash=True), check=status_in(200),
             source="s3cmd/minio-go style", desc="HEAD /bucket/"))
    add(Case("location", lambda s, b, c: s.build_at("GET", b, query="location"),
             check=all_of(status_in(200), lambda r, *a: (b"LocationConstraint" in r.body, "LocationConstraint")),
             source="s3cmd, AWS SDKs", desc="GET /bucket?location"))
    add(Case("location-slash-empty", lambda s, b, c: s.build_at("GET", b, query="location=", bucket_slash=True),
             check=all_of(status_in(200), lambda r, *a: (b"LocationConstraint" in r.body, "LocationConstraint")),
             source="minio-go (probe before first use)", desc="GET /bucket/?location= (empty value, slash)"))

    def mk_create(slash=False, body=b"", hdrs=()):
        def req(s, b, ctx):
            return s.build_at("PUT", ctx["newbucket"], body=body, headers=hdrs, bucket_slash=slash)
        return req

    def newb(s3d, b):
        return {"newbucket": b + "-n"}

    def cleanup_new(check):
        def chk(resp, s3d, b, ctx):
            ok, n = check(resp, s3d, b, ctx)
            s3d.nuke_bucket(ctx["newbucket"])
            return ok, n
        return chk
    add(Case("createbucket", mk_create(), setup=newb, check=cleanup_new(bucket_exists()),
             source="botocore, Go v2, Java v2 (no trailing slash)", desc="PUT /newbucket, empty body"))
    add(Case("createbucket-slash", mk_create(slash=True), setup=newb, check=cleanup_new(bucket_exists()),
             source="s3cmd mb, minio-go, JS v3", desc="PUT /newbucket/ (trailing slash)"))
    add(Case("createbucket-locconstraint-us-east-1", mk_create(body=b"<CreateBucketConfiguration><LocationConstraint>us-east-1</LocationConstraint></CreateBucketConfiguration>"),
             setup=newb, check=cleanup_new(bucket_exists()),
             source="clients that always send LocationConstraint", desc="AWS rejects us-east-1 here; stores differ"))
    add(Case("createbucket-locconstraint-US", mk_create(slash=True, body=b"<CreateBucketConfiguration><LocationConstraint>US</LocationConstraint></CreateBucketConfiguration>"),
             setup=newb, check=cleanup_new(bucket_exists()),
             source="s3cmd (bucket_location = US default)", desc="legacy US location constraint"))
    add(Case("createbucket-existing", lambda s, b, c: s.build_at("PUT", b),
             check=status_in(200, 409), source="rclone (CreateBucket before every upload)",
             desc="BucketAlreadyOwnedByYou vs 200"))
    add(Case("deletebucket-slash", lambda s, b, c: s.build_at("DELETE", c["newbucket"], bucket_slash=True),
             setup=lambda s3d, b: (s3d.create_bucket(b + "-n"), {"newbucket": b + "-n"})[1],
             check=cleanup_new(bucket_exists(False)), source="s3cmd rb, minio-go, JS v3", desc="DELETE /bucket/"))

    # --- listing dialects --------------------------------------------------------------------
    keys = ["a/1", "a/2", "b/c/3", "top", "sp ace", "plus+key", "ü-nicode"]
    sk = seed_keys(keys)
    L = [
        ("list-v1", "", "s3cmd ls (V1)", True),
        ("list-v1-slash-delim", "delimiter=%2F", "s3cmd: GET /b/?delimiter=%2F", True),
        ("list-v2-cli-order", "list-type=2&prefix=&delimiter=%2F&encoding-type=url", "AWS CLI v1/v2 s3 ls", False),
        ("list-v2-rclone", "delimiter=%2F&encoding-type=url&list-type=2&max-keys=1000&prefix=", "rclone", False),
        ("list-v2-miniogo", "delimiter=%2F&encoding-type=url&fetch-owner=true&list-type=2&prefix=", "minio-go/mc", False),
        ("list-v2-bare", "list-type=2", "Go v2, JS v3, Java v2", False),
        ("list-v2-unencoded-delim", "list-type=2&delimiter=/", "hand-written clients (unencoded / in query)", False),
        ("list-v2-prefix-slash-raw", "list-type=2&prefix=a/", "unencoded / in prefix", False),
        ("list-v2-prefix-encoded", "list-type=2&prefix=a%2F", "encoded / in prefix", False),
        ("list-v2-prefix-lowerhex", "list-type=2&prefix=a%2f", "lower-case percent hex", False),
        ("list-v2-start-after", "list-type=2&start-after=a%2F2", "start-after", False),
        ("list-v2-maxkeys-1", "list-type=2&max-keys=1", "paging", False),
        ("list-v2-maxkeys-0", "list-type=2&max-keys=0", "max-keys=0 edge", False),
        ("list-v1-marker", "marker=a%2F2", "V1 marker paging", True),
        ("list-v2-plus-in-prefix", "list-type=2&prefix=plus%2Bkey", "+ encoded as %2B", False),
        ("list-v2-plus-literal", "list-type=2&prefix=plus+key", "literal + in query (form-encoding ambiguity)", False),
        ("list-v2-space-encoded", "list-type=2&prefix=sp%20ace", "space as %20", False),
        ("list-v2-delim-nonslash", "list-type=2&delimiter=-", "delimiter other than /", False),
        ("list-versions", "versions", "ListObjectVersions", None),
        ("list-v2-dup-param", "list-type=2&prefix=a%2F&prefix=b%2F", "duplicate parameter (first vs last wins)", False),
        ("list-v2-unknown-param", "list-type=2&zz-unknown=1", "unknown query parameter", False),
        # report C3: empty values, parameters without '=', stray separators, unusual encodings
        ("list-v2-all-empty", "list-type=2&prefix=&delimiter=&start-after=&continuation-token=",
         "empty-valued parameters", False),
        ("list-v2-flag-noequals", "list-type=2&fetch-owner", "parameter without '='", False),
        ("list-v2-trailing-amp", "list-type=2&", "trailing '&'", False),
        ("list-v2-double-amp", "list-type=2&&prefix=a%2F", "empty parameter between '&&'", False),
        ("list-v2-encoded-equals", "list-type=2&prefix=a%3Db", "'=' encoded inside a value", False),
        ("list-v2-raw-semicolon", "list-type=2&prefix=a;b", "raw ';' (legacy query separator)", False),
        ("list-v2-unicode-prefix", "list-type=2&prefix=%C3%BC", "UTF-8 percent-encoded value", False),
        ("list-v2-overencoded", "list-type=2&prefix=a%252F", "double percent-encoding", False),
        ("list-v2-encoded-name", "list%2Dtype=2", "percent-encoded parameter name", False),
        ("list-v2-uppercase-name", "LIST-TYPE=2", "parameter name case", False),
    ]
    for cid, qs, src, v1 in L:
        for slash in (False, True):
            add(Case(cid + ("-slash" if slash else ""),
                     (lambda qs, slash: lambda s, b, c: s.build_at("GET", b, query=qs, bucket_slash=slash))(qs, slash),
                     setup=sk,
                     check=(status_in(200) if cid == "list-versions" else lists_bucket(v1=v1)),
                     source=src + (" + trailing slash bucket path (s3cmd/minio-go/JS v3)" if slash else ""),
                     desc=f"GET bucket?{qs}"))

    # --- multipart dialects ------------------------------------------------------------------
    def mpu_flow(create_q, part_q_fmt, complete_q_fmt):
        def setup(s3d, b):
            return {}

        def req(s, b, ctx):
            # create through the path under test, then parts + complete through the same path
            from .s3 import S3
            r = rawhttp.send(s.ep, s.build_at("POST", b, "mp", query=create_q))
            m = re.search(rb"<UploadId>([^<]+)</UploadId>", r.body)
            if not m:
                return s.build_at("POST", b, "mp", query=create_q)
            uid = urllib.parse.quote(m.group(1).decode(), safe="")
            p1 = b"A" * (5 * 1024 * 1024)
            p2 = b"B" * 1000
            et = []
            for n, d in ((1, p1), (2, p2)):
                pr = rawhttp.send(s.ep, s.build_at("PUT", b, "mp", query=part_q_fmt.format(n=n, u=uid), body=d))
                et.append((n, pr.header("ETag")))
            body = ("<CompleteMultipartUpload>" + "".join(
                f"<Part><PartNumber>{n}</PartNumber><ETag>{e}</ETag></Part>" for n, e in et) +
                "</CompleteMultipartUpload>").encode()
            return s.build_at("POST", b, "mp", query=complete_q_fmt.format(u=uid), body=body)
        return setup, req

    mp_data = b"A" * (5 * 1024 * 1024) + b"B" * 1000
    for cid, cq, pq, cpq, src in [
        ("mpu-uploads-bare", "uploads", "partNumber={n}&uploadId={u}", "uploadId={u}", "botocore, Java v2, s3cmd"),
        ("mpu-uploads-empty", "uploads=", "partNumber={n}&uploadId={u}", "uploadId={u}", "Go v2, JS v3, minio-go, rclone"),
        ("mpu-uploads-xid", "uploads=&x-id=CreateMultipartUpload", "partNumber={n}&uploadId={u}&x-id=UploadPart",
         "uploadId={u}&x-id=CompleteMultipartUpload", "Go v2 / JS v3 with x-id"),
        ("mpu-param-order", "uploads", "uploadId={u}&partNumber={n}", "uploadId={u}", "uploadId before partNumber"),
    ]:
        st, rq = mpu_flow(cq, pq, cpq)
        add(Case(cid, rq, setup=st, check=stored("mp", mp_data), source=src, desc="CreateMPU/UploadPart/Complete",
                 tags={"mpu"}, compare_body=False))

    # --- x-id and object-level dialects ----------------------------------------------------------
    so = seed(("obj", DATA), ("obj2", DATA2))
    add(Case("put-xid", lambda s, b, c: s.build_at("PUT", b, "k", query="x-id=PutObject", body=DATA),
             check=stored("k", DATA), source="Go v2, JS v3, rclone", desc="PUT ?x-id=PutObject"))
    add(Case("get-xid", lambda s, b, c: s.build_at("GET", b, "obj", query="x-id=GetObject"), setup=so,
             check=body_is(DATA), source="Go v2, JS v3, rclone", desc="GET ?x-id=GetObject"))
    add(Case("delete-xid", lambda s, b, c: s.build_at("DELETE", b, "obj", query="x-id=DeleteObject"), setup=so,
             check=absent("obj"), source="Go v2, JS v3, rclone", desc="DELETE ?x-id=DeleteObject"))
    add(Case("get-xid-mismatch", lambda s, b, c: s.build_at("GET", b, "obj", query="x-id=PutObjectAcl"), setup=so,
             check=body_is(DATA), source="crafted (RustFS selects op by x-id)", desc="x-id naming another operation"))

    # trailing slash behind the object name
    add(Case("put-dir-marker", lambda s, b, c: s.build_at("PUT", b, "dir/", body=b""),
             check=stored("dir/", b""), source="s3cmd/s3fs/console folder objects", desc="PUT key with trailing / (0 B)"))
    add(Case("put-trailing-slash-data", lambda s, b, c: s.build_at("PUT", b, "file/", body=DATA),
             check=stored("file/", DATA), source="s3cmd put to s3://b/name/ (key gets trailing /)",
             desc="PUT data to key ending in /"))
    add(Case("get-obj-trailing-slash", lambda s, b, c: s.build_at("GET", b, "obj/"), setup=so,
             check=status_in(404), source="s3cmd info/get with trailing / behind object name",
             desc="GET obj/ when only obj exists: must be 404 (distinct key)"))
    add(Case("head-obj-trailing-slash", lambda s, b, c: s.build_at("HEAD", b, "obj/"), setup=so,
             check=status_in(404), source="s3cmd", desc="HEAD obj/ when only obj exists"))
    add(Case("delete-obj-trailing-slash", lambda s, b, c: s.build_at("DELETE", b, "obj/"), setup=so,
             check=lambda r, s3d, b, c: (r.status == 204 and s3d.head(b, "obj").status == 200,
                                         f"{r.short()}; obj still present={s3d.head(b, 'obj').status}"),
             source="s3cmd del s3://b/obj/", desc="DELETE obj/ must not delete obj"))
    add(Case("get-dir-marker", lambda s, b, c: s.build_at("GET", b, "dir/"), setup=seed(("dir/", b"")),
             check=body_is(b""), source="s3fs/s3cmd directory markers", desc="GET existing dir/ marker"))

    # --- key encoding edges ------------------------------------------------------------------------
    KE = [
        ("key-space-%20", "sp ace", "sp%20ace"),
        ("key-plus-literal", "plus+key", "plus+key"),
        ("key-plus-encoded", "plus+key", "plus%2Bkey"),
        ("key-tilde-encoded", "t~ilde", "t%7Eilde"),
        ("key-lowerhex", "a b", "a%20b"),
        ("key-encoded-slash", "a/b", "a%2Fb"),
        ("key-double-slash", "a//b", "a//b"),
        ("key-dot-segment", "a/./b", "a/./b"),
        ("key-dotdot-segment", "x/../y", "x/../y"),
        ("key-leading-slash", "/lead", "/lead"),
        ("key-unicode-encoded", "ü-nicode", "%C3%BC-nicode"),
        ("key-unicode-raw-utf8", "ü-nicode", "ü-nicode"),
        ("key-nfd", "ü-nfd", urllib.parse.quote("ü-nfd", safe="")),
        ("key-semicolon", "a;b", "a;b"),
        ("key-backslash", "a\\b", "a%5Cb"),
        ("key-hash-encoded", "h#ash", "h%23ash"),
        ("key-question-encoded", "q?mark", "q%3Fmark"),
        ("key-percent-encoded", "p%cent", "p%25cent"),
        ("key-1024", "k" * 1024, "k" * 1024),
        ("key-ctrl-tab", "t\tab", "t%09ab"),
    ]
    for cid, logical, wire in KE:
        def put_req(wire):
            return lambda s, b, c: s.build_at("PUT", b, wire, body=DATA, raw_key=True)

        def put_chk(logical):
            def chk(resp, s3d, b, ctx):
                if not (200 <= resp.status < 300):
                    return False, resp.short()
                keys = s3d.list_keys(b) or []
                return logical in keys, f"{resp.short()}; listed={keys[:4]}"
            return chk
        # non-ASCII bytes in the request target are invalid HTTP (RFC 9112 3.2 / RFC 3986); no SDK sends
        # them. Maintainer decision: s3firewall must reject them -> tests/test_policy.py, not transparency.
        pol = {"policy", "invalid-target"} if any(ord(ch) > 127 for ch in wire) else set()
        add(Case("put-" + cid, put_req(wire), check=put_chk(logical), source="key corpus (findings 01 §4)",
                 desc=f"PUT key {logical!r} sent as {wire!r}", tags={"keys"} | pol))
        add(Case("get-" + cid, (lambda wire: lambda s, b, c: s.build_at("GET", b, wire, raw_key=True))(wire),
                 setup=seed((logical, DATA)), check=body_is(DATA), source="key corpus",
                 desc=f"GET key {logical!r} sent as {wire!r}", tags={"keys"} | pol))

    # --- header dialects ---------------------------------------------------------------------------
    H = [
        ("no-user-agent", [], "s3cmd (sends no User-Agent)"),
        ("ua-mozilla", [("User-Agent", "Mozilla/5.0 (X11; Linux x86_64)")], "browsers (MinIO changes behaviour on Mozilla)"),
        ("ua-boto", [("User-Agent", "Boto3/1.44.21 md/Botocore#1.44.21 ua/2.1 os/linux")], "botocore"),
        ("sdk-invocation-headers", [("amz-sdk-invocation-id", "0f1d2c3b-aaaa-bbbb-cccc-000000000000"),
                                    ("amz-sdk-request", "attempt=1; max=3")], "AWS SDKs v2 generation"),
        ("x-amz-user-agent", [("x-amz-user-agent", "aws-sdk-js/3.1187.0")], "JS v3 (signed)"),
        ("checksum-mode-upper", [("x-amz-checksum-mode", "ENABLED")], "boto3, Go v2, JS v3"),
        ("checksum-mode-lower", [("x-amz-checksum-mode", "enabled")], "AWS CLI v2 CRT"),
        ("java-te-append-md5", [("x-amz-te", "append-md5")], "AWS Java SDK v2 GetObject"),
        ("accept-encoding-gzip", [("Accept-Encoding", "gzip, deflate")], "most HTTP stacks"),
        ("accept-encoding-identity", [("Accept-Encoding", "identity")], "aws-c-http"),
        ("header-case-lower", [("x-amz-meta-z", "1"), ("accept", "*/*")], "Go net/http canonical vs raw"),
        ("dup-meta-headers", [("x-amz-meta-dup", "one"), ("x-amz-meta-dup", "two")], "duplicate signed headers"),
        ("header-odd-whitespace", [("x-amz-meta-ws", "  a   b\t c  ")], "folded/odd whitespace (SigV4 trims)"),
        ("date-and-amzdate", [("Date", sigv4.http_date())], "Date + x-amz-date both present"),
        ("conn-keepalive", [("Connection", "keep-alive")], "HTTP/1.0-era clients"),
    ]
    for cid, hdrs, src in H:
        sign_all = [n.lower() for n, _ in hdrs if n.lower().startswith(("x-amz-", "amz-"))]
        add(Case("get-hdr-" + cid, (lambda hdrs: lambda s, b, c: s.build_at("GET", b, "obj", headers=hdrs,
                                                                           connection=None if any(n.lower() == "connection" for n, _ in hdrs) else "close"))(hdrs),
                 setup=so, check=body_is(DATA), source=src, desc=f"GET with {hdrs}", tags={"headers"}))

    add(Case("put-unicode-meta", lambda s, b, c: s.build_at("PUT", b, "k", body=DATA,
                                                            headers=[("x-amz-meta-uni", "äöü-値")]),
             check=stored("k", DATA), source="clients sending raw UTF-8 metadata", desc="non-ASCII x-amz-meta value"))
    def meta_roundtrip(key, name, value):
        """Post-state: object stored and its user metadata reads back byte-identical (HEAD, direct)."""
        def chk(resp, s3d, b, ctx):
            ok, why = stored(key, DATA)(resp, s3d, b, ctx)
            if not ok:
                return ok, why
            h = s3d.req("HEAD", f"/{b}/{key}").header(name)
            return h == value, f"{why}; {name}: {h!r}"
        return chk
    for cid, val, desc in [
            ("put-meta-xss-script", "<script>alert(1)</script>", "script tag in x-amz-meta (stored-XSS demo)"),
            ("put-meta-xss-attr", "\"'><img src=x onerror=alert(1)>", "quotes and an event-handler attribute"),
            ("put-meta-rfc2047", "=?UTF-8?B?PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==?=", "RFC 2047 encoded word")]:
        add(Case(cid, lambda s, b, c, v=val: s.build_at("PUT", b, "k", body=DATA, headers=[("x-amz-meta-x", v)]),
                 check=meta_roundtrip("k", "x-amz-meta-x", val), desc=desc,
                 source="F5 lab poisoning demo (research report 3.4): a signed header a WAF must not alter"))
    for path in ("live", "ready", "cluster", "cluster/read"):
        add(Case(f"minio-health-{path.replace('/', '-')}",
                 lambda s, b, c, p=path: s.build("GET", f"/minio/health/{p}", sign=False),
                 check=status_in(200), bucket=False, needs={"minio-ext"},
                 source="MinIO/SILO health endpoints (BIG-IP monitors in the F5 lab)",
                 desc=f"unsigned GET /minio/health/{path}"))
    add(Case("put-meta-120-headers", lambda s, b, c: s.build_at(
                 "PUT", b, "k", body=DATA, headers=[(f"x-amz-meta-m{i:03d}", "1") for i in range(120)]),
             check=stored("k", DATA), source="many small user-metadata fields (S3 limits bytes, not count)",
             desc="120 x-amz-meta-* headers (>101: default haproxy tune.http.maxhdr)"))
    add(Case("put-big-meta", lambda s, b, c: s.build_at("PUT", b, "k", body=DATA, headers=[("x-amz-meta-big", "v" * 1900)]),
             check=stored("k", DATA), source="metadata near the 2 KiB limit", desc="large user metadata"))
    add(Case("put-content-md5", lambda s, b, c: s.build_at("PUT", b, "k", body=DATA, headers=[("Content-MD5", sigv4.md5_b64(DATA))]),
             check=stored("k", DATA), source="s5cmd, rclone, minio-go", desc="PUT with Content-MD5"))
    add(Case("put-checksum-crc32-hdr", lambda s, b, c: s.build_at("PUT", b, "k", body=DATA, headers=[
        ("x-amz-checksum-crc32", sigv4.crc32_b64(DATA)), ("x-amz-sdk-checksum-algorithm", "CRC32")]),
        check=stored("k", DATA), source="boto3/CLI v1 2025 default (header form)", desc="CRC32 header"))
    add(Case("put-checksum-crc64-hdr", lambda s, b, c: s.build_at("PUT", b, "k", body=DATA, headers=[
        ("x-amz-checksum-crc64nvme", sigv4.crc64_b64(DATA))]),
        check=stored("k", DATA), source="CLI v2 / C++ default algorithm", desc="CRC64NVME header, no sdk-alg"))
    add(Case("put-unsigned-payload", lambda s, b, c: s.build_at("PUT", b, "k", body=DATA, payload_hash=sigv4.UNSIGNED),
             check=stored("k", DATA), source="rclone, minio-go over TLS, CLI v2 WHEN_REQUIRED", desc="UNSIGNED-PAYLOAD"))
    add(Case("put-no-content-type", lambda s, b, c: s.build_at("PUT", b, "k", body=DATA),
             check=stored("k", DATA), source="many", desc="no Content-Type"))
    add(Case("put-expect-100", lambda s, b, c: s.build_at("PUT", b, "k", body=DATA, headers=[("Expect", "100-continue")]),
             check=stored("k", DATA), source="botocore, Java v2, size-based in Go/JS/rclone/s5cmd",
             desc="Expect: 100-continue sent with the body (no wait)"))
    add(Case("put-if-none-match", lambda s, b, c: s.build_at("PUT", b, "obj", body=DATA2, headers=[("If-None-Match", "*")]),
             setup=so, check=lambda r, s3d, b, c: (s3d.get(b, "obj").body == DATA, f"{r.short()}; obj unchanged"),
             source="Terraform lockfile, Delta/Iceberg", desc="conditional create on existing key (expect 412)"))
    add(Case("put-zero-cl", lambda s, b, c: s.build_at("PUT", b, "empty", body=b""), check=stored("empty", b""),
             source="all", desc="0-byte PUT"))
    add(Case("http10-get", lambda s, b, c: s.build_at("GET", b, "obj", http_version="HTTP/1.0", connection=None),
             setup=so, check=body_is(DATA), source="HTTP/1.0 clients/monitors", desc="HTTP/1.0 GET"))

    # --- DeleteObjects dialects ------------------------------------------------------------------
    dk = ["d1", "d2", "d 3"]
    dbody = delete_objects_body(["d1", "d2", "d 3"])
    for cid, hdrs, slash, q, src in [
        ("delobjs-md5", [("Content-MD5", sigv4.md5_b64(dbody))], False, "delete", "minio-go, s3cmd, s5cmd, pre-2025 SDKs"),
        ("delobjs-md5-slash", [("Content-MD5", sigv4.md5_b64(dbody))], True, "delete", "s3cmd: POST /b/?delete"),
        ("delobjs-crc32", [("x-amz-checksum-crc32", sigv4.crc32_b64(dbody)), ("x-amz-sdk-checksum-algorithm", "CRC32")],
         False, "delete", "AWS SDKs 2025+ (no Content-MD5)"),
        ("delobjs-crc64", [("x-amz-checksum-crc64nvme", sigv4.crc64_b64(dbody)), ("x-amz-sdk-checksum-algorithm", "CRC64NVME")],
         False, "delete", "AWS CLI v2"),
        ("delobjs-none", [], False, "delete", "no integrity header (ECS rejects)"),
        ("delobjs-empty-value", [("Content-MD5", sigv4.md5_b64(dbody))], False, "delete=", "Go v2, JS v3, s5cmd: ?delete="),
        ("delobjs-form-ctype", [("Content-MD5", sigv4.md5_b64(dbody)), ("Content-Type", "application/x-www-form-urlencoded")],
         False, "delete", "curl default content-type (MinIO: form POST = STS)"),
    ]:
        add(Case(cid, (lambda hdrs, slash, q: lambda s, b, c: s.build_at("POST", b, query=q, body=dbody, headers=hdrs,
                                                                      bucket_slash=slash))(hdrs, slash, q),
                 setup=seed_keys(dk), check=absent(*dk), source=src, desc="DeleteObjects", tags={"deleteobjects"}))

    # --- range / conditional reads -----------------------------------------------------------------
    R = [("range-mid", "bytes=10-19", DATA[10:20]), ("range-open", "bytes=1190-", DATA[1190:]),
         ("range-suffix", "bytes=-10", DATA[-10:]), ("range-whole", "bytes=0-", DATA),
         ("range-beyond", "bytes=0-99999", DATA)]
    for cid, rv, exp in R:
        add(Case("get-" + cid, (lambda rv: lambda s, b, c: s.build_at("GET", b, "obj", headers=[("Range", rv)]))(rv),
                 setup=so, check=body_is(exp), source="CLI v2/s5cmd ranged downloads", desc=f"Range {rv}", tags={"range"}))
    add(Case("get-range-416", lambda s, b, c: s.build_at("GET", b, "obj", headers=[("Range", "bytes=5000-6000")]),
             setup=so, check=status_in(416), source="edge", desc="unsatisfiable range", tags={"range"}))
    add(Case("get-range-multi", lambda s, b, c: s.build_at("GET", b, "obj", headers=[("Range", "bytes=0-1,4-5")]),
             setup=so, check=status_in(200, 206), source="edge (AWS ignores multi-range)", desc="multi-range", tags={"range"}))
    add(Case("get-partnumber-1", lambda s, b, c: s.build_at("GET", b, "obj", query="partNumber=1"), setup=so,
             check=status_in(200, 206), source="CRT/parallel downloaders", desc="GET ?partNumber=1 single-part object"))
    add(Case("get-if-none-match-304", lambda s, b, c: s.build_at("GET", b, "obj", headers=[("If-None-Match", c["etag"])]),
             setup=lambda s3d, b: (s3d.put(b, "obj", DATA), {"etag": s3d.head(b, "obj").header("ETag")})[1],
             check=status_in(304), source="caches/sync tools", desc="conditional GET -> 304"))
    add(Case("get-if-match-412", lambda s, b, c: s.build_at("GET", b, "obj", headers=[("If-Match", '"0000"')]),
             setup=so, check=status_in(412), source="edge", desc="If-Match mismatch -> 412"))
    add(Case("get-response-overrides", lambda s, b, c: s.build_at(
        "GET", b, "obj", query="response-content-disposition=attachment%3B%20filename%3D%22x.bin%22&response-content-type=text%2Fplain"),
        setup=so, check=all_of(body_is(DATA), lambda r, *a: (r.header("Content-Type") == "text/plain", r.header("Content-Type"))),
        source="presigned download links", desc="response-* overrides"))
    add(Case("head-object", lambda s, b, c: s.build_at("HEAD", b, "obj"), setup=so, check=status_in(200),
             source="all", desc="HEAD object (Content-Length, no body)"))
    add(Case("head-missing", lambda s, b, c: s.build_at("HEAD", b, "nope"), setup=so, check=status_in(404),
             source="rclone HEAD-before-PUT", desc="HEAD 404 has no body"))

    # --- copy-source dialects ----------------------------------------------------------------------
    for cid, src_fmt, srcdesc in [
        ("copy-plain", "{b}/obj", "bucket/key"),
        ("copy-leading-slash", "/{b}/obj", "/bucket/key (botocore)"),
        ("copy-encoded-key", "{b}/sp%20ace", "percent-encoded key"),
        ("copy-unencoded-space", "{b}/sp ace", "unencoded space"),
    ]:
        add(Case(cid, (lambda f: lambda s, b, c: s.build_at("PUT", b, "dst", headers=[("x-amz-copy-source", f.format(b=b))]))(src_fmt),
                 setup=seed(("obj", DATA), ("sp ace", DATA)), check=stored("dst", DATA),
                 source=srcdesc, desc="CopyObject x-amz-copy-source form", compare_body=False))

    # --- authentication forms ------------------------------------------------------------------
    add(Case("sigv2-get", lambda s, b, c: s.build_at("GET", b, "obj", sigv2=True), setup=so, check=body_is(DATA),
             source="s3cmd --signature-v2, legacy Java/.NET", desc="SigV2 header auth", tags={"sigv2"}))
    add(Case("sigv2-put", lambda s, b, c: s.build_at("PUT", b, "k", body=DATA, sigv2=True,
                                                     headers=[("Content-Type", "application/octet-stream")]),
             check=stored("k", DATA), source="s3cmd --signature-v2", desc="SigV2 PUT", tags={"sigv2"}))
    add(Case("sigv2-list", lambda s, b, c: s.build_at("GET", b, bucket_slash=True, sigv2=True), setup=so,
             check=lists_bucket(), source="s3cmd --signature-v2 ls", desc="SigV2 ListObjects /b/", tags={"sigv2"}))
    add(Case("presign-v4-get", lambda s, b, c: presigned(s, "GET", b, "obj"), setup=so, check=body_is(DATA),
             source="all SDK presigners", desc="SigV4 presigned GET", tags={"presign"}))
    add(Case("presign-v4-head", lambda s, b, c: presigned(s, "HEAD", b, "obj"), setup=so, check=status_in(200),
             source="SDK presigners", desc="SigV4 presigned HEAD", tags={"presign"}))
    add(Case("presign-v4-put", lambda s, b, c: presigned(s, "PUT", b, "k", body=DATA), check=stored("k", DATA),
             source="browser/curl uploads", desc="SigV4 presigned PUT", tags={"presign"}))
    add(Case("presign-v4-delete", lambda s, b, c: presigned(s, "DELETE", b, "obj"), setup=so, check=absent("obj"),
             source="SDK presigners", desc="SigV4 presigned DELETE", tags={"presign"}))
    add(Case("presign-v4-list", lambda s, b, c: presigned(s, "GET", b, None, extra_query="list-type=2"), setup=so,
             check=lists_bucket(), source="presigned listing", desc="SigV4 presigned ListObjectsV2", tags={"presign"}))
    add(Case("presign-v4-overrides", lambda s, b, c: presigned(
        s, "GET", b, "obj", extra_query="response-content-disposition=attachment%3B%20filename%3D%22a%20b.bin%22"),
        setup=so, check=body_is(DATA), source="download links", desc="presigned GET with response-* override",
        tags={"presign"}))
    add(Case("presign-v4-expired", lambda s, b, c: presigned(s, "GET", b, "obj", expires=1,
                                                              amzdate=sigv4.amz_now(-3600)),
             setup=so, check=status_in(403), source="edge", desc="expired presigned URL -> 403", tags={"presign"}))
    add(Case("presign-v4-7days-plus", lambda s, b, c: presigned(s, "GET", b, "obj", expires=604801), setup=so,
             check=status_in(400, 403), source="edge (AWS max 604800)", desc="X-Amz-Expires > 7 days", tags={"presign"}))
    add(Case("presign-v4-tampered", lambda s, b, c: presigned(s, "GET", b, "obj").replace(b"/obj?", b"/obj2?", 1),
             setup=seed(("obj", DATA), ("obj2", DATA2)), check=status_in(403), source="negative",
             desc="presigned URL used for another key -> 403", tags={"presign"}))
    add(Case("presign-v2-get", lambda s, b, c: presigned(s, "GET", b, "obj", v2=True), setup=so, check=body_is(DATA),
             source="s3cmd signurl, legacy SDKs", desc="SigV2 presigned GET", tags={"presign", "sigv2"}))
    add(Case("post-object", lambda s, b, c: post_object(s, b, "posted", DATA), check=stored("posted", DATA),
             source="browser form upload (POST policy)", desc="POST Object multipart/form-data", tags={"post"}))
    add(Case("post-object-201", lambda s, b, c: post_object(s, b, "posted", DATA,
                                                            extra_fields=[("success_action_status", "201")],
                                                            conditions=[{"success_action_status": "201"}]),
             check=stored("posted", DATA), source="browser form upload", desc="success_action_status=201", tags={"post"}))
    add(Case("anonymous-get", lambda s, b, c: s.build_at("GET", b, "obj", sign=False), setup=so,
             check=status_in(403), source="unauthenticated", desc="anonymous GET -> 403", tags={"auth"}))
    add(Case("options-preflight", lambda s, b, c: s.build_at("OPTIONS", b, "obj", sign=False, headers=[
        ("Origin", "http://app.example"), ("Access-Control-Request-Method", "GET")]), setup=so,
        check=status_in(200, 403), source="browsers (CORS)", desc="CORS preflight without CORS config", tags={"cors"}))
    # --- report C4: presigned URLs with signed headers besides Host -------------------------------
    ct = [("Content-Type", "text/plain")]
    add(Case("presign-v4-put-signed-ctype",
             lambda s, b, c: presigned(s, "PUT", b, "k", body=DATA, headers=ct, signed_headers=ct),
             check=stored("k", DATA), source="browser uploads with signed Content-Type (S3 docs, re:Post)",
             desc="presigned PUT, Content-Type signed into the URL", tags={"presign"}))
    meta = [("x-amz-meta-color", "blue")]
    add(Case("presign-v4-put-signed-meta",
             lambda s, b, c: presigned(s, "PUT", b, "k", body=DATA, headers=meta, signed_headers=meta),
             check=stored("k", DATA), source="SDK presigners with Metadata (header form)",
             desc="presigned PUT, x-amz-meta-* signed as header", tags={"presign"}))
    add(Case("presign-v4-put-meta-in-query",
             lambda s, b, c: presigned(s, "PUT", b, "k", body=DATA, extra_query="x-amz-meta-color=blue"),
             check=stored("k", DATA), source="SDK presigners hoisting x-amz-* into the query",
             desc="presigned PUT, x-amz-meta-* as query parameter", tags={"presign"}))
    add(Case("presign-v4-put-ctype-mismatch",
             lambda s, b, c: presigned(s, "PUT", b, "k", body=DATA, headers=[("Content-Type", "image/png")],
                                       signed_headers=ct),
             check=all_of(status_in(403), not_stored("k")), source="negative: signed header changed",
             desc="presigned PUT, sent Content-Type differs from the signed one", tags={"presign"}))

    # --- report C10/F8: operations a backend may not implement -> errors must pass through unchanged
    def any_answer(resp, *a):
        return (resp.error is None, resp.short())
    for cid, method, key, q, hdrs in [
        ("op-get-lifecycle", "GET", None, "lifecycle", ()),
        ("op-get-website", "GET", None, "website", ()),
        ("op-get-notification", "GET", None, "notification", ()),
        ("op-get-replication", "GET", None, "replication", ()),
        ("op-get-accelerate", "GET", None, "accelerate", ()),
        ("op-get-requestpayment", "GET", None, "requestPayment", ()),
        ("op-get-logging", "GET", None, "logging", ()),
        ("op-get-encryption", "GET", None, "encryption", ()),
        ("op-get-cors", "GET", None, "cors", ()),
        ("op-get-policy", "GET", None, "policy", ()),
        ("op-get-policy-status", "GET", None, "policyStatus", ()),
        ("op-get-ownership", "GET", None, "ownershipControls", ()),
        ("op-get-public-access-block", "GET", None, "publicAccessBlock", ()),
        ("op-get-object-lock-config", "GET", None, "object-lock", ()),
        ("op-get-inventory", "GET", None, "inventory&id=mbt", ()),
        ("op-get-analytics", "GET", None, "analytics&id=mbt", ()),
        ("op-get-metrics", "GET", None, "metrics&id=mbt", ()),
        ("op-get-intelligent-tiering", "GET", None, "intelligent-tiering&id=mbt", ()),
        ("op-get-bucket-acl", "GET", None, "acl", ()),
        ("op-get-bucket-tagging", "GET", None, "tagging", ()),
        ("op-get-versioning", "GET", None, "versioning", ()),
        ("op-get-object-acl", "GET", "obj", "acl", ()),
        ("op-get-object-tagging", "GET", "obj", "tagging", ()),
        ("op-get-object-retention", "GET", "obj", "retention", ()),
        ("op-get-object-legal-hold", "GET", "obj", "legal-hold", ()),
        ("op-get-object-torrent", "GET", "obj", "torrent", ()),
        ("op-get-object-attributes", "GET", "obj", "attributes", (("x-amz-object-attributes", "ETag,ObjectSize"),)),
        ("op-post-restore", "POST", "obj", "restore", ()),
        ("op-post-select", "POST", "obj", "select&select-type=2", ()),
    ]:
        add(Case(cid, (lambda method, key, q, hdrs: lambda s, b, c: s.build_at(
            method, b, key, query=q, headers=list(hdrs), body=b"" if method != "POST" else b"<x/>"))(method, key, q, hdrs),
            setup=so, check=any_answer, source="backend feature coverage (report F8/C10)",
            desc=f"{method} {'object' if key else 'bucket'}?{q}: any answer, passed through unchanged",
            tags={"passthrough"}, compare_state=False))
    return C


def by_id():
    return {c.id: c for c in cases()}
