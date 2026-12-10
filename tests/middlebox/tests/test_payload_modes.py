"""Body framing / payload modes (harness/corpus_payload.py) x addressing styles x backends.

Same verdict rules as test_dialects: middlebox differences fail; backend non-support is recorded.
"""
import os

import pytest

from harness import addressing, corpus_payload, oracle
from harness.cases import run_case

STYLES = addressing.STYLES if os.environ.get("MB_STYLES") == "all" else \
    [s for s in os.environ.get("MB_STYLES", ",".join(addressing.CORE_STYLES)).split(",") if s]
CASES = corpus_payload.cases()

pytestmark = [pytest.mark.core, pytest.mark.smoke]


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("case", CASES, ids=[c.id for c in CASES])
def test_payload(case, style, backend, s3d, s3v, bucket_factory, tap, wire, findings):
    if style.startswith("vhost") and "no-vhost" in backend.features:
        pytest.skip(f"{backend.name} has no virtual-hosted addressing")
    out = run_case(case, backend, s3d, s3v.with_style(style), bucket_factory, tap, wire,
                   findings=lambda d: findings(dict(d, style=style, suite="payload")))
    text = out.failure_text()
    if text:
        pytest.fail(text, pytrace=False)
    if out.verdict == oracle.BACKEND_DEFECT:
        pytest.xfail(f"backend finding: {backend.name} {style}: direct={out.direct} ({out.direct_note})")
