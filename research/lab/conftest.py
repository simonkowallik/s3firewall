"""pytest bootstrap for the S3-firewall verification suite.

Adds this directory to sys.path so `import s3lab` works no matter where pytest is
invoked from, and prints the resolved mode/target in the run header.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def pytest_report_header(config):
    import s3lab
    mode = os.environ.get("S3LAB_MODE", "enforce")
    tgt = "target" if "target" in s3lab.BACKENDS else "(native backend per test)"
    return [
        f"s3firewall: mode={mode}  endpoint={tgt}",
        "  enforce = assert the firewall blocks each dangerous request (point at the firewall listener)",
        "  observe = characterize a bare backend; findings are reported as skips, never failures",
        f"  backends known: {', '.join(sorted(s3lab.BACKENDS))}",
    ]
