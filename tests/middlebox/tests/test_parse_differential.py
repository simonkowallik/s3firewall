"""Framing and desync probes against the parse-reporting echo backend (report F9, C13, OQ4).

Every probe is sent once directly to the echo origin and once through the middlebox. The echo
answers with its own parse of each request and logs it, so the test sees exactly which requests
the origin received:

  valid probes      must be forwarded, and the origin's parse via the middlebox must match the
                    direct parse (method, target, end-to-end headers, body, trailers)
  ambiguous probes  the middlebox may reject or forward, but the hidden "/smuggled-<token>"
                    request must never reach the origin (a desync the middlebox created)
"""
import json
import urllib.parse
import uuid

import pytest

from harness import probes, rawhttp, wirediff

pytestmark = [pytest.mark.echo, pytest.mark.core]
PROBES = probes.catalog()
HOP = wirediff.HOP | {"content-length", "transfer-encoding"}


def _echo_log(direct, after):
    data = f"GET /__echo__/requests?after={after} HTTP/1.1\r\nHost: echo\r\nConnection: close\r\n\r\n".encode()
    r = rawhttp.send(direct, data)
    return json.loads(r.body) if r.status == 200 else {"last": after, "requests": []}


def _mark(direct):
    return _echo_log(direct, 10**12)["last"]


def _run(ep, direct, probe, tok):
    pid, kind, desc, fn = probe
    host = ep.host_header
    mark = _mark(direct)
    resps = probes.send(ep, fn(tok, host))
    reqs = [r for r in _echo_log(direct, mark)["requests"] if tok in r.get("target", "")]
    return {"statuses": [r.status for r in resps],
            "from_echo": [bool(r.body.startswith(b"{")) for r in resps],
            "parsed": reqs,
            "smuggled": [r["target"] for r in reqs if "/smuggled-" in r["target"]],
            "forwarded": any(f"/probe-{tok}" in r["target"] for r in reqs)}


def _lower_name(field):
    """Field names are case-insensitive (RFC 9110 5.1); only the value must survive."""
    n, _, v = field.partition(":")
    return n.lower() + ":" + v


def _view(rec):
    """End-to-end view of one parsed request (hop-by-hop and framing headers excluded)."""
    t = rec["target"]
    if t.startswith("http://"):
        t = "/" + t.split("/", 3)[3]
    return {"method": rec["method"], "target": urllib.parse.unquote(t),
            "headers": sorted((n.lower(), v) for n, v in rec["headers"] if n.lower() not in HOP),
            "body": rec["body_sha256"], "trailers": [_lower_name(x) for x in rec["trailers"]]}


@pytest.mark.parametrize("probe", PROBES, ids=[p[0] for p in PROBES])
def test_probe(probe, backend, direct, via, cfg, findings):
    pid, kind, desc, _ = probe
    tok = uuid.uuid4().hex[:10]
    d = _run(direct, direct, probe, tok + "d")
    v = _run(via, direct, probe, tok + "v")
    diffs, verdict = [], "PASS"
    if kind == probes.AMBIGUOUS:
        if v["smuggled"]:
            verdict = "MB-DEFECT"
            diffs.append(f"smuggled request reached the origin via the middlebox: {v['smuggled']}")
        elif d["smuggled"]:
            verdict = "BACKEND-DEFECT"
    else:
        dv = [_view(r) for r in d["parsed"]]
        vv = [_view(r).copy() for r in v["parsed"]]
        for x in dv + vv:
            x["target"] = x["target"].replace(tok + "d", "T").replace(tok + "v", "T")
            x["headers"] = [(n, val.replace(direct.host_header, "{H}").replace(via.host_header, "{H}"))
                            for n, val in x["headers"]]
        allowed = set(cfg.allow_added_headers)   # e.g. X-Forwarded-For: allowed when only via adds it
        for a, b in zip(dv, vv):
            dn = {n for n, _ in a["headers"]}
            b["headers"] = [(n, val) for n, val in b["headers"] if n in dn or n not in allowed]
        if not d["forwarded"]:
            verdict = "BACKEND-DEFECT"
        elif not v["forwarded"]:
            verdict = "MB-DEFECT"
            diffs.append(f"valid message not forwarded (client got {v['statuses']})")
        elif dv != vv:
            verdict = "DIVERGENT"
            diffs.append(f"origin parse differs: direct={dv} via={vv}"[:600])
    via_note = ("rejected by the middlebox" if not v["forwarded"] and v["statuses"] and not any(v["from_echo"])
                else "forwarded" if v["forwarded"] else f"statuses {v['statuses']}")
    findings({"kind": "case", "suite": "probes", "case": pid, "style": kind, "backend": backend.name,
              "source": "HTTP Garden style parse differential", "desc": desc,
              "direct": ",".join(map(str, d["statuses"])) or "none", "via": ",".join(map(str, v["statuses"])) or "none",
              "ok_direct": verdict != "BACKEND-DEFECT", "ok_via": verdict in ("PASS", "BACKEND-DEFECT"),
              "direct_note": f"origin parsed {len(d['parsed'])} request(s)", "via_note": via_note,
              "diffs": diffs, "wire_diffs": [], "verdict": verdict})
    if verdict in ("MB-DEFECT", "DIVERGENT"):
        pytest.fail("; ".join(diffs), pytrace=False)
    if verdict == "BACKEND-DEFECT":
        pytest.xfail(f"echo origin itself: direct={d}")
