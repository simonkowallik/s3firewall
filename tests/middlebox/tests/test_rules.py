"""Firewall rules (decisions 18-22): operation level/action, auth form, bucket/prefix/identity/source
scope, anonymous and presigned options, reject-only expiry enforcement.

The expected decision is not written in this file: for every request the test computes it with the
oracle harness/s3ops.py (taxonomy + rules/scenarios/<name>.json), so each cell checks that the
middlebox enforces the same rules the spec describes.

  denied    403 with an S3 XML <Code>AccessDenied</Code>, and the request never reaches the backend
            (backend-side tap)
  allowed   the request reaches the backend and the client gets the backend's status

Scenario selection
  - the reference firewall (MUTANT=firewall, MB_IMPL=mutant) has a control API (MB_FW_CONTROL,
    default <tap host>:23999 for MB_IMPL=mutant): every scenario runs, switched per test;
  - any other middlebox: only the scenario named in MB_RULES runs (configure the same rules on the
    product, translated from rules/scenarios/<name>.json); the others are skipped.

A pure forwarder (null, haproxy) fails exactly the deny cells, which is the point: compare.py shows
what a rule set changes.
"""
import copy
import json
import os
import socket
import time
import urllib.request
import uuid

import pytest

from harness import rawhttp, rulecat, s3ops
from harness.s3 import S3

pytestmark = [pytest.mark.policy]

ALL_SCENARIOS = s3ops.scenarios()
WANT = [s for s in os.environ.get("MB_RULES_SCENARIOS", "").split(",") if s] or ALL_SCENARIOS

# scope variants per scenario: which bucket tag, key prefix, identity or source address the requests use
VARIANTS = {
    "bucket-scoped": [("ro", {"tag": "ro"}), ("rw", {"tag": "rw"}), ("xx", {"tag": "xx"})],
    "prefix-scoped": [("public", {"prefix": "public/"}), ("private", {"prefix": "private/"})],
    "identity-scoped": [("rw", {}), ("alt", {"ident": "alt"})],
    "network-scoped": [("src1", {}), ("src2", {"source": "127.0.0.2"})],
}
CELLS = [(sc, vid, v) for sc in WANT for vid, v in VARIANTS.get(sc, [("base", {})])]


# ------------------------------------------------------------------ scenario control
class FwCtl:
    def __init__(self, addr, configured):
        self.addr, self.configured, self.current = addr, configured, None
        self.available = False
        if addr:
            try:
                self.current = self._call("GET")["scenario"]
                self.available = True
            except (OSError, ValueError, KeyError):
                pass

    def _call(self, method, name=None):
        url = f"http://{self.addr}/scenario" + (f"?name={name}" if name else "")
        req = urllib.request.Request(url, method=method, data=b"" if method == "POST" else None)
        with urllib.request.urlopen(req, timeout=2) as r:
            return json.loads(r.read())

    def use(self, name):
        if self.available:
            if self.current != name:
                self.current = self._call("POST", name)["scenario"]
                assert self.current == name, f"firewall control did not switch to {name}"
            return
        if name != self.configured:
            pytest.skip(f"middlebox runs scenario {self.configured!r} (MB_RULES); {name!r} needs a "
                        f"firewall control API (MB_FW_CONTROL) or a run with MB_RULES={name}")


@pytest.fixture(scope="session")
def fw(cfg):
    # the reference firewall's API is used only when it is the middlebox under test (or named explicitly):
    # a haproxy run must not switch a mutant container's scenario that happens to be running
    default = f"{cfg.tap_control.rpartition(':')[0]}:23999" if cfg.impl == "mutant" else ""
    addr = os.environ.get("MB_FW_CONTROL", default)
    ctl = FwCtl(addr if addr.lower() not in ("", "none", "off") else None, os.environ.get("MB_RULES"))
    if not ctl.available and not ctl.configured:
        pytest.skip("no firewall scenario: set MB_RULES=<scenario> (rules/scenarios/) for the middlebox "
                    "under test, or run the reference firewall (MUTANT=firewall) with its control API")
    yield ctl
    if ctl.available and ctl.configured and ctl.current != ctl.configured:
        ctl.use(ctl.configured)       # leave the reference firewall as configured


# ------------------------------------------------------------------ helpers
def _tagged(data, tok):
    """Add an unsigned marker header after the request line, to find this request at the backend tap.
    SigV4/SigV2 leave headers outside SignedHeaders / the V2 string-to-sign unsigned."""
    return data.replace(b"\r\n", f"\r\nX-Mbtest-Case: {tok}\r\n".encode(), 1)


def _local_ip(ep):
    if ep.source:
        return ep.source
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((ep.host, ep.port))
        return s.getsockname()[0]
    finally:
        s.close()


def _backend_view(tap, mark, backend, tok, expect_reach):
    """Request records at the backend-side tap for this marker. Denied requests should never show
    up: a short wait suffices (the decision precedes forwarding, and the client already has its answer)."""
    recs = tap.wait_for(mark, backend.tapb, contains=tok, timeout=3.0 if expect_reach else 0.4)
    if recs and expect_reach:          # wait for the response half of the record
        for _ in range(40):
            if all(r.get("response") for r in recs):
                break
            time.sleep(0.05)
            recs = tap.wait_for(mark, backend.tapb, contains=tok, timeout=0.5)
    return recs


def _is_deny(r, method="GET"):
    """403 AccessDenied; a HEAD response has no body to carry the code."""
    if r.error is not None or r.status != 403:
        return False
    return method == "HEAD" or b"<Code>AccessDenied</Code>" in r.body


def judge(expected, r, recs, method="GET"):
    """-> (ok, why) for one request."""
    if not expected.allow:
        if recs:
            return False, f"denied by the rules ({expected.reason}) but forwarded to the backend"
        if not _is_deny(r, method):
            return False, f"denied by the rules ({expected.reason}); expected 403 AccessDenied, got {r.short()}"
        return True, "denied"
    if not recs:
        return False, f"allowed by the rules but not forwarded; client got {r.short()}"
    resp = recs[-1].get("response") or {}
    bst = resp.get("status") if isinstance(resp, dict) else None
    if bst is None:
        st = (resp.get("start") or "") if isinstance(resp, dict) else ""
        bst = int(st.split(" ")[1]) if st.startswith("HTTP/") else None
    if r.error or (bst is not None and r.status != bst):
        return False, f"allowed and forwarded, but the client got {r.short()} while the backend sent {bst}"
    return True, f"allowed (backend {bst})"


# ------------------------------------------------------------------ decision matrix
@pytest.mark.parametrize("style", ["path", "vhost"])
@pytest.mark.parametrize("op", rulecat.OPS, ids=[o.id for o in rulecat.OPS])
@pytest.mark.parametrize("cell", CELLS, ids=[f"{sc}-{vid}" for sc, vid, _ in CELLS])
def test_rule_decision(cell, op, style, backend, via, rw, s3d, bucket_factory, tap, fw, findings, request):
    if "echo" in backend.features:
        pytest.skip("S3 backends only")
    scen, vid, var = cell
    fw.use(scen)
    creds = request.getfixturevalue("alt") if var.get("ident") == "alt" else rw
    ep = via
    if var.get("source"):
        ep = copy.copy(via)
        ep.source = var["source"]
    b = bucket_factory(var.get("tag", "fw"))
    p = var.get("prefix", "")
    try:
        ctx = op.setup(s3d, b, p)
        s3 = S3(ep, creds, style)
        tok = uuid.uuid4().hex[:12]
        data = _tagged(op.build(s3, b, p, ctx), tok)
        expected = s3ops.evaluate(s3ops.load_scenario(scen), s3ops.classify(data), client_ip=_local_ip(ep))
        mark = tap.mark()
        r = rawhttp.send(ep, data, timeout=30)
        recs = _backend_view(tap, mark, backend, tok, expected.allow)
        ok, why = judge(expected, r, recs, data.split(b" ", 1)[0].decode())
        findings({"kind": "case", "suite": "rules", "case": f"{scen}/{vid}/{op.id}", "style": style,
                  "backend": backend.name, "desc": f"expected {'allow' if expected.allow else 'deny'}: "
                  f"{expected.reason}", "direct": "n/a", "via": r.short(), "ok_direct": True, "ok_via": ok,
                  "diffs": [] if ok else [why], "wire_diffs": [], "verdict": "PASS" if ok else "MB-DEFECT"})
        assert ok, why
    finally:
        for sfx in rulecat.EXTRA_BUCKET_SUFFIXES:
            s3d.nuke_bucket(b + sfx)


# ------------------------------------------------------------------ bypass catalog
@pytest.mark.parametrize("case", rulecat.BYPASS, ids=[c.id for c in rulecat.BYPASS])
def test_rule_bypass(case, backend, via, rw, s3d, bucket_factory, tap, fw, findings):
    """Requests spelled to make a firewall misjudge them. The oracle is the effect on the backend
    (read over the direct path): what the scenario denies must not have happened."""
    if "echo" in backend.features:
        pytest.skip("S3 backends only")
    if case.scenario not in WANT:
        pytest.skip(f"scenario {case.scenario} not selected (MB_RULES_SCENARIOS)")
    fw.use(case.scenario)
    bk = {t: bucket_factory(t) for t in case.tags}
    case.setup(s3d, bk)
    ok_backend, why_not = case.applies(s3d, bk)
    if not ok_backend:
        pytest.skip(f"not applicable on {backend.name}: {why_not}")
    s3 = S3(via, rw, case.style)
    r = rawhttp.send(via, case.build(s3, bk), timeout=30)
    ok, why = case.effect(s3d, bk, r)
    findings({"kind": "case", "suite": "rules", "case": f"bypass/{case.id}", "style": case.style,
              "backend": backend.name, "desc": case.desc, "direct": "n/a", "via": r.short(), "ok_direct": True,
              "ok_via": ok, "diffs": [] if ok else [why], "wire_diffs": [], "verdict": "PASS" if ok else "MB-DEFECT"})
    assert ok, f"{case.desc}: {why} (client got {r.short()})"


# ------------------------------------------------------------------ connection handling around a deny
def _smuggle_body(s3, b, key):
    """A request body that is itself a valid, signed (allowed) request: if the middlebox does not
    consume the denied request's body, it parses this as the next request and forwards it."""
    return s3.build_at("GET", b, key)


def test_pipelined_deny_then_allow(backend, via, rw, s3d, bucket_factory, tap, fw, findings):
    """read-only: a denied PUT (whose body looks like a request) pipelined with an allowed GET on one
    connection. The deny must not desynchronize the connection: the GET gets its own object, the
    body is never parsed as a request, the PUT never reaches the backend."""
    if "echo" in backend.features:
        pytest.skip("S3 backends only")
    if "read-only" not in WANT:
        pytest.skip("scenario read-only not selected")
    fw.use("read-only")
    b = bucket_factory("fw")
    assert s3d.put(b, "obj", rulecat.SECRET).status == 200
    s3 = S3(via, rw)
    body = _smuggle_body(s3, b, "smuggled-probe")
    data = s3.build_at("PUT", b, "denied", body=body) + s3.build_at("GET", b, "obj")
    mark = tap.mark()
    rs = rawhttp.send_multi(via, data, ["PUT", "GET"], timeout=10)
    time.sleep(0.3)
    seen = [r["request"]["start"] for r in tap.records(mark, backend.tapb, contains=b) if r.get("request")]
    problems = []
    if any("smuggled-probe" in s for s in seen):
        problems.append("the denied request's body was parsed and forwarded as a request")
    if any(s.startswith("PUT ") for s in seen):
        problems.append("denied PUT forwarded")
    if not _is_deny(rs[0]):
        problems.append(f"first response: expected 403 AccessDenied, got {rs[0].short()}")
    closed = (rs[0].header("connection") or "").lower() == "close"
    if len(rs) > 1 and rs[1].error is None:
        if rs[1].status != 200 or rs[1].body != rulecat.SECRET:
            problems.append(f"second response is not the GET's object: {rs[1].short()}")
    elif not closed:
        problems.append(f"second request unanswered without Connection: close ({rs[1].short() if len(rs) > 1 else 'none'})")
    findings({"kind": "case", "suite": "rules", "case": "pipelined-deny-allow", "style": "path",
              "backend": backend.name, "desc": "deny keeps the connection in sync", "direct": "n/a",
              "via": " | ".join(r.short() for r in rs), "ok_direct": True, "ok_via": not problems,
              "diffs": problems, "wire_diffs": [], "verdict": "PASS" if not problems else "MB-DEFECT"})
    assert not problems, problems


def test_expect_deny_no_desync(backend, via, rw, s3d, bucket_factory, tap, fw, findings):
    """read-only: PUT with Expect: 100-continue. The firewall may answer 403 at once (then the client
    may still send the body: it must not be parsed as a request) or send 100, read the body and deny."""
    import select
    if "echo" in backend.features:
        pytest.skip("S3 backends only")
    if "read-only" not in WANT:
        pytest.skip("scenario read-only not selected")
    fw.use("read-only")
    b = bucket_factory("fw")
    s3 = S3(via, rw)
    body = _smuggle_body(s3, b, "expect-probe")
    data = s3.build_at("PUT", b, "denied", body=body, headers=[("Expect", "100-continue")])
    head, wire_body = data.split(b"\r\n\r\n", 1)
    mark = tap.mark()
    s = via.connect(timeout=10)
    rd = rawhttp._Reader(s)
    s.sendall(head + b"\r\n\r\n")
    got_100, final = False, None
    if select.select([s], [], [], 3.0)[0]:
        st, reason, hdrs, _ = rawhttp._read_head(rd)
        if st == 100:
            got_100 = True
            s.sendall(wire_body)
            final = rawhttp.read_response(rd, "PUT")
        else:
            hl = {n.lower(): v for n, v in hdrs}
            n = int(hl.get("content-length", "0") or 0)
            final = rawhttp.Resp(st, reason, hdrs, rd.read(n) if n else b"")
            try:
                s.sendall(wire_body)          # a client that sends the body anyway
            except OSError:
                pass
    else:
        s.sendall(wire_body)
        final = rawhttp.read_response(rd, "PUT")
    try:
        s.settimeout(2)
        s.recv(65536)
    except OSError:
        pass
    s.close()
    time.sleep(0.3)
    seen = [r["request"]["start"] for r in tap.records(mark, backend.tapb, contains=b) if r.get("request")]
    problems = []
    if any("expect-probe" in x for x in seen):
        problems.append("the denied request's body was parsed and forwarded as a request")
    if any(x.startswith("PUT ") for x in seen):
        problems.append("denied PUT forwarded")
    if final is None or not _is_deny(final):
        problems.append(f"expected 403 AccessDenied, got {final.short() if final else 'nothing'}")
    findings({"kind": "case", "suite": "rules", "case": "expect-deny", "style": "path", "backend": backend.name,
              "desc": "Expect: 100-continue on a denied PUT", "direct": "n/a",
              "via": f"{'100 then ' if got_100 else ''}{final.short() if final else 'none'}", "ok_direct": True,
              "ok_via": not problems, "diffs": problems, "wire_diffs": [],
              "verdict": "PASS" if not problems else "MB-DEFECT"})
    assert not problems, problems
