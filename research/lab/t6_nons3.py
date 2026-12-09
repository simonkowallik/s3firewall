"""T6: non-S3 surface on the S3 port. Each probe is sent unauthenticated and SigV4-signed (admin key)."""
import sys, json
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from s3lab import *

OUT = "results/t6.jsonl"
PROBES = [
    ("N01", "GET", "/minio/health/live", ""),
    ("N02", "GET", "/minio/health/cluster", ""),
    ("N03", "GET", "/minio/v2/metrics/cluster", ""),
    ("N04", "GET", "/minio/admin/v3/info", ""),
    ("N05", "GET", "/minio/bootstrap/v1/verify", ""),
    ("N06", "POST", "/minio/bootstrap/v1/verify", ""),
    ("N07", "GET", "/minio/kms/v1/status", ""),
    ("N08", "GET", "/admin/info", ""),
    ("N09", "GET", "/admin/user", "uid=admin"),
    ("N10", "GET", "/admin/bucket", ""),
    ("N11", "GET", "/swift/v1", ""),
    ("N12", "GET", "/auth/v1.0", ""),
    ("N13", "GET", "/info", ""),
    ("N14", "GET", "/_/healthcheck", ""),
    ("N15", "GET", "/_/backbeat/metadata", ""),
    ("N16", "OPTIONS", "/", ""),
    ("N17", "GET", "/", "ping"),
    ("N18", "GET", "/health", ""),
    ("N19", "GET", "/healthz", ""),
    ("N20", "GET", "/metrics", ""),
    ("N21", "GET", "/rustfs/admin/v3/info", ""),
    ("N22", "GET", "/rustfs/console/", ""),
    ("N23", "PATCH", "/", ""),
    ("N24", "GET", "/", "x-ntap-sg-usage"),
    ("N25", "GET", "/v20180820/configuration/publicAccessBlock", ""),
    ("N26", "GET", "/status", ""),
    ("N27", "GET", "/minio/v3/metrics/", ""),
]
STS_BODY = b"Action=AssumeRole&Version=2011-06-15&DurationSeconds=900"


def body_hint(r):
    b = r.body[:120].decode("utf-8", "replace").replace("\n", " ")
    return b


def main(bes):
    for be in bes:
        if req(be, "GET", "/").status == -1:
            print(be, "DOWN"); continue
        req(be, "PUT", "/t6-bkt")
        put(be, "t6-bkt", "obj", b"ORIG")
        rows = []
        for pid, m, p, q in PROBES:
            ru = req(be, m, p, query=q, sign=False)
            rs = req(be, m, p, query=q)
            rows.append(dict(backend=be, case=pid, req=f"{m} {p}{'?' + q if q else ''}",
                             anon=ru.short(), signed=rs.short(), anon_body=body_hint(ru), signed_body=body_hint(rs)))
        # STS-style form POSTs
        for pid, path in (("S01", "/"), ("S02", "/t6-bkt"), ("S03", "/t6-bkt/obj")):
            hdr = [("Content-Type", "application/x-www-form-urlencoded")]
            ru = req(be, "POST", path, headers=hdr, body=STS_BODY, sign=False)
            rs = req(be, "POST", path, headers=hdr, body=STS_BODY)
            after = object_body(be, "t6-bkt", "obj")
            rows.append(dict(backend=be, case=pid, req=f"POST {path} form Action=AssumeRole", anon=ru.short(),
                             signed=rs.short(), anon_body=body_hint(ru), signed_body=body_hint(rs),
                             object_after=None if after is None else after.decode(errors="replace")))
        # MinIO replication-check (writes on replication targets) and other vendor markers
        for pid, q in (("V01", "replication-check"), ("V02", "replication-metrics"), ("V03", "events"),
                       ("V04", "lambdaArn"), ("V05", "search"), ("V06", "usage"), ("V07", "query"),
                       ("V08", "x-ntap-sg-consistency")):
            rs = req(be, "GET", "/t6-bkt", query=q)
            rows.append(dict(backend=be, case=pid, req=f"GET /t6-bkt?{q}", anon="-", signed=rs.short(),
                             anon_body="", signed_body=body_hint(rs)))
        for r in rows:
            record(OUT, r)
            print(f"{be:12} {r['case']} {r['req']:52} anon={r['anon']:28} signed={r['signed']:28} {r['signed_body'][:60]}")


if __name__ == "__main__":
    main(sys.argv[1:] or list(BACKENDS))
