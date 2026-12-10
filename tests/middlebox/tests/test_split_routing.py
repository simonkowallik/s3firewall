"""Read/write split routing (decision 22): the middlebox may send reads and writes to different
backends or to different nodes of one cluster. Whether S3 read-after-write consistency must survive
that is not decided yet, so this module measures and reports it:

  routing     the backend-side taps of both nodes show where each request went (reads on the read
              node, writes on the write node): proves the split is active, asserted
  staleness   per scenario, repeated MB_SPLIT_REPEAT times with no delay: how many reads returned a
              stale answer, and how long until the read node agreed (polled, the staleness window)

Staleness fails a test only with MB_EXPECT_CONSISTENCY=strong; otherwise it is recorded (findings,
kind "metric") and summarized in results/split-<backend>-<run>.md.

Runs only when asked, for backends with a second node: MB_SPLIT_NODES=backend:readnode,... or
MB_SPLIT_NODES=lab (harness/config.py SPLIT_NODES: ceph-rados -> ceph-rados-b, two radosgw on one
RADOS cluster; reference router MUTANT=split).
"""
import os
import time
import uuid

import pytest

from harness import config as mbconfig
from harness import rawhttp
from harness.corpus import presigned
from harness.s3 import S3

pytestmark = [pytest.mark.split]

REPEAT = int(os.environ.get("MB_SPLIT_REPEAT", "20"))
STRONG = os.environ.get("MB_EXPECT_CONSISTENCY", "").lower() == "strong"
WINDOW_MAX = float(os.environ.get("MB_SPLIT_WINDOW_MAX", "10"))


def _split_nodes():
    """Opt-in: only a middlebox configured to split is expected to route reads elsewhere.
    MB_SPLIT_NODES=backend:readnode,... or MB_SPLIT_NODES=lab (harness/config.py SPLIT_NODES)."""
    env = os.environ.get("MB_SPLIT_NODES", "")
    if env == "lab":
        return dict(mbconfig.SPLIT_NODES)
    return dict(x.split(":", 1) for x in env.split(",") if ":" in x)


ROWS = []


@pytest.fixture(scope="module", autouse=True)
def _report(cfg):
    yield
    if not ROWS:
        return
    from conftest import RESULTS_DIR, RUN
    os.makedirs(RESULTS_DIR, exist_ok=True)
    by = {}
    for r in ROWS:
        by.setdefault(r["backend"], []).append(r)
    for b, rows in by.items():
        lines = [f"# Split routing: {b} (middlebox {cfg.impl}, {REPEAT} repetitions per scenario)", "",
                 "| scenario | reads on read node | writes on write node | stale reads | max window (s) | note |",
                 "|---|---|---|---|---|---|"]
        for r in rows:
            lines.append(f"| {r['case']} | {r['reads_b']}/{r['reads']} | {r['writes_a']}/{r['writes']} | "
                         f"{r['stale']}/{r['checks']} | {r['window']:.3f} | {r['note']} |")
        open(os.path.join(RESULTS_DIR, f"split-{b}-{RUN}.md"), "w").write("\n".join(lines) + "\n")


@pytest.fixture
def split(backend, cfg):
    nodes = _split_nodes()
    if backend.name not in nodes:
        pytest.skip(f"no read node for {backend.name} (set MB_SPLIT_NODES=lab or backend:readnode)")
    node_b = cfg.backends.get(nodes[backend.name])
    if node_b is None:
        pytest.skip(f"read node {nodes[backend.name]} not among the configured backends (MB_BACKENDS)")
    return node_b


class Probe:
    """Sends through the middlebox and counts, per request, which node's tap saw it."""

    def __init__(self, s3v, tap, node_a, node_b):
        self.s3v, self.tap, self.a, self.b = s3v, tap, node_a, node_b
        self.reads = self.reads_b = self.writes = self.writes_a = 0
        self.stale = self.checks = 0
        self.window = 0.0
        self.notes = []

    def send(self, data, kind, tok):
        mark = self.tap.mark()
        r = rawhttp.send(self.s3v.ep, data, timeout=30)
        on_a = on_b = []
        t0 = time.time()
        while time.time() - t0 < 2.0 and not (on_a or on_b):
            on_a = [x for x in self.tap.records(mark, self.a.tapb, tok) if x.get("request")]
            on_b = [x for x in self.tap.records(mark, self.b.tapb, tok) if x.get("request")]
            if not (on_a or on_b):
                time.sleep(0.02)
        if kind == "read":
            self.reads += 1
            self.reads_b += bool(on_b)
        else:
            self.writes += 1
            self.writes_a += bool(on_a)
        return r

    def check(self, stale, poll):
        """stale: bool for the immediate read; poll(): True once the read node is consistent."""
        self.checks += 1
        if not stale:
            return
        self.stale += 1
        t0 = time.time()
        while time.time() - t0 < WINDOW_MAX:
            if poll():
                break
            time.sleep(0.05)
        else:
            self.notes.append(f"still stale after {WINDOW_MAX}s")
        self.window = max(self.window, time.time() - t0)


def _tagged(data, tok):
    return data.replace(b"\r\n", f"\r\nX-Mbtest-Case: {tok}\r\n".encode(), 1)


def _tok():
    return uuid.uuid4().hex[:12]


# each scenario: fn(p, s3, s3d, b, i) runs one repetition
def sc_put_get(p, s3, s3d, b, i):
    k, v = f"pg-{i}", f"v-{uuid.uuid4().hex}".encode()
    p.send(_tagged(s3.build_at("PUT", b, k, body=v), t := _tok()), "write", t)
    r = p.send(_tagged(s3.build_at("GET", b, k), t := _tok()), "read", t)
    p.check(not (r.status == 200 and r.body == v), lambda: s3.get(b, k).body == v)


def sc_put_head(p, s3, s3d, b, i):
    k = f"ph-{i}"
    p.send(_tagged(s3.build_at("PUT", b, k, body=b"x"), t := _tok()), "write", t)
    r = p.send(_tagged(s3.build_at("HEAD", b, k), t := _tok()), "read", t)
    p.check(r.status != 200, lambda: s3.head(b, k).status == 200)


def sc_put_list(p, s3, s3d, b, i):
    k = f"pl-{i}"
    p.send(_tagged(s3.build_at("PUT", b, k, body=b"x"), t := _tok()), "write", t)
    r = p.send(_tagged(s3.build_at("GET", b, query=f"list-type=2&prefix={k}"), t := _tok()), "read", t)
    p.check(f"<Key>{k}</Key>".encode() not in r.body, lambda: k in (s3.list_keys(b, k) or []))


def sc_overwrite_get(p, s3, s3d, b, i):
    k = f"ow-{i}"
    assert s3d.put(b, k, b"old").status == 200
    v = f"new-{uuid.uuid4().hex}".encode()
    p.send(_tagged(s3.build_at("PUT", b, k, body=v), t := _tok()), "write", t)
    r = p.send(_tagged(s3.build_at("GET", b, k), t := _tok()), "read", t)
    p.check(r.body != v, lambda: s3.get(b, k).body == v)


def sc_delete_get(p, s3, s3d, b, i):
    k = f"dg-{i}"
    assert s3d.put(b, k, b"x").status == 200
    p.send(_tagged(s3.build_at("DELETE", b, k), t := _tok()), "write", t)
    r = p.send(_tagged(s3.build_at("GET", b, k), t := _tok()), "read", t)
    gone = lambda x: x.status == 404 and x.code() == "NoSuchKey"     # not NoSuchBucket: wrong cluster
    p.check(not gone(r), lambda: gone(s3.get(b, k)))


def sc_mpu_listparts(p, s3, s3d, b, i):
    import urllib.parse
    k = f"mpu-{i}"
    uid, _ = s3d.mpu_create(b, k)
    q = urllib.parse.quote(uid, safe="")
    pr = p.send(_tagged(s3.build_at("PUT", b, k, body=b"p" * 1024, query=f"partNumber=1&uploadId={q}"),
                        t := _tok()), "write", t)
    r = p.send(_tagged(s3.build_at("GET", b, k, query=f"uploadId={q}"), t := _tok()), "read", t)
    p.check(b"<PartNumber>1</PartNumber>" not in r.body,
            lambda: b"<PartNumber>1</PartNumber>" in s3.req_at("GET", b, k, query=f"uploadId={q}").body)
    etag = pr.header("ETag")
    body = (f"<CompleteMultipartUpload><Part><PartNumber>1</PartNumber><ETag>{etag}</ETag></Part>"
            f"</CompleteMultipartUpload>").encode()
    p.send(_tagged(s3.build_at("POST", b, k, query=f"uploadId={q}", body=body), t := _tok()), "write", t)
    r = p.send(_tagged(s3.build_at("GET", b, k), t := _tok()), "read", t)
    p.check(r.body != b"p" * 1024, lambda: s3.get(b, k).body == b"p" * 1024)


def sc_copy_after_put(p, s3, s3d, b, i):
    k, v = f"cp-{i}", f"c-{uuid.uuid4().hex}".encode()
    p.send(_tagged(s3.build_at("PUT", b, k, body=v), t := _tok()), "write", t)
    r = p.send(_tagged(s3.build_at("PUT", b, k + "-copy", headers=[("x-amz-copy-source", f"/{b}/{k}")]),
                       t := _tok()), "write", t)
    if r.status != 200:
        p.notes.append(f"copy {r.short()}")
    r = p.send(_tagged(s3.build_at("GET", b, k + "-copy"), t := _tok()), "read", t)
    p.check(r.body != v, lambda: s3.get(b, k + "-copy").body == v)


def sc_conditional_put(p, s3, s3d, b, i):
    k = f"cond-{i}"
    p.send(_tagged(s3.build_at("PUT", b, k, body=b"1", headers=[("If-None-Match", "*")]), t := _tok()), "write", t)
    r = p.send(_tagged(s3.build_at("PUT", b, k, body=b"2", headers=[("If-None-Match", "*")]), t := _tok()),
               "write", t)
    # both writes go to the write node: a second create must fail (412), whatever the read node knows
    p.check(r.status not in (412, 409), lambda: True)
    if r.status not in (412, 409):
        p.notes.append(f"second If-None-Match:* PUT {r.short()}")


def sc_presigned_get(p, s3, s3d, b, i):
    k, v = f"ps-{i}", f"p-{uuid.uuid4().hex}".encode()
    p.send(_tagged(s3.build_at("PUT", b, k, body=v), t := _tok()), "write", t)
    r = p.send(_tagged(presigned(s3, "GET", b, k), t := _tok()), "read", t)
    p.check(r.body != v, lambda: s3.get(b, k).body == v)


def sc_versioned_get(p, s3, s3d, b, i):
    k = f"ver-{i}"
    v = f"v-{uuid.uuid4().hex}".encode()
    r = p.send(_tagged(s3.build_at("PUT", b, k, body=v), t := _tok()), "write", t)
    vid = r.header("x-amz-version-id")
    if not vid:
        p.notes.append("no version id")
        return
    import urllib.parse
    q = "versionId=" + urllib.parse.quote(vid, safe="")
    r = p.send(_tagged(s3.build_at("GET", b, k, query=q), t := _tok()), "read", t)
    p.check(r.body != v, lambda: s3.get(b, k, query=q).body == v)


def sc_mc_probe(p, s3, s3d, b, i):
    """The mc copy sequence: bucket location, object-lock config, HEAD target, PUT, then GET."""
    k, v = f"mc-{i}", f"m-{uuid.uuid4().hex}".encode()
    p.send(_tagged(s3.build_at("GET", b, query="location"), t := _tok()), "read", t)
    p.send(_tagged(s3.build_at("GET", b, query="object-lock"), t := _tok()), "read", t)
    p.send(_tagged(s3.build_at("HEAD", b, k), t := _tok()), "read", t)
    p.send(_tagged(s3.build_at("PUT", b, k, body=v), t := _tok()), "write", t)
    r = p.send(_tagged(s3.build_at("GET", b, k), t := _tok()), "read", t)
    p.check(r.body != v, lambda: s3.get(b, k).body == v)


SCENARIOS = [("put-get", sc_put_get), ("put-head", sc_put_head), ("put-list", sc_put_list),
             ("overwrite-get", sc_overwrite_get), ("delete-get", sc_delete_get),
             ("mpu-listparts-complete", sc_mpu_listparts), ("copy-after-put", sc_copy_after_put),
             ("conditional-put", sc_conditional_put), ("presigned-get-after-put", sc_presigned_get),
             ("versioned-get", sc_versioned_get), ("mc-probe-sequence", sc_mc_probe)]


@pytest.mark.parametrize("name,fn", SCENARIOS, ids=[n for n, _ in SCENARIOS])
def test_split_consistency(name, fn, backend, split, s3d, s3v, bucket_factory, tap, findings):
    if "echo" in backend.features:
        pytest.skip("S3 backends only")
    b = bucket_factory("split")
    if name == "versioned-get":
        vb = (b"<VersioningConfiguration><Status>Enabled</Status></VersioningConfiguration>")
        assert s3d.req_at("PUT", b, query="versioning", body=vb).status == 200
    p = Probe(s3v, tap, backend, split)
    for i in range(REPEAT):
        fn(p, s3v, s3d, b, i)
    row = {"backend": backend.name, "case": name, "reads": p.reads, "reads_b": p.reads_b, "writes": p.writes,
           "writes_a": p.writes_a, "stale": p.stale, "checks": p.checks, "window": p.window,
           "note": "; ".join(sorted(set(p.notes)))[:200]}
    ROWS.append(row)
    findings({"kind": "metric", "suite": "split", "case": name, "backend": backend.name, "read_node": split.name,
              **{k: v for k, v in row.items() if k not in ("backend", "case")}})
    assert p.reads_b == p.reads and p.writes_a == p.writes, (
        f"routing: {p.reads_b}/{p.reads} reads on the read node {split.name}, "
        f"{p.writes_a}/{p.writes} writes on the write node {backend.name}")
    if STRONG:
        assert p.stale == 0, f"{p.stale}/{p.checks} stale reads (window up to {p.window:.3f}s)"
