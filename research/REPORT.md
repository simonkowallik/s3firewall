# S3 Firewall on BIG-IP TMOS — research report

Date: 2026-12-09. Phase: research and analysis only (no design, no code).

This report consolidates twelve research threads. The detail, sources and per-topic requirement lists are in
`findings/`; the machine-readable API catalog is in `catalog/`. Read this file for the conclusions and the
decisions that are open; read the findings files for evidence.

| File | Topic | Derived requirements |
|---|---|---|
| `catalog/` | 119 operations, 39 structured bodies, header/query maps, access classes (botocore 1.44.21) | — |
| `findings/01-addressing.md` | Bucket/key extraction, endpoint forms, operation dispatch | 35 |
| `findings/02-headers.md` | Request headers and query parameters per operation | 38 |
| `findings/03-authentication.md` | SigV4/SigV4A/SigV2, pre-signed URLs, POST policy | 40 |
| `findings/04-payloads.md` | XML/JSON/form bodies, parser hazards, block responses | 35 |
| `findings/05-data-transfer.md` | Uploads, aws-chunked, multipart, downloads, HTTP layer | 31 |
| `findings/06-dialects.md` | 23 server dialects, ~40 clients, common core | 40 |
| `findings/07-attack-surface.md` | Threat catalogue, 98 CVEs, ATT&CK mapping, P1–P3 | 40 |
| `findings/08-bigip-platform.md` | TMOS capabilities and hard limits | 16 constraints |
| `findings/09-lab-backends.md` | Runnable open-source and evaluation backends, lab matrix | — |
| `findings/10-backend-operations.md` | Operations each open-source backend implements (from source), fall-through | 15 |
| `findings/11-clients-and-test-suites.md` | Top client implementations, reusable test suites, test structure | — |
| `findings/12-icap-feasibility.md` | ICAP content scanning per transfer mode | 18 |
| `catalog/backend_support.json` | Per-backend operation support for 9 open-source servers, 48 extra operations | — |

## 0. Scope

The purpose of the firewall is to **limit S3 operations**: decide per request whether an identity may
perform an operation on a bucket or object. Examples that the requirements must support:

- read-only mode for specific identities;
- only specific buckets writable;
- only specific objects (keys or prefixes) writable.

Two categories of traffic arrive on an S3 listener and are kept separate throughout this report:

| Category | What it is | Treatment |
|---|---|---|
| S3 | Requests of the S3 API (the 119 catalog operations, POST Object, CORS preflight, pre-signed forms) | Classified and subjected to policy (sections 3–4) |
| Non-S3 | Admin, identity, metrics, health, inter-node and other-protocol endpoints that vendors expose on the same port | Not S3. Identified and blocked or separately gated (section 3.4); never passed through the S3 policy engine |

Getting the second category wrong defeats the first: a request the classifier does not recognise as S3
must not reach the backend just because no S3 rule matched it.

## 1. Reliability of this research

- The findings files come from documentation, vendor source code and advisories. **No BIG-IP was available**,
  so every TMOS statement remains unverified by test.
- **A lab round then tested the backend claims against nine real servers** (section 2b): Ceph RGW 20.2.5,
  MinIO (last community release), SILO, Garage 2.6.0, SeaweedFS 4.57, RustFS 1.0.7, Versity 1.12.0,
  Scality CloudServer 9.6.4 and s3proxy 4.3.0, driven by a byte-exact raw-HTTP harness with an independent
  SigV4 signer and by ten real client stacks. Harness and results are in `lab/`. This verified the core
  dispatch, auth-strictness, key/path, XML and payload-mode claims, refuted several, and found new issues.
  Where section 2b and a findings file disagree, **section 2b is the measured truth**; the findings files
  are left as first-round source analysis.
- Statements still unverified: everything BIG-IP/TMOS; the commercial backends (StorageGRID, Dell ECS/
  ObjectScale — no lab build obtainable); AWS S3's own edge-case behaviour; ICAP through BIG-IP. The
  findings files mark these `UNVERIFIED` (341 occurrences).
- Checked independently after the agents finished: twelve of the 2025/2026 CVE IDs that carry the main
  conclusions were looked up on the CVE.org record API; all are published and match their descriptions.
  The attack-surface agent reports that all 98 of its IDs resolve.
- Known weak spots:
  - **Dell ECS/ObjectScale**: vendor docs returned HTTP 403 in every thread. Nothing about ECS is verified.
  - **AWS S3's own parser behaviour** (duplicate/unknown sub-resources, XML strictness) is undocumented.
  - **F5 K-articles** on my.f5.com could not be fetched; those facts are second-hand.
  - Most "brief" servers and most clients beyond botocore, minio-go, s3cmd, rclone, S3A and Veeam.
- The catalog is generated from the botocore model, which is AWS-only. Vendor extensions, POST Object,
  OPTIONS and the signing headers are not in it (section 3.2).

## 2. Conclusions

1. **A firewall without secret keys still sees most of the attack surface.** S3 puts its semantics in the
   method, the query sub-resource and headers. Operation, bucket, key, second resources, dangerous headers,
   auth carrier, credential scope, time window and signed-header coverage are all readable without keys.
2. **Without secret keys the access key ID is an unauthenticated claim.** Per-identity allow-lists and rate
   limits can be spoofed or poisoned by anyone. They are safe only as restrictions that the backend's own
   signature check backs up, and counters must be keyed on (source, key ID).
3. **The firewall can only pass a signed request unchanged or reject it.** Host, path bytes, query string
   and every signed header are covered by the signature; bodies are covered by signature or checksum.
   Rewriting any of them requires the re-signing model (section 6, decision D1).
4. **The primary risk of the firewall itself is parser disagreement with the backend.** The firewall decides
   on one reading of a request and the backend executes another. Confirmed from source: Ceph RGW and MinIO
   resolve multiple sub-resources differently, both ignore unknown sub-resources (`PUT /b?x` becomes
   CreateBucket), RGW percent-decodes query names (`?%61cl` is `acl`) and takes the last duplicate where Go
   takes the first. The answer is a closed-world classifier: anything not mapped to exactly one operation
   is rejected, and anything ambiguous (duplicates, case variants, encoded names, two markers) is rejected.
5. **Operation dispatch is solved on paper.** A decision procedure over method, bucket/key level, 42 marker
   names, a few valued parameters, `x-amz-copy-source` and endpoint class identifies all 119 catalog
   operations and resolves all 13 ambiguous groups (`findings/01`, section 5).
6. **Three single-request checks block the most serious recent backend CVEs:**
   - every `x-amz-*` header present must be listed in `SignedHeaders` (Ceph CVE-2026-54330, MinIO
     CVE-2026-97731 and CVE-2026-122267);
   - `x-amz-content-sha256: STREAMING-UNSIGNED-PAYLOAD-TRAILER` must be blockable (MinIO CVE-2025-31489,
     CVE-2026-40344, CVE-2026-41145; blocking it at the load balancer is the vendor workaround);
   - for POST form uploads the policy bucket, form bucket and URL bucket must agree (MinIO CVE-2023-28434,
     Ceph CVE-2023-43040).
7. **Object data cannot be inspected inline on TMOS beyond about 30 MB.** `HTTP::collect` is capped at 32 MB
   and ASM buffers 10 MB by default, 30 MB at most. All structured bodies (largest about 1–4 MB) fit.
   Malware/DLP scanning of large objects is only possible through LTM request-adapt/ICAP, whose large-body
   behaviour is unverified, and has structural gaps (multipart parts, server-side copy, client encryption).
8. **Per-backend profiles are unavoidable.** Backends differ in addressing rules, accepted auth schemes,
   payload modes, checksum algorithms, limits, legal keys, admin paths on the S3 port, and in what they
   silently ignore. One fixed rule set cannot be both safe and compatible.
9. **Backends cannot be trusted to verify what clients sign.** StorageGRID documents that it does not
   validate chunk signatures or `x-amz-decoded-content-length`. Community MinIO is archived upstream (no
   fixes for the 2026 advisories). For such backends the firewall rule is the only mitigation.
10. **F5 has no published S3 firewall reference.** All F5 S3 material covers load balancing, monitors,
    bucket routing and per-source rate limits. TMOS 21.0 added `s3-tcp` and `s3-default-clientssl` profiles
    (transport tuning). F5 announced S3-native iRule commands (`S3::bucket`, `S3::object`, `S3::action`,
    pre-signed expiry, replay and clock-skew protection) as early access in June 2026; they are not in the
    release notes or iRules reference as of this date. This overlaps with the project and needs
    clarification from F5 before design (decision D6).

## 2a. Findings of the second round (after decisions D1–D8)

### 2a.1 Operations the S3-compatible ecosystem implements (`findings/10`)

Read from router source of nine open-source servers; not lab-tested.

| Backend | Catalog operations with a handler |
|---|---|
| RustFS | 77 |
| Ceph RGW | 70 |
| SeaweedFS | 69 |
| Zenko CloudServer | 67 |
| MinIO (last community release) | 57 |
| Versity Gateway | 56 |
| Ozone S3 gateway | 33 |
| Garage | 31 |
| Swift s3api | 26 |

- 21 operations are implemented by all nine; the union is 85 of 119.
- 34 catalog operations are implemented by none (metadata tables, annotations, analytics, inventory,
  metrics, intelligent-tiering, ABAC, CreateSession, UpdateObjectEncryption, WriteGetObjectResponse).
  This confirms the D4 scope cut.
- 48 vendor operations outside the catalog, each with a proposed access class in `findings/10`.

**Most important result: unknown sub-resources fall through to a different operation.** On most servers a
request with a sub-resource the server does not implement is executed as the plain operation for that
method:

| Request | Runs as | Where |
|---|---|---|
| `DELETE /b?publicAccessBlock` (also ownershipControls, analytics, …) | DeleteBucket | MinIO (verified in source: the not-implemented routes at `cmd/api-router.go:619` are registered after the catch-all DeleteBucket route at line 601) |
| `PUT /b?<unknown>` | CreateBucket | most servers |
| `GET /b?<unknown>` | ListObjects | most servers |
| `DELETE /b?lifecycle` | delete the container | Swift s3api |
| `PUT /b/k?retention`, `?legal-hold` | overwrite the object | Swift s3api |
| `PUT` or `DELETE /b/k?annotation`, `?encryption` | PutObject / DeleteObject | several |
| `PUT /b/k?x-id=PutObjectAcl` | PutObjectAcl (the `x-id` value selects the operation) | RustFS |

For the firewall this means: a policy that allows a config operation but forbids deletes or writes can be
bypassed if the firewall classifies by the AWS catalog while the backend dispatches differently. The
classifier must know, per backend, which operations exist, and reject everything else (C5 with a
backend operation list). `x-id` must be rejected for RustFS rather than ignored.

Other behaviours that contradict the request's appearance:
- MinIO treats any form-urlencoded POST, to any path, as an STS call.
- SeaweedFS routes to S3 Tables or S3 Vectors by the service name in the signature's credential scope.
- Versity serves a PATCH admin API on the S3 port when `--admin-port` is not set.
- MinIO `GET ?replication-check` writes and deletes test objects on replication targets.

### 2a.2 Lab backends (`findings/09`)

- **MinIO community edition**: repository archived 2026-04-25, last release `RELEASE.2025-10-15T17-29-55Z`,
  official images no longer pullable. Maintained fork: SILO (`pgsty/silo`, AGPL).
- **Recommended open-source lab set**: Ceph RGW, SILO, last upstream MinIO, Garage, Versity Gateway,
  RustFS, Zenko CloudServer, Swift s3api, s3proxy (switchable auth strictness); SeaweedFS optional
  (its signature code derives from MinIO).
- **Commercial**: no public evaluation for StorageGRID, Pure, VAST, IBM COS, Hitachi, RING. Trials exist for
  Scality ARTESCA (30 days), Cloudian (45 days), ONTAP Select (90 days). Dell ObjectScale Community
  Edition downloads are gated. StorageGRID and ObjectScale need vendor access.
- **Lab traps**: SeaweedFS zero-config, Ozone without Kerberos and LocalStack accept unsigned requests by
  default; Garage has no TLS; Swift s3api allows 1000 parts by default.

### 2a.3 Clients and test suites (`findings/11`)

- Top 10 distinct client implementations (own signing code): botocore, AWS Java SDK v2, AWS Go SDK v2
  (also in rclone), minio-go, AWS Java SDK v1, AWS JS SDK v3, s3fs-fuse, s3cmd, AWS .NET SDK, AWS Go SDK v1
  (in s5cmd, goofys). Runners-up: AWS CRT (mountpoint-s3), Rust `object_store`, DuckDB `httpfs`.
- Reusable suites: ceph s3-tests (about 1,085 tests, now inside the ceph/ceph repository, boto3 only, the
  only suite with several identities); minio/mint (14 SDKs and tools, archived, single key); versitygw
  tests (active, hand-built signed requests).
- No existing suite tests firewall policies; those must be written. Malformed requests need an in-house
  SigV4 signer checked against the AWS test vectors (`curl --aws-sigv4` normalizes paths).
- Matrix: full about 120,000 runs; minimal subset of 11 client configurations × 3 backends × 4 identities
  × 60 scenarios, about 7,900 runs, covering every payload and signing mode once.

### 2a.4 ICAP content scanning (`findings/12`)

Answer to D7: **inline ICAP is reliable only for single-request uploads with a plain (not aws-chunked) body
below the scanner's size limit.** Everything else needs scanning after upload plus a read gate.

| Transfer mode | Inline ICAP |
|---|---|
| Single PutObject, plain body | Feasible |
| Multipart parts, POST Object, gzip | Partial (parts scanned alone; split content evades) |
| aws-chunked uploads (default of current AWS SDKs) | Not feasible: no scanner understands the framing and BIG-IP cannot de-frame for the scanner only |
| CopyObject, UploadPartCopy | Not feasible (no data passes) |
| Client-side encrypted data | Not feasible |
| SSE-C uploads | Feasible (plaintext on the wire); inline is the only place it can be scanned |
| GetObject full / Range / partNumber | Full feasible; partial reads unreliable |

- BIG-IP request-adapt streams the body to the scanner and forwards whatever body the scanner returns, so
  it cannot enforce "unmodified". Integrity then depends on a scan-only scanner and the backend checking
  the signed payload hash or checksum. `UNSIGNED-PAYLOAD` without a checksum would store a modified body.
- Default scanner limits fail open: c-icap/ClamAV skips objects above 5 MB, so every multipart part passes
  unscanned; ClamAV's hard limit is 2 GB.
- Advanced WAF antivirus buffers at most 30 MB and scans only form-file uploads, not PutObject/UploadPart.
- Alternative: backend notification → scan → move to a clean bucket or tag; the firewall allows reads only
  from clean buckets. The bucket-split variant needs no state in the firewall.

## 2b. Lab verification (9 backends, 2026-12-09)

Tested with a byte-exact raw-HTTP harness (`lab/s3lab.py`, independent SigV4 signer) and ten real client
stacks. Backends: Ceph RGW 20.2.5 (dbstore), MinIO `RELEASE.2025-10-15`, SILO `2026-12-07`, Garage 2.6.0,
SeaweedFS 4.57, RustFS 1.0.7, Versity 1.12.0, CloudServer 9.6.4, s3proxy 4.3.0. Scripts and raw results:
`lab/` (`t1` dispatch, `t2` auth, `t3` keys/XML, `t5` payload/clients, `t6` non-S3, `t8` full catalog).
Caveat: these are open-source backends and in some cases non-default lab setups (RGW dbstore is
experimental); AWS, StorageGRID and ECS were not testable. Each "success" below was proven by a side
effect (object read back and byte-compared, copy target vs source, tag/metadata via read-back), not by a
status code alone.

The Ceph RGW and MinIO findings are written up as reproducible **firewall re-tests** in
[`retest-ceph-minio.md`](retest-ceph-minio.md) (request, observed effect, firewall requirement, how to re-run).
Most are automated in the isolated, self-contained suite `firewall-tests/` (`firewall-tests/test_firewall.py`),
which runs in `enforce` mode against a firewall listener (a dangerous effect getting through = failure) or
`observe` mode against a bare backend. The exploratory research harness (`lab/`, with its own `s3lab.py`,
`t1`–`t8` and `lab/setup/`) reproduces the backends; `firewall-tests/` carries a vendored `s3lab.py` and
depends on none of it.

### 2b.1 Confirmed — the governing design facts

1. **Fall-through is real and destructive** (t1, t8). An unrecognised sub-resource executes as the plain
   operation for the method, on real servers:
   - `DELETE /bucket?<unknown>` (e.g. `?ownershipControls`, `?zzunknown`) deletes an **empty** bucket on
     Ceph, MinIO, SILO, Garage, RustFS, Versity and CloudServer (non-empty → BucketNotEmpty).
   - `PUT /bucket/key?<unknown>` (e.g. `?encryption`, `?annotation`, `?zzunknown`) **overwrites** the object,
     and `DELETE` **deletes** it, on all nine.
   - SeaweedFS is the only backend that rejects unknown sub-resources, and only at bucket level.
   - RustFS: `?x-id=<Op>` **selects** the operation — `PUT ?x-id=PutObjectAcl` changes the ACL, not the body.
   Consequence: the classifier must hold a per-backend operation list and reject everything else; `x-id`
   must be rejected (not ignored) for RustFS. (Confirms findings/10, FW rows of findings/07.)
2. **Parameter name handling** (t1, t3): all nine percent-decode query names (`?%61cl` = `?acl`) and accept
   `?acl=x` (value on a marker). Case variants (`?ACL`, `?Tagging`) are not recognised and fall through.
   So the classifier must decode once, reject case variants, and reject values on markers.
3. **Signed-header coverage matters and backends disagree** (t2): `host` may be omitted from SignedHeaders
   on SeaweedFS and RustFS; the firewall rule "host must be signed" cannot be delegated to the backend.
4. **The firewall must add checks most backends skip** (t2): UNSIGNED-PAYLOAD over plain HTTP accepted by
   all 9; wrong credential-scope region ignored by 7/9; future-dated presign accepted by 3/9; Garage ignores
   clock skew entirely. These structural checks are load-bearing because the backend will not make them.
5. **SigV2 is live**: accepted by default on 7/9 (all but Garage and Versity) — supports the decision to
   detect and block it by default.
6. **Keys must not be normalised, and whether they are is per backend** (t3). Three classes:
   - store literally (AWS-faithful): Ceph, Garage, CloudServer;
   - reject `.`/`..`/`//` segments: MinIO, SILO, RustFS, s3proxy;
   - **silently normalise** (`a//b`→`a/b`, `a\b`→`a/b`): **SeaweedFS, Versity**.
   The third class is the proxy/backend key-confusion the report warned of, now demonstrated. Strict
   backends re-canonicalise the path (proven: `SignatureDoesNotMatch` on `%2f`, `+`, `;`, `\`), which is
   direct evidence for the byte-exact-forward requirement. `%252F` single-decodes on all 9.
7. **XML parser differentials** (t3) exactly as findings/04 predicted: Ceph (libexpat) expands internal DTD
   entities into stored values and accepts DOCTYPE and UTF-16; Go-based servers reject these as
   MalformedXML. Duplicate `<Status>`: Ceph/CloudServer first-wins, MinIO/SILO/SeaweedFS last-wins, RustFS
   rejects. Comments stripped, `&#47;` decoded on all 9. External-entity XXE did not reproduce.
8. **Client wire formats** (t5) confirm findings/05–06: botocore path-style, hex body hash over HTTP;
   Go v2/JS v3 virtual-hosted and add `x-id`; CLI v2 uses the CRT client and CRC64NVME; DeleteObjects sends
   a CRC, not Content-MD5; part sizes as documented; s3cmd uses ListObjects V1. The aws-chunked framing and
   the Expect-desync leftover-body behaviour both reproduced.
9. **Backends do not verify streaming integrity uniformly** (t5): a wrong trailer CRC, wrong CRC32 header
   and wrong Content-MD5 are rejected everywhere, but RGW accepts a bad signature on the final 0-byte chunk;
   `decoded-length ≠ real size` is mishandled by Garage, SeaweedFS and CloudServer (CloudServer zero-pads
   to the declared length).

### 2b.2 Live CVE reproductions (MinIO build under test)

Each proven by the actual side effect.

| Shape | Result | Research ref |
|---|---|---|
| Unsigned `x-amz-*` header not in SignedHeaders, header auth | **MinIO only** honours it (meta/tag stored); Ceph 20.2.5, SILO and 6 others reject | CVE-2026-54330 class, findings/03 §5d |
| Pre-signed PUT + unsigned `x-amz-copy-source` | **MinIO only** performs the copy (target held source bytes) | CVE-2026-97731, findings/03 §6 |
| `STREAMING-UNSIGNED-PAYLOAD-TRAILER` + credential only in query, no signature | **MinIO only** writes the object | CVE-2026-41145, findings/03 §7 |
| Wrong-secret unsigned trailer; snowball auto-extract | rejected by all 9 (this MinIO is patched for CVE-2025-31489 / 2026-40344) | findings/07 §2.5 |
| Anonymous GET with `response-content-type` on a public-read object | **CloudServer** honours it (attacker `text/html`); Ceph/SeaweedFS ignore it (safe); no CR/LF reflection | CVE-2020-1760 class, findings/07 §2.1 |

The three MinIO signature bypasses are distinct code paths, as the research stated: this build is
vulnerable to CVE-2026-41145 but patched against its two siblings.

### 2b.3 Non-S3 surface on the S3 port (t6)

- **RustFS** answers a real STS `AssumeRole` on `POST /` and serves a MinIO-style admin API (`/rustfs/admin/v3`,
  `/minio/admin/v3`) on the S3 port.
- **MinIO / SILO** treat any form-encoded `POST` to any path, `/bucket/key` included, as an STS call.
- **Unauthenticated health/metrics** answer on MinIO, SILO, RustFS, SeaweedFS and s3proxy.
- **Garage** answers `PATCH /` and `POST /` as ListBuckets (no method check there).
- Confirms the requirement to block non-S3 paths, `Action=` form POSTs and vendor markers by default.

### 2b.4 Corrections to the first-round findings

The lab refuted or corrected these source-only claims (findings files left as-is; this list governs):

1. "Unsigned-trailer mode only over TLS" (findings/06 §1.3) — **false**: CLI v2, JS v3 and Java v2 use it
   over plain HTTP.
2. "Plain `Transfer-Encoding: chunked` without `x-amz-decoded-content-length` → 411 everywhere"
   (findings/05 §2.1) — holds on only 5/9; RGW, Garage, SeaweedFS and s3proxy accept it.
3. "MinIO rejects a trailing slash in a key" (findings/01 §4.4) — this build stored `a/`.
4. "1024-byte key cap" — not universal; Garage stored a 1025-byte key and a NUL byte.
5. Java default is the **signed-trailer** form, not plain signed chunks; Java sends no `x-amz-checksum-mode`
   on GET (findings/06 §3.1).
6. CLI v2 uses the CRT client by default, not only on EC2 (findings/05 §2.7).
7. The old Ceph RGW unsigned-trailer breakage is **not** present on 20.2.5.
8. `STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER` (signed trailer) is rejected by Garage and CloudServer,
   accepted by the other 7.

### 2b.5 New issues found in the lab

- **Ceph RGW 20.2.5 (dbstore) ranged GET returns wrong bytes**: a 206 with correct headers but a body from
  an aligned offset, running past Content-Length; `bytes=10-19` returned bytes 0–9, and multipart downloads
  decode corrupt while clients exit 0. Likely specific to the experimental dbstore backend — flagged for
  retest on a production RADOS backend, not relied on.
- **RGW Expect-desync**: after an early 403/404 it kept the connection open and then executed the 119
  requests embedded in the unread body — a concrete request-smuggling vector for the firewall to prevent
  (one connection per in-flight body; do not reuse after early final response).
- **Robustness bugs**: Garage stores NUL bytes and >1024-byte keys and accepts 1001 DeleteObjects keys;
  Versity returns HTTP 500 on a NUL byte or a trailing-dot Host; RustFS stores empty CDATA with a
  parser/store mismatch.
- **Multi-range GET**: no backend returns `multipart/byteranges`; 7 send the whole object, RGW serves the
  first range, RustFS returns 400 — so a single-range-only firewall rule is safe.


## 3. What the firewall has to understand

### 3.1 Request anatomy

| Element | Where it is | Notes |
|---|---|---|
| Bucket | Host label (virtual-hosted) or first path segment (path-style) | Depends on the backend's configured domain list. AWS never falls back; MinIO falls back to path-style. Tenant can also be in a host label or `x-emc-namespace`. |
| Key | Rest of the path, percent-decoded exactly once | 1–1024 UTF-8 bytes. `//`, `.`, `..`, leading and trailing `/` are significant. Never normalize. |
| Operation | Method + level + query marker + a few parameters + `x-amz-copy-source` | 119 operations: 85 bucket-level, 31 object-level, 3 service-level. |
| Auth carrier | `Authorization` header, query parameters, or multipart form fields | 11 distinguishable classes; exactly one may be present. |
| Payload mode | `x-amz-content-sha256` | Hex hash, `UNSIGNED-PAYLOAD`, or one of the `STREAMING-*` modes (aws-chunked body framing). |
| Second resources | `x-amz-copy-source`, `x-amz-rename-source`, DeleteObjects keys, list `prefix`, targets inside config bodies | Need their own authorization. |
| Header-equivalents in the body | POST form fields, aws-chunked trailers | ACL, SSE-C key, redirect and checksums invisible to header rules. |

### 3.2 S3 requests outside the AWS operation model

- **POST Object** (browser form upload): bucket-level POST with `multipart/form-data`; key and auth are in the body.
- **OPTIONS** CORS preflight: unauthenticated.
- **Signing/protocol headers**: `Authorization`, `x-amz-date`, `x-amz-content-sha256`, `x-amz-security-token`,
  `x-amz-decoded-content-length`, `x-amz-trailer`, pre-sign parameters, and the `x-id` hint that SDKs add.
- **Vendor semantics on standard-looking S3 requests**: ECS `PUT` + `Range` is a partial overwrite; Ceph
  `?append&position=`; MinIO `x-minio-extract` and `x-amz-meta-snowball-auto-extract` unpack archives
  server-side; R2 `cf-create-bucket-if-missing` creates buckets.

### 3.3 Data transfer facts that shape the design

- AWS SDKs since January 2025 upload by default with `Transfer-Encoding: chunked`, `Content-Encoding:
  aws-chunked`, `STREAMING-UNSIGNED-PAYLOAD-TRAILER` and a CRC trailer inside the body. No `Content-Length`.
- `Expect: 100-continue` is sent on every streamed PUT/POST by botocore, which waits only 1 s for the answer.
- CompleteMultipartUpload, CopyObject and UploadPartCopy can return 200 with an `<Error>` body.
- AWS limits: 5 GB single PUT, 10,000 parts, about 50 TB object. MinIO and StorageGRID accept 5 TiB single
  PUTs, so on-prem the firewall is the only size bound.
- Clients open 4–25 connections per transfer; s5cmd up to 256.
- Block responses must be complete 4xx S3 error XML. SDKs retry 5xx, `RequestTimeout`, `SlowDown` and resets.

### 3.4 Non-S3 surface on the S3 listener

These are not S3 endpoints. They share the port, and most are reachable by path or by a form-encoded
`POST /`, so a classifier that only knows S3 would see them as bucket or object requests.

| Backend | Non-S3 surface on the S3 port |
|---|---|
| MinIO | `/minio/admin/v3`, `/minio/kms`, `/minio/health`, `/minio/v2/metrics`, inter-node `/minio/{grid,storage,peer,bootstrap,lock}`; STS as `POST /` with `Action=` |
| Ceph RGW | Admin ops `/admin`, Swift `/swift` and `/auth`, STS and IAM as `POST /` with `Action=`, SNS-style topics, s3control; all enabled by default on one listener |
| Scality CloudServer | `/_/healthcheck`, `/_/backbeat`, `/_/metadata`, `/_/report` |
| StorageGRID | `?x-ntap-sg-*` management parameters, unauthenticated `OPTIONS /` health |
| Dell ECS | unauthenticated `GET /?ping`, metadata search `?query=` (unverified) |

Consequences:

- Identification is per backend (a profile list of reserved path prefixes, reserved bucket names, vendor
  query markers and `Action=` calls) and applies in both addressing styles.
- Default is block. Health endpoints are reachable by BIG-IP monitors only. If STS is needed it gets its
  own listener or rule class, not the S3 policy.
- Several of the worst backend CVEs sit here (MinIO CVE-2023-28432 bootstrap disclosure, CVE-2024-55949
  IAM import; Ceph CVE-2024-48916 and CVE-2026-39944 on STS). Detail in `findings/06` section 2.25 and
  `findings/07` sections 2.5 and 2.8.

## 4. Requirements

The eight findings files contain about 260 numbered requirements with test descriptions. They overlap
heavily; this is the de-duplicated set. Priorities follow `findings/07` (P1 blocks a known CVE class or a
one-request high-impact action; P2 constrains abuse; P3 hardening). "Keys" = needs secret keys.

### 4.0 Policy enforcement (core use case)

A policy decision needs four inputs per request: identity, operation, bucket, key. Sections 4.1–4.4 are the
preconditions for extracting them reliably; this section is what is done with them.

**Access classes.** `catalog/access_classes.md` assigns each of the 119 operations to one class. This is
the project's own classification by operation semantics, not AWS's IAM access-level list.

| Class | Mutating | Ops | Examples |
|---|---|---|---|
| data-read | no | 6 | GetObject, HeadObject, GetObjectAttributes, GetPart, SelectObjectContent |
| list | no | 9 | ListObjectsV2, ListObjectVersions, ListMultipartUploads, ListParts, ListBuckets, HeadBucket |
| object-meta-read | no | 6 | GetObjectAcl, GetObjectTagging, GetObjectRetention |
| bucket-config-read | no | 31 | GetBucketPolicy, GetBucketVersioning, GetBucketLifecycleConfiguration |
| session | no | 1 | CreateSession (S3 Express; carries a ReadOnly/ReadWrite mode header) |
| data-write | yes | 9 | PutObject, CopyObject, multipart create/upload/complete, RenameObject, RestoreObject |
| data-delete | yes | 3 | DeleteObject, DeleteObjects, AbortMultipartUpload |
| object-meta-write | yes | 8 | PutObjectAcl, PutObjectTagging, PutObjectRetention, PutObjectLegalHold |
| bucket-config-write | yes | 44 | PutBucketPolicy, PutBucketLifecycleConfiguration, PutBucketVersioning |
| bucket-lifecycle | yes | 2 | CreateBucket, DeleteBucket |

**What each example policy requires.**

| Policy | Rule | What makes it harder than it looks |
|---|---|---|
| Read-only identity | Allow only the non-mutating classes for that identity | The HTTP method is not the test: SelectObjectContent is a POST that reads, and POST Object is a write outside the catalog. No catalog operation mutates through GET or HEAD. Vendor extensions must be checked per backend. |
| Only specific buckets writable | Mutating classes allowed only where the target bucket is on the list | The bucket must come from the same host/path rule the backend uses (C2). CopyObject and UploadPartCopy write to the URL bucket and read another. Bucket-config writes change data indirectly: lifecycle expiry deletes objects, replication copies them, a bucket policy changes who can write. CreateBucket and DeleteBucket need their own rule. |
| Only specific objects writable | Mutating object-level classes allowed only where the key matches an exact key or prefix | Keys are matched after exactly one percent-decode, never normalized (C3). The key is not always in the URL: DeleteObjects carries keys in the XML body, POST Object in a form field, RenameObject has a source key in a header. All multipart calls carry the key in the URL, so no upload state is needed for this rule. Version-specific deletes and object-meta writes (ACL, tags, retention) are separate decisions. |

**Identity.** Without secret keys the identity is the access key ID that the request claims.

- Restricting by claimed key ID is sound for a *restriction*: a request claiming key X only succeeds if the
  backend verifies it against X's secret, so the holder of X cannot escape X's policy by claiming Y.
- This holds only if firewall and backend read the same key ID from the same request. That is why exactly
  one auth carrier, strict carrier syntax and signed-header coverage (A1–A3) are preconditions, and why
  unknown key IDs and anonymous requests must fall into the most restrictive policy, not the default-allow one.
- The key ID is present in every carrier: `Authorization` header, `X-Amz-Credential` in pre-signed URLs,
  form field in POST Object, `AWSAccessKeyId` in SigV2. A pre-signed URL minted before a policy change is
  still subject to the policy, because the key ID travels with it.
- Gaps:
  - STS temporary credentials have key IDs that do not reveal the parent identity.
  - MinIO service accounts and Ceph subusers give one principal several key IDs.
  - A key ID that the firewall cannot map must therefore be denied or mapped by an explicit rule.
- Other identity sources that need no keys: client certificate (mTLS), source network, listener.
  They can be combined with the key ID.

| # | Requirement | Prio |
|---|---|---|
| P1 | Policy decision on (identity, operation or access class, bucket, key or prefix) with default deny; rules expressible per access class and per single operation. | P1 |
| P2 | Read-only mode per identity as an allow-list of the non-mutating classes; POST Object and unknown operations count as mutating. | P1 |
| P3 | Writable-bucket and writable-key/prefix lists per identity, applied to every place a target key appears: URL, DeleteObjects body, POST form field, rename source. | P1 |
| P4 | Second-resource decisions: read permission on copy and rename sources; delete permission on rename sources. | P1 |
| P5 | Bucket-config-write and bucket-lifecycle classes decided separately from data writes; a writable bucket does not imply configurable. | P1 |
| P6 | Identity resolved from exactly one carrier; unknown, unmappable and anonymous identities get the most restrictive policy. Optional binding of key ID to client certificate or source network. | P1 |
| P7 | Key matching semantics defined once (exact, prefix; case-sensitive; on the once-decoded key) and identical for all operations. | P1 |
| P8 | Policy data separate from logic (data groups or external files), changeable without code change, with a log-only mode per rule. | P2 |
| P9 | Every deny logged with identity, operation, bucket, key and rule ID. | P1 |

### 4.1 Classification and addressing

| # | Requirement | Prio |
|---|---|---|
| C1 | Fail closed: any error, lookup miss or unclassifiable request is rejected. | P1 |
| C2 | Derive the effective host by one fixed precedence; reject SNI/Host/absolute-URI mismatches; match against an explicit per-listener domain list identical to the backend's; no fallback. | P1 |
| C3 | Extract bucket and key from raw bytes; never normalize, re-encode or case-fold; forward request line and Host byte-identical. Evaluate policy on the once-decoded key. | P1 |
| C4 | Reject keys and buckets that backends may read differently: malformed or double percent-encoding, NUL and control characters, invalid UTF-8, `.`/`..` segments, key over 1024 bytes, bare `+` in path (configurable). | P1 |
| C5 | Closed-world operation classifier per `findings/01` section 5.3; reject unknown, duplicated, case-variant or percent-encoded parameter names, more than one marker, and markers with values. | P1 |
| C6 | Non-S3 surface (section 3.4) identified before S3 classification and blocked by default: reserved paths and bucket names per backend, vendor query markers, `Action=` calls on `/` (query or form body). Health endpoints reachable by BIG-IP monitors only. | P1 |
| C7 | Method allow-list GET/HEAD/PUT/POST/DELETE (OPTIONS by dedicated rule). No method-override headers. | P1 |
| C8 | Reject AWS-only host forms (access points, MRAP, Object Lambda, S3 Express, website, s3-control); only path-style and virtual-hosted on configured domains are parsed (decision D4). | P2 |

### 4.2 Authentication shape (no keys)

| # | Requirement | Prio |
|---|---|---|
| A1 | Classify into exactly one auth carrier; reject mixed, partial or duplicated carriers; per-carrier switches (SigV2 off by default, SigV4A, pre-signed, POST form, anonymous, STS). | P1 |
| A2 | Validate carrier syntax strictly (algorithm, credential with five parts, 64-hex signature, sorted lowercase SignedHeaders, all pre-sign parameters exactly once). | P1 |
| A3 | Every `x-amz-*` header present (except `x-amz-content-sha256`), `host`, and `content-md5` if present must be in SignedHeaders; every name in SignedHeaders must be present. | P1 |
| A4 | Allow-list of `x-amz-content-sha256` values per backend, carrier and operation class; unsigned-trailer mode switchable. | P1 |
| A5 | Credential scope: service `s3`, region in a configured set, scope date equals request date. Access key ID syntax and optional allow/deny list. | P1 |
| A6 | Time window: header-auth skew (default 15 min); pre-signed `X-Amz-Expires` cap, expired and future-dated URLs rejected. | P2 |
| A7 | Pre-signed policy per bucket: allowed methods, no `x-amz-copy-source`, optional size cap and single-use replay cache. | P2 |
| A8 | Anonymous requests only for listed buckets/prefixes and GET/HEAD. | P1 |

### 4.3 Headers and parameters

| # | Requirement | Prio |
|---|---|---|
| H1 | Per-operation allow-list of headers and query parameters generated from the catalog, plus a global protocol list; reject unknown `x-amz-*` headers and unknown parameters. Enforce catalog `required` flags, enums and value syntax. | P1 |
| H2 | Explicit control for each high-risk header (and its query and form-field equivalent): ACL/grants, bypass-governance-retention, SSE-C, KMS key ID, website-redirect, copy-source/rename-source, REPLACE directives, object-lock, storage class, tagging, `x-amz-mfa`, write-offset, `response-*` overrides. | P1 |
| H3 | Copy-source and rename-source parsed by one defined algorithm into bucket/key/version; read policy on the source, write policy on the destination; cross-bucket allow-list. | P1 |
| H4 | Reject vendor-internal headers from clients (`x-minio-*`, `x-rgw-*`, `x-emc-*`, `x-ntap-*`, …), allow by profile. Reserved metadata names such as snowball auto-extract denied. | P1 |
| H5 | Reject CR/LF and control characters in any value the backend stores and reflects. | P1 |
| H6 | Limits: header block (8 KB AWS), metadata 2 KB, tags, key length, `partNumber`, `max-keys`, single `Range`. | P2 |
| H7 | Strip client `X-Forwarded-*`/`Forwarded`/`X-Real-IP` when unsigned, reject when signed, insert firewall-authored value. | P2 |
| H8 | Capability profile: reject what the backend does not implement instead of forwarding it to be ignored (e.g. conditional writes on StorageGRID). | P2 |

### 4.4 Bodies

| # | Requirement | Prio |
|---|---|---|
| B1 | Config sub-resource writes, CreateBucket, DeleteBucket, ListBuckets denied by default on data listeners; admin allow-list. | P1 |
| B2 | Body parser chosen by operation, never by `Content-Type`. Per-operation size cap, `Content-Length` required, no aws-chunked on config operations. Bodies rejected on operations that define none. | P2 |
| B3 | Strict XML subset: no DOCTYPE/entities, prefixes, unknown or duplicate elements, non-UTF-8, comments, CDATA; root must match; depth and count limits from the catalog. | P2 |
| B4 | DeleteObjects: parse keys, per-key policy, count cap, version-delete rule, logging regardless of `Quiet`. | P1 |
| B5 | Content rules for security-relevant bodies: public ACL grants, wildcard-principal policies, PublicAccessBlock, replication/logging/notification/inventory targets, short lifecycle expiry, KMS key and `BlockedEncryptionTypes`, versioning suspension, object-lock weakening, website redirects, CORS wildcard. Each switchable block/log/off. | P2 |
| B6 | POST Object: deny by default; if enabled, bounded parse up to `file`, bucket agreement, policy conditions, same field rules as headers. | P1 |
| B7 | aws-chunked framing validation where streaming is allowed: decoded length, chunk syntax, terminal chunk, trailer names. Feasibility on TMOS unproven (section 5). | P2 |
| B8 | Block responses: complete 4xx S3 `<Error>` XML with request ID, never 5xx or reset, no body on HEAD. | P1 |

### 4.5 Transport, state, telemetry

| # | Requirement | Prio |
|---|---|---|
| T1 | HTTP framing strictness: reject CL+TE, duplicate `Content-Length`/`Host`, TE other than chunked, obs-fold. HTTP/1.1 to clients unless HTTP/2 is explicitly required. | P1 |
| T2 | Never buffer object bodies; `HTTP::collect` only for bounded control bodies. Timeouts, minimum data rate, connection caps that tolerate 4–256 connections per client. | P2 |
| T3 | `Expect: 100-continue` relayed correctly; backend connection not reused after early final response. | P2 |
| T4 | Rate and volume limits keyed on (source, key ID) and source: auth failures, lists, deletes, bytes, multipart initiations. | P2 |
| T5 | Response handling: do not alter bodies, ETag, lengths, checksums; optional stripping of backend-identifying headers; `nosniff`; error normalisation for pre-auth failures. | P2 |
| T6 | One structured log record per request with derived operation, bucket, key, second resources, auth claims, payload mode, verdict and backend status; outcome from the XML root for 200-with-error operations; redaction list enforced. Field list in `findings/07` section 5.2. | P1/P2 |
| T7 | Backend not reachable except through the firewall. | P1 |
| T8 | Every rule individually switchable to log-only; allow-lists generated from the botocore model by a repeatable process and updatable without code change. | P2 |
| T9 | Differential regression suite: every parser-differential case run against each supported backend version; client compatibility matrix (AWS CLI, boto3, Java, Go, JS, rclone, s3cmd, mc, s5cmd, Veeam, S3A). | P1 |

### 4.6 Requires secret keys (only if D1 selects it)

Verify SigV4 header and pre-signed signatures, POST policy signatures, chunk-signature chains; credential
store with sync, rotation and protection; handling of STS temporary credentials; optional re-signing. An
unknown key must be a hard reject and an empty secret must never verify (CVE-2026-88018, CVE-2026-79787).

### 4.7 Requirements found beyond the initial brief

The initial brief covered addressing, headers, SigV4/pre-signed URLs, payload schemas and transfer types.
The research adds:

1. Parser-differential control as the governing design rule (closed world, reject ambiguity).
2. Non-S3 surface on the S3 port (admin, identity, metrics, other protocols): not S3, but must be identified and blocked.
3. POST Object form uploads as a separate request class with auth and headers in the body.
4. Second-resource authorization (copy-source, rename-source, body targets, list prefixes).
5. Signed-header coverage and payload-mode allow-listing as CVE mitigations.
6. Per-backend capability profiles, including "reject what the backend would ignore".
7. S3-compatible block responses and SDK retry behaviour.
8. Telemetry as a compensating control for what a proxy cannot decide.
9. 200-with-error responses and `Expect: 100-continue` handling.
10. CORS preflight handling.
11. Ransomware-specific controls: SSE-C, KMS key swap, lifecycle expiry, version deletes, object-lock bypass.
12. A conformance and differential test suite as a release gate.

## 5. BIG-IP feasibility of the requirements

| Capability | Verdict | Note |
|---|---|---|
| Raw un-normalized URI, all duplicate headers | Supported | Byte-exactness for odd bytes and header-name case unverified. |
| Operation classifier, header/parameter allow-lists | Supported in iRules | ASM positive security models S3 only coarsely (no cross-parameter logic). |
| SigV4 structural checks, time window | Supported | `clock seconds`, string parsing. |
| SigV4 HMAC verification | Supported with limits | `CRYPTO::sign -alg hmac-sha256`; canonicalization must be hand-built (`URI::encode` does not match); CPU cost unmeasured; secrets in clear config. |
| SigV4A (ECDSA) verification | Not supported | `CRYPTO::verify` is HMAC-only. |
| Payload hash verification | Up to 32 MB only | Incremental hashing undocumented. |
| aws-chunked parsing, chunk signatures | Unverified | No documented streaming-inspection API; assume infeasible until lab-proven. |
| XML validation of config bodies | ASM XML profile or iRules LX | No XML parser in iRule Tcl. ASM default of 1024 children per element is below a CompleteMultipartUpload with up to 10,000 parts and leaves almost no margin for a 1000-key DeleteObjects. Native `JSON::*` only in 21.0+. |
| S3 XML error responses | Supported | `HTTP::respond`; ASM block pages are static. |
| Rate limits per key/bucket | Supported with limits | `table`; per HA pair, not global. |
| Large-object AV/DLP | Unverified | LTM request-adapt/ICAP only; ASM AV capped at 30 MB. |
| HTTP/2 to clients | Significant limits | MRF required, no `HTTP_REQUEST_SEND`, no OneConnect. |
| Structured logging | Supported | `HSL::send`. |

Two findings disagree and need a lab answer: `findings/05` requires that the firewall never synthesises
`100 Continue`, while `findings/08` reports that an iRule that collects a body must send the 100 itself or
stall. This affects every operation whose body the firewall inspects.

## 6. Decisions

Answers given on 2026-12-09, with the consequences for the requirements.

| # | Decision | Answer | Consequence |
|---|---|---|---|
| D1 | Auth model | All three, as selectable modes: (a) structural checks, (b) verify only, (c) verify and re-sign | Section 4.2 applies in every mode; section 4.6 applies in (b) and (c). Because the targets are on-prem stores, secret keys are obtainable from the backend's admin side, so (b) and (c) are feasible. Each mode needs its own key store and sync design (design phase). |
| D2 | Backends and clients for verification | Several open-source / freely available backends; the top 10 client implementations as the basis of a test suite | See 2a.1–2a.3. Commercial backends need vendor access. |
| D3 | TMOS version | 21.1 / latest; platform choice not in scope yet | Nothing excluded on platform grounds yet. 21.x has native `JSON::*` commands. |
| D4 | Signature versions and AWS-specific features | The signature versions currently in use. Focus on S3 as adopted by MinIO, Dell/EMC, NetApp and open source; AWS is not the primary goal | See 6.1. |
| D5 | Unsigned-trailer upload mode | Unclear | Explained in 6.2 with a recommendation. |
| D6 | F5's announced S3-native iRules | Ignore for now | Removed from scope. |
| D7 | Object content inspection | Via ICAP, depending on transport feasibility | Inline feasible only for plain single uploads; see 2a.4. Post-upload scanning with a read gate covers the rest. |
| D8 | Direction | Ingress only: protect the S3 storage system | Egress requirements (destination allow-lists, bucket-owner checks against squatting) dropped. |

### 6.1 Scope after D4

**Signature versions.** "Currently in use" is interpreted as:

| Scheme | In scope | Reason |
|---|---|---|
| SigV4 header auth, all payload modes incl. aws-chunked | Yes | Default of every current client. |
| SigV4 pre-signed URLs | Yes | Widely used for sharing and browser uploads. |
| SigV4 POST Object (browser form upload) | Yes | Implemented by MinIO, Ceph and others; used by web applications. |
| SigV2 (header and query) | Recognise and block by default; allow per backend and identity as an exception (confirmed 2026-12-09) | Deprecated by AWS, but still accepted by Ceph, StorageGRID and FlashBlade and still selectable in s3cmd and some older applications. Detecting it is cheap; supporting it fully (incl. verification with HMAC-SHA1) only if a real client needs it. |
| SigV4A | No | Only used for AWS Multi-Region Access Points. |

**AWS-only features removed from scope.** They are not implemented by the on-prem and open-source stores
(to be confirmed by `findings/10`); requests for them are rejected as unknown operations:

- **S3 Express One Zone / directory buckets**: an AWS storage class introduced in 2023 for low-latency
  workloads. Buckets live in a single availability zone, use a separate zonal endpoint and naming scheme
  (`name--zone-id--x-s3`), and authenticate with a short-lived session token from a `CreateSession` call
  instead of signing every request. Not part of the S3 API that other vendors adopted.
- Object Lambda, Multi-Region Access Points, access points, S3 Outposts, website endpoints, S3 Control,
  metadata tables, object annotations, bucket ABAC, torrent.

This removes about 50 headers from the allow-lists (S3 Express and Object Lambda alone) and simplifies host
parsing to two forms: path-style and virtual-hosted on configured domains.

**Effect on the catalog.** The botocore catalog stays the vocabulary for operation names, because vendors
implement the AWS operations under the same names. The operation set the firewall must classify becomes
the union of what the target backends implement, plus their S3-like extensions (e.g. Ceph append, ECS
range update). `findings/10` derives this from backend source code.

### 6.1a Further answers (2026-12-09)

| Question | Answer | Consequence |
|---|---|---|
| SigV2 handling | Recognise, block by default, per-backend exceptions | As in 6.1. |
| Commercial backends (StorageGRID, Dell ObjectScale) in the lab | Not available | Lab is open-source only (`findings/09` recommended set). Requirements derived for commercial backends from documentation (e.g. StorageGRID not verifying chunk signatures, ECS range update) stay UNVERIFIED; the firewall must not rely on backend-specific behaviour that the lab cannot confirm. |
| Product-level qualification of backup software (Veeam etc.) | No | Client coverage is the SDK/tool level of `findings/11`. |
| Licence review of AGPL test tools (warp, Garage) | No; tools are used internally only, nothing is shipped | No action. |

### 6.2 D5 explained: the unsigned-trailer upload mode

**What it is.** Every SigV4 request carries `x-amz-content-sha256`, which states how the body is protected.
In the mode `STREAMING-UNSIGNED-PAYLOAD-TRAILER` the body is sent in `aws-chunked` framing and ends with a
checksum (e.g. CRC32) in a trailer. The signature covers the headers, but not the body and not the
checksum. Integrity rests on TLS plus the checksum, which anyone can recompute.

**Who uses it.** Since January 2025 the AWS SDKs (boto3 1.36, AWS CLI 2.23, Java 2.30, Go S3 1.73, JS 3.729)
use it by default for streamed uploads over HTTPS. Clients of the S3-compatible ecosystem built on these
SDKs therefore send it unless configured with `WHEN_REQUIRED` checksum calculation. Several backends
reject it (ONTAP S3, older Ceph, StorageGRID before 11.9) — those deployments have already configured
their clients to avoid it.

**Why it matters.** MinIO's handling of this mode has had three signature-bypass vulnerabilities, all
allowing writes without knowing the secret key:

| CVE | Request shape | Blocked without blocking the mode? |
|---|---|---|
| CVE-2026-41145 | Credential only in the query string, no `Authorization` header | Yes: A1/A2 reject an incomplete pre-signed parameter set and streaming modes on query auth |
| CVE-2026-40344 | Combined with header `x-amz-meta-snowball-auto-extract` | Yes: H4 rejects that header |
| CVE-2025-31489 | Normal header auth; the signature is not actually validated | Only by verifying the signature at the firewall (D1 mode b/c) or by blocking the mode |

The upstream advisories state that the fixes for the 2026 issues ship only in MinIO's commercial AIStor;
the archived community edition stays affected.

**Options.**

| Option | Effect |
|---|---|
| Always allow | Compatible with all current clients. Unpatched MinIO backends stay exposed to CVE-2025-31489. |
| Always block | Mitigates all three. Default-configured current AWS-SDK-based clients fail on streamed uploads until reconfigured to `WHEN_REQUIRED`. |
| Per backend profile (recommended) | Block only for backends known to be affected and only while the firewall is not verifying signatures; allow otherwise. A1, A2 and H4 still apply everywhere. |

**Recommendation.** Make it a backend-profile setting, defaulting to "allow" for backends not known to be
affected and to "block" for community MinIO when the firewall runs in structural mode (a). In verify modes
(b) and (c) the firewall checks the signature itself, so the mode can be allowed. The requirement that
remains in every mode: the firewall must parse the `aws-chunked` framing correctly (decoded length,
trailer names), otherwise it breaks current clients.

## 7. Lab tests — status

The backend lab tests of the first list are **done** (section 2b, `lab/`). What remains needs hardware or
systems not in this container:

Still to do:
1. **BIG-IP / TMOS** (no device was available): `HTTP::uri` byte-exactness; header-name case and order;
   `Expect: 100-continue` with and without `HTTP::collect`; aws-chunked and nested chunking through
   `sustain`; trailers; `:authority` vs Host on h2; CPU cost of the classifier and the SigV4 HMAC chain at
   target rate; iRule size limit; request-adapt/ICAP with multi-GB bodies and the framing of the body
   returned to the backend.
2. **Commercial backends** (no lab build obtainable): StorageGRID, Dell ECS/ObjectScale, ONTAP S3 — repeat
   the `t1`–`t8` suites to confirm fall-through, key normalisation, auth strictness and payload modes.
3. **AWS S3 itself**: the same suites, to confirm AWS edge-case behaviour that is undocumented.
4. Re-test the Ceph RGW ranged-GET and Expect-desync findings (2b.5) on a production RADOS backend rather
   than the experimental dbstore used here.

Done (section 2b): dispatch/fall-through, parameter case/encoding, auth strictness and the CVE shapes,
key/path normalisation, XML parser differentials, payload modes and checksums, the non-S3 surface, and the
real-client wire-format matrix, across nine open-source backends. The harness (`lab/s3lab.py`) is reusable
for items 2–3 by adding the backend to its table. The Ceph/MinIO findings are captured as runnable firewall
re-tests in `retest-ceph-minio.md` + the isolated `firewall-tests/` suite; point them at a firewall listener in `enforce`
mode to verify an implementation.
