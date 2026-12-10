"""Framing and desync probes against the parse-reporting echo backend (report F9, C13, OQ4).

Every probe is sent once directly to the echo origin and once through the middlebox. The echo
answers with its own parse of each request and logs it, so the test sees exactly which requests
the origin received:

  valid probes      must be forwarded, and the origin's parse via the middlebox must match the
                    direct parse (method, target, end-to-end headers, body, trailers)
  ambiguous probes  the middlebox may reject or forward, but the hidden "/smuggled-<token>"
                    request must never reach the origin (a desync the middlebox created)
"""
import urllib.parse
import uuid

import pytest

from harness import probes, rawhttp, wirediff

pytestmark = [pytest.mark.echo, pytest.mark.core]
PROBES = probes.catalog()
HOP = wirediff.HOP | {"content-length", "transfer-encoding"}


def _run(ep, direct, probe, tok):
    return probes.run_probe(ep, direct, probe, tok)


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
    elif v["smuggled"] and not d["smuggled"]:
        verdict = "MB-DEFECT"
        diffs.append(f"smuggled request reached the origin via the middlebox: {v['smuggled']}")
    elif kind == probes.REJECT_OK and not v["forwarded"] and v["statuses"] and not any(v["from_echo"]) \
            and all(400 <= st < 500 for st in v["statuses"]):
        pass                                    # rejected by the middlebox: allowed for this kind
    else:
        dv = [_view(r) for r in d["parsed"]]
        vv = [_view(r).copy() for r in v["parsed"]]
        import hashlib
        side_body = {hashlib.sha256(probes.smuggled(tok + "d", direct.host_header)).hexdigest(): "SMUGGLE-BODY",
                     hashlib.sha256(probes.smuggled(tok + "v", via.host_header)).hexdigest(): "SMUGGLE-BODY"}
        for x in dv + vv:
            x["body"] = side_body.get(x["body"], x["body"])   # bodies embedding the per-side token/Host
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
