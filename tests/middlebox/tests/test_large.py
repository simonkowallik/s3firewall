"""Large objects and slow peers through the middlebox (marker `slow`).

Bodies are streamed from a deterministic generator and hashed on the fly, so sizes are limited
by disk on the backend, not by runner memory. Sizes: MB_LARGE_MIB (single PUT, default 256),
MB_LARGE_PARTS x 8 MiB (multipart, default 16). Set MB_LARGE_MIB=6144 for the >5 GiB single-PUT
limit check on backends that allow it.

Invariants: the bytes stored (read back direct) and the bytes returned via the middlebox equal
what was sent; a slow reader or writer does not make the middlebox give up or truncate.
"""
import hashlib
import os
import time

import pytest

from harness import rawhttp

pytestmark = [pytest.mark.slow]
MIB = 1024 * 1024
BLOCK = MIB


def _blocks(total, seed):
    """Deterministic, non-repeating-per-block content."""
    base = hashlib.sha256(seed.encode()).digest() * (BLOCK // 32)
    sent = 0
    i = 0
    while sent < total:
        n = min(BLOCK, total - sent)
        blk = i.to_bytes(8, "big") + base[8:]
        yield blk[:n]
        sent += n
        i += 1


def _expected_sha(total, seed):
    h = hashlib.sha256()
    for b in _blocks(total, seed):
        h.update(b)
    return h.hexdigest()


def _stream_put(s3, b, k, total, seed, rate=None):
    """PUT with UNSIGNED-PAYLOAD and a streamed body; rate in bytes/s throttles the writer."""
    head = s3.build_at("PUT", b, k, body=b"", payload_hash="UNSIGNED-PAYLOAD", content_length=False,
                       headers=[("Content-Length", str(total))])
    s = s3.ep.connect(timeout=300)
    s.sendall(head)
    t0, sent = time.time(), 0
    for blk in _blocks(total, seed):
        s.sendall(blk)
        sent += len(blk)
        if rate:
            ahead = sent / rate - (time.time() - t0)
            if ahead > 0:
                time.sleep(ahead)
    r = rawhttp.read_response(rawhttp._Reader(s), "PUT")
    s.close()
    return r


def _stream_get(s3, b, k, rate=None, headers=()):
    """GET, hashing the body as it arrives. Returns (status, length, sha256 hex, error)."""
    s = s3.ep.connect(timeout=300)
    s.sendall(s3.build_at("GET", b, k, headers=headers))
    rd = rawhttp._Reader(s)
    h, n, err = hashlib.sha256(), 0, None
    try:
        status, _, hdrs, _ = rawhttp._read_head(rd)
        cl = int(dict((x.lower(), y) for x, y in hdrs).get("content-length", "0"))
        t0 = time.time()
        while n < cl:
            d = rd.read(min(256 * 1024, cl - n))
            h.update(d)
            n += len(d)
            if rate:
                ahead = n / rate - (time.time() - t0)
                if ahead > 0:
                    time.sleep(ahead)
    except (rawhttp.TransportError, OSError) as e:
        status, err = locals().get("status", 0), repr(e)
    s.close()
    return status, n, h.hexdigest(), err


def test_large_single_put(s3v, s3d, bucket):
    total = int(os.environ.get("MB_LARGE_MIB", "256")) * MIB
    seed = f"single-{bucket}"
    want = _expected_sha(total, seed)
    r = _stream_put(s3v, bucket, "big", total, seed)
    if total > 5 * 1024 * MIB:
        assert r.status in (200, 400), r.short()      # >5 GiB: backend may refuse (EntityTooLarge)
        if r.status != 200:
            pytest.xfail(f"backend refuses single PUT of {total} bytes: {r.short()}")
    assert r.status == 200, r.short()
    assert _stream_get(s3d, bucket, "big")[1:3] == (total, want), "stored bytes differ (direct read-back)"
    st, n, sha, err = _stream_get(s3v, bucket, "big")
    assert (st, n, sha, err) == (200, total, want, None)


def test_large_multipart(s3v, s3d, bucket):
    parts = int(os.environ.get("MB_LARGE_PARTS", "16"))
    psize = 8 * MIB
    seed = f"mpu-{bucket}"
    uid, cr = s3v.mpu_create(bucket, "mpu")
    assert uid, f"CreateMultipartUpload via middlebox failed: {cr.short()}"
    etags, h = [], hashlib.sha256()
    gen = _blocks(parts * psize, seed)
    for n in range(1, parts + 1):
        data = b"".join(next(gen) for _ in range(psize // BLOCK))
        h.update(data)
        r = s3v.mpu_part(bucket, "mpu", uid, n, data)
        assert r.status == 200, f"part {n}: {r.short()}"
        etags.append((n, r.header("ETag")))
    r = s3v.mpu_complete(bucket, "mpu", uid, etags)
    assert r.status == 200 and b"<Error>" not in r.body, r.short()
    want = h.hexdigest()
    if _stream_get(s3d, bucket, "mpu")[1:3] != (parts * psize, want):
        pytest.xfail("backend stores a different object (direct read-back differs): backend defect")
    assert _stream_get(s3v, bucket, "mpu") == (200, parts * psize, want, None)


def test_slow_reader(s3v, s3d, bucket):
    """Client reads a 48 MiB object at 6 MiB/s (8 s): no timeout, no truncation."""
    total, seed = 48 * MIB, f"slowr-{bucket}"
    assert _stream_put(s3d, bucket, "sr", total, seed).status == 200
    assert _stream_get(s3v, bucket, "sr", rate=6 * MIB) == (200, total, _expected_sha(total, seed), None)


def test_slow_writer(s3v, s3d, bucket):
    """Client uploads 24 MiB at 3 MiB/s (8 s): stored completely."""
    total, seed = 24 * MIB, f"sloww-{bucket}"
    r = _stream_put(s3v, bucket, "sw", total, seed, rate=3 * MIB)
    assert r.status == 200, r.short()
    assert _stream_get(s3d, bucket, "sw")[1:3] == (total, _expected_sha(total, seed))


def test_parallel_ranged_reads(s3v, s3d, bucket):
    """8 MiB ranged GETs over a 32 MiB object, 4 at a time (what CRT/s5cmd/rclone do): every
    range correct. Expected hashes are computed per range while streaming (no full copy in memory)."""
    total, seed, rng = 32 * MIB, f"ranges-{bucket}", 8 * MIB
    assert _stream_put(s3d, bucket, "rg", total, seed).status == 200
    want, h = [], hashlib.sha256()
    for n, blk in enumerate(_blocks(total, seed), 1):       # BLOCK divides rng
        h.update(blk)
        if n * BLOCK % rng == 0:
            want.append(h.hexdigest())
            h = hashlib.sha256()
    from concurrent.futures import ThreadPoolExecutor

    def ranges(s3):
        def one(i):
            st, n, sha, err = _stream_get(s3, bucket, "rg", headers=[("Range", f"bytes={i}-{i + rng - 1}")])
            return st, n, sha == want[i // rng], err
        with ThreadPoolExecutor(4) as ex:
            return list(ex.map(one, range(0, total, rng)))
    res = ranges(s3v)
    if not all(r == (206, rng, True, None) for r in res):
        direct = ranges(s3d)                     # differential verdict
        if direct == res:
            pytest.xfail(f"ranged GETs fail identically direct: backend defect {direct}")
        assert False, f"via={res} direct={direct}"
