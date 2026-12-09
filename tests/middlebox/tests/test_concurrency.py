"""Concurrency through a pooling middlebox: many clients and identities, keep-alive connections.

The key transport-optimizer risk is response cross-wiring: a pooled upstream connection serving
one client's response to another. Every worker owns its own bucket, keys and identity and checks
every byte it gets back.
"""
import hashlib
import threading

import pytest

from harness import rawhttp
from harness.s3 import S3

pytestmark = [pytest.mark.core]
WORKERS = 24
ITER = 25


def test_no_cross_wiring_multi_identity(s3d, direct, via, rw, cfg, backend, bucket_factory, tap, findings):
    idents = [rw] + ([cfg.alt] if "alt" in backend.features else [])
    buckets = [bucket_factory(f"cc{i}") for i in range(len(idents))]
    if len(idents) > 1:   # the alt identity must own its bucket
        s3d.nuke_bucket(buckets[1])
        assert S3(direct, idents[1]).create_bucket(buckets[1]).status == 200
    payload = {}
    for w in range(WORKERS):
        i = w % len(idents)
        body = hashlib.sha256(f"w{w}".encode()).digest() * (w * 37 % 400 + 1)
        payload[w] = (i, f"k-{w}", body)
        assert S3(direct, idents[i]).put(buckets[i], f"k-{w}", body).status == 200
    errors = []
    mark = tap.mark()

    def worker(w):
        i, k, body = payload[w]
        s3 = S3(via, idents[i])
        try:
            c = rawhttp.Conn(via)
            for n in range(ITER):
                r = c.request(s3.build_at("GET", buckets[i], k, connection=None))
                if r.error or r.status != 200 or r.body != body:
                    errors.append((w, n, r.short(), len(r.body)))
                    c.close()
                    c = rawhttp.Conn(via)
            c.close()
        except Exception as e:  # noqa: BLE001
            errors.append((w, "exc", repr(e)))

    ts = [threading.Thread(target=worker, args=(w,)) for w in range(WORKERS)]
    [t.start() for t in ts]
    [t.join(120) for t in ts]
    # backend-side connections that carried this test's requests (all buckets share the run prefix)
    prefix = buckets[0].rsplit("-", 2)[0] + "-cc"
    pool = tap.pooling(mark, backend.tapb, prefix, expect=WORKERS * ITER)
    findings({"kind": "metric", "suite": "concurrency", "case": "cross-wiring", "backend": backend.name,
              "client_requests": WORKERS * ITER, "client_conns": WORKERS, **pool, "errors": len(errors)})
    assert not errors, errors[:10]


def test_parallel_uploads_integrity(s3d, s3v, bucket):
    bodies = {f"u{i}": hashlib.sha512(str(i).encode()).digest() * (2000 + i * 300) for i in range(16)}
    res = {}

    def up(k):
        res[k] = s3v.put(bucket, k, bodies[k]).status

    ts = [threading.Thread(target=up, args=(k,)) for k in bodies]
    [t.start() for t in ts]
    [t.join(120) for t in ts]
    assert all(v == 200 for v in res.values()), res
    for k, b in bodies.items():
        assert s3d.get(bucket, k).body == b, k


def test_pooling_evidence_short_client_connections(s3d, s3v, bucket, tap, backend, findings):
    """Optimization evidence: 50 sequential client connections (Connection: close). A pooling
    middlebox serves them over fewer backend connections. Reported as a metric; asserted only with
    MB_EXPECT_POOLING=1 (a pass-through middlebox legitimately shows 50)."""
    import os
    assert s3d.put(bucket, "p", b"pool" * 100).status == 200
    mark = tap.mark()
    bad = [r.short() for r in (s3v.req_at("GET", bucket, "p") for _ in range(50)) if r.status != 200 or r.body != b"pool" * 100]
    pool = tap.pooling(mark, backend.tapb, bucket, expect=50)
    findings({"kind": "metric", "suite": "concurrency", "case": "pooling-short-conns", "backend": backend.name,
              "client_requests": 50, "client_conns": 50, **pool})
    assert not bad, bad
    if os.environ.get("MB_EXPECT_POOLING") == "1":
        assert pool["backend_conns"] < 50, pool
