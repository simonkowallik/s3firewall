"""Client retry behaviour under throttling (research report 3.2, gap 9).

AWS throttles with 503 SlowDown (S3 XML), and botocore honours only x-amz-retry-after; the F5 lab's
limiter answers 429 + Retry-After. Which form a firewall's own rate limiter should use depends on
what real clients retry. This module measures it: the mutant in throttle mode answers every second
request on a listener with the configured throttle response, and each client runs a short
operation sequence through it.

Per client and operation it records success, attempts (requests seen at the client-side tap) and
duration, and writes results/throttle-<style>-<run>.md. It is a measurement: a test fails only when
a client reports success while the post-state (read direct) disagrees.

    MUTANT=throttle THROTTLE_STYLE=slowdown|slowdown-retry-after|429 (lab compose, mb-mutant)
    MB_IMPL=mutant MB_THROTTLE=<same style> pytest -m throttle tests/test_throttle.py
"""
import os
import time

import pytest

from harness import clients

pytestmark = [pytest.mark.throttle, pytest.mark.clients]

STYLE = os.environ.get("MB_THROTTLE")
CLIENTS = [c for c in clients.catalog() if not c.name.endswith(("-virtual", "-sigv2"))]
OPS = ("put", "head", "list", "delete")
ROWS = []


@pytest.fixture(scope="module", autouse=True)
def _report(cfg):
    yield
    if not ROWS:
        return
    from conftest import RESULTS_DIR, RUN
    os.makedirs(RESULTS_DIR, exist_ok=True)
    lines = [f"# Client retries under throttling: {STYLE} (every 2nd request throttled, middlebox {cfg.impl})", "",
             "requests/throttled = requests the client sent for the operation (client-side tap, including "
             "preliminary requests such as HEAD before PUT) / how many got the throttle response; every client "
             "runs with its own retry defaults", "",
             "| client | " + " | ".join(OPS) + " |", "|---|" + "---|" * len(OPS)]
    for r in ROWS:
        lines.append(f"| {r['client']} | " + " | ".join(
            ("n/a" if c["ok"] is None else f"{'ok' if c['ok'] else 'FAIL'} {c['attempts']}/{c.get('throttled', 0)} {c['took']:.1f}s") for c in r["ops"]) + " |")
    open(os.path.join(RESULTS_DIR, f"throttle-{STYLE}-{RUN}.md"), "w").write("\n".join(lines) + "\n")


@pytest.mark.parametrize("client", CLIENTS, ids=[c.name for c in CLIENTS])
def test_client_retries(client, backend, via_tapped, s3d, bucket_factory, tap, cfg, findings):
    if not STYLE:
        pytest.skip("set MB_THROTTLE=<style> with the mutant in throttle mode (MUTANT=throttle)")
    if "echo" in backend.features:
        pytest.skip("S3 backends only")
    if not client.available():
        pytest.skip(f"{client.tool} not installed")
    b = bucket_factory("thr")
    wd = clients.workdir()
    src = os.path.join(wd, "small.bin")
    data = os.urandom(1500)
    open(src, "wb").write(data)
    host = clients.VHOST_DOMAIN if backend.host_header else via_tapped.host
    res, bad = [], []
    try:
        for op in OPS:
            if not client.supports(op):
                res.append({"op": op, "ok": None, "attempts": 0, "throttled": 0, "took": 0.0})
                continue
            c = clients.Ctx(host, via_tapped.port, cfg.rw, backend.region, b, workdir=wd, default_retries=True)
            c.key = "small.bin"
            if op == "put":
                c.file = src
            mark = tap.mark()
            t0 = time.time()
            r = client.run(op, c)
            took = time.time() - t0
            time.sleep(0.2)
            recs = [x for x in tap.records(mark, via_tapped.tap_listener, b) if x.get("request")]
            thr = sum(1 for x in recs if (x.get("response") or {}).get("start", "").split(" ")[1:2] in (["503"], ["429"]))
            if r.code == "UnsupportedOp":          # the adapter does not implement this operation
                res.append({"op": op, "ok": None, "attempts": 0, "throttled": 0, "took": 0.0})
                continue
            res.append({"op": op, "ok": bool(r.ok), "attempts": len(recs), "throttled": thr, "took": took})
            if op == "put" and r.ok and s3d.get(b, "small.bin").body != data:
                bad.append("put reported success but the object differs")
            if op == "delete" and r.ok and s3d.head(b, "small.bin").status != 404:
                bad.append("delete reported success but the object still exists")
    finally:
        clients.cleanup(wd)
    ROWS.append({"client": client.name, "ops": res})
    findings({"kind": "metric", "suite": "throttle", "case": f"{STYLE}/{client.name}", "backend": backend.name,
              "ops": res, "problems": bad})
    assert not bad, bad
