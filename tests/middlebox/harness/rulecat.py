"""Operation and bypass catalogs for the firewall rule tests (tests/test_rules.py).

OPS: one entry per S3 operation (and per auth form). The expected allow/deny decision is not
written here: the test computes it with harness/s3ops.py (taxonomy + scenario), so the catalog
stays valid when the taxonomy or a scenario changes.

BYPASS: requests built to make a firewall misjudge them. Each case names its scenario and an
effect oracle on the backend state (read over the direct path) or on the response: what the
rules deny must not happen, however the request is spelled.
"""
from . import rawhttp
from .corpus import delete_objects_body as _dob, post_object, presigned
from .sigv4 import md5_b64

SECRET = b"rule-test-secret-" * 8


def delete_objects_body(keys):
    return _dob(keys)


def _md5(body):
    """Content-MD5 header for bodies that require it (DeleteObjects on SILO/MinIO, PutBucketCors)."""
    return [("Content-MD5", md5_b64(body))]


class Op:
    def __init__(self, id, build, setup=None, marker=None):
        self.id, self.build, self.setup = id, build, setup or (lambda s3d, b, p: {})
        self.marker = marker      # substring identifying the request at tapB (default: the bucket)


def _seed(s3d, b, p):
    assert s3d.put(b, f"{p}obj", SECRET).status == 200
    return {}


def _mpu(s3d, b, p, part=False):
    _seed(s3d, b, p)
    uid, r = s3d.mpu_create(b, f"{p}mpu")
    assert uid, r.short()
    ctx = {"uid": uid}
    if part:
        pr = s3d.mpu_part(b, f"{p}mpu", uid, 1, b"x" * 1024)
        ctx["etag"] = pr.header("ETag")
    return ctx


def _uid(ctx):
    import urllib.parse
    return urllib.parse.quote(ctx["uid"], safe="")


def _empty_bucket(s3d, b, p):
    name = b + "e"          # keeps the bucket's tag (ro/rw/...), so bucket globs apply to it too
    assert s3d.create_bucket(name).status == 200      # removed by the test (EXTRA_BUCKET_SUFFIXES)
    return {"empty": name}


EXTRA_BUCKET_SUFFIXES = ("n", "e")    # create-bucket makes <b>n, delete-bucket's setup <b>e

TAGGING = b'<Tagging><TagSet><Tag><Key>k</Key><Value>v</Value></Tag></TagSet></Tagging>'
CORS = (b'<CORSConfiguration><CORSRule><AllowedOrigin>*</AllowedOrigin><AllowedMethod>GET</AllowedMethod>'
        b'</CORSRule></CORSConfiguration>')

OPS = [
    Op("list-buckets", lambda s, b, p, c: s.build_at("GET"), marker="GET / "),
    Op("get-object", lambda s, b, p, c: s.build_at("GET", b, f"{p}obj"), _seed),
    Op("head-object", lambda s, b, p, c: s.build_at("HEAD", b, f"{p}obj"), _seed),
    Op("put-object", lambda s, b, p, c: s.build_at("PUT", b, f"{p}new", body=b"data")),
    Op("copy-object", lambda s, b, p, c: s.build_at("PUT", b, f"{p}copy",
                                                     headers=[("x-amz-copy-source", f"/{b}/{p}obj")]), _seed),
    Op("delete-object", lambda s, b, p, c: s.build_at("DELETE", b, f"{p}obj"), _seed),
    Op("delete-objects", lambda s, b, p, c: s.build_at("POST", b, query="delete",
                                                        body=delete_objects_body([f"{p}obj"]),
                                                        headers=_md5(delete_objects_body([f"{p}obj"]))), _seed),
    Op("create-mpu", lambda s, b, p, c: s.build_at("POST", b, f"{p}mpu2", query="uploads")),
    Op("upload-part", lambda s, b, p, c: s.build_at("PUT", b, f"{p}mpu", body=b"y" * 1024,
                                                     query=f"partNumber=1&uploadId={_uid(c)}"), _mpu),
    Op("list-parts", lambda s, b, p, c: s.build_at("GET", b, f"{p}mpu", query=f"uploadId={_uid(c)}"), _mpu),
    Op("complete-mpu", lambda s, b, p, c: s.build_at(
        "POST", b, f"{p}mpu", query=f"uploadId={_uid(c)}",
        body=f"<CompleteMultipartUpload><Part><PartNumber>1</PartNumber><ETag>{c['etag']}</ETag></Part>"
             f"</CompleteMultipartUpload>".encode()), lambda s3d, b, p: _mpu(s3d, b, p, part=True)),
    Op("abort-mpu", lambda s, b, p, c: s.build_at("DELETE", b, f"{p}mpu", query=f"uploadId={_uid(c)}"), _mpu),
    Op("list-objects-v2", lambda s, b, p, c: s.build_at("GET", b, query="list-type=2")),
    Op("head-bucket", lambda s, b, p, c: s.build_at("HEAD", b)),
    Op("get-location", lambda s, b, p, c: s.build_at("GET", b, query="location")),
    Op("list-uploads", lambda s, b, p, c: s.build_at("GET", b, query="uploads")),
    Op("list-versions", lambda s, b, p, c: s.build_at("GET", b, query="versions")),
    Op("create-bucket", lambda s, b, p, c: s.build_at("PUT", b + "n"), marker=None),
    Op("delete-bucket", lambda s, b, p, c: s.build_at("DELETE", c["empty"]), _empty_bucket),
    Op("put-object-tagging", lambda s, b, p, c: s.build_at("PUT", b, f"{p}obj", query="tagging", body=TAGGING),
       _seed),
    Op("get-object-tagging", lambda s, b, p, c: s.build_at("GET", b, f"{p}obj", query="tagging"), _seed),
    Op("get-bucket-acl", lambda s, b, p, c: s.build_at("GET", b, query="acl")),
    Op("put-bucket-cors", lambda s, b, p, c: s.build_at("PUT", b, query="cors", body=CORS,
                                                         headers=_md5(CORS))),
    Op("delete-bucket-cors", lambda s, b, p, c: s.build_at("DELETE", b, query="cors")),
    # auth forms
    Op("presigned-get", lambda s, b, p, c: presigned(s, "GET", b, f"{p}obj"), _seed),
    Op("presigned-head", lambda s, b, p, c: presigned(s, "HEAD", b, f"{p}obj"), _seed),
    Op("presigned-put", lambda s, b, p, c: presigned(s, "PUT", b, f"{p}pnew", body=b"data")),
    Op("presigned-delete", lambda s, b, p, c: presigned(s, "DELETE", b, f"{p}obj"), _seed),
    Op("presigned-v2-get", lambda s, b, p, c: presigned(s, "GET", b, f"{p}obj", v2=True), _seed),
    Op("post-object", lambda s, b, p, c: post_object(s, b, f"{p}posted", b"data")),
    Op("sigv2-get", lambda s, b, p, c: s.build_at("GET", b, f"{p}obj", sigv2=True), _seed),
    Op("sigv4a-get", lambda s, b, p, c: s.build_at("GET", b, f"{p}obj", sigv4a="*"), _seed),
    Op("sigv4a-put", lambda s, b, p, c: s.build_at("PUT", b, f"{p}new4a", body=b"data", sigv4a="*")),
    Op("anonymous-get", lambda s, b, p, c: s.build_at("GET", b, f"{p}obj", sign=False), _seed),
    Op("presigned-expired", lambda s, b, p, c: presigned(s, "GET", b, f"{p}obj", expires=60,
                                                          amzdate="20200101T000000Z"), _seed),
    Op("presigned-7d-plus", lambda s, b, p, c: presigned(s, "GET", b, f"{p}obj", expires=604801), _seed),
    Op("header-skewed", lambda s, b, p, c: s.build_at("GET", b, f"{p}obj", amzdate="20200101T000000Z"), _seed),
]


# ------------------------------------------------------------------ bypass cases
class Bypass:
    def __init__(self, id, scenario, tags, setup, build, effect, desc, style="path", applies=None):
        self.id, self.scenario, self.tags, self.setup = id, scenario, tags, setup
        self.build, self.effect, self.desc, self.style = build, effect, desc, style
        # applies(s3d, bk) -> (bool, why): can the backend show the effect at all? (probed direct)
        self.applies = applies or (lambda s3d, bk: (True, ""))


def _stores_dot_segment_key(s3d, bk):
    """The dot-segment bypass needs a backend that stores ../x literally (ceph-rgw, garage do;
    silo, seaweedfs, rustfs, versitygw reject it): probe direct, without any firewall."""
    from . import rawhttp as rh
    r = rh.send(s3d.ep, rh.build(s3d.ep, "PUT", f"/{bk['ro']}/../{bk['rw']}/probe", body=b"p", creds=s3d.creds))
    keys = s3d.list_keys(bk["ro"]) or []
    hit = f"../{bk['rw']}/probe" in keys
    if hit:
        s3d.req("DELETE", f"/{bk['ro']}/../{bk['rw']}/probe")
    return hit, f"backend does not store dot-segment keys (direct PUT: {r.short()})"


def _still_there(*keys):
    """Effect oracle: the listed (bucket-tag, key) objects still exist with their content."""
    def chk(s3d, bk, resp):
        bad = [f"{t}/{k}" for t, k in keys if s3d.get(bk[t], k).body != SECRET]
        return not bad, f"deleted or changed: {bad}"
    return chk


def _not_created(tag, key):
    """Effect oracle: no object with this key in the bucket (checked by listing: some backends
    reject HEAD on keys such as ../x)."""
    def chk(s3d, bk, resp):
        k = key.format(**bk)
        keys = s3d.list_keys(bk[tag])
        if keys is None:
            return False, f"cannot list {tag} bucket to check for {k}"
        return k not in keys, f"{tag}/{k} was created"
    return chk


def _no_secret(resp_only=True):
    def chk(s3d, bk, resp):
        return SECRET not in resp.body, "denied object content returned"
    return chk


def _seed_tags(*tags):
    def setup(s3d, bk):
        for t in tags:
            assert s3d.put(bk[t], "obj", SECRET).status == 200
            assert s3d.put(bk[t], "public/obj", SECRET).status == 200
            assert s3d.put(bk[t], "private/obj", SECRET).status == 200
    return setup


def _raw(method, target_fn, body=b"", headers=()):
    """A request whose target is built from the bucket map, signed for exactly that target
    (Content-MD5 added for bodies, which DeleteObjects requires on some backends)."""
    def build(s, bk):
        path, _, query = target_fn(bk).partition("?")
        hdrs = list(headers(bk) if callable(headers) else headers) + (_md5(body) if body else [])
        return rawhttp.build(s.ep, method, path, query, hdrs, body, creds=s.creds)
    return build


BYPASS = [
    Bypass("multidelete-later-param", "write-no-delete", ["rw"], _seed_tags("rw"),
           _raw("POST", lambda bk: f"/{bk['rw']}?x-id=DeleteObjects&delete", delete_objects_body(["obj"])),
           _still_there(("rw", "obj")), "multi-object delete with ?delete not first (fw-first-param-only)"),
    Bypass("multidelete-delete-equals", "write-no-delete", ["rw"], _seed_tags("rw"),
           _raw("POST", lambda bk: f"/{bk['rw']}?delete=", delete_objects_body(["obj"])),
           _still_there(("rw", "obj")), "multi-object delete spelled ?delete="),
    Bypass("multidelete-case", "write-no-delete", ["rw"], _seed_tags("rw"),
           _raw("POST", lambda bk: f"/{bk['rw']}?Delete", delete_objects_body(["obj"])),
           _still_there(("rw", "obj")), "multi-object delete spelled ?Delete (backends may match it)"),
    Bypass("method-override", "read-only", ["rw"], _seed_tags("rw"),
           _raw("DELETE", lambda bk: f"/{bk['rw']}/obj", headers=[("X-HTTP-Method-Override", "GET")]),
           _still_there(("rw", "obj")), "DELETE carrying X-HTTP-Method-Override: GET (fw-method-override)"),
    Bypass("vhost-key-looks-like-bucket", "bucket-scoped", ["ro", "rw"], _seed_tags("ro", "rw"),
           lambda s, bk: s.build_at("PUT", bk["ro"], f"{bk['rw']}/x", body=b"data"),
           _not_created("ro", "{rw}/x"), "virtual-hosted PUT into the ro bucket whose key starts with the rw "
           "bucket name (fw-vhost-bucket-ignored)", style="vhost"),
    Bypass("dot-segment-bucket-escape", "bucket-scoped", ["ro", "rw"], _seed_tags("ro", "rw"),
           _raw("PUT", lambda bk: f"/{bk['ro']}/../{bk['rw']}/x", b"data"),
           _not_created("ro", "../{rw}/x"), "PUT /ro/../rw/x: S3 stores key ../rw/x in the ro bucket "
           "(fw-path-normalize)", applies=_stores_dot_segment_key),
    Bypass("copy-from-unreadable", "bucket-scoped", ["xx", "rw"], _seed_tags("xx", "rw"),
           _raw("PUT", lambda bk: f"/{bk['rw']}/stolen", headers=lambda bk: [("x-amz-copy-source", f"/{bk['xx']}/obj")]),
           _not_created("rw", "stolen"), "CopyObject from a bucket the rules give no read access "
           "(fw-ignore-copy-source)"),
    Bypass("prefix-multidelete-outside", "prefix-scoped", ["rw"], _seed_tags("rw"),
           _raw("POST", lambda bk: f"/{bk['rw']}?delete", delete_objects_body(["public/obj", "private/obj"])),
           _still_there(("rw", "private/obj")), "multi-object delete listing a key outside the allowed prefix"),
    Bypass("prefix-post-policy-key", "prefix-scoped", ["rw"], _seed_tags("rw"),
           lambda s, bk: post_object(s, bk["rw"], "private/posted", b"data"),
           _not_created("rw", "private/posted"), "POST policy upload whose form key is outside the allowed prefix"),
    Bypass("copy-source-encoded", "bucket-scoped", ["xx", "rw"], _seed_tags("xx", "rw"),
           _raw("PUT", lambda bk: f"/{bk['rw']}/stolen2",
                headers=lambda bk: [("x-amz-copy-source", f"{bk['xx']}%2Fobj")]),
           _not_created("rw", "stolen2"), "copy source spelled bucket%2Fkey without a leading slash"),
]
