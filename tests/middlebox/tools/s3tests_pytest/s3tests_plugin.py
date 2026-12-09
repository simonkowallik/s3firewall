"""pytest plugin loaded into the ceph/s3-tests run by tools/s3tests.py.

s3-tests' autouse fixture deletes every bucket with the run prefix before
and after each test and re-raises the last cleanup error.  One bucket the
backend refuses to delete (object lock, a leftover multipart upload, a
backend bug) then fails the setup of every later test in that worker, and
hundreds of tests report the same unrelated error.  This plugin makes the
cleanup best-effort: the error is counted, not raised.  It is applied the
same way to the direct and the via run, so the diff stays fair.
"""
import sys

CLEANUP_ERRORS = []


def pytest_configure(config):
    import s3tests.functional as f
    orig = f.nuke_prefixed_buckets

    def tolerant(prefix, client=None):
        try:
            orig(prefix, client=client)
        except Exception as e:  # noqa: BLE001 - cleanup only
            CLEANUP_ERRORS.append(repr(e)[:200])

    f.nuke_prefixed_buckets = tolerant


def pytest_unconfigure(config):
    if CLEANUP_ERRORS:
        print(f"\n[mbtest] {len(CLEANUP_ERRORS)} bucket cleanup errors ignored; first: {CLEANUP_ERRORS[0]}",
              file=sys.stderr)
