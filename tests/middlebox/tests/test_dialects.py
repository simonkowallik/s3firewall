"""Client dialects and protocol edge cases (harness/corpus.py) x addressing styles x backends.

Each case runs direct and through the middlebox. The test FAILS only when the middlebox changes
the outcome or the bytes (MB-DEFECT / DIVERGENT / wire difference). A backend that rejects or
misreads a dialect is recorded as BACKEND-DEFECT in the results file (a finding) and reported as
xfail, so the backend conformance matrix and the middlebox verdict come from one run.

Styles: MB_STYLES=all for every addressing form (harness/addressing.py), default path + vhost.
"""
import os

import pytest

from harness import addressing, corpus, oracle
from harness.cases import run_case

STYLES = addressing.STYLES if os.environ.get("MB_STYLES") == "all" else \
    [s for s in os.environ.get("MB_STYLES", ",".join(addressing.CORE_STYLES)).split(",") if s]
CASES = corpus.cases()
_SELECT = os.environ.get("MB_CASES")
if _SELECT:
    CASES = [c for c in CASES if any(c.id.startswith(p) for p in _SELECT.split(","))]

pytestmark = [pytest.mark.core]


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("case", CASES, ids=[c.id for c in CASES])
def test_dialect(case, style, backend, s3d, s3v, bucket_factory, tap, wire, findings, request):
    if style in addressing.VHOST_STYLES and "no-vhost" in backend.features:
        pytest.skip(f"{backend.name} has no virtual-hosted addressing (a vhost request would address another bucket)")
    out = run_case(case, backend, s3d, s3v.with_style(style), bucket_factory, tap, wire,
                   findings=lambda d: findings(dict(d, style=style, suite="dialects")))
    text = out.failure_text()
    if text:
        pytest.fail(text, pytrace=False)
    if out.verdict == oracle.BACKEND_DEFECT:
        pytest.xfail(f"backend finding: {backend.name} {style}: direct={out.direct} ({out.direct_note})")
