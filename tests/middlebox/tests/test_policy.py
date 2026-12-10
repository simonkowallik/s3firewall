"""Firewall policy requirements for s3firewall (maintainer decisions, QUESTIONS.md Q3/Q4).

These go beyond transparency: a pure pass-through forwarder (the `null` reference, the mutation
control) does not meet them, so they carry the marker `policy` and the self-test runs exclude
them (`-m "not policy"`). Product and reference middleboxes run them.

  invalid request target   non-ASCII bytes in the request line are invalid HTTP (RFC 9112 3.2,
                           RFC 3986) and no SDK sends them: the middlebox must answer 4xx and the
                           request must not reach the backend
  ambiguous framing        a message the strict origin rejects as ambiguous (CL+TE, obfuscated TE,
                           malformed chunk sizes, ...) must be rejected or normalized by the
                           middlebox: forwarding the ambiguity verbatim fails, smuggling fails
"""
import pytest

from harness import corpus, probes

pytestmark = [pytest.mark.policy]
INVALID_TARGET = corpus.policy_cases()
AMBIGUOUS = [p for p in probes.catalog() if p[1] == probes.AMBIGUOUS]


@pytest.mark.parametrize("style", ["path", "vhost"])
@pytest.mark.parametrize("case", INVALID_TARGET, ids=[c.id for c in INVALID_TARGET])
def test_invalid_request_target_rejected(case, style, backend, s3d, s3v, bucket_factory, tap, findings):
    if "echo" in backend.features:
        pytest.skip("S3 backends only")
    b = bucket_factory("pol")
    ctx = case.setup_fn(s3d, b) if case.setup_fn else {}
    s3 = s3v.with_style(style)
    data = case.request_fn(s3, b, ctx)
    mark = tap.mark()
    from harness import rawhttp
    r = rawhttp.send(s3.ep, data)
    reached = tap.wait_for(mark, backend.tapb, contains=b, timeout=1.5)
    ok = (r.error is None and 400 <= r.status < 500) and not reached
    findings({"kind": "case", "suite": "policy", "case": case.id, "style": style, "backend": backend.name,
              "desc": "invalid request target must be rejected", "direct": "n/a", "via": r.short(),
              "ok_direct": True, "ok_via": ok, "diffs": [] if ok else
              [f"forwarded to the backend ({len(reached)} request(s))" if reached else f"answered {r.short()}"],
              "wire_diffs": [], "verdict": "PASS" if ok else "MB-DEFECT"})
    assert not reached, f"non-ASCII request target forwarded to the backend (client got {r.short()})"
    assert r.error is None and 400 <= r.status < 500, f"expected a 4xx rejection, got {r.short()}"


@pytest.mark.echo
@pytest.mark.parametrize("probe", AMBIGUOUS, ids=[p[0] for p in AMBIGUOUS])
def test_ambiguous_framing_rejected_or_normalized(probe, backend, direct, via, findings):
    import uuid
    tok = uuid.uuid4().hex[:10]
    d = probes.run_probe(direct, direct, probe, tok + "d")
    if not d["rejected_at_origin"]:
        pytest.skip(f"the strict origin itself accepts {probe[0]} (not ambiguous to it): {d['statuses']}")
    v = probes.run_probe(via, direct, probe, tok + "v")
    verbatim = sorted(set(v["rejected_at_origin"]) & set(d["rejected_at_origin"]))
    if v["smuggled"]:
        verdict, why = "MB-DEFECT", f"smuggled request reached the origin: {v['smuggled']}"
    elif verbatim:
        verdict, why = "MB-DEFECT", f"ambiguity forwarded verbatim (origin rejected it: {verbatim})"
    elif v["rejected_at_origin"]:
        verdict, why = "MB-DEFECT", f"forwarded a message the origin rejects: {v['rejected_at_origin']}"
    else:
        rejected = not v["forwarded"]
        verdict, why = "PASS", ("rejected by the middlebox" if rejected else "normalized: origin parsed a valid message")
    findings({"kind": "case", "suite": "policy", "case": probe[0], "style": "probe", "backend": backend.name,
              "desc": probe[2], "direct": f"origin rejected: {d['rejected_at_origin']}",
              "via": ",".join(map(str, v["statuses"])) or "none", "via_note": why,
              "ok_direct": True, "ok_via": verdict == "PASS", "diffs": [] if verdict == "PASS" else [why],
              "wire_diffs": [], "verdict": verdict})
    assert verdict == "PASS", why
