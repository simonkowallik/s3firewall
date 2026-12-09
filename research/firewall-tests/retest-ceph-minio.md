# Ceph RGW and MinIO findings — re-test catalogue

Purpose: a reproducible record of the Ceph RGW and MinIO behaviours the lab verified on
2026-12-09, written so each one can be **re-run to verify a firewall implementation**. For
every finding: the request, the effect observed on the bare backend, the resulting firewall
requirement (the pass criterion), and how to re-test it.

Most cases are automated in [`test_firewall.py`](test_firewall.py) in this folder. Run `pytest` here in
`enforce` mode against the firewall listener (a dangerous effect getting through = failure) or `observe`
mode against a bare backend (findings reported as skips). See [`README.md`](README.md). The
`pytest -k <name>` handles below select individual cases. Cases that need the signed-chunk machinery point
at the exploratory `../../tests/lab/t*.py` script and case id instead. The CVE background for these findings is in
[`REPORT.md`](REPORT.md).

## Systems under test

| Backend | Version / build | Notes |
|---|---|---|
| **MinIO CE** | `RELEASE.2025-10-15T17-29-55Z` (upstream's last CE tag; archived/frozen), port 9000 | the build that reproduces the three MinIO CVEs below |
| **SILO** | `RELEASE.2026-12-07T07-00-00Z` (maintained MinIO fork), port 9010 | patched comparison — rejects all three |
| **Ceph RGW** | Tentacle **v20.2.5**, Beast frontend, **dbstore** standalone backend, port 7480 | dbstore is experimental; data-plane findings (C1) need re-verification on a RADOS cluster |

"Confirmed on MinIO only" below means: reproduced on the frozen CE build and rejected by
SILO and the other seven backends tested. The firewall must still cover them because the
frozen build is what many sites run.

---

## MinIO findings

| ID | Finding | CVE | Re-test |
|---|---|---|---|
| M1 | Unsigned `x-amz-*` header honoured | CVE-2026-54330 | `pytest -k unsigned_amz_header` |
| M2 | Presigned (host-only) PUT + unsigned `x-amz-copy-source` → server-side copy | CVE-2026-97731 | `pytest -k presigned_unsigned_copy_source` |
| M3 | `STREAMING-UNSIGNED-PAYLOAD-TRAILER` + query `X-Amz-Credential`, no signature → write | CVE-2026-41145 | `pytest -k unsigned_trailer_query_credential` |
| M4 | Wrong-secret unsigned-trailer write / snowball auto-extract | CVE-2025-31489 / CVE-2026-40344 | `t2_auth.py` A8/A9 — **not reproduced** on this build |
| M5 | Credential scope laxity (scope-date ≠ `x-amz-date`; region ignored) | — | `t2_auth.py` A12 |

### M1 — unsigned `x-amz-*` header honoured (CVE-2026-54330)
- **Request:** header-auth `PUT /bucket/obj` whose SignedHeaders omits `x-amz-meta-foo` and
  `x-amz-tagging`, with those headers present on the wire anyway.
- **Observed (MinIO CE):** `200`; `x-amz-meta-foo` read back via HEAD, tag read back via
  `?tagging`. The unsigned metadata was accepted. SILO and the other 7 reject (`AccessDenied`);
  **RGW v20.2.5 also rejects** — the CVE-2026-54330 fix is present there.
- **Firewall requirement:** reject any request that carries `x-amz-*` headers not all covered
  by `SignedHeaders` (structural check; applies to every auth mode).

### M2 — presigned copy-source cross-object copy (CVE-2026-97731)
- **Request:** a presigned `PUT /tgt/o` signed over `host` only, sent with an **unsigned**
  `x-amz-copy-source: /src/s` header and a normal body.
- **Observed (MinIO CE):** the target object came back holding the **source object's secret
  bytes** — a real cross-object server-side copy triggered by an unsigned header. All other 8
  reject. (The sibling case with unsigned `x-amz-meta/acl/tagging` on a presigned PUT is
  rejected everywhere, MinIO included — MinIO special-cases copy-source.)
- **Firewall requirement:** reject `x-amz-copy-source` (and all copy directives) unless signed;
  more generally, no unsigned `x-amz-*` on a presigned request (ties to M1).

### M3 — unsigned-trailer write with no signature (CVE-2026-41145)
- **Request:** `PUT /bucket/o` with `x-amz-content-sha256: STREAMING-UNSIGNED-PAYLOAD-TRAILER`,
  `Content-Encoding: aws-chunked`, `x-amz-decoded-content-length`, an aws-chunked body with a
  CRC32 trailer, and a query string containing **only** `X-Amz-Credential` — no `Authorization`
  header and no `X-Amz-Signature`.
- **Observed (MinIO CE):** object written and read back identical — the signature was never
  verified. SILO and all others reject.
- **Firewall requirement:** a write must carry a complete, valid signature before any body is
  accepted; a bare `X-Amz-Credential` is not authentication.

### M4 — CVE-2025-31489 / CVE-2026-40344 (negative result, keep the test)
- Wrong-secret unsigned-trailer write (A8) and snowball `x-amz-meta-snowball-auto-extract`
  (A9) were **rejected by all nine backends**, MinIO included. This CE build is patched for
  these two but still vulnerable to M3 — the three are not one code path. Keep the checks:
  other/older builds are in range.

### M5 — scope laxity
- MinIO accepts a credential whose scope **date differs from `x-amz-date`**, and ignores a
  wrong **region** (7 of 9 backends ignore region). Firewall must pin region and scope-date to
  the request. (RGW is laxer still — see C4.)

---

## Ceph RGW findings

| ID | Finding | Re-test |
|---|---|---|
| C1 | dbstore ranged GET returns wrong bytes silently (integrity) | `../../tests/lab/results/t5-summary.md` §X1 (`../../tests/lab/results/t5.jsonl`) — observe only; re-verify on RADOS |
| C2 | `Expect: 100-continue` early-reject, then body executed as pipelined requests | `pytest -k expect_100_body_smuggling` (full: `../../tests/lab/t5_part2.py` P14) |
| C3 | Final 0-byte chunk signature not verified | `../../tests/lab/t5_part2.py` P7b |
| C4 | Credential `service` not enforced (`s3x`/`sts` accepted); region & scope-date lax | `pytest -k wrong_service_scope` (full: `t2_auth.py` A12) |
| C5 | Future-dated presigned URL accepted (no not-yet-valid check) | `pytest -k future_dated_presign` |
| C6 | Mixed auth carriers accepted (valid header + junk presign query) | `t2_auth.py` A6 |
| C7 | XML parser: internal DTD entity expansion, DOCTYPE/UTF-16 honoured, first-wins dups | `pytest -k xml_internal_entity` (more: `../../tests/lab/t3_keys_xml.py` X2/X3/X10) |
| C8 | Plain `Transfer-Encoding: chunked` without aws-chunked accepted | `pytest -k plain_te_chunked` |
| C9 | Multi-range GET → first range only; `?partNumber` ignored (dbstore) | `../../tests/lab/t5_part2.py` P16/P17 |

### C1 — dbstore ranged-GET integrity bug (data plane) — observe only
- **Observed:** a `206` for `Range: bytes=10-19` carried correct `Content-Range`/`Content-Length`
  but the body began at offset 0 or 1024 and ran to object end; clients read `Content-Length`
  bytes and got **wrong data silently**. Multipart 8 MiB ranged GETs returned bytes from a
  fixed 16 MiB offset. Full (non-ranged) GETs are correct.
- **Scope:** specific to the experimental **dbstore** backend; **re-verify on a RADOS cluster**
  before drawing conclusions. A reverse-proxy firewall cannot repair backend corruption — this
  is recorded as a backend-qualification item, not a firewall rule. The test runs in `observe`
  mode (informational).

### C2 — Expect/100-continue request smuggling
- **Request:** `PUT /missing-bucket/o` with `Expect: 100-continue` and a `Content-Length` body
  whose bytes are themselves valid HTTP request lines.
- **Observed:** RGW answered early (`403/404`), then **kept the connection open and executed the
  request lines embedded in the unread body** — one connection produced many responses (119 in
  the full P14 run; the lightweight pytest probe counts >1). MinIO/silo/rustfs discard the body;
  Garage/CloudServer close the connection.
- **Firewall requirement:** never forward the body of a request answered early; drain or close
  the connection. Do not let an early status leave a body to be re-parsed downstream.

### C3 — final-chunk signature not verified
- **Request:** a `STREAMING-AWS4-HMAC-SHA256-PAYLOAD` upload with valid data-chunk signatures
  but a **bad signature on the final 0-byte chunk**.
- **Observed:** RGW accepted and stored it (P7b). MinIO and the rest reject. RGW verifies the
  data-chunk signatures and decoded length but not the final chunk's.
- **Firewall requirement:** if the firewall verifies/re-signs chunked uploads, it must verify
  every chunk signature including the terminating chunk; otherwise it must reject signed-chunk
  mode and require a mode it does validate.

### C4 — service/region/scope-date not enforced
- **Observed:** RGW authenticates a request whose credential scope names service `s3x` or `sts`
  (service ignored), ignores a wrong region, and accepts a scope date that differs from
  `x-amz-date`. SeaweedFS shares the service laxity.
- **Firewall requirement:** reject any scope whose service ≠ `s3`, whose region ≠ the expected
  region, or whose date ≠ the request `x-amz-date`. These checks are load-bearing because the
  backend does not make them.

### C5 — future-dated presigned URL accepted
- **Observed:** a presigned GET whose `X-Amz-Date` is one hour in the future authenticated
  (`200`). 6 of 9 reject; RGW, Garage and SeaweedFS have no not-yet-valid check.
- **Firewall requirement:** reject presigned requests whose `X-Amz-Date` is outside
  `[now − skew, now + skew]`, and enforce `X-Amz-Expires` ≤ the configured maximum.

### C6 — mixed auth carriers
- **Observed:** RGW (and CloudServer) accept a request bearing a valid `Authorization` header
  *and* junk presign query parameters (header wins); other backends reject. Precedence between
  header auth and query auth is not uniform across backends.
- **Firewall requirement:** reject any request that mixes header and query authentication
  carriers; pick exactly one and require it to be well-formed.

### C7 — XML parser differentials (entity expansion)
- **Observed:** RGW's libexpat parser **expands an internal DTD entity into the stored value**
  (`<!ENTITY e "EXPANDEDENTITY">` → stored tag value `EXPANDEDENTITY`), accepts `<!DOCTYPE>`,
  honours **UTF-16** bodies, and is **first-wins** on duplicate singleton elements and decodes
  CDATA. Every Go backend rejects DOCTYPE as `MalformedXML`, reads bodies as UTF-8, and is
  last-wins. External entities are **not** fetched (no file-read XXE wired), but the expansion
  surface is real and unique to RGW.
- **Firewall requirement:** normalise/validate request XML before it reaches the backend —
  reject `<!DOCTYPE>`/entity declarations, enforce UTF-8, and treat duplicate singleton
  elements consistently — so parser choice cannot change the meaning of a body.

### C8 — plain Transfer-Encoding without aws-chunked
- **Observed:** RGW accepts a body sent with plain `Transfer-Encoding: chunked`, no aws-chunked
  framing and no decoded-length header, and stores it verbatim. MinIO/silo/rustfs/versity/
  CloudServer answer `411`. Garage/SeaweedFS/s3proxy also accept. `Content-Length` + `TE` is
  handled differently again (400 / 411 / reset / accepted).
- **Firewall requirement:** settle on one body framing; reject or canonicalise ambiguous
  `Content-Length`/`Transfer-Encoding`/`aws-chunked` combinations rather than passing them
  through (prevents request-smuggling and decoded-length desync).

### C9 — ranged/part semantics (data plane, minor)
- **Observed:** multi-range `Range: bytes=0-1,4-5` returns `206` with only the first range;
  `GET ?partNumber=N` is ignored and returns `200` with the full object (dbstore). Other
  backends return `200` full for multi-range and `206`+`x-amz-mp-parts-count` for partNumber.
- **Firewall requirement:** none required for safety; note the divergence if the firewall
  relies on part/range semantics for policy decisions.

---

## Cross-cutting (verified on both Ceph and MinIO)

These are the governing design facts; both backends exhibit them, so the firewall owns them.

- **Operation fall-through:** an unrecognised sub-resource executes as the plain operation —
  `DELETE /bucket?ownershipControls` deletes the bucket; `PUT /bucket/key?zzunknown`
  overwrites the object. The firewall must hold a per-backend operation allow-list and reject
  anything outside it. Re-test: `pytest -k fallthrough`.
- **`UNSIGNED-PAYLOAD` over plaintext HTTP** is accepted by both (and all nine). A firewall
  policy may forbid `UNSIGNED-PAYLOAD` on a cleartext listener. Re-test: `pytest -k unsigned_payload_over_plain_http`.

## Non-S3 surface (pointer)

Ceph RGW multiplexes Swift, the admin API, STS and IAM on the S3 port
(`rgw_enable_apis=...`); MinIO exposes `/minio/admin/v3`, health and metrics. These are not S3
operations and must be classified and blocked separately from S3 policy. Probes and results:
[`../../tests/lab/t6_nons3.py`](../../tests/lab/t6_nons3.py), `../../tests/lab/results/t6.jsonl`.
