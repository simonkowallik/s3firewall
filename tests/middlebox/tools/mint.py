#!/usr/bin/env python3
"""Run storj gateway-mint (Mint fork; its SDK suites) directly and through the middlebox, then diff.

    python tools/mint.py --backend silo [--impl haproxy] [--sdks aws-sdk-php,aws-sdk-ruby,...]
                         [--direct-log F] [-o diff.md]

Maintainer decision Q7. Mint brings SDKs the own adapters do not cover (PHP, Ruby, minio-js,
minio-py, minio-java, aws-sdk-java v1, ...). The image (versions.lock MINT_IMAGE) runs on the
host network against SERVER_ENDPOINT, writing one JSON object per test function to
/mint/log/log.json ({name, function, status PASS|FAIL|NA, error, ...}). Verdicts per test:

  PASS            passed direct and via
  BACKEND-DEFECT  failed direct and via
  MB-DEFECT       passed direct, failed via            -> exit status 1
  DIVERGENT       failed direct, passed via

Cells go to results/<label>-mint-<stamp>-<backend>.jsonl (suite "mint") for tools/report.py and
tools/compare.py. The direct run does not depend on the middlebox and can be reused (--direct-log).
`healthcheck` (MinIO-only admin endpoints) is not run by default.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from harness import config as mbconfig  # noqa: E402

DEFAULT_SDKS = ["aws-sdk-go", "aws-sdk-java", "aws-sdk-java-v2", "aws-sdk-php", "aws-sdk-ruby", "awscli",
                "mc", "minio-go", "minio-java", "minio-js", "minio-py", "s3cmd", "s3select", "versioning"]


def image():
    for ln in open(os.path.join(HERE, "versions.lock")):
        if ln.startswith("MINT_IMAGE="):
            return ln.split("=", 1)[1].strip()
    return "storjlabs/gateway-mint:latest"


def run(addr, cfg, backend, tag, sdks, workdir, timeout):
    logdir = os.path.join(workdir, f"mint-{tag}")
    os.makedirs(logdir, exist_ok=True)
    for f in os.listdir(logdir):
        p = os.path.join(logdir, f)
        if os.path.isfile(p):
            os.remove(p)
    argv = ["docker", "run", "--rm", "--network", "host", "-v", f"{logdir}:/mint/log",
            "-e", f"SERVER_ENDPOINT={addr}", "-e", f"ACCESS_KEY={cfg.rw[0]}", "-e", f"SECRET_KEY={cfg.rw[1]}",
            "-e", "ENABLE_HTTPS=0", "-e", f"SERVER_REGION={backend.region}", "-e", "MINT_MODE=core",
            "-e", "RUN_ON_FAIL=1", image()] + list(sdks)
    t = time.time()
    p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    print(f"  {tag}: rc={p.returncode} ({time.time() - t:.0f}s)", flush=True)
    return os.path.join(logdir, "log.json")


def outcomes(path):
    """test id -> (status, message). Mint logs one JSON object per test function; repeated
    name/function pairs get an index so they stay distinct."""
    res, seen = {}, collections.Counter()
    if not os.path.exists(path):
        return res
    for ln in open(path, errors="replace"):
        ln = ln.strip()
        if not ln.startswith("{"):
            continue
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        base = f"{d.get('name', '?')}::{d.get('function', '?')}"[:200]
        seen[base] += 1
        key = base if seen[base] == 1 else f"{base}#{seen[base]}"
        res[key] = (str(d.get("status", "")).upper(), str(d.get("error") or d.get("message") or "")[:240])
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="silo")
    ap.add_argument("--impl", default=os.environ.get("MB_IMPL", "null"))
    ap.add_argument("--sdks", default=",".join(DEFAULT_SDKS))
    ap.add_argument("--direct-log", help="reuse an earlier direct log.json")
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    os.environ["MB_IMPL"] = a.impl
    cfg = mbconfig.get()
    b = cfg.backends[a.backend]
    label = os.environ.get("MB_LABEL") or cfg.impl
    res_dir = os.environ.get("MB_RESULTS_DIR", os.path.join(HERE, "results"))
    workdir = os.path.join(res_dir, "mint")
    os.makedirs(workdir, exist_ok=True)
    sdks = [s for s in a.sdks.split(",") if s]
    print(f"gateway-mint on {b.name}: direct={b.direct} via={b.via} ({cfg.impl}); sdks={sdks}", flush=True)
    import socket
    for name, addr in (("direct", b.direct), ("via", b.via)):
        h, _, p = addr.rpartition(":")
        try:
            socket.create_connection((h, int(p)), timeout=3).close()
        except OSError as e:
            sys.exit(f"{name} endpoint {addr} not reachable: {e}")
    dl = a.direct_log or run(b.direct, cfg, b, f"direct-{b.name}", sdks, workdir, a.timeout)
    vl = run(b.via, cfg, b, f"via-{cfg.impl}-{b.name}", sdks, workdir, a.timeout)
    D, V = outcomes(dl), outcomes(vl)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out_path = os.path.join(res_dir, f"{label}-mint-{stamp}-{b.name}.jsonl")
    counts = collections.Counter()
    regress = []
    with open(out_path, "w") as f:
        f.write(json.dumps({"kind": "run", "run": f"mint-{stamp}", "label": label, "impl": cfg.impl, "t": time.time(),
                            "backends": {b.name: {"direct": b.direct, "via": b.via}}}) + "\n")
        for name in sorted(set(D) | set(V)):
            (sd, md), (sv, mv) = D.get(name, ("MISSING", "")), V.get(name, ("MISSING", ""))
            if "NA" in (sd, sv) or "MISSING" in (sd, sv):
                counts["not-comparable"] += 1
                continue
            okd, okv = sd == "PASS", sv == "PASS"
            verdict = ("PASS" if okd and okv else "BACKEND-DEFECT" if not okd and not okv
                       else "MB-DEFECT" if okd else "DIVERGENT")
            counts[verdict] += 1
            if verdict == "MB-DEFECT":
                regress.append((name, mv))
            f.write(json.dumps({"kind": "case", "suite": "mint", "case": name, "style": name.split("::")[0],
                                "backend": b.name, "source": "storj gateway-mint", "desc": name, "tags": [],
                                "direct": sd, "via": sv, "ok_direct": okd, "ok_via": okv,
                                "direct_note": md, "via_note": mv,
                                "diffs": [] if okd == okv else [f"direct {sd}, via {sv}: {mv or md}"],
                                "wire_diffs": [], "verdict": verdict}) + "\n")
    lines = [f"# gateway-mint on {b.name}: direct vs {cfg.impl}", "", f"{dict(counts)}", "",
             f"results: {out_path}", "", f"## Passed direct, failed via ({len(regress)})", ""]
    lines += [f"- {n}: {m}" for n, m in regress] or ["None: proxied failures are a subset of direct failures."]
    text = "\n".join(lines)
    print(text)
    if a.out:
        open(a.out, "w").write(text + "\n")
    sys.exit(1 if regress else 0)


if __name__ == "__main__":
    main()
