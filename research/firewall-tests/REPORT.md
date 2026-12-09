# S3 firewall — security report (CVEs, vulnerabilities, weaknesses)

This file consolidates the CVE and vulnerability/weakness material for the S3-firewall
project. It is kept with the security test suite so that the exploit knowledge, the
re-tests that exercise it, and the backend attack-surface findings sit together, separate
from the design/behaviour report in [`../REPORT.md`](../REPORT.md).

Contents:
- lab-verified CVE reproductions (what actually fired, on which build);
- weaknesses found in the lab;
- the non-S3 admin-surface CVEs;
- the single-request checks that block the most serious recent backend CVEs (the rationale
  behind the firewall's auth/header/payload requirements, by CVE);
- the unsigned-trailer upload mode deep-dive (decision D5).

Runnable re-tests for the reproductions below are in
[`retest-ceph-minio.md`](retest-ceph-minio.md) and automated in
[`test_firewall.py`](test_firewall.py). The backend attack-surface, authentication, payload
and dialect research is in [`findings/`](findings/) (03, 04, 06, 07). Requirement ids (A*,
H*, B*, D1) refer to `../REPORT.md` section 4 and section 6.

> Systems under test: MinIO CE `RELEASE.2025-10-15T17-29-55Z` (frozen upstream), SILO
> `RELEASE.2026-12-07T07-00-00Z` (maintained fork), Ceph RGW Tentacle v20.2.5 (dbstore),
> Garage 2.6.0, SeaweedFS 4.57, RustFS 1.0.7, Versity 1.12.0, CloudServer 9.6.4, s3proxy
> 4.3.0. "Confirmed on MinIO only" = reproduced on the frozen CE build and rejected by SILO
> and the other seven.

## 1. Live CVE reproductions (lab, 2026-12-09)

Each proven by the actual side effect (object read back and byte-compared, copy target vs
source, tag/metadata via read-back), not by a status code alone.

| Shape | Result | Reference |
|---|---|---|
| Unsigned `x-amz-*` header not in SignedHeaders, header auth | **MinIO only** honours it (meta/tag stored); Ceph 20.2.5, SILO and 6 others reject | CVE-2026-54330 class, findings/03 §5d |
| Pre-signed PUT + unsigned `x-amz-copy-source` | **MinIO only** performs the copy (target held source bytes) | CVE-2026-97731, findings/03 §6 |
| `STREAMING-UNSIGNED-PAYLOAD-TRAILER` + credential only in query, no signature | **MinIO only** writes the object | CVE-2026-41145, findings/03 §7 |
| Wrong-secret unsigned trailer; snowball auto-extract | rejected by all 9 (this MinIO is patched for CVE-2025-31489 / 2026-40344) | findings/07 §2.5 |
| Anonymous GET with `response-content-type` on a public-read object | **CloudServer** honours it (attacker `text/html`); Ceph/SeaweedFS ignore it (safe); no CR/LF reflection | CVE-2020-1760 class, findings/07 §2.1 |

The three MinIO signature bypasses are distinct code paths, as the research stated: this
build is vulnerable to CVE-2026-41145 but patched against its two siblings.

## 2. Weaknesses found in the lab

- **Ceph RGW 20.2.5 (dbstore) ranged GET returns wrong bytes**: a 206 with correct headers
  but a body from an aligned offset, running past Content-Length; `bytes=10-19` returned
  bytes 0–9, and multipart downloads decode corrupt while clients exit 0. Likely specific to
  the experimental dbstore backend — flagged for retest on a production RADOS backend, not
  relied on.
- **RGW Expect-desync**: after an early 403/404 it kept the connection open and then executed
  the 119 requests embedded in the unread body — a concrete request-smuggling vector for the
  firewall to prevent (one connection per in-flight body; do not reuse after early final
  response).
- **Robustness bugs**: Garage stores NUL bytes and >1024-byte keys and accepts 1001
  DeleteObjects keys; Versity returns HTTP 500 on a NUL byte or a trailing-dot Host; RustFS
  stores empty CDATA with a parser/store mismatch.
- **Multi-range GET**: no backend returns `multipart/byteranges`; 7 send the whole object,
  RGW serves the first range, RustFS returns 400 — so a single-range-only firewall rule is
  safe.

## 3. Non-S3 admin-surface CVEs

Vendors expose admin, identity (STS/IAM), metrics and health endpoints on the S3 port. These
are not S3 operations and must be identified and blocked (or separately gated) before S3
classification; default is block. Several of the worst backend CVEs sit here:

- MinIO: CVE-2023-28432 (bootstrap disclosure), CVE-2024-55949 (IAM import).
- Ceph: CVE-2024-48916 and CVE-2026-39944 (STS).

Detail in `../findings/06` section 2.25 and `findings/07` sections 2.5 and 2.8. The non-S3
surface observed live in the lab (STS on `POST /`, MinIO/RustFS admin APIs, unauthenticated
health/metrics, Garage answering `PATCH`/`POST /` as ListBuckets) is in `../REPORT.md`
section 2b.3.

## 4. Single-request checks that block recent backend CVEs

These are the CVE-specific reasons behind the firewall's structural requirements. The
requirement ids are in `../REPORT.md` section 4.

- **Every `x-amz-*` header present must be listed in `SignedHeaders`** (requirement near H1;
  enforced structurally) — Ceph CVE-2026-54330, MinIO CVE-2026-97731 and CVE-2026-122267.
- **`x-amz-content-sha256: STREAMING-UNSIGNED-PAYLOAD-TRAILER` must be blockable** — MinIO
  CVE-2025-31489, CVE-2026-40344, CVE-2026-41145; blocking it at the load balancer is the
  vendor workaround. See section 6.
- **POST form uploads: policy bucket, form bucket and URL bucket must agree** (B6) — MinIO
  CVE-2023-28434, Ceph CVE-2023-43040.
- **An unknown key must be a hard reject and an empty secret must never verify** (section 4.6,
  only if D1 selects signature verification) — CVE-2026-88018, CVE-2026-79787.

Priorities in the requirements follow `findings/07` (P1 blocks a known CVE class or a
direct data-loss/disclosure path).

## 5. Backend trust note

StorageGRID documents that it does not validate chunk signatures or
`x-amz-decoded-content-length`. Community MinIO is archived upstream (no fixes for the 2026
advisories). For such backends the firewall rule is the only mitigation — the backend cannot
be trusted to verify what clients sign.

## 6. The unsigned-trailer upload mode (decision D5)

**What it is.** Every SigV4 request carries `x-amz-content-sha256`, which states how the body
is protected. In the mode `STREAMING-UNSIGNED-PAYLOAD-TRAILER` the body is sent in
`aws-chunked` framing and ends with a checksum (e.g. CRC32) in a trailer. The signature
covers the headers, but not the body and not the checksum. Integrity rests on TLS plus the
checksum, which anyone can recompute.

**Who uses it.** Since January 2025 the AWS SDKs (boto3 1.36, AWS CLI 2.23, Java 2.30, Go S3
1.73, JS 3.729) use it by default for streamed uploads over HTTPS. Clients of the
S3-compatible ecosystem built on these SDKs therefore send it unless configured with
`WHEN_REQUIRED` checksum calculation. Several backends reject it (ONTAP S3, older Ceph,
StorageGRID before 11.9) — those deployments have already configured their clients to avoid
it.

**Why it matters.** MinIO's handling of this mode has had three signature-bypass
vulnerabilities, all allowing writes without knowing the secret key:

| CVE | Request shape | Blocked without blocking the mode? |
|---|---|---|
| CVE-2026-41145 | Credential only in the query string, no `Authorization` header | Yes: A1/A2 reject an incomplete pre-signed parameter set and streaming modes on query auth |
| CVE-2026-40344 | Combined with header `x-amz-meta-snowball-auto-extract` | Yes: H4 rejects that header |
| CVE-2025-31489 | Normal header auth; the signature is not actually validated | Only by verifying the signature at the firewall (D1 mode b/c) or by blocking the mode |

The upstream advisories state that the fixes for the 2026 issues ship only in MinIO's
commercial AIStor; the archived community edition stays affected.

**Options.**

| Option | Effect |
|---|---|
| Always allow | Compatible with all current clients. Unpatched MinIO backends stay exposed to CVE-2025-31489. |
| Always block | Mitigates all three. Default-configured current AWS-SDK-based clients fail on streamed uploads until reconfigured to `WHEN_REQUIRED`. |
| Per backend profile (recommended) | Block only for backends known to be affected and only while the firewall is not verifying signatures; allow otherwise. A1, A2 and H4 still apply everywhere. |

**Recommendation.** Make it a backend-profile setting, defaulting to "allow" for backends not
known to be affected and to "block" for community MinIO when the firewall runs in structural
mode (a). In verify modes (b) and (c) the firewall checks the signature itself, so the mode
can be allowed. The requirement that remains in every mode: the firewall must parse the
`aws-chunked` framing correctly (decoded length, trailer names), otherwise it breaks current
clients.
