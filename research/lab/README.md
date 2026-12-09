# S3 firewall lab & re-test harness

A byte-exact raw-HTTP harness for S3-compatible backends, plus a pytest suite that
re-tests the Ceph RGW and MinIO findings so you can **verify a firewall implementation**
in any environment. Everything here uses only the Python 3.8+ standard library except the
optional `pytest`/`boto3` extras.

## Layout

| Path | What |
|---|---|
| `s3lab.py` | the harness: independent SigV4 signer, raw-socket request builder (`req`, `raw`, `presign_query`, `sign_headers`, `aws_chunked_unsigned`), backend table and credentials |
| `s3lab.config.example.json` | copy to `s3lab.config.json` to retarget backends/credentials |
| `test_firewall.py` + `conftest.py` | **the firewall-verification suite** (pytest) |
| `t1_dispatch.py` | operation dispatch / fall-through (unknown sub-resource → destructive op) |
| `t2_auth.py` | auth strictness: unsigned headers, presign abuses, SigV2, scope checks (the MinIO CVEs live here) |
| `t3_keys_xml.py` | key normalisation and XML-parser differentials (Ceph entity expansion) |
| `t5_part2.py`, `t5_proxy.py`, `t5_part1.py` | payload/wire modes and real-client capture (signed-chunk cases: P7b, P14) |
| `t6_nons3.py` | non-S3 surface on the S3 port (admin/STS/health) |
| `t8_catalog.py` | all 119 S3 operations × every backend |
| `results/` | raw `*.jsonl` + `*-summary.md` from the original lab run (2026-12-09) |
| `setup/` | `docker-compose.yml`, `setup_backends.sh`, backend config files |

The findings these tests verify are documented, one re-test per finding, in
[`../retest-ceph-minio.md`](../retest-ceph-minio.md).

## Configure the target

Precedence: built-in defaults < `s3lab.config.json` < environment variables.

- **Bare backends on loopback** (as the lab ran): `cp s3lab.config.example.json s3lab.config.json`.
- **One remote backend or a firewall listener**, no file needed:
  ```
  export S3LAB_TARGET=fw.example.com:443:us-east-1     # becomes backend "target"
  export S3LAB_ADMIN=AKID:secret                        # creds the firewall/backend accepts
  ```
  When a backend named `target` exists, the pytest suite sends **every** case to it.

## Run the firewall-verification suite

```
pip install -r requirements.txt
```

- **Characterize a bare backend** (no firewall) — findings print as skips, never failures:
  ```
  S3LAB_MODE=observe pytest -rs
  ```
- **Verify the firewall** — point `target` at the firewall and assert it blocks each
  dangerous request (a side effect getting through = test failure):
  ```
  S3LAB_TARGET=fw.example.com:443:us-east-1 S3LAB_MODE=enforce pytest
  ```

`enforce` is the default. With nothing in front, enforce **fails every case by design** —
that failing list is exactly the backlog the firewall must clear.

## Run the scripted tests (full matrices)

Each writes JSONL to `results/`:
```
python3 t1_dispatch.py results/t1.jsonl              # all backends, or pass names
python3 t6_nons3.py ceph-rgw minio
python3 t8_catalog.py
```
`t2`/`t3`/`t5` are run the same way; see their module docstrings.

## Stand up the backends

```
cd setup
./setup_backends.sh            # docker compose up the image-pullable backends + seed users
./setup_backends.sh binaries   # download + run MinIO CE and versitygw
```
See `setup/docker-compose.yml` for the per-backend images/commands (transcribed from the
invocations this lab verified) and `setup_backends.sh` for seeding and the binary-only
backends. Version-sensitive steps (Garage layout/key import) are marked in the script.

## Lab hygiene (when sharing a backend)

Tests use unique, prefixed bucket names per run and never stop or reconfigure a backend.
Keep that convention if you point several runs at one shared backend.
