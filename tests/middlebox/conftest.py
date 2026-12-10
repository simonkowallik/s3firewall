"""pytest fixtures for the S3 middlebox suite.

Every test that takes the `backend` fixture is parametrized over the configured backends
(harness/config.py; restrict with MB_BACKENDS). Unreachable backends are skipped, not failed.
"""
import itertools
import os
import socket
import sys
import uuid

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from harness import config as mbconfig  # noqa: E402
from harness import rawhttp, tapclient, wirediff  # noqa: E402
from harness.s3 import S3  # noqa: E402
from harness.tapclient import TapClient  # noqa: E402

RUN = uuid.uuid4().hex[:6]
_COUNTER = itertools.count(1)
_REACH = {}


def pytest_report_header(config):
    c = mbconfig.get()
    lines = [f"middlebox impl={c.impl}  tap-control={c.tap_control}"]
    for b in c.backends.values():
        lines.append(f"  {b.name:12s} direct={b.direct}  via={b.via}  tls={b.via_tls}")
    return lines


def pytest_generate_tests(metafunc):
    if "backend" in metafunc.fixturenames:
        # the echo backend is not S3: only tests marked "echo" run against it, and only against it
        echo = metafunc.definition.get_closest_marker("echo") is not None
        names = [n for n, b in mbconfig.get().backends.items() if ("echo" in b.features) == echo]
        metafunc.parametrize("backend_name", names, ids=names, scope="session")


def _reachable(addr):
    if addr in _REACH:
        return _REACH[addr]
    host, _, port = addr.rpartition(":")
    try:
        socket.create_connection((host, int(port)), timeout=2).close()
        _REACH[addr] = True
    except OSError:
        _REACH[addr] = False
    return _REACH[addr]


def endpoint(b, addr, tls=False, name=""):
    host, _, port = addr.rpartition(":")
    return rawhttp.Endpoint(host, int(port), b.region, tls=tls, ca=b.ca, name=name,
                            host_header=b.host_header.format(port=port) if b.host_header else None)


@pytest.fixture(scope="session")
def cfg():
    return mbconfig.get()


@pytest.fixture(scope="session")
def backend(backend_name, cfg):
    b = cfg.backends[backend_name]
    if not b.direct or not _reachable(b.direct):
        pytest.skip(f"backend {backend_name} not reachable at {b.direct}")
    return b


@pytest.fixture(scope="session")
def direct(backend):
    return endpoint(backend, backend.direct, name=f"direct:{backend.name}")


@pytest.fixture(scope="session")
def via(backend):
    if not backend.via or not _reachable(backend.via):
        pytest.skip(f"middlebox listener for {backend.name} not reachable ({backend.via})")
    return endpoint(backend, backend.via, tls=backend.via_tls, name=f"via:{backend.name}")


@pytest.fixture(scope="session")
def via_tapped(backend, via, tap, cfg):
    """Client -> tapC -> middlebox. Lets tests see the exact bytes a real client sent.
    Each test run gets its own client-side listener (tapc-<run>-<backend>), so concurrent runs
    against different middleboxes never share one."""
    name = f"tapc-{RUN}-{backend.name}"
    bind = tap.listen(name, backend.via, bind=f"{cfg.tap_control.rpartition(':')[0]}:0", tls=backend.via_tls)
    ep = endpoint(backend, bind, tls=backend.via_tls, name=f"via-tapped:{backend.name}")
    ep.tap_listener = name
    yield ep
    tap.unlisten(name)


@pytest.fixture(scope="session")
def tap(cfg):
    t = TapClient(cfg.tap_control)
    if not t.alive():
        pytest.skip(f"tap control API not reachable at {cfg.tap_control}")
    return t


@pytest.fixture(scope="session")
def rw(cfg):
    return cfg.rw


@pytest.fixture(scope="session")
def alt(cfg, backend):
    if "alt" not in backend.features:
        pytest.skip(f"no second identity seeded on {backend.name}")
    if cfg.wire_mode == "resign":
        pytest.skip("a re-signing middlebox replaces the client identity with its own")
    return cfg.alt


@pytest.fixture(scope="session")
def s3d(direct, rw):
    """rw identity, direct to the backend (used for setup and post-state checks)."""
    return S3(direct, rw)


@pytest.fixture(scope="session")
def s3v(via, rw):
    """rw identity, through the middlebox."""
    return S3(via, rw)


def new_bucket_name(tag="b"):
    return f"mbt-{RUN}-{tag}-{next(_COUNTER)}"[:63].lower()


@pytest.fixture
def bucket_factory(s3d):
    made = []

    def make(tag="b", headers=()):
        name = new_bucket_name(tag)
        r = s3d.create_bucket(name, headers=headers)
        assert r.status == 200, f"setup: CreateBucket {name} direct failed: {r}"
        made.append(name)
        return name

    yield make
    for b in made:
        s3d.nuke_bucket(b)


@pytest.fixture
def bucket(bucket_factory):
    return bucket_factory()


@pytest.fixture
def wire(tap, backend, cfg):
    """wire(sent_bytes, client_resp) -> list of differences between what the client sent/received
    and what the backend received/sent (recorded by the backend-side tap)."""

    def check(sent, resp, mark, method=None, match_resp=True):
        if cfg.wire_mode == "resign":   # a re-signing middlebox may legitimately change the bytes
            return []
        sent_rec = wirediff.parse_message(sent)
        recs = tap.wait_for(mark, backend.tapb, start=sent_rec["start"],
                            host=tapclient.header(sent_rec, "host"), timeout=3.0)
        if not recs:   # Host rewritten (itself a finding, diffed below): fall back to the request line
            recs = tap.wait_for(mark, backend.tapb, start=sent_rec["start"], timeout=2.0)
        if not recs:
            return ["request not seen by the backend-side tap"]
        rec = recs[-1]
        diffs = wirediff.diff_message(sent_rec, rec["request"], cfg.allow_added_headers, cfg.allow_reframe)
        if match_resp and resp is not None and not resp.error:
            diffs += wirediff.diff_response(resp, rec.get("response"), ["via"], cfg.allow_reframe)
        return diffs

    return check


# ------------------------------------------------------------------ findings / results file
RESULTS_DIR = os.environ.get("MB_RESULTS_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "results"))


def _git_rev():
    import subprocess
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip()
    except OSError:
        return ""


@pytest.fixture(scope="session")
def findings(cfg):
    """findings(dict) appends one record to results/<label>-<run>.jsonl. The first line is a run header
    so tools/report.py and tools/compare.py can tell runs (and middleboxes) apart."""
    import json
    import time
    os.makedirs(RESULTS_DIR, exist_ok=True)
    label = os.environ.get("MB_LABEL") or cfg.impl
    path = os.path.join(RESULTS_DIR, f"{label}-{time.strftime('%Y%m%d-%H%M%S')}-{RUN}.jsonl")
    f = open(path, "a")
    f.write(json.dumps({"kind": "run", "run": RUN, "label": label, "impl": cfg.impl, "t": time.time(),
                        "git": _git_rev(), "backends": {n: {"direct": b.direct, "via": b.via}
                                                        for n, b in cfg.backends.items()}}) + "\n")

    def rec(d):
        f.write(json.dumps(d, default=str) + "\n")
        f.flush()

    rec.path = path
    yield rec
    f.close()


def pytest_terminal_summary(terminalreporter):
    import glob
    files = sorted(glob.glob(os.path.join(RESULTS_DIR, f"*-{RUN}.jsonl")))
    if files:
        terminalreporter.write_line(f"results: {files[-1]}  (render: python tools/report.py {files[-1]})")
