# S3 lab — exploratory test harness

A byte-exact raw-HTTP harness for driving S3-compatible backends, with the exploratory
matrices (t1–t8) that mapped out dispatch, auth, keys/XML, payload modes and the non-S3
surface across nine backends. Everything here uses only the Python 3.8+ standard library
except the optional `boto3` extra (used by the t5 client-capture tests).

> **The security-relevant firewall-verification suite lives in its own isolated folder,
> [`../../research/firewall-tests/`](../../research/firewall-tests/).** It is self-contained (its own vendored
> `s3lab.py`, pytest only) and does not depend on anything here. Use it to verify a firewall
> implementation. This `lab/` folder is the exploratory harness those findings came from.

## Layout

| Path | What |
|---|---|
| `s3lab.py` | the harness: independent SigV4 signer, raw-socket request builder (`req`, `raw`, `presign_query`, `sign_headers`, `aws_chunked_unsigned`), backend table and credentials |
| `s3lab.config.example.json` | copy to `s3lab.config.json` to retarget backends/credentials |
| `t1_dispatch.py` | operation dispatch / fall-through (unknown sub-resource → destructive op) |
| `t3_keys_xml.py` | key normalisation and XML-parser differentials (Ceph entity expansion) |
| `t5_part2.py`, `t5_proxy.py`, `t5_part1.py` | payload/wire modes and real-client capture (signed-chunk cases: P7b, P14) |
| `t6_nons3.py` | non-S3 surface on the S3 port (admin/STS/health) |
| `t8_catalog.py` | all 119 S3 operations × every backend |
| `results/` | raw `*.jsonl` + `*-summary.md` from the original lab run (2026-12-09) |
| `setup/` | `docker-compose.yml`, `setup_backends.sh`, backend config files |

The findings these tests verify are documented, one re-test per finding, in
[`../../research/firewall-tests/retest-ceph-minio.md`](../../research/firewall-tests/retest-ceph-minio.md).

## Configure the target

Precedence: built-in defaults < `s3lab.config.json` < environment variables.

- **Bare backends on loopback** (as the lab ran): `cp s3lab.config.example.json s3lab.config.json`.
- **One remote backend or a firewall listener**, no file needed:
  ```
  export S3LAB_TARGET=fw.example.com:443:us-east-1     # becomes backend "target"
  export S3LAB_ADMIN=AKID:secret                        # creds the firewall/backend accepts
  ```
  The scripted tests below read this table, so overriding it retargets them too.

## Run the scripted tests (full matrices)

Each writes JSONL to `results/`:
```
python3 t1_dispatch.py results/t1.jsonl              # all backends, or pass names
python3 t6_nons3.py ceph-rgw minio
python3 t8_catalog.py
```
`t3`/`t5` are run the same way; see their module docstrings. The auth-strictness test (`t2_auth.py`) and its
results now live in the security module `../../research/firewall-tests/` (with its vendored harness); run it from there.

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
