#!/usr/bin/env python3
"""Per-backend expected-failure lists (research report F8).

    python tools/baseline.py RESULTS.jsonl[,MORE] [--dir baselines]      # write/refresh
    python tools/baseline.py RESULTS.jsonl --check [--dir baselines]       # compare a run with them

A baseline records, per backend, every cell where the backend itself fails (the direct path fails:
verdict BACKEND-DEFECT): the dialects, payload modes, client operations and s3-tests cases the
backend does not handle, with the direct status and note. Keep them in git: they document the
backend gaps, and --check separates backend changes (a new backend failure, a fixed one) from
middlebox findings. Build them from a run with MB_IMPL=direct or null.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report import load, split  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def key(r):
    return f"{r.get('suite', '')}|{r['case']}|{r.get('style', '')}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files")
    ap.add_argument("--dir", default=os.path.join(HERE, "baselines"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    _, recs = load(a.files.split(","))
    cases, _ = split(recs)
    by_backend = {}
    for r in cases:
        by_backend.setdefault(r["backend"], []).append(r)
    os.makedirs(a.dir, exist_ok=True)
    rc = 0
    for b, rs in sorted(by_backend.items()):
        path = os.path.join(a.dir, f"{b}.json")
        cur = {key(r): {"direct": r.get("direct"), "note": (r.get("direct_note") or "")[:200], "desc": r.get("desc", "")}
               for r in rs if r["verdict"] == "BACKEND-DEFECT"}
        seen = {key(r) for r in rs}
        if not a.check:
            old = json.load(open(path)) if os.path.exists(path) else {"expected_failures": {}}
            exp = old.get("expected_failures", {})
            exp = {k: v for k, v in exp.items() if k not in seen}   # keep cells this run did not cover
            exp.update(cur)
            json.dump({"backend": b, "expected_failures": dict(sorted(exp.items()))}, open(path, "w"), indent=1)
            print(f"{b}: {len(cur)} expected failures from this run, {len(exp)} total -> {path}")
            continue
        exp = json.load(open(path))["expected_failures"] if os.path.exists(path) else {}
        new = sorted(k for k in cur if k not in exp)
        fixed = sorted(k for k in exp if k in seen and k not in cur)
        print(f"{b}: {len(cur)} backend failures; {len(new)} not in the baseline, {len(fixed)} baseline entries now pass")
        for k in new:
            print(f"  NEW   {k}: {cur[k]['direct']} {cur[k]['note'][:100]}")
        for k in fixed:
            print(f"  FIXED {k}")
        rc |= 1 if new else 0
    sys.exit(rc)


if __name__ == "__main__":
    main()
