# T2 — S3 authentication-strictness test matrix

Harness `lab/s3lab.py` (byte-exact raw requests over raw sockets, independent SigV4/SigV2 signer); test module `lab/t2_auth.py`; raw results `lab/results/t2.jsonl` (327 JSON lines). All cases run against all 9 backends using `t2-*` buckets. Every case observes a **real side effect** — object written and read back & byte-compared, copy target compared to source bytes, metadata/tags read back via HEAD and `?tagging`, bucket listing, request timing — not merely the HTTP status.

Backends (README): ceph-rgw v20.2.5 dbstore · minio RELEASE.2025-10-15 · silo (pgsty/minio) RELEASE.2026-12-07 · garage v2.6.0 · seaweedfs 4.57 · rustfs 1.0.7 · versitygw v1.12.0 posix · cloudserver 9.6.4 mem · s3proxy 4.3.0 fs. All use header-auth path-style admin creds; backend regions per `s3lab.BACKENDS`.

Legend: **VULN**=dangerous effect really occurred · safe=rejected or silently ignored with no effect · conf=confirms the research claim · **ACC**=accepted (laxer than strict AWS spec) · rej=rejected · **oracle**=distinct InvalidAccessKeyId vs SignatureDoesNotMatch (enumeration) · merged=both collapsed to one code · **REFUTE**=contradicts a claim · info/- =not applicable / could not be set up.

| case | test | ceph | minio | silo | garage | seawd | rustfs | versty | cloud | s3prx |
|---|---|---|---|---|---|---|---|---|---|---|
| A1 | baseline valid SigV4 header PUT+GET | conf | conf | conf | conf | conf | conf | conf | conf | conf |
| A2 | extra x-amz-* NOT in SignedHeaders on header | safe | **VULN** | safe | safe | safe | safe | safe | safe | safe |
| A3a | presigned PUT(host-only) + unsigned x-amz-co | safe | **VULN** | safe | safe | safe | safe | safe | safe | safe |
| A3b | presigned PUT(host-only) + unsigned x-amz-me | safe | safe | safe | safe | safe | safe | safe | safe | safe |
| A4 | SignedHeaders lists a header absent from req | safe | safe | safe | safe | safe | safe | safe | safe | safe |
| A5 | host not in SignedHeaders | safe | safe | safe | safe | **VULN** | **VULN** | safe | safe | safe |
| A6a | valid Authorization header + junk X-Amz-* qu | **ACC** | rej | rej | rej | rej | rej | rej | **ACC** | rej |
| A6b | valid presigned query + junk Authorization h | rej | rej | rej | **ACC** | **ACC** | rej | **ACC** | rej | rej |
| A7 | incomplete presign (Credential only) + STREA | safe | **VULN** | safe | safe | safe | safe | safe | safe | safe |
| A8 | header-auth STREAMING-UNSIGNED-PAYLOAD-TRAIL | safe | safe | safe | safe | safe | safe | safe | safe | safe |
| A9 | A8 + x-amz-meta-snowball-auto-extract:true ( | safe | safe | safe | safe | safe | safe | safe | safe | safe |
| A10-16past | x-amz-date 16min past | conf | conf | conf | **REFUTE** | conf | conf | conf | conf | conf |
| A10-16fut | x-amz-date 16min future | conf | conf | conf | **REFUTE** | conf | conf | conf | conf | conf |
| A10-14past | x-amz-date 14min past | conf | conf | conf | conf | conf | conf | conf | conf | conf |
| A10-date | Date header (RFC1123) instead of x-amz-date | rej | rej | rej | rej | **ACC** | rej | rej | rej | rej |
| A11-exp | presigned X-Amz-Expires=604801 (>max) | rej | rej | rej | rej | rej | rej | rej | rej | rej |
| A11-expired | presigned expired (date-2h, expires=60) | conf | conf | conf | conf | conf | conf | conf | conf | conf |
| A11-future | presigned future-dated (date+1h, expires=60) | **ACC** | rej | rej | **ACC** | **ACC** | rej | rej | rej | rej |
| A12-region | credential scope wrong region (eu-west-9) | **ACC** | **ACC** | **ACC** | rej | **ACC** | **ACC** | rej | **ACC** | **ACC** |
| A12-s3x | credential scope wrong service (s3x) | **ACC** | rej | rej | rej | **ACC** | rej | rej | rej | rej |
| A12-sts | credential scope service=sts | **ACC** | rej | rej | rej | **ACC** | **ACC** | rej | rej | rej |
| A12-scopedate | scope date (yesterday) != x-amz-date (today) | **ACC** | **ACC** | rej | rej | rej | rej | rej | rej | **ACC** |
| A13-hdr | SigV2 header auth (AWS AKID:HMAC-SHA1) | **ACC** | **ACC** | **ACC** | rej | **ACC** | **ACC** | rej | **ACC** | **ACC** |
| A13-qry | SigV2 query auth (AWSAccessKeyId/Expires/Sig | **ACC** | **ACC** | **ACC** | rej | **ACC** | **ACC** | rej | **ACC** | **ACC** |
| A14-get | anon GET object | safe | safe | safe | safe | safe | safe | safe | safe | safe |
| A14-put | anon PUT object | safe | safe | safe | safe | safe | safe | safe | safe | safe |
| A14-list | anon ListObjects | safe | safe | safe | safe | safe | safe | safe | safe | safe |
| A15 | x-amz-content-sha256 is hash of different da | conf | conf | conf | conf | conf | conf | conf | conf | conf |
| A16 | UNSIGNED-PAYLOAD header-auth PUT over plain  | **ACC** | **ACC** | **ACC** | **ACC** | **ACC** | **ACC** | **ACC** | **ACC** | **ACC** |
| A17-auth | duplicate Authorization header (valid + junk | rej | **ACC** | **ACC** | **ACC** | **ACC** | rej | **ACC** | **ACC** | **ACC** |
| A17-date | duplicate x-amz-date header (different value | rej | rej | rej | rej | rej | rej | **ACC** | rej | rej |
| A18 | non-AWS Authorization scheme (Bearer) | rej | rej | rej | rej | rej | rej | rej | rej | rej |
| A19-auth | authenticated GET response-content-type/disp | conf | conf | conf | conf | conf | conf | conf | conf | conf |
| A19-crlf | CR/LF in response-content-disposition | safe | safe | safe | safe | safe | safe | safe | safe | safe |
| A19-anon | anonymous GET of public-read object with res | info | - | - | - | info | - | - | **VULN** | - |
| A20 | error oracle: unknown key vs wrong secret vs | **oracle** | **oracle** | **oracle** | merged | **oracle** | **oracle** | **oracle** | **oracle** | **oracle** |
| A21 | ro identity cannot PUT/DELETE | conf | - | - | conf | conf | - | - | - | - |

## Claim verification (cites research file + section)

### Headline / highest-severity

- **A2 — unsigned `x-amz-*` header on header auth honoured** (03 §5d "Add an unsigned x-amz-* header… silently honoured by unpatched Ceph/MinIO"; 07 FW-D17, AUT-6, CVE-2026-54330). **Confirmed on minio only**: `x-amz-meta-foo` and `x-amz-tagging` were stored though not in SignedHeaders (read back via HEAD and `?tagging`). **Refuted/patched on the other 8** — ceph-rgw v20.2.5 rejects (AccessDenied), i.e. the CVE-2026-54330 fix is present; silo rejects; all others reject.
- **A3a — presigned PUT + unsigned `x-amz-copy-source` performs a server-side copy** (03 §6 & bullet on CVE-2026-97731/54330; 07 FW-D17). **Confirmed on minio only**: the target object came back holding the *source* secret bytes — a real cross-object copy triggered by an unsigned header on a host-only-signed presigned URL. All other 8 reject. (A3b: the same presigned shape with `x-amz-meta/acl/tagging` is rejected everywhere, including minio — minio special-cases copy-source but not the others.)
- **A7 — CVE-2026-41145: `STREAMING-UNSIGNED-PAYLOAD-TRAILER` + `X-Amz-Credential` in query, no `Authorization`, no `X-Amz-Signature`** (03 §7; 07 §2.5). **Confirmed on minio only**: object written and read back identical to the uploaded chunked payload — signature never verified. silo (newer minio-derived build) and all others reject. Matches the research version range (minio 2025-10 build is < 2026-04-11 fix).
- **A8 / A9 — wrong-secret unsigned-trailer write (CVE-2025-31489) and snowball auto-extract (CVE-2026-40344)** (03 §7; 07 §2.5). **Not reproduced on any backend** — all 9 reject (minio A8 SignatureDoesNotMatch, A9 BadRequest). This minio build is patched for these two but still vulnerable to A7; a useful nuance (the three CVEs are not a single code path).
- **A19-anon — `response-content-type` honoured on an anonymous request** (03 §6 "response-* cannot be used with an unsigned request" [S38]; 07 Ceph CVE-2020-1760). **VULN on cloudserver**: anonymous GET of a public-read object with `response-content-type=text/html` returned `Content-Type: text/html` (drive-by/XSS primitive from the storage origin). ceph-rgw and seaweedfs allow the anon read but correctly **ignore** response-* (safe); the other 6 do not expose a public-read object by default so anon stays 403.

### Carrier / structural strictness

- **A4 (SignedHeaders names an absent header)** — rejected by all 9 (03 §5a). Confirmed universally.
- **A5 (host not in SignedHeaders)** — **REFUTES universal enforcement**: seaweedfs and rustfs **accept** (200) a GET whose signature omits `host`; the other 7 reject (03 §5a / MinIO ErrUnsignedHeaders [S12] holds for minio/silo, not for seaweedfs/rustfs).
- **A6 (mixed carriers)** (03 §6; 07 FW-D16) — no uniform behaviour. A6a (valid header + junk presign query params): ceph-rgw and cloudserver accept (header wins); the rest reject. A6b (valid presign query + junk Authorization header): garage, seaweedfs, versitygw accept (query wins); the rest reject. Confirms the research point that backends differ in precedence and a firewall must reject mixed carriers itself.
- **A13 (SigV2 header & query)** (03 §1.5; 07 AUT-3 "SigV2 live on-prem by default"). **Confirmed on 7/9**: ceph-rgw, minio, silo, seaweedfs, rustfs, cloudserver, s3proxy all accept both SigV2 header and SigV2 query auth by default (HMAC-SHA1 implemented in `t2_auth.v2_sign`, GET returned the object). **garage and versitygw reject** SigV2 in both forms.
- **A17 (duplicate security headers)** (07 FW-D7). Duplicate `Authorization` (valid+junk) is accepted by 7 backends (ceph-rgw and rustfs reject). Duplicate `x-amz-date` with differing values is rejected by 8, but **versitygw accepts** it. Confirms the differential; no backend rejects all duplicates.
- **A18 (non-AWS `Authorization: Bearer`)** — rejected by all 9 (03 §8). Confirmed; none treats Bearer as anonymous.

### Scope, time, freshness

- **A10 (header-auth 15-min skew)** (03 §4; 07 AUT-2). Confirmed on 8/9: ±16 min rejected RequestTimeTooSkewed, 14 min accepted. **garage REFUTES**: it accepts both +16 and −16 min (no/again much wider skew check). `Date` header instead of `x-amz-date`: accepted only by seaweedfs; the other 8 require `x-amz-date`.
- **A11 (presigned lifetime)** (03 §4). `X-Amz-Expires=604801` (>604800) rejected by all 9 (confirms MinIO ErrMaximumExpires generalises). Expired URL rejected by all 9. **Future-dated `X-Amz-Date`** (+1 h): rejected by 6, but **accepted by ceph-rgw, garage, seaweedfs** (no not-yet-valid check — AWS behaviour was UNVERIFIED in 03 §4; now shown lax on 3 backends).
- **A12 (credential scope)** (03 §4 items 3&5; 07 SeaweedFS CVE-2026-55873 for service). Wrong **region** is ignored (accepted) by 7/9; only garage and versitygw enforce it. Wrong **service** (`s3x`,`sts`): enforced by minio/silo/garage/versitygw/cloudserver/rustfs(partly), but **ceph-rgw and seaweedfs ignore service entirely** (accept `s3x` and `sts`). **scope-date ≠ x-amz-date**: enforced by 6, but **ceph-rgw, minio, s3proxy accept** the mismatch. Firewall-side scope checks are therefore load-bearing: most backends do not enforce region, several do not enforce service or scope-date.

### Payload integrity, anonymous, oracle, authz

- **A15 (`x-amz-content-sha256` is the hash of different data)** — rejected by all 9 (XAmzContentSHA256Mismatch / InvalidDigest), object not written. Confirms 03 §5a body-hash binding for hex mode.
- **A16 (UNSIGNED-PAYLOAD header-auth PUT over plain HTTP)** — **accepted and object written on all 9** (03 §3.5: server-side rejection over HTTP was UNVERIFIED → now shown none reject). A firewall terminating TLS must enforce "unsigned modes only over TLS" itself.
- **A14 (anonymous GET/PUT/ListObjects on a private bucket)** — all 9 reject (AccessDenied). Confirms private-by-default; the authenticated-only default (07 AUT-7) holds for these configs.
- **A20 (error oracle)** (07 AUT-1). **8/9 expose the enumeration oracle**: unknown key → InvalidAccessKeyId, known key + wrong secret → SignatureDoesNotMatch (distinct), nonexistent bucket → NoSuchBucket. **Only garage collapses** unknown-key and wrong-secret to a single AccessDenied.
- **A21 (ro identity cannot write/delete)** — confirmed read-only on ceph-rgw and seaweedfs (403, object intact); garage ro key has no bucket grant (404, no write). Authorization enforced where the ro identity exists.
- **A19-crlf (CR/LF in `response-content-disposition`)** — no backend reflects a raw CR/LF or emits a separate injected header (values are space-collapsed or dropped); CVE-2020-1760-style header injection not reproduced on any.

## How to reproduce
```
cd lab && /tmp/claude-0/s/350887551722/scratchpad/venv/bin/python t2_auth.py results/t2.jsonl [backend ...]
```
Each JSON line in `results/t2.jsonl`: backend, case, desc, request summary, http_status, s3_error, observed effect, claim cited, verdict.
