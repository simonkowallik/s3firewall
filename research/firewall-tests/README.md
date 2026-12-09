# Firewall-verification tests (security)

The security module for the S3-firewall project: the CVE/vulnerability documentation, the
backend attack-surface research, and the re-tests that verify a firewall against them —
isolated from the exploratory lab. The tests point at a firewall listener and assert the
firewall blocks each dangerous request, or point at a bare backend and characterize it.

This folder is **self-contained**: it carries its own vendored copy of the harness
(`s3lab.py`) and depends only on the Python standard library plus `pytest`. It does not
import or run the exploratory lab scripts that remain in `../../tests/lab/` (t1, t3, t5, t6, t8).

## Contents

| File | What |
|---|---|
| `REPORT.md` | security report: lab-verified CVE reproductions, weaknesses, admin-surface CVEs, the single-request CVE checks, the unsigned-trailer deep-dive |
| `retest-ceph-minio.md` | per-finding re-test catalogue (request, observed effect, firewall requirement, how to re-run) |
| `findings/03,04,07` | the authentication, payload and attack-surface research (moved here from `../findings/`) |
| `test_firewall.py` | the pytest suite (MinIO CVEs, Ceph auth/transport/XML, fall-through, unsigned-payload) |
| `t2_auth.py` | the exploratory auth-strictness matrix (21 cases × 9 backends); run `python3 t2_auth.py results/t2.jsonl`. Uses the vendored `s3lab.py` |
| `results/t2.jsonl`, `results/t2-summary.md` | raw results and summary of the auth-strictness run |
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
finding on a different build. Stand up loopback backends with `../../tests/lab/setup` if needed.

```
S3LAB_TARGET=127.0.0.1:9000:us-east-1 S3LAB_MODE=observe pytest   # e.g. a bare MinIO
```

When a backend named `target` is configured (env or `s3lab.config.json`), **every** test is
sent to it. Without a `target`, MinIO cases hit `minio` and Ceph cases hit `ceph-rgw` using
the defaults in `s3lab.py`.

## Scope

Transport/chunk-signing cases that need the signed-chunk machinery (final-chunk signature
P7b; the full 119-request Expect/body-smuggling P14) are driven by `../../tests/lab/t5_part2.py`; a
lightweight smuggling probe is included here. See `retest-ceph-minio.md` for the full
per-finding catalogue and which script covers each.

> Vendored harness: `s3lab.py` here is a copy of `../../tests/lab/s3lab.py`. Keep the two in sync if
> you change either.
