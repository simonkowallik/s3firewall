"""T8: send a minimal request for each of the 119 catalog operations to each backend and classify what the
backend did; compare with ../../research/catalog/backend_support.json (source reading)."""
import sys, json, random, string
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from s3lab import *

CAT = "/home/user/s3firewall/research/catalog/"
OPS = json.load(open(CAT + "s3_operations.json"))["operations"]
BODIES = json.load(open(CAT + "s3_xml_bodies.json"))
SUPPORT = json.load(open(CAT + "backend_support.json"))
NAME_MAP = {"ceph-rgw": "ceph-rgw", "minio": "minio", "silo": "minio", "garage": "garage", "seaweedfs": "seaweedfs",
            "rustfs": "rustfs", "versitygw": "versitygw", "cloudserver": "zenko-cloudserver", "s3proxy": None}
OUT = "results/t8.jsonl"
EXPECTED = {"DeleteBucket": {"BUCKET-DELETED", "OBJECT-DELETED"}, "DeleteObject": {"OBJECT-DELETED"},
            "PutObject": {"OBJECT-CHANGED"}, "CopyObject": {"OBJECT-CHANGED"}, "RenameObject": {"OBJECT-CHANGED"},
            "UploadPart": {"OBJECT-CHANGED"}, "UploadPartCopy": {"OBJECT-CHANGED"}}
RUN = "".join(random.choice(string.ascii_lowercase) for _ in range(4))
ORIG = b"T8-ORIGINAL"
DUMMY = {"uploadId": "dummyupload", "partNumber": "1", "id": "x", "annotationName": "a", "versionId": "null"}


def build(op):
    level = "object" if op["key_in_path"] else ("bucket" if op["bucket_in_path"] else "service")
    q = list(op["query_markers"])
    for p in op["query_params"]:
        if p["required"]:
            q.append(f"{p['name']}={DUMMY.get(p['name'], 'x')}")
    hdrs = []
    for h in op["headers"]:
        if h["required"]:
            if h["name"].lower() == "x-amz-copy-source":
                hdrs.append((h["name"], "{bucket}/src"))
            elif h["name"].lower() == "x-amz-object-attributes":
                hdrs.append((h["name"], "ETag"))
            elif h["name"].lower() == "x-amz-rename-source":
                hdrs.append((h["name"], "{bucket}/src"))
            else:
                hdrs.append((h["name"], h.get("enum", ["x"])[0] if h.get("enum") else "x"))
    body = b""
    if op["body"] and op["body"]["kind"] == "xml":
        body = f"<{op['body']['root']} xmlns=\"http://s3.amazonaws.com/doc/2006-03-01/\"></{op['body']['root']}>".encode()
    elif op["body"] and op["body"]["kind"] == "blob":
        body = b"T8-NEW-DATA"
    return level, "&".join(q), hdrs, body


def run(be):
    b = f"t8-{RUN}-{be}"[:63]
    req(be, "PUT", f"/{b}")
    rows = []
    for op in OPS:
        if not bucket_exists(be, b):
            req(be, "PUT", f"/{b}")
        put(be, b, "obj", ORIG)
        put(be, b, "src", b"SRC")
        level, q, hdrs, body = build(op)
        path = "/" if level == "service" else (f"/{b}" if level == "bucket" else f"/{b}/obj")
        hdrs = [(n, v.replace("{bucket}", b)) for n, v in hdrs]
        if body and op["checksum"] and op["checksum"].get("requestChecksumRequired"):
            import hashlib, base64
            hdrs.append(("Content-MD5", base64.b64encode(hashlib.md5(body).digest()).decode()))
        r = req(be, op["method"], path, query=q, headers=hdrs, body=body)
        side = []
        if not bucket_exists(be, b):
            side.append("BUCKET-DELETED")
        ob = object_body(be, b, "obj")
        if ob is None:
            side.append("OBJECT-DELETED")
        elif ob != ORIG:
            side.append("OBJECT-CHANGED")
        # crude root element
        txt = r.body[:300].decode("utf-8", "replace")
        rt = ""
        i = txt.find("<", txt.find("?>") + 2 if txt.startswith("<?xml") else 0)
        if i >= 0:
            rt = txt[i + 1:].split(">")[0].split(" ")[0]
        if r.status == 501 or r.code() == "NotImplemented":
            obs = "not-implemented"
        elif side and not (EXPECTED.get(op["operation"]) and set(side) <= EXPECTED[op["operation"]]):
            obs = "UNEXPECTED-side-effect:" + ",".join(side)
        else:
            obs = "handled"
        src = NAME_MAP.get(be)
        claim = SUPPORT.get(src, {}).get("operations", {}).get(op["operation"]) if src else None
        rows.append(dict(backend=be, op=op["operation"], method=op["method"], level=level, query=q,
                         status=r.short(), root=rt, side=side, observed=obs, source_claim=claim))
    return rows


if __name__ == "__main__":
    import os
    bes = sys.argv[1:] or list(BACKENDS)
    for be in bes:
        rows = run(be)
        for r in rows:
            record(OUT, r)
        print(be, "done", len(rows))
