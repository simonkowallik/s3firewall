#!/usr/bin/env python3
"""Compare two runs cell by cell: what changed when the middlebox (or a backend) was swapped.

    python tools/compare.py BASELINE.jsonl[,MORE.jsonl] CANDIDATE.jsonl[,MORE.jsonl] [-o diff.md]

Typical use: BASELINE = run against the null middlebox (pure forwarder), CANDIDATE = the same
suite against the middlebox under test. Cells are keyed by (suite, case, addressing style,
backend). Reported:
  - regressions: cells that were fine and are now MB-DEFECT / DIVERGENT / wire-diff, with how
    (status direct vs via, the response differences, the exact wire differences)
  - fixes: the reverse
  - changed backend behaviour (direct results differ: backend version or config drift)
  - cells present in only one run
Exit status 1 if there are regressions.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report import cell, load, split  # noqa: E402


def index(recs):
    return {(r.get("suite", ""), r["case"], r.get("style", ""), r["backend"]): r for r in recs}


def bad(r):
    return r["verdict"] in ("MB-DEFECT", "DIVERGENT") or bool(r.get("wire_diffs"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("baseline")
    ap.add_argument("candidate")
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    ra, A = load(a.baseline.split(","))
    rb, B = load(a.candidate.split(","))
    (A, MA), (B, MB) = split(A), split(B)
    ia, ib = index(A), index(B)
    la = ra[0]["label"] if ra else "baseline"
    lb = rb[0]["label"] if rb else "candidate"
    reg, fix, drift, only_a, only_b, changed = [], [], [], [], [], []
    for k in sorted(set(ia) | set(ib)):
        x, y = ia.get(k), ib.get(k)
        if x is None:
            only_b.append(k)
            continue
        if y is None:
            only_a.append(k)
            continue
        if not bad(x) and bad(y):
            reg.append((k, x, y))
        elif bad(x) and not bad(y):
            fix.append((k, x, y))
        elif cell(x)[0] != cell(y)[0]:
            changed.append((k, x, y))
        if x["direct"] != y["direct"]:
            drift.append((k, x, y))
    out = [f"# {la} → {lb}", "",
           f"cells: {len(set(ia) & set(ib))} compared, {len(reg)} regressions, {len(fix)} fixed, "
           f"{len(changed)} other changes, {len(drift)} backend (direct) changes, "
           f"{len(only_a)} only in {la}, {len(only_b)} only in {lb}", ""]

    def fmt(k):
        return f"**{k[1]}** [{k[2]}] on {k[3]}"
    out += [f"## Regressions ({len(reg)})", ""]
    for k, x, y in reg:
        out.append(f"- {fmt(k)}: {cell(x)[0] or '-'} → **{cell(y)[0]}**")
        out.append(f"  - {la}: direct={x['direct']} via={x['via']}")
        out.append(f"  - {lb}: direct={y['direct']} via={y['via']} {y.get('via_note', '')}")
        for d in (y.get("diffs") or []) + (y.get("wire_diffs") or []):
            out.append(f"    - {d}")
    out += ["", f"## Fixed ({len(fix)})", ""]
    out += [f"- {fmt(k)}: {cell(x)[0]} → {cell(y)[0]}" for k, x, y in fix]
    out += ["", f"## Other cell changes ({len(changed)})", ""]
    out += [f"- {fmt(k)}: {cell(x)[0]} → {cell(y)[0]} ({cell(y)[1][:200]})" for k, x, y in changed]
    out += ["", f"## Backend behaviour changed (direct path) ({len(drift)})", ""]
    out += [f"- {fmt(k)}: direct {x['direct']} → {y['direct']}" for k, x, y in drift]
    if only_a or only_b:
        out += ["", "## Coverage differences", ""]
        out += [f"- only in {la}: {k[1]} [{k[2]}] {k[3]}" for k in only_a[:200]]
        out += [f"- only in {lb}: {k[1]} [{k[2]}] {k[3]}" for k in only_b[:200]]
    mk = lambda m: (m.get("suite"), m.get("case"), m.get("backend"))  # noqa: E731
    ma, mb = {mk(m): m for m in MA if "backend_conns" in m}, {mk(m): m for m in MB if "backend_conns" in m}
    if ma or mb:
        out += ["", "## Optimization evidence (backend connections for the same client traffic)", "",
                f"| suite | case | backend | {la} | {lb} |", "|---|---|---|---|---|"]
        for k in sorted(set(ma) | set(mb), key=str):
            f = lambda m: f"{m.get('client_requests', m.get('requests'))} req / {m['backend_conns']} conns" if m else "-"  # noqa: E731
            out.append(f"| {k[0]} | {k[1]} | {k[2]} | {f(ma.get(k))} | {f(mb.get(k))} |")
    text = "\n".join(out)
    if a.out:
        open(a.out, "w").write(text)
    print(text)
    sys.exit(1 if reg else 0)


if __name__ == "__main__":
    main()
