"""Bucket state snapshots for the post-state oracle (report F5 / checklist C12).

After a mutating scenario the direct bucket and the via bucket are read back over the direct path and
compared: keys, sizes, ETags, the object metadata a client can observe with HEAD (content headers,
x-amz-meta-*, checksums, tag count), versions and delete markers, and open multipart uploads.
A transport-only middlebox must leave exactly the same state behind as the direct path.
"""
import urllib.parse

from .s3 import xml_find_all, xml_text

HEAD_FIELDS = ("content-length", "content-type", "content-encoding", "content-disposition", "content-language",
               "cache-control", "expires", "etag", "x-amz-tagging-count", "x-amz-website-redirect-location",
               "x-amz-server-side-encryption", "x-amz-object-lock-mode", "x-amz-object-lock-legal-hold")
MAX_OBJECTS = 40


def snapshot(s3, b, max_objects=MAX_OBJECTS):
    """Observable state of bucket b (read with the given S3 helper, normally the direct path)."""
    st = {"objects": {}, "versions": None, "uploads": None}
    r = s3.req_at("GET", b, query="list-type=2&encoding-type=url&max-keys=1000")
    if r.status != 200:
        st["list"] = r.status
        return st
    for c in xml_find_all(r.body, "Contents")[:max_objects]:
        key = urllib.parse.unquote_plus(xml_text(c, "Key") or "")
        st["objects"][key] = {"size": xml_text(c, "Size"), "etag": (xml_text(c, "ETag") or "").strip('"')}
    for key, o in st["objects"].items():
        h = s3.head(b, key, headers=[("x-amz-checksum-mode", "ENABLED")])
        if h.status != 200:
            o["head"] = h.status
            continue
        for n in HEAD_FIELDS:
            v = h.header(n)
            if v is not None:
                o[n] = v.strip('"') if n == "etag" else v
        for n, v in h.headers:
            ln = n.lower()
            if ln.startswith(("x-amz-meta-", "x-amz-checksum-")) and ln != "x-amz-checksum-type":
                o[ln] = v
    v = s3.req_at("GET", b, query="versions")
    if v.status == 200:
        st["versions"] = sorted((xml_text(e, "Key"), tag, xml_text(e, "IsLatest"))
                                for tag in ("Version", "DeleteMarker") for e in xml_find_all(v.body, tag))
    u = s3.req_at("GET", b, query="uploads")
    if u.status == 200:
        st["uploads"] = sorted(xml_text(e, "Key") for e in xml_find_all(u.body, "Upload"))
    return st


def diff(a, b):
    """Differences between two snapshots (direct bucket vs via bucket)."""
    out = []
    ka, kb = set(a.get("objects", {})), set(b.get("objects", {}))
    if ka != kb:
        out.append(f"state: keys direct-only={sorted(ka - kb)[:5]} via-only={sorted(kb - ka)[:5]}")
    for k in sorted(ka & kb):
        oa, ob = a["objects"][k], b["objects"][k]
        if oa != ob:
            ch = {f: (oa.get(f), ob.get(f)) for f in sorted(set(oa) | set(ob)) if oa.get(f) != ob.get(f)}
            out.append(f"state: object {k!r} differs: {ch}")
    for f in ("versions", "uploads", "list"):
        if a.get(f) != b.get(f):
            out.append(f"state: {f} direct={str(a.get(f))[:150]} via={str(b.get(f))[:150]}")
    return out
