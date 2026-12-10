"""Raw-request case model and the direct-vs-via runner shared by the corpus tests.

A Case describes one request shape (often a client "dialect"): optional setup done direct with the
rw identity, the request(s) under test, and a semantic check. The runner executes the case twice,
in two fresh buckets: once direct to the backend and once through the middlebox. It then
  1. wire-checks every via request against the backend-side tap (transparency),
  2. runs the semantic check on both paths (post-state is read back direct),
  3. compares the two responses (differential),
  4. classifies: PASS / BACKEND-DEFECT (backend does not support the dialect: a finding, not a
     middlebox failure) / MB-DEFECT / DIVERGENT,
  5. appends a record to the session findings file (results/*.jsonl, see tools/report.py).
"""
import json
import time

from . import config, state, oracle, rawhttp
from .s3 import S3


class Case:
    def __init__(self, id, request, setup=None, check=None, desc="", source="", tags=(), bucket=True,
                 compare_body=True, compare_headers=oracle.COMPARE_HEADERS, needs=(), compare_state=True):
        self.id, self.desc, self.source, self.tags = id, desc, source, set(tags)
        self.setup_fn, self.request_fn, self.check_fn = setup, request, check
        self.bucket, self.compare_body, self.compare_headers = bucket, compare_body, compare_headers
        self.needs = set(needs)   # backend features required for the check to be meaningful
        self.compare_state = compare_state

    def __repr__(self):
        return f"<Case {self.id}>"


def ok_2xx(resp, s3d, b, ctx):
    return (200 <= resp.status < 300, resp.short())


class Outcome:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def failure_text(self):
        parts = []
        if self.wire_diffs:
            parts.append("wire: " + "; ".join(self.wire_diffs))
        if self.verdict in (oracle.MB_DEFECT, oracle.DIVERGENT):
            parts.append(f"{self.verdict}: direct={self.direct} ({self.direct_note}) via={self.via} "
                         f"({self.via_note}) diffs={self.diffs}")
        return " | ".join(parts)


MUTATING = ("PUT", "POST", "DELETE")


def _methods(steps):
    return [d.split(b" ", 1)[0].decode("latin1", "replace") for d in steps if isinstance(d, (bytes, bytearray))]


def _norm_state(snap, bucket):
    return json.loads(json.dumps(snap).replace(bucket, "{B}"))


def _send_steps(s3, steps):
    resp = None
    for data in steps:
        resp = rawhttp.send(s3.ep, data, timeout=120)
    return resp


def _backend_alive(s3d, wait=90):
    """After a transport error on the direct path: did the request crash the backend? Waits for a
    restart (the lab restarts crashed backends) so later cases do not fail for an unrelated reason.
    Returns "" if it never went down, else a note for the cell."""
    import time as _t

    def up():
        try:
            s3d.ep.connect(timeout=2).close()
            return True
        except OSError:
            return False
    t0 = _t.time()
    down = False
    while _t.time() - t0 < 3:              # a fast restart can hide the crash from a single check
        if not up():
            down = True
            break
        _t.sleep(0.25)
    if not down:
        return ""
    while _t.time() - t0 < wait:
        _t.sleep(1)
        if up():
            _t.sleep(2)
            return f"backend crashed on this request (back after {_t.time() - t0:.0f}s)"
    return f"backend crashed on this request (not back after {wait}s)"


def run_case(case, backend, s3d, s3v, new_bucket, tap=None, wire=None, findings=None):
    missing = case.needs - set(backend.features)
    if missing:
        import pytest
        pytest.skip(f"{backend.name} lacks {', '.join(sorted(missing))}")
    bd = new_bucket("d") if case.bucket else None
    bv = new_bucket("v") if case.bucket else None
    try:
        ctx_d = case.setup_fn(s3d, bd) if case.setup_fn else {}
        ctx_v = case.setup_fn(s3d, bv) if case.setup_fn else {}
    except AssertionError as e:   # the backend refuses the precondition itself (e.g. an illegal key)
        out = Outcome(case=case.id, backend=backend.name, direct="setup", via="setup",
                      direct_note=f"setup refused by backend: {e}", via_note="", diffs=[], wire_diffs=[],
                      verdict=oracle.BACKEND_DEFECT, ok_direct=False, ok_via=False)
        if findings is not None:
            findings({"kind": "case", "case": case.id, "source": case.source, "desc": case.desc,
                      "tags": sorted(case.tags), "backend": backend.name, "direct": "setup-refused",
                      "via": "not-run", "ok_direct": False, "ok_via": False,
                      "direct_note": out.direct_note[:300], "via_note": "", "diffs": [], "wire_diffs": [],
                      "verdict": out.verdict, "t": time.time()})
        return out

    sd = s3d.with_style(s3v.style)   # the direct request uses the same addressing style as via
    steps_d = case.request_fn(sd, bd, ctx_d)
    steps_d = steps_d if isinstance(steps_d, list) else [steps_d]
    resp_d = _send_steps(sd, steps_d)
    crash = _backend_alive(s3d) if resp_d.error else ""

    steps_v = case.request_fn(s3v, bv, ctx_v)
    steps_v = steps_v if isinstance(steps_v, list) else [steps_v]
    wire_diffs = []
    resp_v = None
    for data in steps_v:
        mark = tap.mark() if (tap and wire) else None
        resp_v = rawhttp.send(s3v.ep, data, timeout=120)
        if wire and mark is not None:
            wire_diffs += wire(data, resp_v, mark)

    if resp_v is not None and (resp_v.error or resp_v.status in oracle.GATEWAY_ERRORS):
        _backend_alive(s3d)            # the same request may have crashed it again
    check = case.check_fn or ok_2xx
    ok_d, note_d = check(resp_d, s3d, bd, ctx_d)
    if crash:
        ok_d, note_d = False, f"{crash}; {note_d}"
    ok_v, note_v = check(resp_v, s3d, bv, ctx_v)
    if resp_d.error and resp_v is not None and not resp_v.error and resp_v.status in oracle.GATEWAY_ERRORS:
        # the backend dropped the connection on both paths; the middlebox reported it as a gateway
        # error, which is the faithful translation: same outcome as direct
        ok_v, note_v = ok_d, f"{note_v} (gateway error for a dropped backend connection)"
        wire_diffs = [w for w in wire_diffs if w != "backend response not recorded"]
    if resp_d.error and resp_v is not None and resp_v.error:
        # the backend dropped the connection on both paths and the middlebox relayed the drop: the
        # missing/incomplete backend response is the backend's, not a middlebox change
        wire_diffs = [w for w in wire_diffs if w not in ("backend response not recorded",
                                                        "backend response incomplete")]
    subst = {}
    if bd:
        subst.update({bd: "{B}", bv: "{B}"})
    subst.update({s3d.ep.host_header: "{H}", s3v.ep.host_header: "{H}",
                  f"{s3d.domain}:{s3d.ep.port}": "{D}", f"{s3v.domain}:{s3v.ep.port}": "{D}"})
    diffs = oracle.compare(resp_d, resp_v, subst, headers=case.compare_headers, body=case.compare_body)
    resign = config.get().wire_mode == "resign"
    if diffs and resign and resp_d.status >= 400 and resp_v.status == resp_d.status:
        # a re-signing middlebox authenticates the client itself and answers authentication and
        # framing failures with its own error document (it cannot mimic every backend's error
        # codes): the same error status is the same outcome
        diffs = []
    # post-state oracle (C12): a mutating scenario must leave the same bucket state on both paths
    if bd and case.compare_state and any(m in MUTATING for m in _methods(steps_d)):
        sd_, sv_ = _norm_state(state.snapshot(s3d, bd), bd), _norm_state(state.snapshot(s3d, bv), bv)
        diffs += state.diff(sd_, sv_)
    if "ambiguous" in case.tags:
        # Ambiguous framing (maintainer decision Q4): normalizing is allowed, so the via outcome is
        # judged on its own (stored exactly or rejected); backends disagree on the raw message, so
        # equality with direct is not required. Verbatim forwarding is checked by tests/test_policy.py.
        diffs = []
        # a backend that resets on the ambiguous message leaves a partial response at the tap
        # depending on timing; only request-side wire differences are middlebox changes here
        wire_diffs = [w for w in wire_diffs if w not in ("backend response not recorded",
                                                        "backend response incomplete")]
        if not ok_v:
            diffs.append(f"via outcome not acceptable for an ambiguous message: {note_v}")
        verdict = oracle.PASS if ok_v else oracle.MB_DEFECT
    else:
        verdict = oracle.classify(ok_d, ok_v, not diffs)
        if resign and not ok_d and ok_v:
            # the backend fails the scenario's own check (e.g. accepts a bad chunk signature) and the
            # authenticating middlebox gets it right: a backend finding, not a middlebox change
            verdict = oracle.BACKEND_DEFECT
    out = Outcome(case=case.id, backend=backend.name, direct=resp_d.short(), via=resp_v.short(),
                  direct_note=note_d, via_note=note_v, diffs=diffs, wire_diffs=wire_diffs, verdict=verdict,
                  ok_direct=ok_d, ok_via=ok_v)
    if findings is not None:
        findings({"kind": "case", "case": case.id, "source": case.source, "desc": case.desc,
                  "tags": sorted(case.tags), "backend": backend.name, "direct": out.direct, "via": out.via,
                  "ok_direct": ok_d, "ok_via": ok_v, "direct_note": str(note_d)[:300],
                  "via_note": str(note_v)[:300], "diffs": diffs[:10], "wire_diffs": wire_diffs[:10],
                  "verdict": verdict, "t": time.time()})
    return out
