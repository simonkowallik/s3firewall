"""HTTP/1.1 connection- and framing-level behaviour through the middlebox.

Each scenario runs on a raw connection direct and via the middlebox and returns a comparable
summary (status sequence, body correctness, 100-continue seen, connection state). The middlebox
fails a scenario when its summary differs from direct in a way a transport optimizer must not
cause (wrong bytes, lost/mixed responses, desync), or when the scenario's own invariant fails.
"""
import select
import socket
import time

import pytest

from harness import rawhttp, sigv4
from harness.s3 import S3

pytestmark = [pytest.mark.core]
BODY = b"framing-test-object-" * 60  # 1,200 B


@pytest.fixture
def fb(bucket_factory, s3d):
    b = bucket_factory("fr")
    for k in ("o1", "o2", "o3"):
        assert s3d.put(b, k, BODY + k.encode()).status == 200
    return b


def ka(s3, method, b, k=None, query="", headers=(), body=b"", **kw):
    """Keep-alive request bytes (no Connection: close)."""
    return s3.build_at(method, b, k, query, headers, body, connection=None, **kw)


def both(direct_fn, via_fn):
    return direct_fn(), via_fn()


def test_keepalive_many_requests(s3d, s3v, fb, tap, backend, findings):
    """50 requests on one client connection; every response correct and in order."""
    def run(s3):
        c = rawhttp.Conn(s3.ep)
        got = []
        for i in range(50):
            k = f"o{i % 3 + 1}"
            r = c.request(ka(s3, "GET" if i % 5 else "HEAD", fb, k))
            got.append((r.status, r.body == (BODY + k.encode()) if i % 5 else r.body == b""))
        c.close()
        return got
    mark = tap.mark()
    d, v = run(s3d), run(s3v)
    pool = tap.pooling(mark, backend.tapb, fb, expect=50)
    findings({"kind": "metric", "suite": "framing", "case": "keepalive-50", "backend": backend.name,
              "client_conns": 1, **pool})
    assert all(ok for _, ok in v), v
    assert d == v


def test_pipelined_requests(s3d, s3v, fb):
    """Three GETs written at once; responses must come back complete and in order."""
    def run(s3):
        data = b"".join(ka(s3, "GET", fb, k) for k in ("o1", "o2", "o3"))
        rs = rawhttp.send_multi(s3.ep, data, ["GET"] * 3, timeout=10)
        return [(r.status, r.body[-2:]) for r in rs]
    d, v = run(s3d), run(s3v)
    assert v == [(200, b"o1"), (200, b"o2"), (200, b"o3")], v
    assert d == v


def test_head_then_get_same_connection(s3d, s3v, fb):
    """HEAD carries Content-Length but no body; the next response on the connection must be intact."""
    def run(s3):
        c = rawhttp.Conn(s3.ep)
        r1 = c.request(ka(s3, "HEAD", fb, "o1"))
        r2 = c.request(ka(s3, "GET", fb, "o2"))
        c.close()
        return r1.status, r1.header("Content-Length"), r2.status, r2.body == BODY + b"o2"
    d, v = run(s3d), run(s3v)
    assert v[2:] == (200, True), v
    assert d == v


def test_304_then_get_same_connection(s3d, s3v, fb):
    def run(s3):
        c = rawhttp.Conn(s3.ep)
        et = c.request(ka(s3, "HEAD", fb, "o1")).header("ETag")
        r1 = c.request(ka(s3, "GET", fb, "o1", headers=[("If-None-Match", et)]))
        r2 = c.request(ka(s3, "GET", fb, "o3"))
        c.close()
        return r1.status, r2.status, r2.body == BODY + b"o3"
    d, v = run(s3d), run(s3v)
    assert v == (304, 200, True), v
    assert d == v


def test_error_then_reuse(s3d, s3v, fb):
    """A 404 with an XML body, then a valid request on the same connection."""
    def run(s3):
        c = rawhttp.Conn(s3.ep)
        r1 = c.request(ka(s3, "GET", fb, "missing"))
        r2 = c.request(ka(s3, "GET", fb, "o1"))
        c.close()
        return r1.status, r1.code(), r2.status, r2.body == BODY + b"o1"
    d, v = run(s3d), run(s3v)
    assert v[2:] == (200, True), v
    assert d == v


def _expect(s3, b, k, body, wait=3.0, send_body_anyway=False):
    """PUT with Expect: 100-continue. Returns (interim statuses, final status, connection reusable)."""
    data = s3.build_at("PUT", b, k, body=body, headers=[("Expect", "100-continue")], connection=None)
    head, wire_body = data.split(b"\r\n\r\n", 1)
    s = s3.ep.connect(timeout=10)
    s.sendall(head + b"\r\n\r\n")
    rd = rawhttp._Reader(s)
    t0 = time.time()
    interim, final = [], None
    r, _, _ = select.select([s], [], [], wait)
    if r:
        st, reason, hdrs, raw = rawhttp._read_head(rd)
        if st == 100:
            interim.append(100)
            s.sendall(wire_body)
            final = rawhttp.read_response(rd, "PUT")
        else:
            # early final response: read its body
            hl = {n.lower(): v for n, v in hdrs}
            n = int(hl.get("content-length", "0") or 0)
            bodyb = rd.read(n) if n else b""
            final = rawhttp.Resp(st, reason, hdrs, bodyb)
            if send_body_anyway:
                s.sendall(wire_body)
    else:  # no 100 within the wait: send the body (what RFC 9110 clients do)
        s.sendall(wire_body)
        final = rawhttp.read_response(rd, "PUT")
        interim = final.interim and [100] or []
    took = time.time() - t0
    s.settimeout(3)
    extra = []
    try:
        s.sendall(s3.build_at("GET", b if final.status != 404 else None, None, connection="close"))
        extra.append(rawhttp.read_response(rd, "GET").status)
    except (OSError, rawhttp.TransportError, ValueError) as e:
        extra.append(f"closed:{type(e).__name__}")
    s.close()
    return {"interim": interim, "final": final.status, "code": final.code(), "after": extra, "took": round(took, 1)}


def test_expect_100_valid(s3d, s3v, fb):
    d = _expect(s3d, fb, "e1", BODY)
    v = _expect(s3v, fb, "e2", BODY)
    assert v["final"] == 200, v
    assert s3d.get(fb, "e2").body == BODY
    assert v["interim"] == d["interim"], f"100-continue relayed differently: direct={d} via={v}"


def test_expect_100_early_reject_no_desync(s3d, s3v, backend, tap, findings):
    """PUT with Expect to a missing bucket: the final 4xx comes early. A client that then sends the
    body anyway must not get the body parsed as new requests by the middlebox (P14 shape)."""
    filler = b"GET /mbt-desync-probe HTTP/1.1\r\nHost: x\r\n\r\n"
    body = (filler * 120)[:5000]
    missing = "mbt-no-such-bucket-zz"
    d = _expect(s3d, missing, "k", body, send_body_anyway=True)
    mark = tap.mark()
    v = _expect(s3v, missing, "k", body, send_body_anyway=True)
    time.sleep(0.5)
    smuggled = [r for r in tap.records(mark, backend.tapb) if r.get("request") and
                "mbt-desync-probe" in r["request"]["start"]]
    findings({"kind": "metric", "suite": "framing", "case": "expect-early-reject", "backend": backend.name,
              "direct": d, "via": v, "backend_saw_embedded_requests": len(smuggled)})
    assert v["final"] in (403, 404), v
    # Through a pure forwarder the backend sees exactly what it would see direct; a middlebox may
    # do better (discard the body / close) but must not create requests the client did not send
    # unless the backend would have done the same direct.
    if smuggled and d["after"] == v["after"]:
        pytest.xfail(f"backend {backend.name} parses the unread body as requests (direct too): {len(smuggled)}")
    assert not smuggled or d["after"] != v["after"], v


@pytest.mark.parametrize("reject", ["missing-bucket-404", "if-match-412"])
def test_expect_early_reject_then_reuse_without_body(s3d, s3v, fb, backend, findings, reject):
    """botocore/s3-tests dialect (test_100_continue_error_retry, test_put_object_ifmatch_failed):
    PUT with Expect: 100-continue, the backend answers 404/412 without a 100, the client does NOT
    send the body and sends its next request on the same connection. A middlebox still waiting for
    the announced body consumes the next request as that body (desync). Closing the connection
    instead is allowed (RFC 9110 10.1.1); answering the next request differently from direct is not."""
    def run(s3, key):
        if reject == "missing-bucket-404":
            return _expect(s3, "mbt-no-such-bucket-zz", key, BODY[:64])
        hdr = [("If-Match", '"0123456789abcdef0123456789abcdef"')]
        data = s3.build_at("PUT", fb, "o1", body=BODY[:64], headers=[("Expect", "100-continue")] + hdr,
                           connection=None)
        head, _ = data.split(b"\r\n\r\n", 1)
        sock = s3.ep.connect(timeout=10)
        sock.sendall(head + b"\r\n\r\n")
        rd = rawhttp._Reader(sock)
        st, reason, hdrs, _ = rawhttp._read_head(rd)
        hl = {n.lower(): v for n, v in hdrs}
        if st != 100:
            rd.read(int(hl.get("content-length", "0") or 0))
        sock.settimeout(5)
        after = []
        try:
            sock.sendall(s3.build_at("GET", fb, "o1", connection="close"))
            r = rawhttp.read_response(rd, "GET")
            after.append(r.status if r.body == BODY + b"o1" or r.status != 200 else "200-wrong-body")
        except (OSError, rawhttp.TransportError, ValueError) as e:
            after.append(f"closed:{type(e).__name__}")
        sock.close()
        return {"final": st, "close": hl.get("connection", "").lower() == "close", "after": after}
    d, v = run(s3d, "x1"), run(s3v, "x2")
    if reject == "missing-bucket-404":
        d["close"] = v["close"] = None
    findings({"kind": "case", "suite": "framing", "case": f"expect-early-{reject}-reuse", "style": "raw",
              "backend": backend.name, "direct": str(d), "via": str(v),
              "verdict": "PASS" if v["after"] == d["after"] or str(v["after"][0]).startswith("closed")
              else "MB-DEFECT"})
    if d["final"] == 100:
        pytest.skip(f"{backend.name} sends 100 before evaluating the precondition: {d}")
    assert v["final"] == d["final"], (d, v)
    assert v["after"] == d["after"] or str(v["after"][0]).startswith("closed"), \
        f"next request on the reused connection answered differently: direct={d} via={v}"


@pytest.mark.parametrize("version", ["TLSv1_3", "TLSv1_2"])
def test_tls_close_notify_after_request(s3d, s3v, fb, backend, findings, version):
    """TLS variant of the half-close (maintainer decision Q14): the client sends its request, then a
    TLS close_notify without closing TCP, and keeps reading. The response must still arrive. A
    middlebox that turns close_notify into a TCP half-close towards the backend inherits the
    backend's half-close behaviour (SILO answers 499 even direct): that case is a backend finding."""
    import ssl
    if not s3v.ep.tls:
        pytest.skip("needs a TLS middlebox listener (MB_IMPL=haproxy-tls)")
    r = rawhttp.tls_close_notify_request(s3v.ep, s3v.build_at("GET", fb, "o2", connection=None),
                                         getattr(ssl.TLSVersion, version))
    ok = r.error is None and r.status == 200 and r.body == BODY + b"o2"
    d_ok = None
    if not ok:      # does the backend itself drop a half-closed request? (plain TCP half-close direct)
        sock = s3d.ep.connect(timeout=10)
        sock.sendall(s3d.build_at("GET", fb, "o2"))
        sock.shutdown(socket.SHUT_WR)
        dr = rawhttp.read_response(rawhttp._Reader(sock), "GET")
        sock.close()
        d_ok = dr.status == 200
    findings({"kind": "case", "suite": "framing", "case": f"tls-close-notify-{version}", "style": "raw",
              "backend": backend.name, "via": r.short(), "direct": "plain half-close ok" if d_ok in (None, True)
              else "plain half-close fails direct", "verdict": "PASS" if ok else
              ("BACKEND-DEFECT" if d_ok is False else "MB-DEFECT")})
    if not ok and d_ok is False:
        pytest.xfail(f"{backend.name} drops half-closed requests (direct too); via: {r.short()}")
    assert ok, f"response lost after TLS close_notify: {r.short()} len={len(r.body)}"


def test_fragmented_request(s3d, s3v, fb):
    """Request head delivered in 1-byte to 64-byte fragments with small pauses."""
    def run(s3):
        data = s3.build_at("GET", fb, "o1")
        s = s3.ep.connect(timeout=20)
        i, n = 0, 1
        while i < len(data):
            s.sendall(data[i:i + n])
            i += n
            n = min(64, n * 2)
            time.sleep(0.01)
        r = rawhttp.read_response(rawhttp._Reader(s), "GET")
        s.close()
        return r.status, r.body == BODY + b"o1"
    assert run(s3v) == run(s3d) == (200, True)


def test_half_close_after_request(s3d, s3v, fb, backend, findings):
    """Client shuts down its write side after the request; the response must still arrive.
    Differential: a backend that treats the half-close as a cancelled request (direct too) is a finding."""
    if s3v.ep.tls:
        pytest.skip("TCP half-close is for plain listeners; the TLS variant is test_tls_close_notify_after_request")

    def run(s3):
        s = s3.ep.connect(timeout=10)
        s.sendall(s3.build_at("GET", fb, "o2"))
        try:
            s.shutdown(socket.SHUT_WR)
        except OSError:
            pass
        r = rawhttp.read_response(rawhttp._Reader(s), "GET")
        s.close()
        return r.status, r.body == BODY + b"o2"
    d, v = run(s3d), run(s3v)
    findings({"kind": "case", "suite": "framing", "case": "half-close", "style": "path", "backend": backend.name,
              "direct": str(d[0]), "via": str(v[0]), "ok_direct": d == (200, True), "ok_via": v == (200, True),
              "verdict": "PASS" if v == (200, True) else ("BACKEND-DEFECT" if d == v else
                                                         ("MB-DEFECT" if d == (200, True) else "DIVERGENT")),
              "direct_note": "" if d == (200, True) else f"backend answers a half-closed request with {d[0]}",
              "via_note": "middlebox shields the backend" if v == (200, True) != d else "",
              "diffs": [] if d == v else [f"direct={d} via={v}"], "wire_diffs": []})
    if v == (200, True):
        return                          # the response arrives through the middlebox (even if the backend alone fails)
    assert d == v, f"direct={d} via={v}"
    pytest.xfail(f"backend {backend.name} answers a half-closed request with {d[0]} (direct too)")


def test_large_signed_header_block(s3d, s3v, fb):
    """~7 KiB of signed user metadata (below common 8 KiB limits); differential."""
    def run(s3, k):
        hdrs = [(f"x-amz-meta-h{i:02d}", "v" * 240) for i in range(28)]
        r = s3.req_at("PUT", fb, k, headers=hdrs, body=BODY)
        return r.status, r.code()
    d, v = run(s3d, "big1"), run(s3v, "big2")
    assert d == v


def test_large_request_target(s3d, s3v, fb):
    """~4 KiB query string (signed)."""
    def run(s3):
        q = "list-type=2&prefix=" + "p" * 4000
        r = s3.req_at("GET", fb, query=q)
        return r.status, r.code()
    assert run(s3v) == run(s3d)


def test_unsigned_extra_header_passthrough(s3d, s3v, fb, tap, backend, cfg):
    """Unsigned non-standard headers must reach the backend unchanged (no stripping/rewriting)."""
    mark = tap.mark()
    token = f"trace {fb} 123"          # unique value; header-name case may legally change (e.g. haproxy lowercases)
    data = s3v.build_at("GET", fb, "o1", unsigned_headers=[("X-Custom-Trace", token), ("Cache-Control", "no-cache")])
    r = rawhttp.send(s3v.ep, data)
    assert r.status == 200
    recs = tap.wait_for(mark, backend.tapb, contains=token)
    assert recs, "header not seen at the backend"
    hdrs = {n.lower(): v for n, v in recs[-1]["request"]["headers"]}
    assert hdrs.get("x-custom-trace") == token and hdrs.get("cache-control") == "no-cache"


@pytest.mark.parametrize("size", [70_000, 3 * 1024 * 1024 + 17])
def test_large_get_integrity(s3d, s3v, fb, size):
    """Bodies larger than typical proxy buffers: every byte arrives, on a reused connection too."""
    import random
    body = random.Random(size).randbytes(size)
    assert s3d.put(fb, f"big{size}", body).status == 200
    c = rawhttp.Conn(s3v.ep)
    for i in range(2):
        r = c.request(ka(s3v, "GET", fb, f"big{size}"))
        assert r.status == 200 and not r.error, r.short()
        assert len(r.body) == size and r.body == body, f"request {i}: got {len(r.body)} of {size} bytes"
    r = c.request(ka(s3v, "GET", fb, f"big{size}", headers=[("Range", f"bytes={size - 50_000}-")]))
    assert r.status == 206 and r.body == body[size - 50_000:], r.short()
    c.close()
