#!/usr/bin/env python3
"""Run ceph/s3-tests directly against a backend and through the middlebox, then diff the outcomes.

    python tools/s3tests.py --backend silo [--impl null] [-k EXPR] [-m MARKEXPR] [-n 8]
                            [--files test_s3.py,test_headers.py] [--direct-junit F] [-o diff.md]

Report F2/F5, checklist C11: "proxied failures must be a subset of direct failures".
The suite (pinned commit, clients/install.sh s3tests) gets one S3TEST_CONF per path, generated
from the suite config (harness/config.py: endpoints, rw identity as "main", alt as "alt" and as the
mandatory "tenant" placeholder). Both runs use the same test selection. Outcome per test:

  PASS            passed direct and via
  BACKEND-DEFECT  failed direct and via (the backend's own baseline; not the middlebox)
  MB-DEFECT       passed direct, failed via            -> exit status 1
  DIVERGENT       failed direct, passed via (flaky or the middlebox masks a backend behaviour)

Every test becomes a cell in results/<label>-s3tests-*.jsonl (suite "s3-tests"), so tools/report.py
renders it in the conformance matrix and tools/compare.py diffs it across middleboxes. The direct
run can be reused across middleboxes with --direct-junit (it does not depend on the middlebox).
"""
import argparse
import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from harness import config as mbconfig  # noqa: E402

TOOLS = os.environ.get("MB_TOOLS", os.path.join(HERE, "clients", ".tools"))
SUITE = os.path.join(TOOLS, "s3-tests")
# features the lab backends are not set up for (IAM/STS accounts, SNS, cloud tiers, lifecycle timing)
DEFAULT_MARKS = ("not (iam_account or iam_cross_account or iam_role or iam_tenant or iam_user or role_policy "
                 "or group or group_policy or sns or webidentity_test or token_claims_trust_policy_test "
                 "or cloud_transition or cloud_restore or lifecycle_expiration or lifecycle_transition "
                 "or bucket_logging or fails_without_logging_rollover or s3select or test_of_sts or abac_test "
                 "or session_policy or user_policy)")


def conf(addr, cfg, region, prefix):
    host, _, port = addr.rpartition(":")
    rw, alt = cfg.rw, cfg.alt
    return f"""[DEFAULT]
host = {host}
port = {port}
is_secure = False
ssl_verify = False

[fixtures]
bucket prefix = {prefix}-{{random}}-

[s3 main]
display_name = mbtest-main
user_id = mbtest-main
email = main@mbtest.invalid
api_name = {region}
access_key = {rw[0]}
secret_key = {rw[1]}

[s3 alt]
display_name = mbtest-alt
user_id = mbtest-alt
email = alt@mbtest.invalid
access_key = {alt[0]}
secret_key = {alt[1]}

[s3 tenant]
display_name = mbtest-tenant
user_id = mbtest-tenant
email = tenant@mbtest.invalid
access_key = {alt[0]}
secret_key = {alt[1]}
tenant = mbtest

[iam]
email = iam@mbtest.invalid
user_id = mbtest-iam
access_key = {rw[0]}
secret_key = {rw[1]}
display_name = mbtest-iam

[iam root]
access_key = {alt[0]}
secret_key = {alt[1]}
user_id = mbtest-iam-root
email = iamroot@mbtest.invalid

[iam alt root]
access_key = {alt[0]}
secret_key = {alt[1]}
user_id = mbtest-iam-alt-root
email = iamaltroot@mbtest.invalid
"""


def run(addr, cfg, backend, tag, files, k, m, n, workdir):
    path = os.path.join(workdir, f"s3tests-{tag}.conf")
    open(path, "w").write(conf(addr, cfg, backend.region, f"mbt{tag[0]}{int(time.time()) % 100000}"))
    junit = os.path.join(workdir, f"s3tests-{tag}.xml")
    argv = [os.path.join(SUITE, "venv", "bin", "python"), "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "-p", "s3tests_plugin", f"--junitxml={junit}", "-o", "junit_family=xunit2", "-m", m]
    if k:
        argv += ["-k", k]
    if n > 1:
        argv += ["-n", str(n)]
    argv += [os.path.join("s3tests", "functional", f) for f in files]
    env = {x: y for x, y in os.environ.items() if not x.upper().endswith("_PROXY") and not x.startswith("AWS_")}
    env.update(S3TEST_CONF=path, NO_PROXY="*", no_proxy="*", AWS_CONFIG_FILE=os.devnull,
               AWS_SHARED_CREDENTIALS_FILE=os.devnull,
               PYTHONPATH=os.path.join(os.path.dirname(os.path.abspath(__file__)), "s3tests_pytest"))
    t = time.time()
    p = subprocess.run(argv, cwd=SUITE, env=env, capture_output=True, text=True)
    tail = (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]
    print(f"  {tag}: {tail[0]}  ({time.time() - t:.0f}s)", flush=True)
    return junit


def outcomes(junit):
    res = {}
    for tc in ET.parse(junit).getroot().iter("testcase"):
        name = tc.get("classname", "").rsplit(".", 1)[-1] + "::" + tc.get("name", "")
        st, msg = "passed", ""
        for tag in ("failure", "error", "skipped"):
            e = tc.find(tag)
            if e is not None:
                st = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                msg = (e.get("message") or "")[:240]
                break
        res[name] = (st, msg)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="silo")
    ap.add_argument("--impl", default=os.environ.get("MB_IMPL", "null"))
    ap.add_argument("--files", default="test_s3.py,test_headers.py")
    ap.add_argument("-k", default="")
    ap.add_argument("-m", default=DEFAULT_MARKS)
    ap.add_argument("-n", type=int, default=8)
    ap.add_argument("--direct-junit", help="reuse an earlier direct run")
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    if not os.path.exists(os.path.join(SUITE, "venv", "bin", "pytest")):
        sys.exit("ceph/s3-tests not installed: run clients/install.sh s3tests")
    os.environ["MB_IMPL"] = a.impl
    cfg = mbconfig.get()
    b = cfg.backends[a.backend]
    label = os.environ.get("MB_LABEL") or cfg.impl
    res_dir = os.environ.get("MB_RESULTS_DIR", os.path.join(HERE, "results"))
    os.makedirs(res_dir, exist_ok=True)
    workdir = os.path.join(res_dir, "s3tests")
    os.makedirs(workdir, exist_ok=True)
    files = [f for f in a.files.split(",") if f]
    print(f"s3-tests on {b.name}: direct={b.direct} via={b.via} ({cfg.impl})", flush=True)
    import socket
    for name, addr in (("direct", b.direct), ("via", b.via)):
        h, _, p = addr.rpartition(":")
        try:
            socket.create_connection((h, int(p)), timeout=3).close()
        except OSError as e:     # a dead listener would turn every test into a connection error
            sys.exit(f"{name} endpoint {addr} not reachable: {e}")
    dj = a.direct_junit or run(b.direct, cfg, b, f"direct-{b.name}", files, a.k, a.m, a.n, workdir)
    vj = run(b.via, cfg, b, f"via-{cfg.impl}-{b.name}", files, a.k, a.m, a.n, workdir)
    D, V = outcomes(dj), outcomes(vj)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out_path = os.path.join(res_dir, f"{label}-s3tests-{stamp}-{b.name}.jsonl")
    counts = {"PASS": 0, "BACKEND-DEFECT": 0, "MB-DEFECT": 0, "DIVERGENT": 0, "skipped": 0}
    regress = []
    with open(out_path, "w") as f:
        f.write(json.dumps({"kind": "run", "run": f"s3tests-{stamp}", "label": label, "impl": cfg.impl, "t": time.time(),
                            "backends": {b.name: {"direct": b.direct, "via": b.via}}}) + "\n")
        for name in sorted(set(D) | set(V)):
            (sd, md), (sv, mv) = D.get(name, ("missing", "")), V.get(name, ("missing", ""))
            if "skipped" in (sd, sv) or "missing" in (sd, sv):
                counts["skipped"] += 1
                continue
            okd, okv = sd == "passed", sv == "passed"
            verdict = ("PASS" if okd and okv else "BACKEND-DEFECT" if not okd and not okv
                       else "MB-DEFECT" if okd else "DIVERGENT")
            counts[verdict] += 1
            if verdict == "MB-DEFECT":
                regress.append((name, mv))
            f.write(json.dumps({"kind": "case", "suite": "s3-tests", "case": name, "style": "boto3",
                                "backend": b.name, "source": "ceph/s3-tests", "desc": name, "tags": [],
                                "direct": sd, "via": sv, "ok_direct": okd, "ok_via": okv,
                                "direct_note": md, "via_note": mv, "diffs": [] if okd == okv else [f"direct {sd}, via {sv}: {mv or md}"],
                                "wire_diffs": [], "verdict": verdict}) + "\n")
    lines = [f"# ceph/s3-tests on {b.name}: direct vs {cfg.impl}", "",
             f"{counts}", "", f"results: {out_path}", "", f"## Passed direct, failed via ({len(regress)})", ""]
    lines += [f"- {n}: {m}" for n, m in regress] or ["None: proxied failures are a subset of direct failures."]
    text = "\n".join(lines)
    print(text)
    if a.out:
        open(a.out, "w").write(text + "\n")
    sys.exit(1 if regress else 0)


if __name__ == "__main__":
    main()
