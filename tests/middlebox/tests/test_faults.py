"""Upstream faults between the middlebox and the backend (toxiproxy).

Path: client -> middlebox faults listener (via_faults) -> toxiproxy -> tapB -> backend.
Invariants a transport optimizer must keep under faults:
  - slow or throttled upstreams still deliver complete, correct bodies;
  - a response cut off upstream never reaches the client as a complete-looking success
    (a 200 with wrong bytes, or a short body inside correct framing);
  - a request cut off upstream never leaves a partial object;
  - pooled connections the backend closed are not used for the next request (stale pool);
  - an unreachable backend gives an error status, never a 2xx, and the middlebox recovers.

Every test uses its own toxics and removes them; the suite shares one toxiproxy, so runs with
the `faults` marker must not overlap.
"""
import os
import time

import pytest

from conftest import endpoint, _reachable
from harness.faults import Toxi
from harness.s3 import S3

pytestmark = [pytest.mark.faults]
MIB = 1024 * 1024


def _blob(n, seed=b"fault"):
    unit = (seed + b"-" + os.urandom(8).hex().encode() + b"|") * 64
    return (unit * (n // len(unit) + 1))[:n]


@pytest.fixture(scope="module")
def toxi(cfg):
    t = Toxi(cfg.toxiproxy)
    if not t.alive():
        pytest.skip(f"toxiproxy not reachable at {cfg.toxiproxy}")
    return t


@pytest.fixture
def fp(toxi, backend):
    """Toxiproxy proxy for this backend, clean before and after each test."""
    if not (backend.toxi_listen and backend.toxi_upstream):
        pytest.skip("no toxiproxy listener configured for this backend")
    name = f"mb-{backend.name}"
    toxi.ensure(name, backend.toxi_listen, backend.toxi_upstream)
    yield name
    toxi.clear(name)
    toxi.enable(name, True)


@pytest.fixture
def s3f(backend, rw, fp):
    """rw identity through the middlebox's faults listener."""
    if not backend.via_faults:
        pytest.skip(f"middlebox implementation has no faults listener for {backend.name}")
    time.sleep(0.2)
    if not _reachable(backend.via_faults):
        pytest.skip(f"faults listener {backend.via_faults} not reachable")
    return S3(endpoint(backend, backend.via_faults, tls=backend.via_tls, name=f"faults:{backend.name}"), rw)


def _complete_success(r, data):
    return r.error is None and r.status == 200 and r.body == data


def _looks_like_success_but_wrong(r, data):
    """The one outcome that is never acceptable: a 2xx the client cannot tell from a good one."""
    return r.error is None and 200 <= r.status < 300 and r.body != data


def test_faults_path_baseline(s3f, s3d, bucket, findings, backend):
    data = _blob(MIB)
    assert s3f.put(bucket, "base", data).status == 200
    r = s3f.get(bucket, "base")
    assert _complete_success(r, data), r.short()


def test_latency(s3f, s3d, bucket, toxi, fp):
    """400 ms each way: PUT and GET still correct."""
    toxi.toxic(fp, "latency", "downstream", latency=400, jitter=50)
    toxi.toxic(fp, "latency", "upstream", latency=400, jitter=50)
    data = _blob(256 * 1024)
    assert s3f.put(bucket, "lat", data).status == 200
    assert s3d.get(bucket, "lat").body == data
    r = s3f.get(bucket, "lat")
    assert _complete_success(r, data), r.short()


def test_bandwidth_limited_download(s3f, s3d, bucket, toxi, fp):
    """Throttled backend (1 MiB/s): a 3 MiB GET arrives complete (no buffering timeout, no cut)."""
    data = _blob(3 * MIB)
    assert s3d.put(bucket, "bw", data).status == 200
    toxi.toxic(fp, "bandwidth", "downstream", rate=1024)
    r = s3f.get(bucket, "bw")
    assert _complete_success(r, data), r.short()
    assert r.elapsed >= 2.0, f"throttle not in effect ({r.elapsed:.1f}s): is the faults path wired?"


def test_bandwidth_limited_upload(s3f, s3d, bucket, toxi, fp):
    """Throttled request direction (1 MiB/s): a 3 MiB PUT is stored completely."""
    data = _blob(3 * MIB)
    toxi.toxic(fp, "bandwidth", "upstream", rate=1024)
    r = s3f.put(bucket, "bwu", data)
    assert r.status == 200, r.short()
    assert s3d.get(bucket, "bwu").body == data


def test_slow_time_to_first_byte(s3f, s3d, bucket, toxi, fp):
    """8 s before the backend's response starts (slow CompleteMultipartUpload / CopyObject):
    the middlebox must wait, not time out early or answer for the backend."""
    data = _blob(64 * 1024)
    assert s3d.put(bucket, "ttfb", data).status == 200
    toxi.toxic(fp, "latency", "downstream", latency=8000)
    r = s3f.get(bucket, "ttfb")
    assert _complete_success(r, data), r.short()


def test_response_cut_mid_body(s3f, s3d, bucket, toxi, fp, findings, backend):
    """Upstream connection closes after 1 MiB of a 4 MiB response. The client must see an error
    (short body / reset / 5xx); a 2xx with a body it cannot tell from a good one is a defect."""
    data = _blob(4 * MIB)
    assert s3d.put(bucket, "cut", data).status == 200
    toxi.bounce(fp)                                       # no pooled connection with a byte count
    toxi.toxic(fp, "limit_data", "downstream", bytes=MIB)
    r = s3f.get(bucket, "cut", )
    findings({"kind": "case", "suite": "faults", "case": "response-cut-mid-body", "style": "path",
              "backend": backend.name, "verdict": "MB-DEFECT" if _looks_like_success_but_wrong(r, data) else "PASS",
              "via": r.short(), "via_note": f"len={len(r.body)} error={r.error}"})
    assert not _looks_like_success_but_wrong(r, data), \
        f"truncated upstream response delivered as success: {r.short()} len={len(r.body)}"


def test_request_cut_mid_body(s3f, s3d, bucket, toxi, fp):
    """Upstream connection closes after 512 KiB of a 4 MiB PUT: the client gets an error and no
    partial object exists (either nothing, or - if a retry completed - the full object)."""
    data = _blob(4 * MIB)
    toxi.bounce(fp)
    toxi.toxic(fp, "limit_data", "upstream", bytes=512 * 1024)
    r = s3f.put(bucket, "cutup", data)
    toxi.clear(fp)
    got = s3d.get(bucket, "cutup")
    assert got.status in (200, 404), got.short()
    if got.status == 200:
        assert got.body == data, f"partial object stored: {len(got.body)} of {len(data)} bytes"
    else:
        assert r.error or r.status >= 400, f"client told success but nothing stored: {r.short()}"


def test_stale_pooled_connection(s3f, s3d, bucket, toxi, fp):
    """The backend side closes every (pooled) connection between two client requests. The next
    GET and PUT must succeed: a pooling middlebox must not hand out a dead connection."""
    data = _blob(64 * 1024)
    assert s3d.put(bucket, "stale", data).status == 200
    for _ in range(3):                                    # warm the pool
        assert _complete_success(s3f.get(bucket, "stale"), data)
    toxi.bounce(fp, pause=0.2)
    time.sleep(0.5)
    r = s3f.get(bucket, "stale")
    assert _complete_success(r, data), f"GET after backend closed pooled connections: {r.short()}"
    r = s3f.put(bucket, "stale2", data)
    assert r.status == 200, f"PUT after backend closed pooled connections: {r.short()}"
    assert s3d.get(bucket, "stale2").body == data


def test_reset_peer_then_recover(s3f, s3d, bucket, toxi, fp):
    """reset_peer (TCP RST) on the backend side: error status or transport error, never a 2xx;
    once the toxic is gone the middlebox serves requests again."""
    data = _blob(16 * 1024)
    assert s3d.put(bucket, "rst", data).status == 200
    t = toxi.toxic(fp, "reset_peer", "downstream", timeout=0)
    toxi.bounce(fp, pause=0.1)
    r = s3f.get(bucket, "rst")
    assert r.error or r.status >= 500, f"backend reset answered as {r.short()}"
    toxi.remove(fp, t)
    time.sleep(0.3)
    r = s3f.get(bucket, "rst")
    assert _complete_success(r, data), f"no recovery after reset: {r.short()}"


def test_backend_unreachable_then_recover(s3f, s3d, bucket, toxi, fp):
    """Backend listener gone (connection refused): 5xx or transport error, never 2xx; recovery."""
    data = _blob(16 * 1024)
    assert s3d.put(bucket, "down", data).status == 200
    toxi.enable(fp, False)
    try:
        r = s3f.get(bucket, "down")
        assert r.error or r.status >= 500, f"unreachable backend answered as {r.short()}"
    finally:
        toxi.enable(fp, True)
    time.sleep(0.5)
    r = s3f.get(bucket, "down")
    assert _complete_success(r, data), f"no recovery after backend came back: {r.short()}"
