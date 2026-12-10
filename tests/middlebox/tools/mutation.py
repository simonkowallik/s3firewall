#!/usr/bin/env python3
"""Mutation testing of the suite: run it against the mutant middlebox once per defect.

    python tools/mutation.py [--backends silo] [--mutants a,b] [--tests "tests/test_00_topology.py ..."]
                             [--docker] [-o results/mutation.md]

For each mutation (lab/middlebox/mutant/mutant.py) the mutant is (re)started with only that defect,
the selected tests run with MB_IMPL=mutant, and the mutation counts as killed when at least one test
fails. The control run ("none") must pass, and the benign transformations (allowed by the wire rules:
X-Forwarded-For, header-name case, re-chunking) must not be flagged (false-positive control). Prints the kill table and the mutation score
(killed / mutations). Exit status 1 when the control fails or a mutation survives.

--policy scores the firewall rule tests instead: the control is the reference firewall
(MUTANT=firewall), each mutation is one faulty firewall variant (MUTANT=firewall,fw-...), and the
tests are tests/test_rules.py (all scenarios, switched through the firewall control API).

By default the mutant runs as a local process (needs only python3); --docker recreates the
mb-mutant compose service instead.
"""
import argparse
import os
import re
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUTANTS = ["normalize-path", "decode-path", "merge-dup-headers", "rewrite-host", "add-amz-header", "drop-header",
           "strip-expect", "drop-100", "reframe", "drop-trailers", "gzip-response", "truncate-response",
           "cross-wire", "status-rewrite", "lenient-framing"]
# allowed transformations under the transport-only wire rules: the suite must NOT flag them
# (false-positive control, report C5)
BENIGN = ["add-xff", "lowercase-headers", "rechunk"]
# faulty firewall variants (mutant.py FW_FAULTS): each must be caught by tests/test_rules.py
FW_MUTANTS = ["fw-presign-put-leak", "fw-anon-header-only", "fw-multidelete-as-write", "fw-ignore-copy-source",
              "fw-first-param-only", "fw-vhost-bucket-ignored", "fw-path-normalize", "fw-expiry-extend",
              "fw-method-override"]
POLICY_TESTS = ["tests/test_rules.py"]
DEFAULT_TESTS = ["tests/test_00_topology.py", "tests/test_http_framing.py", "tests/test_concurrency.py",
                 "tests/test_payload_modes.py", "tests/test_dialects.py", "tests/test_parse_differential.py",
                 "tests/test_faults.py"]
# a dialect subset that touches paths, headers, checksums, conditionals and errors (keeps a run short)
SMOKE_CASES = ("get-key-space,get-key-double-slash,get-key-tilde,put-key-dot-segment,get-key-ctrl-tab,"
               "get-hdr-dup-meta-headers,put-content-md5,put-checksum-crc32-hdr,put-checksum-crc64-hdr,delobjs-,"
               "get-range,get-if-none-match-304,head-object,head-missing,listbuckets,list-v2-bare,list-v2-dup-param,"
               "presign-v4-get,presign-v4-put,sigv2-get,post-object,copy-plain,copy-encoded-key,mpu-uploads-bare")


def start_local(mutant):
    env = dict(os.environ, MUTANT=mutant)
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "lab", "launch.py"), "mutant"], env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    time.sleep(1.0)
    return p


def stop_local(p):
    if p and p.poll() is None:
        os.killpg(p.pid, signal.SIGTERM)
        p.wait(10)


def start_docker(mutant):
    subprocess.run(["docker", "compose", "-f", os.path.join(HERE, "lab", "docker-compose.yml"), "--profile", "mutant",
                    "up", "-d", "--force-recreate", "mb-mutant"], env=dict(os.environ, MUTANT=mutant), check=True,
                   capture_output=True)
    time.sleep(2.0)
    return None


def run_tests(tests, backends, cases, timeout, extra=()):
    env = dict(os.environ, MB_IMPL="mutant", MB_BACKENDS=backends, MB_CASES=cases, MB_LABEL=os.environ.get(
        "MB_LABEL_PREFIX", "mutant"))
    t = time.time()
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rf"] + list(extra) + tests, cwd=HERE, env=env, capture_output=True, text=True, timeout=timeout)
    out = p.stdout + p.stderr
    failed = re.findall(r"^FAILED (\S+)", out, re.M)
    summary = (out.strip().splitlines() or [""])[-1]
    return p.returncode, failed, summary, time.time() - t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backends", default="silo,echo")
    ap.add_argument("--benign", default=",".join(BENIGN), help="allowed transformations that must survive")
    ap.add_argument("--mutants", default=",".join(MUTANTS))
    ap.add_argument("--tests", default=" ".join(DEFAULT_TESTS))
    ap.add_argument("--cases", default=SMOKE_CASES, help="MB_CASES for the dialect/payload suites ('' = all)")
    ap.add_argument("--docker", action="store_true")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--policy", action="store_true", help="score tests/test_rules.py with the faulty firewall variants")
    ap.add_argument("--maxfail", type=int, default=0, help="stop a run after N failures (0: run all)")
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    if a.policy:
        if a.mutants == ",".join(MUTANTS):
            a.mutants = ",".join(FW_MUTANTS)
        if a.tests == " ".join(DEFAULT_TESTS):
            a.tests = " ".join(POLICY_TESTS)
        if a.benign == ",".join(BENIGN):
            a.benign = ""
        if a.backends == "silo,echo":
            a.backends = "silo"   # plus, separately, the bypass tests on ceph-rgw (it stores dot-segment keys)
    tests = a.tests.split()
    extra = [f"--maxfail={a.maxfail}"] if a.maxfail else []
    rows, survived, false_pos = [], [], []
    benign = [x for x in a.benign.split(",") if x]
    control = "firewall" if a.policy else "none"
    for m in [control] + [x for x in a.mutants.split(",") if x] + benign:
        spec = m if m == control or not a.policy else f"firewall,{m}"
        proc = start_docker(spec) if a.docker else start_local(spec)
        try:
            rc, failed, summary, took = run_tests(tests, a.backends, a.cases, a.timeout, extra)
        finally:
            if not a.docker:
                stop_local(proc)
        killed = bool(failed) or rc not in (0, 5)
        kind = "control" if m == control else ("benign" if m in benign else "defect")
        rows.append((m, kind, killed, failed, summary, took))
        label = {("control", False): "pass", ("control", True): "CONTROL FAILED", ("defect", True): "KILLED",
                 ("defect", False): "SURVIVED", ("benign", False): "accepted (ok)",
                 ("benign", True): "FALSE POSITIVE"}[(kind, killed)]
        print(f"{m:20s} {label:15s} {len(failed)} failing  ({took:.0f}s)  {summary}", flush=True)
        if kind == "defect" and not killed:
            survived.append(m)
        if kind == "benign" and killed:
            false_pos.append(m)
    muts = [r for r in rows if r[1] == "defect"]
    score = sum(1 for r in muts if r[2]) / len(muts) if muts else 0.0
    control_ok = not rows[0][2]
    lines = ["# Mutation score", "", f"backends: {a.backends}; tests: {' '.join(tests)}", "",
             f"control (no mutation): {'pass' if control_ok else 'FAIL — results below are not meaningful'}", "",
             f"**score: {sum(1 for r in muts if r[2])}/{len(muts)} = {score:.0%}**; "
             f"false positives on allowed transformations: {len(false_pos)}/{len(benign)}", "",
             "| mutation | kind | outcome | failing tests | first killers |", "|---|---|---|---|---|"]
    for m, kind, killed, failed, summary, took in rows:
        outcome = ("killed" if killed else "survived") if kind == "defect" else (
            ("FALSE POSITIVE" if killed else "accepted") if kind == "benign" else ("FAILED" if killed else "pass"))
        lines.append(f"| {m} | {kind} | {outcome} | {len(failed)} | "
                     f"{', '.join(f.split('::', 1)[-1] for f in failed[:4])} |")
    text = "\n".join(lines)
    print("\n" + text)
    if a.out:
        open(a.out, "w").write(text + "\n")
    sys.exit(0 if control_ok and not survived and not false_pos else 1)


if __name__ == "__main__":
    main()
