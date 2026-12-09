"""Topology self-checks: without these passing, every other result is meaningless."""
import pytest

from harness import wirediff

pytestmark = [pytest.mark.smoke, pytest.mark.core]


def test_direct_listbuckets(s3d):
    r = s3d.req("GET", "/")
    assert r.status == 200, r


def test_via_listbuckets(s3v):
    r = s3v.req("GET", "/")
    assert r.status == 200, r


def test_via_reaches_backend_through_tapb(s3v, tap, backend, bucket):
    """The middlebox must forward to the backend-side tap, else wire checks see nothing."""
    mark = tap.mark()
    r = s3v.req("HEAD", f"/{bucket}")
    assert r.status == 200, r
    recs = tap.wait_for(mark, backend.tapb, contains=bucket)
    assert recs, f"middlebox traffic did not pass {backend.tapb}; is the middlebox upstream set to the tapB listener?"


def test_host_header_reaches_backend_unchanged(s3v, tap, backend, bucket, cfg):
    if cfg.wire_mode == "resign":
        pytest.skip("re-signing middlebox may rewrite Host")
    mark = tap.mark()
    data = s3v.build("GET", f"/{bucket}", "list-type=2")
    from harness import rawhttp
    r = rawhttp.send(s3v.ep, data)
    assert r.status == 200, r
    rec = tap.wait_for(mark, backend.tapb, start=wirediff.parse_message(data)["start"])[-1]
    hosts = [v for n, v in rec["request"]["headers"] if n.lower() == "host"]
    assert hosts == [s3v.ep.host_header]


def test_alt_identity(alt, direct, via):
    from harness.s3 import S3
    assert S3(direct, alt).req("GET", "/").status == 200
    assert S3(via, alt).req("GET", "/").status == 200
