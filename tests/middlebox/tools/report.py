#!/usr/bin/env python3
"""Render a results file (results/*.jsonl) as a conformance matrix.

    python tools/report.py [RESULTS.jsonl ...] [-o out.md] [--html out.html]

With no file, the newest results/*.jsonl is used. Several files (e.g. one per backend group) are
merged. Output sections:
  1. run header and verdict totals per backend
  2. middlebox failures (MB-DEFECT, DIVERGENT, wire differences) with details
  3. the conformance matrix: one row per (suite, case, addressing style), one column per backend.
     Cell legend:
       ok          direct and via both succeed and are equivalent
       B:<status>  backend finding: the backend itself rejects/misreads the dialect (same via MB)
       MB:<st>     middlebox defect: direct succeeds, via fails
       ≠           both succeed but responses differ
       W           wire difference (request/response bytes changed by the middlebox)
"""
import argparse
import collections
import glob
import html
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(paths):
    runs, recs = [], []
    for p in paths:
        for line in open(p):
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            (runs if d.get("kind") == "run" else recs).append(d)
    return runs, recs


def split(recs):
    return [r for r in recs if r.get("kind") == "case"], [r for r in recs if r.get("kind") == "metric"]


def metrics_section(metrics):
    out = ["## Optimization evidence (backend-side connections)", ""]
    if not metrics:
        return out + ["No metrics recorded.", ""]
    out += ["| suite | case | backend | client requests | client conns | backend conns | requests/backend conn |",
            "|---|---|---|---|---|---|---|"]
    for m in metrics:
        if "backend_conns" not in m:
            continue
        req = m.get("client_requests", m.get("requests"))
        bc = m.get("backend_conns") or 0
        out.append(f"| {m.get('suite')} | {m.get('case')} | {m.get('backend')} | {req} | {m.get('client_conns')} | {bc} | "
                   f"{(req / bc) if bc else 0:.1f} |")
    return out + [""]


def _mode_str(modes, ops):
    seen = []
    for m in modes or []:
        if m.get("op") not in ops:
            continue
        parts = [m.get("sha") if m.get("sha") and len(m["sha"]) < 40 else ("hex" if m.get("sha") else "-")]
        if m.get("te"):
            parts.append("TE")
        if m.get("expect"):
            parts.append("Expect")
        if m.get("md5"):
            parts.append("MD5")
        if m.get("checksum"):
            parts.append("+".join(c.replace("x-amz-checksum-", "") for c in m["checksum"]))
        if m.get("trailers"):
            parts.append("trailer")
        s = " ".join(parts)
        if s not in seen:
            seen.append(s)
    return "<br>".join(seen)


def client_modes_section(cases):
    cl = [r for r in cases if r.get("suite") == "clients"]
    if not cl:
        return []
    out = ["## Client wire modes (observed on the client-side tap)", "",
           "| client config | family | PUT (small) | multipart upload | addressing | UA | expectation drift |",
           "|---|---|---|---|---|---|---|"]
    by = collections.OrderedDict()
    for r in cl:
        by.setdefault(r["style"], {})[r["case"]] = r
    for name, ops in by.items():
        put, up = ops.get("put", {}), ops.get("upload", {})
        modes = (put.get("wire_mode") or []) + (up.get("wire_mode") or [])
        host = next((m.get("host") for m in modes if m.get("host")), "")
        vh = "virtual" if host.split(".")[0].startswith("mbt-") else "path"
        ua = next((m.get("ua") for m in modes if m.get("ua")), "") or "(none)"
        drift = sorted({x for r in ops.values() for x in r.get("mode_check") or []})
        out.append(f"| {name} | {put.get('family', '')} | {_mode_str(put.get('wire_mode'), ('PUT', 'POST'))} | "
                   f"{_mode_str(up.get('wire_mode'), ('PUT', 'POST'))} | {vh} | {html.escape(ua[:50])} | {'; '.join(drift)} |")
    return out + [""]


def key(r):
    return (r.get("suite", ""), r.get("case", ""), r.get("style", ""))


def cell(r):
    if r is None:
        return "", ""
    v = r["verdict"]
    if r.get("wire_diffs"):
        return "W", "; ".join(r["wire_diffs"])
    if v == "PASS":
        return "ok", ""
    if v == "BACKEND-DEFECT":
        return f"B:{r['direct']}", r.get("direct_note", "")
    if v == "MB-DEFECT":
        return f"MB:{r['via']}", f"direct={r['direct']} via={r['via']} {r.get('via_note', '')}"
    return "≠", f"direct={r['direct']} via={r['via']} " + "; ".join(r.get("diffs") or [])


def build(runs, recs):
    recs, metrics = split(recs)
    backends = sorted({r["backend"] for r in recs})
    rows = collections.OrderedDict()
    for r in recs:
        rows.setdefault(key(r), {})[r["backend"]] = r
    out = []
    w = out.append
    for run in runs:
        w(f"- run `{run['run']}` label **{run['label']}** impl `{run['impl']}` git `{run.get('git', '')}`")
    w("")
    w("## Totals")
    w("")
    w("| backend | cases | ok | backend findings | MB defects | divergent | wire diffs |")
    w("|---|---|---|---|---|---|---|")
    for b in backends:
        rs = [r for r in recs if r["backend"] == b]
        c = collections.Counter(r["verdict"] for r in rs)
        wd = sum(1 for r in rs if r.get("wire_diffs"))
        w(f"| {b} | {len(rs)} | {c['PASS']} | {c['BACKEND-DEFECT']} | {c['MB-DEFECT']} | {c['DIVERGENT']} | {wd} |")
    w("")
    bad = [r for r in recs if r["verdict"] in ("MB-DEFECT", "DIVERGENT") or r.get("wire_diffs")]
    w(f"## Middlebox failures ({len(bad)})")
    w("")
    if not bad:
        w("None: every case behaved through the middlebox exactly as direct, byte-transparent on the wire.")
    for r in bad:
        w(f"- **{r['case']}** [{r.get('style')}] on {r['backend']}: {cell(r)[1]}")
    w("")
    out += metrics_section(metrics)
    out += client_modes_section(recs)
    w("## Conformance matrix")
    w("")
    w("| suite | case | style | " + " | ".join(backends) + " | source |")
    w("|---|---|---|" + "---|" * len(backends) + "---|")
    for (suite, case, style), per in rows.items():
        src = next(iter(per.values())).get("source", "")
        w(f"| {suite} | {case} | {style} | " + " | ".join(cell(per.get(b))[0] for b in backends) + f" | {src} |")
    w("")
    w("## Backend findings (dialects the backend itself does not handle)")
    w("")
    for (suite, case, style), per in rows.items():
        for b in backends:
            r = per.get(b)
            if r and r["verdict"] == "BACKEND-DEFECT":
                w(f"- {b} · {case} [{style}]: {r['direct']} — {r.get('direct_note', '')} ({r.get('desc', '')})")
    return "\n".join(out), backends, rows


def to_html(md_title, backends, rows):
    color = {"ok": "#d7f5dd", "B": "#fff1c2", "MB": "#ffc9c9", "≠": "#ffc9c9", "W": "#ffc9c9"}
    h = [f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{html.escape(md_title)}</title>",
         "<style>body{font:13px system-ui;margin:16px}table{border-collapse:collapse}td,th{border:1px solid #ccc;"
         "padding:2px 6px;white-space:nowrap}th{position:sticky;top:0;background:#f4f4f4}</style></head><body>",
         f"<h1>{html.escape(md_title)}</h1><table><tr><th>suite</th><th>case</th><th>style</th>"]
    h += [f"<th>{html.escape(b)}</th>" for b in backends] + ["</tr>"]
    for (suite, case, style), per in rows.items():
        h.append(f"<tr><td>{suite}</td><td>{html.escape(case)}</td><td>{style}</td>")
        for b in backends:
            t, tip = cell(per.get(b))
            bg = color.get(t.split(":")[0], "#fff") if t else "#fff"
            h.append(f"<td style='background:{bg}' title='{html.escape(tip, quote=True)}'>{html.escape(t)}</td>")
        h.append("</tr>")
    h.append("</table></body></html>")
    return "".join(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("-o", "--out")
    ap.add_argument("--html")
    a = ap.parse_args()
    files = a.files or sorted(glob.glob(os.path.join(HERE, "results", "*.jsonl")), key=os.path.getmtime)[-1:]
    if not files:
        sys.exit("no results files")
    runs, recs = load(files)
    md, backends, rows = build(runs, recs)
    title = "S3 middlebox conformance: " + ", ".join(r["label"] for r in runs)
    md = f"# {title}\n\n" + md
    if a.out:
        open(a.out, "w").write(md)
    else:
        print(md)
    if a.html:
        open(a.html, "w").write(to_html(title, backends, rows))


if __name__ == "__main__":
    main()
