# Firewall-verification tests (security)

The security-relevant re-tests for the **Ceph RGW** and **MinIO** findings, isolated as a
self-contained suite. Point it at a firewall listener and it asserts the firewall blocks
each dangerous request; point it at a bare backend and it characterizes what that backend
does. The findings each test encodes are documented in
[`../retest-ceph-minio.md`](../retest-ceph-minio.md).

This folder is **self-contained**: it carries its own vendored copy of the harness
(`s3lab.py`) and depends only on the Python standard library plus `pytest`. It does not
import or run any of the exploratory lab scripts in `../lab/` (t1–t8).

## Contents

| File | What |
|---|---|
| `test_firewall.py` | the pytest suite (MinIO CVEs, Ceph auth/transport/XML, fall-through, unsigned-payload) |
| `conftest.py` | puts this folder on `sys.path` and prints the resolved mode/target |
| `s3lab.py` | vendored harness: independent SigV4 signer + raw-socket request builder |
| `s3lab.config.example.json` | copy to `s3lab.config.json` to choose the target |
| `requirements.txt` | `pytest` (nothing else) |

## Install

```
pip install -r requirements.txt
```

## Verify a firewall (enforce mode — the point of this suite)

Point `target` at the firewall's listener and assert it neutralizes every dangerous
request. A side effect getting through (object overwritten, bucket deleted, unsigned write
stored, cross-object copy, smuggled request executed, …) is a **test failure**.

```
S3LAB_TARGET=fw.example.com:443:us-east-1 \
S3LAB_ADMIN=<akid-the-firewall-accepts>:<secret> \
S3LAB_MODE=enforce \
pytest
```

`enforce` is the default mode. Run against a backend with no firewall in front and the
suite fails every case by design — that failing list is the backlog the firewall must clear.

## Characterize a bare backend (observe mode)

Reports each finding as a skip (`REPRODUCED …` / `not reproduced …`), never a failure —
useful to confirm a backend version is vulnerable before/after patching, or to re-verify a
finding on a different build. Stand up loopback backends with `../lab/setup` if needed.

```
S3LAB_TARGET=127.0.0.1:9000:us-east-1 S3LAB_MODE=observe pytest   # e.g. a bare MinIO
```

When a backend named `target` is configured (env or `s3lab.config.json`), **every** test is
sent to it. Without a `target`, MinIO cases hit `minio` and Ceph cases hit `ceph-rgw` using
the defaults in `s3lab.py`.

## Scope

Transport/chunk-signing cases that need the signed-chunk machinery (final-chunk signature
P7b; the full 119-request Expect/body-smuggling P14) are driven by `../lab/t5_part2.py`; a
lightweight smuggling probe is included here. See `../retest-ceph-minio.md` for the full
per-finding catalogue and which script covers each.

> Vendored harness: `s3lab.py` here is a copy of `../lab/s3lab.py`. Keep the two in sync if
> you change either.
