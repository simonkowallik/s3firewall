"""warp (minio/warp, pinned in versions.lock) direct vs through the middlebox.

Each mode/variant runs twice with the same parameters: against the backend directly and against
the middlebox listener for it. Oracles:
  - errors: warp's own error count (benchdata JSON total_errors / first_errors). Errors via the
    middlebox that do not happen direct are MB-DEFECT; errors in both are a backend finding (xfail);
  - optimization evidence (reported, not failing): throughput and request latency direct vs via,
    and backend-side connections per request from the tapB records.

Duration per run: MB_WARP_DURATION (default 8s). warp 1.3.1 has no SigV2 option; SigV2 is covered
by the client matrix (boto3-sigv2, minio-go-sigv2, s3cmd-sigv2).
"""
import json
import os
import subprocess
import tempfile

import pytest

from conftest import new_bucket_name
from harness import clients, hosts

pytestmark = [pytest.mark.load]
WARP = os.path.join(clients.BIN, "warp")
DUR = os.environ.get("MB_WARP_DURATION", "8s")

# name -> (subcommand + args, required backend feature or None)
MODES = {
    "mixed":          (["mixed", "--obj.size", "64KiB", "--objects", "200"], None),
    "get":            (["get", "--obj.size", "256KiB", "--objects", "100"], None),
    "get-range":      (["get", "--obj.size", "1MiB", "--objects", "50", "--range"], None),
    "put":            (["put", "--obj.size", "256KiB"], None),
    "put-md5":        (["put", "--obj.size", "64KiB", "--md5"], None),
    "put-unsigned":   (["put", "--obj.size", "64KiB", "--disable-sha256-payload"], None),
    "put-checksum":   (["put", "--obj.size", "64KiB", "--checksum", "CRC32C"], "checksum-trailer"),
    "stat":           (["stat", "--obj.size", "4KiB", "--objects", "200"], None),
    "list":           (["list", "--obj.size", "1KiB", "--objects", "400"], None),
    "delete":         (["delete", "--obj.size", "1KiB", "--objects", "2000", "--batch", "50"], None),
    "multipart-put":  (["multipart-put", "--parts", "3", "--part.size", "5MiB", "--part.concurrent", "3"], None),
    "versioned":      (["versioned", "--obj.size", "16KiB", "--objects", "100"], "versioning"),
    "mixed-vhost":    (["mixed", "--obj.size", "64KiB", "--objects", "200", "--lookup", "host"], "vhost"),
}
# backends whose warp prepare/cleanup is known not to work (reason)
SKIP = {"echo": "not S3"}


def _load(path):
    import zstandard
    with open(path, "rb") as f:
        return json.loads(zstandard.ZstdDecompressor().stream_reader(f).read())


def _run(host, b, creds, region, args, tls, tag):
    """Run one warp benchmark; return (summary dict, raw text tail)."""
    out = os.path.join(tempfile.mkdtemp(prefix="warp-"), tag)
    argv = [WARP] + args + ["--host", host, "--access-key", creds[0], "--secret-key", creds[1],
                            "--region", region, "--bucket", b, "--duration", DUR, "--concurrent", "8",
                            "--benchdata", out, "--no-color"]
    if "--lookup" not in args:
        argv += ["--lookup", "path"]
    if tls:
        argv += ["--tls", "--insecure"]
    p = subprocess.run(argv, capture_output=True, text=True, env=clients._env(), timeout=600)
    tail = (p.stdout + p.stderr).strip().splitlines()[-6:]
    path = out + ".json.zst"
    if not os.path.exists(path):
        return {"ok": False, "rc": p.returncode, "errors": None, "first_errors": tail}, tail
    d = _load(path)
    t = d.get("total") or {}
    ops = {}
    for op, v in (d.get("by_op_type") or {}).items():
        th = v.get("throughput") or {}
        ms = (th.get("measure_duration_millis") or 0) / 1000 or None
        ops[op] = {"requests": v.get("total_requests"), "errors": v.get("total_errors"),
                   "ops_s": round(th.get("ops", 0) / ms, 1) if ms else None,
                   "mib_s": round(th.get("bytes", 0) / ms / 2**20, 2) if ms else None}
    return {"ok": p.returncode == 0, "rc": p.returncode, "requests": t.get("total_requests"),
            "errors": t.get("total_errors"), "first_errors": (t.get("first_errors") or [])[:3], "ops": ops}, tail


@pytest.mark.parametrize("mode", list(MODES))
def test_warp(mode, backend, direct, via, cfg, tap, s3d, findings):
    if not os.path.exists(WARP):
        pytest.skip("warp not installed (clients/install.sh warp)")
    if backend.name in SKIP:
        pytest.skip(SKIP[backend.name])
    args, feat = MODES[mode]
    if feat in ("versioning", "object-lock") and feat not in backend.features:
        pytest.skip(f"{backend.name} lacks {feat}")
    dh = f"{direct.host}:{direct.port}"
    vh = f"{via.host}:{via.port}"
    if backend.host_header or feat == "vhost":
        hosts.ensure([clients.VHOST_DOMAIN])
        dh, vh = f"{clients.VHOST_DOMAIN}:{direct.port}", f"{clients.VHOST_DOMAIN}:{via.port}"
    bd, bv = new_bucket_name("wd"), new_bucket_name("wv")
    if feat == "vhost" and not hosts.ensure([f"{bd}.{clients.VHOST_DOMAIN}", f"{bv}.{clients.VHOST_DOMAIN}"]):
        pytest.skip("cannot add vhost names to the hosts file")
    try:
        d, dtail = _run(dh, bd, cfg.rw, backend.region, args, False, f"{mode}-direct")
        mark = tap.mark()
        v, vtail = _run(vh, bv, cfg.rw, backend.region, args, backend.via_tls, f"{mode}-via")
        conns = tap.pooling(mark, backend.tapb, bv, expect=1, timeout=2.0)
    finally:
        for b in (bd, bv):
            try:
                s3d.nuke_bucket(b)
            except Exception:  # noqa: BLE001 - cleanup only
                pass
    ok_d = d["ok"] and d["errors"] == 0
    ok_v = v["ok"] and v["errors"] == 0
    verdict = "PASS" if ok_v else ("BACKEND-DEFECT" if not ok_d else "MB-DEFECT")
    findings({"kind": "case", "suite": "warp", "case": mode, "style": "warp", "backend": backend.name,
              "verdict": verdict, "direct": f"errors={d['errors']}", "via": f"errors={v['errors']}",
              "ok_direct": ok_d, "ok_via": ok_v, "direct_note": str(d.get("first_errors") or dtail[-1:])[:300],
              "via_note": str(v.get("first_errors") or vtail[-1:])[:300], "desc": " ".join(args)})
    findings({"kind": "metric", "suite": "warp", "case": mode, "backend": backend.name,
              "direct_ops": d.get("ops"), "via_ops": v.get("ops"), "via_requests": v.get("requests"),
              "backend_conns_seen": conns.get("backend_conns")})
    if verdict == "BACKEND-DEFECT":
        pytest.xfail(f"warp {mode} fails direct on {backend.name}: {d.get('first_errors') or dtail[-2:]}")
    assert ok_v, f"warp {mode} via middlebox: errors={v['errors']} rc={v['rc']} {v.get('first_errors') or vtail}"
