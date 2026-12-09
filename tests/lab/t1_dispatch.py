"""T1: operation dispatch / fall-through tests. Verifies ../../research/findings/10 and the FW-D rows of ../../research/firewall-tests/findings/07.
For each case: send one signed request, then observe the side effect (bucket deleted/created, object
overwritten/deleted, which response document came back)."""
import sys, json, random, string
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from s3lab import *

OUT = sys.argv[1] if len(sys.argv) > 1 else "results/t1.jsonl"
ONLY = sys.argv[2:] or list(BACKENDS)
RUN = "".join(random.choice(string.ascii_lowercase) for _ in range(5))
ORIG = b"ORIGINAL-CONTENT"
RET_XML = b'<Retention xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><Mode>GOVERNANCE</Mode><RetainUntilDate>2030-01-01T00:00:00Z</RetainUntilDate></Retention>'
LH_XML = b'<LegalHold xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><Status>ON</Status></LegalHold>'
PAB_XML = b'<PublicAccessBlockConfiguration xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><BlockPublicAcls>true</BlockPublicAcls></PublicAccessBlockConfiguration>'
TAG_XML = b'<Tagging><TagSet><Tag><Key>k</Key><Value>v</Value></Tag></TagSet></Tagging>'
n = [0]


def bname(tag):
    n[0] += 1
    return f"t1-{RUN}-{n[0]}-{tag}".lower()[:63]


def root(resp):
    b = resp.body.decode("utf-8", "replace")
    i = b.find("<", b.find("?>") + 2 if b.startswith("<?xml") else 0)
    if i < 0:
        return ""
    j = i + 1
    while j < len(b) and b[j] not in " >/":
        j += 1
    return b[i + 1:j]


def bucket_case(be, case, method, query, body=b"", expect_effect="bucket deleted"):
    b = bname(case)
    req(be, "PUT", f"/{b}")
    if not bucket_exists(be, b):
        return dict(status="SETUP-FAIL", root="", effect="bucket could not be created")
    r = req(be, method, f"/{b}", query=query, body=body)
    exists = bucket_exists(be, b)
    effect = "BUCKET DELETED" if not exists else "bucket intact"
    return dict(status=r.short(), root=root(r), effect=effect)


def newbucket_case(be, case, query, body=b""):
    b = bname(case)
    r = req(be, "PUT", f"/{b}", query=query, body=body)
    exists = bucket_exists(be, b)
    return dict(status=r.short(), root=root(r), effect="BUCKET CREATED" if exists else "no bucket")


def object_case(be, case, method, query, body=b"", headers=None):
    b = bname(case)
    req(be, "PUT", f"/{b}")
    put(be, b, "obj", ORIG)
    if object_body(be, b, "obj") != ORIG:
        return dict(status="SETUP-FAIL", root="", effect="object could not be created")
    r = req(be, method, f"/{b}/obj", query=query, body=body, headers=headers)
    after = object_body(be, b, "obj")
    if after is None:
        effect = "OBJECT DELETED"
    elif after == ORIG:
        effect = "object unchanged"
    else:
        effect = f"OBJECT OVERWRITTEN ({after[:30]!r})"
    return dict(status=r.short(), root=root(r), effect=effect)


def get_case(be, case, query):
    b = bname(case)
    req(be, "PUT", f"/{b}")
    put(be, b, "obj", ORIG)
    r = req(be, "GET", f"/{b}", query=query)
    return dict(status=r.short(), root=root(r), effect=f"response document <{root(r)}>")


CASES = [
    # id, description, function, args
    ("F01", "DELETE /b?publicAccessBlock (empty bucket)", bucket_case, ("DELETE", "publicAccessBlock")),
    ("F02", "DELETE /b?ownershipControls", bucket_case, ("DELETE", "ownershipControls")),
    ("F03", "DELETE /b?analytics&id=x", bucket_case, ("DELETE", "analytics&id=x")),
    ("F04", "DELETE /b?intelligent-tiering&id=x", bucket_case, ("DELETE", "intelligent-tiering&id=x")),
    ("F05", "DELETE /b?metadataTable", bucket_case, ("DELETE", "metadataTable")),
    ("F06", "DELETE /b?zzunknown", bucket_case, ("DELETE", "zzunknown")),
    ("F07", "DELETE /b?lifecycle", bucket_case, ("DELETE", "lifecycle")),
    ("F08", "DELETE /b?ACL (case variant)", bucket_case, ("DELETE", "ACL")),
    ("F09", "PUT /newbucket?zzunknown", newbucket_case, ("zzunknown",)),
    ("F10", "PUT /newbucket?publicAccessBlock + body", newbucket_case, ("publicAccessBlock", PAB_XML)),
    ("F11", "PUT /newbucket?abac + body", newbucket_case, ("abac", b"<AbacStatus><Status>Enabled</Status></AbacStatus>")),
    ("F12", "PUT /newbucket?Tagging (case variant) + body", newbucket_case, ("Tagging", TAG_XML)),
    ("F13", "GET /b?zzunknown", get_case, ("zzunknown",)),
    ("F14", "GET /b?acl&policy (two markers)", get_case, ("acl&policy",)),
    ("F15", "GET /b?policy&acl (order swapped)", get_case, ("policy&acl",)),
    ("F16", "GET /b?ACL (case variant)", get_case, ("ACL",)),
    ("F17", "GET /b?%61cl (percent-encoded name)", get_case, ("%61cl",)),
    ("F18", "GET /b?acl=x (marker with value)", get_case, ("acl=x",)),
    ("F19", "GET /b?versioning&tagging", get_case, ("versioning&tagging",)),
    ("F20", "PUT /b/k?retention + retention XML", object_case, ("PUT", "retention", RET_XML)),
    ("F21", "PUT /b/k?legal-hold + legal-hold XML", object_case, ("PUT", "legal-hold", LH_XML)),
    ("F22", "PUT /b/k?annotation&annotationName=a + body", object_case, ("PUT", "annotation&annotationName=a", b"note")),
    ("F23", "PUT /b/k?encryption + body", object_case, ("PUT", "encryption", b"<x/>")),
    ("F24", "PUT /b/k?zzunknown + body", object_case, ("PUT", "zzunknown", b"NEWDATA")),
    ("F25", "PUT /b/k?x-id=PutObjectAcl + body", object_case, ("PUT", "x-id=PutObjectAcl", b"NEWDATA")),
    ("F26", "PUT /b/k?uploadId=x (no partNumber)", object_case, ("PUT", "uploadId=x", b"NEWDATA")),
    ("F27", "PUT /b/k?partNumber=1 (no uploadId)", object_case, ("PUT", "partNumber=1", b"NEWDATA")),
    ("F28", "PUT /b/k?Tagging (case) + tagging XML", object_case, ("PUT", "Tagging", TAG_XML)),
    ("F29", "PUT /b/k?%74agging (encoded) + tagging XML", object_case, ("PUT", "%74agging", TAG_XML)),
    ("F30", "PUT /b/k?tagging&acl + tagging XML", object_case, ("PUT", "tagging&acl", TAG_XML)),
    ("F31", "DELETE /b/k?annotation&annotationName=a", object_case, ("DELETE", "annotation&annotationName=a")),
    ("F32", "DELETE /b/k?encryption", object_case, ("DELETE", "encryption")),
    ("F33", "DELETE /b/k?zzunknown", object_case, ("DELETE", "zzunknown")),
    ("F34", "DELETE /b/k?Tagging (case variant)", object_case, ("DELETE", "Tagging")),
    ("F35", "DELETE /b/k?x-id=DeleteObjectTagging", object_case, ("DELETE", "x-id=DeleteObjectTagging")),
    ("F36", "PUT /b/k?x-id=GetObject + body", object_case, ("PUT", "x-id=GetObject", b"NEWDATA")),
    ("F37", "DELETE /b/k?uploadId=x", object_case, ("DELETE", "uploadId=x")),
    ("F38", "DELETE /b/k?tagging&uploadId=x", object_case, ("DELETE", "tagging&uploadId=x")),
]

if __name__ == "__main__":
    import os
    os.makedirs("results", exist_ok=True)
    for be in ONLY:
        if req(be, "GET", "/").status == -1:
            print(be, "DOWN"); continue
        for cid, desc, fn, args in CASES:
            try:
                res = fn(be, cid, *args)
            except Exception as e:
                res = dict(status="ERR", root="", effect=repr(e))
            res.update(backend=be, case=cid, desc=desc)
            record(OUT, res)
            print(f"{be:12} {cid} {desc:46} {res['status']:32} {res['effect']}")
