# 02 - S3 request headers and query parameters: catalog, semantics, firewall relevance

Scope: research only. Ground truth for *modelled* headers/params is `research/catalog/s3_operations.json`
(botocore 1.44.21, API 2006-03-01, 119 operations, 133 distinct modelled request headers + `x-amz-meta-*` prefix map,
30 valued query params, 44 query markers). Everything not in the model is sourced from AWS docs or vendor docs/source
and cited. Claims that could not be confirmed against a primary source are marked **UNVERIFIED**.

Note on AWS doc URLs: the non-`API_*` pages of the S3 API Reference (SigV4, POST, error list, common headers) are now
served under `/AmazonS3/latest/developerguide/`; the old `/API/` URLs return a stub. Source keys used below:

| Key | URL |
|---|---|
| [SIG-HDR] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sig-v4-header-based-auth.html |
| [SIG-AUTH] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-auth-using-authorization-header.html |
| [SIG-STREAM] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-streaming.html |
| [SIG-TRAILER] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-streaming-trailers.html |
| [SIG-QUERY] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-query-string-auth.html |
| [POST] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/RESTObjectPOST.html |
| [POST-POLICY] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-HTTPPOSTConstructPolicy.html |
| [OPTIONS] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/RESTOPTIONSobject.html |
| [ERR] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/ErrorResponses.html |
| [REQ-HDR] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/RESTCommonRequestHeaders.html |
| [RESP-HDR] | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/RESTCommonResponseHeaders.html |
| [META] | https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingMetadata.html |
| [TAG] | https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-tagging.html |
| [SSE-C] | https://docs.aws.amazon.com/AmazonS3/latest/userguide/ServerSideEncryptionCustomerKeys.html |
| [COND-W] | https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html |
| [COND-D] | https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-deletes.html |
| [REQ-PAY] | https://docs.aws.amazon.com/AmazonS3/latest/userguide/ObjectsinRequesterPaysBuckets.html |
| [KEYS] | https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-keys.html |
| [ACL] | https://docs.aws.amazon.com/AmazonS3/latest/userguide/acl-overview.html |
| [INTEGRITY] | https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html |
| [API-x] | https://docs.aws.amazon.com/AmazonS3/latest/API/API_x.html (PutObject, GetObject, CopyObject, DeleteObject, HeadObject, PutObjectAcl) |
| [MINIO-GH] | https://github.com/minio/minio/blob/master/cmd/generic-handlers.go |
| [MINIO-RT] | https://github.com/minio/minio/blob/master/cmd/api-router.go |
| [MINIO-HDR] | https://github.com/minio/minio/blob/master/internal/http/headers.go |
| [SGRID-PUT] | https://docs.netapp.com/us-en/storagegrid/s3/put-object.html |
| [SGRID-KB] | https://kb.netapp.com/hybrid/SGRID/Protocols/Protocols_KBs/StorageGRID_http_501_error_due_to_x-amz-security-token_header_being_used |
| [CEPH-FE] | https://docs.ceph.com/en/latest/radosgw/frontends/ |
| [CEPH-CFG] | https://docs.ceph.com/en/latest/radosgw/config-ref/ |

Operation-class abbreviations used in tables:

| Abbrev | Operations (from catalog) |
|---|---|
| OBJ-WRITE | PutObject, CopyObject, CreateMultipartUpload |
| MPU | CreateMultipartUpload, UploadPart, UploadPartCopy, CompleteMultipartUpload, AbortMultipartUpload, ListParts, GetPart |
| OBJ-READ | GetObject, HeadObject (+ GetObjectAttributes, GetPart where stated) |
| COPY | CopyObject, UploadPartCopy |
| LIST | ListObjects, ListObjectsV2, ListObjectVersions, ListMultipartUploads |
| CFG-PUT | the 30+ `Put*`/`Update*`/`Create*MetadataConfiguration` bucket/object sub-resource writes with an XML body |
| ANY | all 119 operations except those listed |

---

## 1. Request headers by functional family

"Catalog ops" = exact operations whose model lists the header. "n/m" = not in the SDK model (protocol-level; added by
signer/HTTP layer), so the catalog cannot be used to allow-list them - they need a separate global rule set.

### 1.1 Authentication / signing / payload integrity (all n/m unless noted)

| Header | Value syntax / allowed values | Accepted on | Security relevance |
|---|---|---|---|
| `Authorization` | SigV4: `AWS4-HMAC-SHA256 Credential=<AKID>/<yyyymmdd>/<region>/s3/aws4_request, SignedHeaders=<lc;sorted;list>, Signature=<64 hex>`. SigV4A: `AWS4-ECDSA-P256-SHA256 ...`. SigV2 (legacy): `AWS <AKID>:<base64 HMAC-SHA1>`. Absent = anonymous. | ANY | Identifies principal, region, signed-header set. Parse to learn which headers are integrity-protected. Reject multiple auth mechanisms in one request (header + `X-Amz-Signature` query + POST policy); MinIO itself rejects this as "malicious" [MINIO-GH]. |
| `x-amz-date` | `YYYYMMDD'T'HHMMSS'Z'` (16 chars). Optional if `Date` is used; overrides `Date` when present [REQ-HDR]. | ANY signed | Replay window. S3 rejects skew with `RequestTimeTooSkewed` (403) [ERR]; window is 15 min (**UNVERIFIED** in fetched pages). |
| `Date` | RFC 7231 HTTP-date, or ISO 8601 basic if used for SigV4 signing [REQ-HDR]. | ANY | Same as above; SigV2 signs `Date`. |
| `x-amz-content-sha256` | Required on every SigV4 header-auth request [SIG-HDR]. One of: 64 lowercase hex; `UNSIGNED-PAYLOAD`; `STREAMING-UNSIGNED-PAYLOAD-TRAILER`; `STREAMING-AWS4-HMAC-SHA256-PAYLOAD`; `STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER`; `STREAMING-AWS4-ECDSA-P256-SHA256-PAYLOAD`; `STREAMING-AWS4-ECDSA-P256-SHA256-PAYLOAD-TRAILER` [SIG-AUTH]. | ANY signed | Tells the firewall whether the body is integrity-bound to the signature. `UNSIGNED-PAYLOAD` / `STREAMING-UNSIGNED-PAYLOAD-TRAILER` = body not covered by signature (policy decision: allow only over TLS / only for object data, never for CFG-PUT XML). It is the only `x-amz-*` header that need not be in `SignedHeaders` [SIG-HDR]. |
| `x-amz-security-token` | Opaque STS session token (base64-ish, typically 300-1500+ bytes; no documented max - **UNVERIFIED**). Must be signed [SIG-HDR]. | ANY signed | Bearer-like secret half; never log. StorageGRID returns 501 `XNotImplemented` on PUT with this header (at least some releases) [SGRID-KB]. Consumes a large share of the 8 KB header budget. |
| `x-amz-decoded-content-length` | Decimal integer = real object size; mandatory with any `STREAMING-*` payload [SIG-STREAM]. | PutObject, UploadPart (aws-chunked uploads) | Firewall must use this, not `Content-Length`, for object-size policy. StorageGRID does not verify it against the data [SGRID-PUT]. |
| `x-amz-trailer` | Comma list of trailer header names; documented values are `x-amz-checksum-<algo>` [SIG-TRAILER][INTEGRITY]. | PutObject, UploadPart with `*-TRAILER` payload | Announces headers that arrive *after* the body (`x-amz-checksum-*`, `x-amz-trailer-signature`). A header allow-list that only inspects the header block cannot validate these. Unsupported on StorageGRID [SGRID-PUT]. |
| `x-amz-sdk-checksum-algorithm` (catalog) | Enum `CRC32, CRC32C, SHA1, SHA256, CRC64NVME, SHA512, MD5, XXHASH64, XXHASH3, XXHASH128`. Must be accompanied by matching `x-amz-checksum-<algo>` or `x-amz-trailer`, else 400 [API-PutObject]. | 34 ops: PutObject, UploadPart, DeleteObjects, RestoreObject, PutObjectAnnotation, UpdateObjectEncryption, all CFG-PUT | Integrity only. Unsupported on StorageGRID [SGRID-PUT]. |
| `x-amz-checksum-{crc32,crc32c,crc64nvme,sha1,sha256,sha512,md5,xxhash64,xxhash3,xxhash128}` (catalog) | Base64 of the raw digest (crc32/crc32c: 8 chars; crc64nvme/xxhash64/xxhash3: 12; sha1: 28; md5/xxhash128: 24; sha256: 44; sha512: 88). Composite MPU checksums carry a `-<parts>` suffix on CompleteMultipartUpload [INTEGRITY]. | PutObject, UploadPart, CompleteMultipartUpload, PutObjectAnnotation | Integrity. Also sent as trailer. The sha512/md5/xxhash* variants are recent; on-prem stores mostly lack them (StorageGRID lists md5/sha1/sha512/xxhash* as unsupported [SGRID-PUT]). |
| `x-amz-checksum-algorithm` (catalog) | Same enum as above. | CopyObject, CreateMultipartUpload | Chooses stored checksum algorithm. |
| `x-amz-checksum-type` (catalog) | `COMPOSITE` \| `FULL_OBJECT` | CreateMultipartUpload, CompleteMultipartUpload | Low. |
| `x-amz-checksum-mode` (catalog) | `ENABLED` | GetObject, HeadObject, GetPart, GetObjectAnnotation | Low (asks S3 to return checksums). |
| `x-amz-mp-object-size` (catalog) | integer | CompleteMultipartUpload | Size assertion; low. |

Presigned-URL equivalents (query string, n/m): `X-Amz-Algorithm`, `X-Amz-Credential`, `X-Amz-Date`,
`X-Amz-Expires` (integer 1..604800), `X-Amz-SignedHeaders`, `X-Amz-Signature`, `X-Amz-Security-Token` [SIG-QUERY].
SigV2 presign: `AWSAccessKeyId`, `Signature`, `Expires`. Payload is always `UNSIGNED-PAYLOAD` for presigned URLs
[SIG-QUERY]. Any modelled `x-amz-*` request header may alternatively be supplied as a signed query parameter in a
presigned URL (documented for `x-amz-request-payer` [REQ-PAY]; general rule in [SIG-QUERY]: "If you add a signed header
that is also a signed query parameter...") - so header policy must also be applied to same-named query parameters.

### 1.2 Standard HTTP entity / transfer / conditional headers

| Header | Value syntax | Catalog ops | Security relevance |
|---|---|---|---|
| `Host` (n/m) | endpoint or `<bucket>.<endpoint>` | ANY | Always signed. Determines bucket in virtual-host style. Proxy must not rewrite (section 4). |
| `Content-Length` | decimal; with aws-chunked = encoded body length incl. chunk metadata [SIG-STREAM] | PutObject, UploadPart, WriteGetObjectResponse (model); in practice every request with a body | Size enforcement, request smuggling (CL vs TE conflict). `MissingContentLength` 411 if absent [ERR]. |
| `Transfer-Encoding` (n/m) | `chunked`; allowed with aws-chunked signing; if value other than `identity`, `Content-Length` must be omitted [SIG-STREAM] | PutObject, UploadPart | Smuggling vector; hop-by-hop. StorageGRID: supported only together with aws-chunked [SGRID-PUT]. |
| `Content-MD5` | base64 of 16-byte MD5 = exactly 24 chars | 30 ops: PutObject, UploadPart, PutObjectAcl/Tagging/Retention/LegalHold/LockConfiguration, PutObjectAnnotation, UpdateObjectEncryption, PutPublicAccessBlock, all `PutBucket*` with body, metadata-table ops | Must be signed if present [SIG-HDR]. `Content-MD5` or `x-amz-sdk-checksum-algorithm` is *required* for uploads with Object Lock retention [API-PutObject]. Catalog `requestChecksumRequired=true` for DeleteObjects and nearly all CFG-PUT. |
| `Content-Type` | MIME type | OBJ-WRITE (stored as object metadata) | Stored and replayed to browsers -> stored-XSS / content-spoofing if bucket is web-reachable. For POST uploads it is `multipart/form-data; boundary=...` and is the dispatch discriminator. |
| `Content-Encoding` | token list. `aws-chunked` signals SigV4 streaming body; may be combined: `aws-chunked,gzip`; S3 strips `aws-chunked` before storing [SIG-STREAM] | OBJ-WRITE | Firewall must de-frame aws-chunked to inspect body. Stored value replayed on GET. |
| `Content-Disposition`, `Content-Language`, `Cache-Control`, `Expires` | RFC 9110/9111 values | OBJ-WRITE | Stored and replayed on GET; `Content-Disposition` controls download vs inline rendering; `Cache-Control` can cause cache poisoning on downstream caches. |
| `Expect` (n/m) | `100-continue` only [REQ-HDR] | any with body | Proxy must handle 100-continue correctly; do not buffer 5 GB bodies waiting. |
| `Range` | `bytes=a-b` / `bytes=a-` / `bytes=-n`; S3 does **not** support multiple ranges per GET [API-GetObject] | GetObject, HeadObject, GetPart | Reject multi-range (`,`) - not valid for S3, classic DoS vector on other servers. Cannot be combined meaningfully with `partNumber`. |
| `If-Match` | ETag string (`"<hex>"`, `"<hex>-<N>"`); `*` accepted on DeleteObject [API-DeleteObject] | GetObject, HeadObject (read precondition); PutObject, CompleteMultipartUpload, CopyObject (conditional write); DeleteObject (conditional delete); RenameObject | Conditional writes: mismatch -> 412; race -> 409 `ConditionalRequestConflict` [API-PutObject]. StorageGRID lists `If-Match`/`If-None-Match` on PutObject as *unsupported*: either 501 or **silently accepted but non-functional** depending on config [SGRID-PUT] - a client relying on no-overwrite semantics is silently unprotected. |
| `If-None-Match` | Reads: ETag list. Writes: only `*` [API-PutObject][COND-W] | GetObject, HeadObject; PutObject, CompleteMultipartUpload, CopyObject; RenameObject | Write-once semantics. Firewall can *require* `If-None-Match: *` on PUT to enforce no-overwrite, but only if the backend honours it (see StorageGRID). |
| `If-Modified-Since`, `If-Unmodified-Since` | HTTP-date | GetObject, HeadObject, RenameObject | Low. |
| `x-amz-if-match-last-modified-time` | timestamp | DeleteObject (directory buckets only [API-DeleteObject]) | Conditional delete. |
| `x-amz-if-match-size` | long | DeleteObject (directory buckets only) | Conditional delete. |
| `x-amz-if-match-initiated-time` | timestamp | AbortMultipartUpload | Conditional abort (directory buckets). |
| `x-amz-object-if-match` | ETag | PutObjectAnnotation, DeleteObjectAnnotation | Precondition on parent object (catalog only; feature is new). |

### 1.3 Copy-source / rename-source family

| Header | Value syntax | Catalog ops | Security relevance |
|---|---|---|---|
| `x-amz-copy-source` (**required**) | URL-encoded `<bucket>/<key>[?versionId=<id>]` (optional leading `/`), or URL-encoded access-point ARN `arn:aws:s3:<region>:<acct>:accesspoint/<name>/object/<key>` [API-CopyObject] | CopyObject, UploadPartCopy | **Second resource hidden in a header.** Bucket/key/version ACLs enforced on the URL are bypassed unless the firewall decodes this header and applies the *read* policy to the source bucket/key. Double-decoding and path-normalisation (`..`, `%2f`) must match the backend. Also the dispatch discriminator PutObject vs CopyObject and UploadPart vs UploadPartCopy (catalog `dispatch_ambiguities.json`). |
| `x-amz-copy-source-range` | `bytes=first-last` (single range, both bounds required) | UploadPartCopy | Low. |
| `x-amz-copy-source-if-match`, `-if-none-match`, `-if-modified-since`, `-if-unmodified-since` | ETag / HTTP-date | CopyObject, UploadPartCopy | Low. |
| `x-amz-copy-source-server-side-encryption-customer-algorithm`, `-customer-key`, `-customer-key-MD5` | as SSE-C (1.4) | CopyObject, UploadPartCopy | Carries the *source* object's SSE-C key in clear (inside TLS). |
| `x-amz-source-expected-bucket-owner` | 12-digit account ID; mismatch -> 403 [API-CopyObject] | CopyObject, UploadPartCopy | Confused-deputy guard for source bucket. |
| `x-amz-metadata-directive` | `COPY` (default) \| `REPLACE` | CopyObject | `REPLACE` lets caller rewrite Content-Type/metadata of an existing object (self-copy = in-place metadata edit). |
| `x-amz-tagging-directive` | `COPY` \| `REPLACE` | CopyObject | `REPLACE` rewrites tags -> bypass of tag-based access control / lifecycle. |
| `x-amz-object-annotation-directive` | `COPY` \| `EXCLUDE` | CopyObject | Catalog only (new). |
| `x-amz-rename-source` (**required**) | source key path | RenameObject (`PUT ?renameObject`, directory buckets) | Same "hidden resource" issue as copy-source. |
| `x-amz-rename-source-if-match`, `-if-none-match`, `-if-modified-since`, `-if-unmodified-since` | ETag / date | RenameObject | Low. |
| `x-amz-client-token` | idempotency token string | RenameObject | Low. |

### 1.4 Server-side encryption family

| Header | Value syntax | Catalog ops | Security relevance |
|---|---|---|---|
| `x-amz-server-side-encryption` | `AES256` (SSE-S3) \| `aws:kms` (SSE-KMS) \| `aws:kms:dsse` (DSSE-KMS) \| `aws:fsx` \| `aws:backup` | PutObject, CopyObject, CreateMultipartUpload, CreateSession | Firewall can enforce "must be present and = X" (same as bucket policy `s3:x-amz-server-side-encryption`). Downgrade (`aws:kms` -> `AES256`) is a compliance issue. |
| `x-amz-server-side-encryption-aws-kms-key-id` | KMS key ID (UUID), key ARN, or alias [API-PutObject] | same 4 | Allow-list of permitted key ARNs. A foreign-account key ARN makes the object unreadable to the owner (ransom pattern). |
| `x-amz-server-side-encryption-context` | Base64 of UTF-8 JSON object of string pairs [API-PutObject] | same 4 | Opaque to simple regex; decode if policy needs it. Stored as metadata and passed to KMS. |
| `x-amz-server-side-encryption-bucket-key-enabled` | `true` \| `false` | same 4 | Cost/audit granularity only. |
| `x-amz-server-side-encryption-customer-algorithm` | `AES256` (only valid value) | 11 ops: PutObject, CopyObject, CreateMultipartUpload, UploadPart, UploadPartCopy, CompleteMultipartUpload, GetObject, HeadObject, GetObjectAttributes, ListParts, SelectObjectContent | SSE-C marker. All three SSE-C headers must appear together. |
| `x-amz-server-side-encryption-customer-key` | Base64 of a 256-bit key = exactly 44 chars ending `=` | same 11 | **Raw encryption key in a request header.** S3 rejects SSE-C over plain HTTP [SSE-C]; MinIO likewise (`ErrInsecureSSECustomerRequest`) [MINIO-GH]. The BIG-IP terminates TLS, so the key is visible to iRules, logs, HSL, tcpdump, AWAF request logs: must be masked everywhere and the server-side leg must be TLS. SSE-C with an attacker-chosen key on overwrite = ransomware primitive (object unreadable without the key). AWS disables SSE-C by default on new general purpose buckets since April 2026 (403 AccessDenied unless re-enabled via PutBucketEncryption) [SSE-C]. |
| `x-amz-server-side-encryption-customer-key-MD5` | Base64 MD5 of the raw key = 24 chars | same 11 | Key fingerprint; lets a firewall pin an allowed key without seeing other keys. |

### 1.5 ACL / grant / ownership family

| Header | Value syntax | Catalog ops | Security relevance |
|---|---|---|---|
| `x-amz-acl` | Enum `private, public-read, public-read-write, authenticated-read, aws-exec-read, bucket-owner-read, bucket-owner-full-control` | PutObject, CopyObject, CreateMultipartUpload, CreateBucket, PutBucketAcl, PutObjectAcl | `public-read`/`public-read-write` = anonymous access (AllUsers); `authenticated-read` = any AWS account [ACL]. Highest-value header to control. With BucketOwnerEnforced only `bucket-owner-full-control` or none is accepted, else 400 `AccessControlListNotSupported` [API-PutObject]. Unsupported on StorageGRID PutObject [SGRID-PUT]. |
| `x-amz-grant-read`, `x-amz-grant-read-acp`, `x-amz-grant-write-acp`, `x-amz-grant-full-control` | Comma list of `id="<canonical-id>"`, `uri="<group-uri>"`, `emailAddress="<addr>"` [API-PutObjectAcl] | same 6 as `x-amz-acl` | Equivalent to an ACL body. Public if value contains `uri="http://acs.amazonaws.com/groups/global/AllUsers"` or `.../AuthenticatedUsers` [ACL]. `write-acp`/`full-control` to a third party = permanent takeover of the object ACL. |
| `x-amz-grant-write` | same syntax | CreateBucket, PutBucketAcl, PutObjectAcl only | Bucket-level write grant. |
| `x-amz-object-ownership` | `BucketOwnerPreferred` \| `ObjectWriter` \| `BucketOwnerEnforced` | CreateBucket | Anything other than `BucketOwnerEnforced` re-enables ACLs. |
| `x-amz-confirm-remove-self-bucket-access` | boolean | PutBucketPolicy | Confirms a policy that locks the caller out - lock-out / sabotage indicator. |

Note: the same grants can be sent in the XML body of `PUT ?acl`; header control alone is insufficient (see body findings).

### 1.6 Object Lock / retention / legal hold

| Header | Value syntax | Catalog ops | Security relevance |
|---|---|---|---|
| `x-amz-object-lock-mode` | `GOVERNANCE` \| `COMPLIANCE` | OBJ-WRITE | `COMPLIANCE` is irreversible until retain date - storage-exhaustion / cost DoS if abused with far-future dates. |
| `x-amz-object-lock-retain-until-date` | ISO 8601 timestamp | OBJ-WRITE | Policy: max retention horizon. |
| `x-amz-object-lock-legal-hold` | `ON` \| `OFF` | OBJ-WRITE | Indefinite immutability. |
| `x-amz-object-lock-event-hold` | `ON` \| `OFF` | OBJ-WRITE | Catalog + [API-PutObject] (new feature). |
| `x-amz-object-lock-event-hold-duration-days` / `-years` | integer; mutually exclusive [API-PutObject] | OBJ-WRITE | As above. |
| `x-amz-bypass-governance-retention` | `true` \| `false` | DeleteObject, DeleteObjects, PutObjectRetention | **Overrides GOVERNANCE-mode WORM.** Backend additionally requires `s3:BypassGovernanceRetention` [API-DeleteObject]; firewall should default-deny `true` (defence in depth vs over-broad IAM/on-prem policies). |
| `x-amz-bucket-object-lock-enabled` | boolean | CreateBucket | Irreversible bucket property. |
| `x-amz-bucket-object-lock-token` | opaque token | PutObjectLockConfiguration, PutBucketReplication | Enables lock on existing bucket. |

### 1.7 Storage class, tagging, redirect, metadata

| Header | Value syntax | Catalog ops | Security relevance |
|---|---|---|---|
| `x-amz-storage-class` | Enum `STANDARD, REDUCED_REDUNDANCY, STANDARD_IA, ONEZONE_IA, INTELLIGENT_TIERING, GLACIER, DEEP_ARCHIVE, OUTPOSTS, GLACIER_IR, SNOW, EXPRESS_ONEZONE, FSX_OPENZFS, FSX_ONTAP, AWS_BACKUP_WARM, AWS_BACKUP_LOW_COST_WARM` | OBJ-WRITE | Cost and availability: archive classes make data non-readable without restore (hours) and add minimum-duration charges; `REDUCED_REDUNDANCY`/`ONEZONE_IA` lower durability. On-prem meaning differs: StorageGRID accepts only `STANDARD`/`REDUCED_REDUNDANCY` and uses it for ingest-copy count [SGRID-PUT]; MinIO supports `STANDARD`/`REDUCED_REDUNDANCY` mapped to EC parity (**UNVERIFIED** here); Ceph maps it to placement-target storage classes (**UNVERIFIED** here). Per-backend enum needed. |
| `x-amz-tagging` | URL-query-encoded `k1=v1&k2=v2` [API-PutObject]; max 10 tags, key <= 128, value <= 256 Unicode chars, case-sensitive, unique keys [TAG] | OBJ-WRITE | Tags drive ABAC (`s3:ExistingObjectTag`), lifecycle and replication filters; caller-controlled tags can grant access to, or expire, the object. `aws:`-prefixed (system) tags rejected with `InvalidTag` [ERR]. |
| `x-amz-website-redirect-location` | `/key` in same bucket, or `http://`/`https://` URL [API-PutObject]; 2 KB limit (**UNVERIFIED**, not on fetched page) | OBJ-WRITE | **Open redirect / phishing**: any object on a website endpoint can 301 to an attacker URL. Not copied by `x-amz-metadata-directive: COPY` [API-CopyObject]. StorageGRID returns `XNotImplemented` [SGRID-PUT]. |
| `x-amz-meta-*` | Name: lowercase-stored token; value: US-ASCII recommended; non-ASCII is RFC 2047 decoded/encoded [META]. Sum of UTF-8 bytes of all keys+values <= 2 KB [META] | PutObject, CopyObject, CreateMultipartUpload, WriteGetObjectResponse (prefix map) | Free-form stored data replayed as response headers on GET/HEAD: header-injection / response-splitting if CR/LF survives, covert channel, backend-specific triggers (MinIO: `x-amz-meta-snowball-auto-extract: true` makes a PUT unpack a tar server-side, with `x-amz-meta-minio-snowball-prefix` etc. [MINIO-RT][MINIO-HDR]; StorageGRID: `x-amz-meta-creation-time` drives ILM reference time [SGRID-PUT]). Duplicate names are joined with commas [META]. |
| `x-amz-write-offset-bytes` | long; must equal current object size, `0` creates [API-PutObject] | PutObject (S3 Express One Zone directory buckets only) | Turns PUT into **append** - breaks "PUT replaces whole object" assumption of content scanning. MinIO explicitly rejects any PUT carrying this header [MINIO-RT]. |

### 1.8 Ownership assertion, billing, MFA, misc. control headers

| Header | Value syntax | Catalog ops | Security relevance |
|---|---|---|---|
| `x-amz-expected-bucket-owner` | 12-digit AWS account ID; mismatch -> 403 [API-CopyObject] | 113 of 119 ops (all except CreateBucket, CreateSession, ListBuckets, ListDirectoryBuckets, RenameObject, WriteGetObjectResponse) | Protective (bucket-sniping guard). Safe to allow; firewall may pin to the known owner ID. On-prem stores have no account IDs in this form - behaviour **UNVERIFIED**. |
| `x-amz-request-payer` | `requester` | 35 object-level ops (see catalog) + GetBucketAccelerateConfiguration | Caller accepts charges on Requester-Pays buckets; without it 403 [REQ-PAY]. Cost-shifting: an internal principal can be induced to pay egress for a third-party bucket. Meaningless on-prem. Can also appear as query parameter in presigned URLs [REQ-PAY]. |
| `x-amz-mfa` | `<device serial or ARN><space><6-digit code>` [API-DeleteObject] | DeleteObject, DeleteObjects, PutBucketVersioning | Contains a live OTP: mask in logs. Presence marks high-impact operations (permanent version delete, changing MFA-Delete). |
| `x-amz-object-attributes` (**required**) | comma list of `ETag, Checksum, ObjectParts, StorageClass, ObjectSize` (enum values from AWS docs; catalog types it only as `list`) | GetObjectAttributes | Low. |
| `x-amz-max-parts`, `x-amz-part-number-marker` | integer | GetObjectAttributes | Low. |
| `x-amz-optional-object-attributes` | list; documented value `RestoreStatus` | ListObjects, ListObjectsV2, ListObjectVersions | Low. |
| `x-amz-skip-destination-validation` | boolean | PutBucketNotificationConfiguration | Skips validation of notification targets - data-exfil configuration helper. |
| `x-amz-transition-default-minimum-object-size` | `varies_by_storage_class` \| `all_storage_classes_128K` | PutBucketLifecycleConfiguration | Low. |
| `x-amz-bucket-namespace` | `account-regional` \| `global` | CreateBucket | Catalog only (new). |
| `x-amz-create-session-mode` | `ReadOnly` \| `ReadWrite` | CreateSession (S3 Express) | Session privilege level. |
| `x-amz-request-route`, `x-amz-request-token` (**required**), `x-amz-fwd-status`, `x-amz-fwd-error-code`, `x-amz-fwd-error-message`, `x-amz-fwd-header-*` (38 headers) | see catalog | WriteGetObjectResponse only (S3 Object Lambda; different host `*.s3-object-lambda.*`, unsigned body) | Not applicable to a storage front-end; block the operation and the whole `x-amz-fwd-*` family unless Object Lambda is in scope. |

---

## 2. Query parameters

### 2.1 Valued query parameters (catalog)

| Parameter | Syntax / limits | Catalog ops | Security relevance |
|---|---|---|---|
| `versionId` | opaque string or `null`; URL-safe [RESP-HDR] | 19 ops: Get/Head/DeleteObject, Get/PutObjectAcl, Get/Put/DeleteObjectTagging, Get/PutObjectRetention, Get/PutObjectLegalHold, GetObjectAttributes, RestoreObject, UpdateObjectEncryption, annotation ops. Also inside `x-amz-copy-source`. | `DELETE ?versionId=` is a **permanent** delete (bypasses delete-marker protection); `GET ?versionId=` reads superseded data. Separate policy from the unversioned form. |
| `partNumber` | integer 1..10000 | **required**: UploadPart, UploadPartCopy, GetPart; optional: GetObject, HeadObject | Dispatch discriminator (with `uploadId`) PutObject vs UploadPart. On GET it is a ranged read. |
| `uploadId` | opaque string | **required**: UploadPart, UploadPartCopy, CompleteMultipartUpload, AbortMultipartUpload, ListParts, GetPart | Dispatch discriminator (GetObject vs ListParts, DeleteObject vs AbortMultipartUpload, POST object). |
| `response-content-type`, `response-content-disposition`, `response-content-encoding`, `response-content-language`, `response-cache-control`, `response-expires` | free header values (`response-expires` = HTTP-date) | GetObject, HeadObject | **Caller-controlled response headers.** "You must sign the request ... cannot be used with an unsigned (anonymous) request" [API-GetObject]. Risk is in *presigned URLs*: whoever mints the URL chooses e.g. `response-content-type=text/html` + `response-content-disposition=inline` and gets script execution in the storage origin (XSS / content spoofing); `response-content-encoding` can make clients mis-decode; `response-cache-control` can poison shared caches. A firewall should (a) reject them on unsigned requests (on-prem stores may not enforce the AWS rule - **UNVERIFIED** for MinIO/Ceph/StorageGRID/ECS), (b) restrict values (MIME allow-list, forbid CR/LF, force `attachment`). |
| `prefix` | UTF-8 string (<= key limit 1024 bytes) | LIST, ListBuckets | Enumeration scope; policy hook (per-user prefix). |
| `delimiter` | string (usually `/`) | LIST | Low. |
| `encoding-type` | `url` | LIST | Low. |
| `max-keys` | integer; S3 returns at most 1000 | ListObjects, ListObjectsV2, ListObjectVersions | Bound 0..1000; negative/huge values are fuzzing indicators. |
| `marker`, `start-after`, `continuation-token`, `key-marker`, `version-id-marker`, `upload-id-marker`, `part-number-marker` | key string / opaque token / integer | LIST family, ListParts, List*Configurations, ListBuckets, ListDirectoryBuckets | Low; length-bound. |
| `fetch-owner` | `true` \| `false` | ListObjectsV2 | Discloses owner IDs. |
| `max-parts`, `max-uploads` | integer (S3 max 1000) | ListParts / ListMultipartUploads | Low. |
| `max-buckets`, `bucket-region` | integer (1..10000) / region string | ListBuckets | Account-wide enumeration. |
| `max-directory-buckets` | integer | ListDirectoryBuckets | n/a on-prem. |
| `id` (**required**) | configuration ID string | Get/Put/Delete of analytics, inventory, metrics, intelligent-tiering configurations | Low. |
| `annotationName` (**required**), `annotation-prefix`, `max-annotation-results` | string / integer | Put/Get/DeleteObjectAnnotation, ListObjectAnnotations | Catalog only (new). |

### 2.2 Query markers (sub-resource selectors, catalog - 44)

`abac, accelerate, acl, analytics, annotation, attributes, cors, default-storage-class, delete, encryption,
intelligent-tiering, inventory, legal-hold, lifecycle, list-type=2, location, logging, metadataAnnotationTable,
metadataConfiguration, metadataInventoryTable, metadataJournalTable, metadataTable, metrics, notification, object-lock,
ownershipControls, part, policy, policyStatus, publicAccessBlock, renameObject, replication, requestPayment, restore,
retention, select, select-type=2, session, tagging, torrent, uploads, versioning, versions, website`

These are the operation selectors; a default-deny firewall allow-lists `(method, level, marker)` tuples. Markers are
case-sensitive. Markers that carry no value may arrive as `?acl`, `?acl=` (both forms occur in SDKs).

### 2.3 Query parameters not in the model

| Parameter | Origin | Treatment |
|---|---|---|
| `X-Amz-Algorithm`, `X-Amz-Credential`, `X-Amz-Date`, `X-Amz-Expires`, `X-Amz-SignedHeaders`, `X-Amz-Signature`, `X-Amz-Security-Token` | SigV4 presigned URL [SIG-QUERY] | Global allow on any operation; validate syntax; `X-Amz-Expires` 1..604800; require all-or-none of the mandatory six. |
| `AWSAccessKeyId`, `Signature`, `Expires` | SigV2 presigned URL | Allow only if SigV2 is permitted at all. |
| `x-id` | Added by AWS SDK for JavaScript v3 / Go v2 presigners and some serializers as `x-id=<OperationName>`; part of the signed canonical query; S3 ignores it (**UNVERIFIED** in AWS docs; observable in SDK output) | Allow; value must match `^[A-Za-z]+$`. Do **not** trust it for operation identification (client-controlled, not interpreted by S3). |
| `x-amz-*` header names used as query params (`x-amz-request-payer`, `x-amz-checksum-*`, `x-amz-server-side-encryption*`, `x-amz-acl`, ...) | Presigned URLs with hoisted headers [REQ-PAY][SIG-QUERY] | Apply the header policy of section 1 to the same-named query parameter (case-insensitive name match). |
| `x-amz-user-agent`, `X-Amz-User-Agent` | Browser SDKs | Allow, length-bound. |

---

## 3. Headers and inputs not in the SDK model

| Item | Direction | Notes |
|---|---|---|
| `x-amz-user-agent` | req | Browser SDKs (cannot set `User-Agent`). It is an `x-amz-*` header, therefore it **must be signed** [SIG-HDR]. Free text, harmless; allow with length bound. |
| `User-Agent` | req | Unsigned normally. Do not rewrite if listed in `SignedHeaders`. |
| `amz-sdk-invocation-id` | req | UUID per logical call (SDK retry tracking). Not `x-amz-*`; SDKs usually sign it. Allow `^[0-9a-f-]{36}$`. |
| `amz-sdk-request` | req | `attempt=N; max=M[; ttl=...]`. Usually signed by SDKs. Allow, length-bound. |
| `x-amz-api-version` | req | Sent by some SDKs/clients (`2006-03-01`). Signed (x-amz-*). S3 behaviour on other values **UNVERIFIED**. Allow exact `2006-03-01`. |
| `x-amzn-trace-id` | req | X-Ray trace header some SDK runtimes add. Not `x-amz-`; **UNVERIFIED** whether signed. Allow, length-bound. |
| `x-amz-expected-bucket-owner`, `x-amz-source-expected-bucket-owner` | req | These *are* in the model (section 1.8 / 1.3); listed here only because the task asked: 12-digit ID, 403 on mismatch. |
| `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers` | req | CORS. Preflight = `OPTIONS /{key}` with `Origin` + `Access-Control-Request-Method` (required) and optional `Access-Control-Request-Headers`; **unauthenticated, not in the operation model**; 403 if no CORS config on bucket [OPTIONS]. `Origin` also appears on the actual (signed) request and affects response `Access-Control-*`/`Vary`. Firewall needs an explicit OPTIONS rule (allow/deny per bucket, origin allow-list) because the op-dispatch table has no entry. |
| `x-amz-id-2`, `x-amz-request-id` | resp | Request correlation IDs [RESP-HDR]. Keep (needed for support) and log; they do fingerprint the backend. |
| POST form fields (browser upload, `POST /{bucket}` `multipart/form-data`) | req body | Not an SDK-model operation. Fields mirror headers: `key`, `acl`, `Cache-Control`, `Content-Type`, `Content-Disposition`, `Content-Encoding`, `Expires`, `success_action_redirect` / `redirect`, `success_action_status` (200/201/204), `tagging` (XML, not query-encoded), `x-amz-storage-class`, `x-amz-meta-*`, `x-amz-security-token`, `x-amz-website-redirect-location`, `x-amz-server-side-encryption*` (incl. SSE-C key fields), `x-amz-checksum-*`, auth fields `policy`, `x-amz-algorithm`, `x-amz-credential`, `x-amz-date`, `x-amz-signature` (SigV2: `AWSAccessKeyId`, `signature`), and `file` which must be last [POST][POST-POLICY]. Fields prefixed `x-ignore-` are ignored by S3 [POST-POLICY]. Without `policy` the request is anonymous [POST]. **All header-borne risks (ACL, redirect, SSE-C key, storage class, metadata) recur inside the multipart body**, invisible to header rules; `success_action_redirect` is an additional open-redirect. Pre-file fields limited: `MaxPostPreDataLengthExceededError` (400) [ERR]; 20 KB figure **UNVERIFIED**. |
| SigV4 chunk metadata / trailers | req body | `;chunk-signature=` per chunk, trailing `x-amz-checksum-*` and `x-amz-trailer-signature` after the last chunk [SIG-TRAILER]. Body-level "headers". |
| Backend-specific request headers | req | MinIO: `x-minio-*` (e.g. `x-minio-force-delete` = delete non-empty bucket, `x-minio-source-replication-request`, `x-minio-source-mtime`, `x-minio-source-etag`, `X-Minio-Source-Proxy-Request`) [MINIO-HDR]; `X-Minio-Internal-*` is rejected by MinIO itself (`ErrUnsupportedMetadata`) [MINIO-GH]. Ceph RGW: `x-rgw-*`, `x-amz-meta` plus `rgw_extended_http_attrs` and `rgwx-*` query params for multisite (**UNVERIFIED** list). Dell ECS: `x-emc-*` extensions (**UNVERIFIED** list). These are *not* `x-amz-*` so they are not forced into the signature; a default-deny on unknown headers must cover them. |
| `X-Forwarded-For`, `X-Real-IP`, `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host` | req | See section 5. |

---

## 4. Security-sensitive headers/parameters a firewall policy should control explicitly

| # | Header / parameter | Why | Suggested default |
|---|---|---|---|
| 1 | `x-amz-acl`, `x-amz-grant-*` (and POST `acl`) | Public or cross-account exposure in one header; `grant-write-acp`/`full-control` hands over ACL ownership | Allow only `private` / `bucket-owner-full-control`; deny grant headers containing `AllUsers`/`AuthenticatedUsers` URIs or any `emailAddress=`; ideally deny all `x-amz-grant-*`. |
| 2 | `x-amz-bypass-governance-retention` | Defeats GOVERNANCE WORM | Deny `true` except for a named admin identity. |
| 3 | `x-amz-server-side-encryption-customer-key` and `x-amz-copy-source-...-customer-key` | Raw key visible to the TLS-terminating proxy; attacker-supplied key on overwrite = ransomware | Deny SSE-C unless required; if allowed: never log, require TLS on both legs, optionally pin `...-customer-key-MD5` values. |
| 4 | `x-amz-server-side-encryption`, `...-aws-kms-key-id`, `...-context` | Encryption downgrade; foreign KMS key makes data unreadable to owner | Enforce required value / allow-listed key ARNs per bucket. |
| 5 | `x-amz-website-redirect-location` (and POST `success_action_redirect`, `redirect`) | Stored open redirect / phishing from a trusted domain | Deny, or restrict to relative `/...` targets or an allow-listed host set. |
| 6 | `x-amz-copy-source`, `x-amz-rename-source`, `x-amz-copy-source-range` | Reads a second bucket/key/version not present in the URL; cross-bucket exfiltration or policy bypass | Decode once, normalise, apply the caller's *read* policy to source bucket/key/versionId; deny access-point ARNs unless needed. |
| 7 | `x-amz-metadata-directive`, `x-amz-tagging-directive` | In-place rewrite of Content-Type/metadata/tags via self-copy | Treat `REPLACE` as a metadata-write permission. |
| 8 | `x-amz-mfa` | Contains OTP; gates permanent deletes and versioning changes | Mask in logs; allow only on DeleteObject/DeleteObjects/PutBucketVersioning. |
| 9 | `x-amz-storage-class` | Cost, durability, retrieval latency (archive = data temporarily unavailable) | Per-backend allow-list (e.g. `STANDARD` only). |
| 10 | `x-amz-tagging` (and `PUT ?tagging`, POST `tagging`) | Tags feed ABAC, lifecycle expiry, replication | Enforce count <= 10, key <= 128, value <= 256; optionally reserve tag-key prefixes that clients may not set. |
| 11 | `response-*` query overrides | Presigned-URL XSS / content spoofing / cache poisoning | Deny on unsigned requests; restrict `response-content-type` to a safe MIME allow-list; reject CR/LF and control chars; optionally force `response-content-disposition=attachment`. |
| 12 | `x-amz-meta-*` | Size abuse, header injection on replay, backend-specific triggers (MinIO snowball auto-extract, StorageGRID `creation-time`) | Name `^x-amz-meta-[a-z0-9._-]+$`; value printable ASCII; total <= 2 KB; deny-list backend trigger names. |
| 13 | `x-amz-request-payer` | Cost-shifting to the caller's account | Deny on-prem; on AWS allow only where Requester Pays is expected. |
| 14 | `x-amz-object-lock-mode`, `...-retain-until-date`, `...-legal-hold`, `...-event-hold*` | Irreversible retention -> storage/cost DoS | Cap retain-until horizon; restrict `COMPLIANCE`. |
| 15 | `versionId` on DELETE; `x-amz-bucket-object-lock-enabled`; `x-amz-object-ownership`; `x-amz-confirm-remove-self-bucket-access`; `x-amz-skip-destination-validation` | Permanent deletion / irreversible or lock-out bucket configuration | Admin-only. |
| 16 | `x-amz-write-offset-bytes` | Append changes object after content inspection | Deny unless S3 Express append is a requirement. |
| 17 | `x-amz-content-sha256: UNSIGNED-PAYLOAD` / `STREAMING-UNSIGNED-PAYLOAD-TRAILER` | Body not bound to signature (MITM between client and proxy can alter it; relevant if any non-TLS hop) | Deny over HTTP; deny for CFG-PUT/DeleteObjects bodies. |
| 18 | `Content-Type`, `Content-Disposition`, `Content-Encoding`, `Cache-Control` on OBJ-WRITE | Stored and replayed to browsers | MIME allow-list for web-exposed buckets. |
| 19 | `Range` | Multi-range not supported by S3 | Allow only single `bytes=` range. |
| 20 | `x-amz-security-token`, `Authorization`, `X-Amz-Signature`, `X-Amz-Credential`, `X-Amz-Security-Token` (query), POST `policy`/`x-amz-signature` | Credentials material | Never log in clear; presigned URLs leak via Referer/access logs. |
| 21 | Backend-proprietary headers (`x-minio-*`, `x-rgw-*`, `x-emc-*`, `X-Minio-Internal-*`) | Privileged or internal semantics (force-delete, replication impersonation) | Deny from clients. |
| 22 | Client-supplied `X-Forwarded-For` / `X-Real-IP` / `Forwarded` | Spoofs `aws:SourceIp` on backends that trust them (section 5) | Strip and re-insert, or deny. |

---

## 5. SigV4 signing constraints for a proxy

### 5.1 What must be signed

| Header | Signed? | Source |
|---|---|---|
| `host` | MUST | [SIG-HDR] |
| every `x-amz-*` header present in the request | MUST (only documented exception: `x-amz-content-sha256`, optional) | [SIG-HDR]: "the host header and all x-amz-* headers, excluding x-amz-content-sha256, are required" |
| `content-md5` | MUST if present | [SIG-HDR] |
| `x-amz-security-token` | MUST if used | [SIG-HDR] |
| `content-type` | Not required by current S3 text; generic SigV4 docs and most SDKs sign it. Treat as "usually signed". | [SIG-HDR] (list contains only host, Content-MD5, x-amz-*) |
| `content-length`, `content-encoding`, `range`, `if-*`, `cache-control`, `expect`, `user-agent`, `amz-sdk-*`, `accept-encoding` | Optional; client's choice ("you should consider including all the headers"). AWS streaming examples sign `content-encoding;content-length` [SIG-STREAM]. | [SIG-HDR] |
| Presigned URL | `host` MUST; any `x-amz-*` header that will be sent MUST; all query params except `X-Amz-Signature` are in the canonical query string | [SIG-QUERY] |
| SigV2 | `Content-MD5`, `Content-Type`, `Date`, all `x-amz-*` headers, plus a fixed list of sub-resource/`response-*` query params | RESTAuthentication page (developerguide) |

Consequences:

1. The exact signed set is per-request: parse `SignedHeaders=` (or `X-Amz-SignedHeaders`). Any header named there is
   **immutable** for the proxy: name (case-insensitive), value (after trim and inner-whitespace collapse), and its presence.
2. The canonical request also covers method, URI-encoded path (S3 does **not** normalise the path, and encodes each
   segment once) and the full sorted query string. The proxy must not: re-encode or normalise the path, collapse `//`,
   resolve `.`/`..`, change `%2F`/`+`/`%20` encoding, add/remove/reorder-with-change any query parameter, or switch
   path-style <-> virtual-host style (changes both `host` and path).
3. The proxy must not **add any `x-amz-*` header** to a signed request. AWS S3 rejects requests containing unsigned
   `x-amz-*` headers (403 `AccessDenied`, "There were headers present in the request which were not signed", with a
   `HeadersNotSigned` element). **UNVERIFIED** against docs (observed behaviour); on-prem stores vary - test per backend.
4. The proxy must not **remove** a signed header (signature mismatch) and should not remove unsigned `x-amz-*` headers
   silently either (changes semantics) - reject the request instead.
5. Body: when `x-amz-content-sha256` is a hex digest or `STREAMING-AWS4-*`, any body modification (incl. re-chunking of
   aws-chunked framing, decompression, charset changes) breaks the request. HTTP/1.1 `Transfer-Encoding: chunked`
   framing is a transport detail and may be changed *only if* `content-length`/`transfer-encoding` are not signed.
6. `Host`: BIG-IP must send the same `Host` value (including explicit `:port` if the client sent one) to the pool
   member, or the backend must be configured to know the external endpoint name. No host rewriting to node names.
7. A firewall can only "fix" a request by re-signing, which requires holding the secret key (out of scope) - so the
   only safe enforcement actions are **allow unchanged** or **reject**.
8. HTTP/2 on the client side: `:authority` maps to `host`; header names are already lowercase; ensure the BIG-IP
   HTTP/2 -> HTTP/1.1 gateway does not merge/split duplicate headers differently from what was signed
   (SigV4 canonicalises duplicates as comma-joined values). **UNVERIFIED** for BIG-IP specifics.

### 5.2 Hop-by-hop and commonly unsigned headers

| Header | Class | Proxy may change? |
|---|---|---|
| `Connection`, `Keep-Alive`, `Proxy-Connection`, `Proxy-Authorization`, `TE`, `Trailer`, `Upgrade` | hop-by-hop (RFC 9110 7.6.1) | Yes; never signed by sane clients. Reject `Upgrade`. |
| `Transfer-Encoding` | hop-by-hop | Only if not in `SignedHeaders`; AWS streaming example signs `content-length`, some clients sign `transfer-encoding`. Check per request. |
| `Expect` | end-to-end but usually unsigned | BIG-IP may answer 100-continue itself; if `expect` is in `SignedHeaders` it must still reach the backend unchanged. |
| `Accept`, `Accept-Encoding`, `User-Agent`, `Accept-Language`, `Referer`, `Cookie`, `Origin`, `Pragma` | end-to-end, normally unsigned (boto3 signs none of them; some SDKs sign `user-agent`/`accept-encoding` - check `SignedHeaders`) | Only if not signed. Recommend not touching. `Cookie` has no meaning for S3 - can be dropped/denied. |
| `Via`, `X-Forwarded-*`, `Forwarded`, `X-Real-IP` | proxy-added | See below. |

### 5.3 What BIG-IP inserts, and whether it is safe

| BIG-IP behaviour | Effect on SigV4 | Other risk |
|---|---|---|
| HTTP profile "Insert X-Forwarded-For" | Safe: not `x-amz-*`, and not signed unless the client deliberately put `x-forwarded-for` in `SignedHeaders` (then appending a value breaks the signature - treat a signed `x-forwarded-for` as an anomaly and reject). | Backends may use XFF as the client IP for policy conditions and logs: Ceph RGW via `rgw_remote_addr_param` (default `REMOTE_ADDR`, i.e. not trusted unless reconfigured) [CEPH-CFG]; MinIO derives source IP from `X-Forwarded-For`/`X-Real-IP`/`Forwarded` (**UNVERIFIED** in fetched source; documented MinIO behaviour for `aws:SourceIp`). BIG-IP by default *appends* to a client-supplied XFF -> client can spoof the left-most entry. Requirement: remove client-supplied XFF/X-Real-IP/Forwarded, then insert a single trusted value. |
| `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port` (iRule / policy inserted) | Safe for the signature. | Some backends use `X-Forwarded-Host`/`-Proto` to build redirect or presigned URLs or to validate `Host` (**UNVERIFIED** per backend). Strip client-supplied copies. |
| OneConnect / connection pooling, `Connection` rewriting | Safe (hop-by-hop). | - |
| Chunking mode (rechunk/unchunk), compression profile, HTTP/2 gateway | Body bytes unchanged if compression is off; `Content-Length`<->chunked conversion breaks clients that sign `content-length`/`transfer-encoding` only if the header value changes or disappears. Request-side: keep `Content-Length` as received ("preserve"). Response compression must be **off** (changes `Content-Length`/`ETag` semantics, breaks SDK checksum validation). | - |
| AWAF/ASM cookie insertion (`TS*` cookies), `Set-Cookie` | Response-side only; harmless to signature but meaningless to S3 clients. | Disable; SDKs ignore cookies, browsers would return them on presigned GETs. |
| `Via` insertion, `Server` rewrite | Safe. | - |
| Any insertion of `x-amz-*` | **Unsafe** (5.1 item 3). | - |
| SNAT | n/a | Backend sees BIG-IP self-IP: source-IP bucket policies need XFF handling as above. |

---

## 6. Response headers worth filtering or inspecting

| Response header | Seen on | Firewall interest |
|---|---|---|
| `x-amz-meta-*`, `x-amz-missing-meta` | GetObject, HeadObject | Attacker-stored values replayed to victims; validate charset (no CR/LF/NUL), size; optionally strip for anonymous/web traffic. RFC 2047 encoded-words appear for non-ASCII [META]. |
| `Content-Type`, `Content-Disposition`, `Content-Encoding`, `Content-Language`, `Cache-Control`, `Expires` | GetObject, HeadObject | Stored at upload or overridden by `response-*`. For browser-reachable buckets add `X-Content-Type-Options: nosniff` and consider forcing `Content-Disposition: attachment` and a restrictive `Content-Security-Policy` (response headers are not signed, proxy may add them). |
| `x-amz-website-redirect-location`, `Location` (301/302/307 from website endpoints or region redirects, POST `success_action_redirect` 303) | Get/HeadObject, POST | Open-redirect detection; restrict target hosts. |
| `Server` (`AmazonS3`, `MinIO`, `Ceph`...?), `x-amz-id-2`, `x-amz-request-id`, `x-minio-deployment-id`, `x-minio-version`*, `X-Minio-*`, `x-rgw-*`, `x-ntap-sg-*`, `x-emc-*` | all | Backend fingerprinting. `Server: AmazonS3` default per [RESP-HDR]; MinIO header names per [MINIO-HDR] (*`x-minio-version` etc. are defined in source; whether emitted on S3 API responses is **UNVERIFIED**); StorageGRID/ECS names **UNVERIFIED**. Keep `x-amz-request-id`/`x-amz-id-2` (support), strip or normalise the rest. |
| `ETag` | most object ops | Formats: `"<32 hex>"` = MD5 for single-part plaintext / SSE-S3 objects; `"<32 hex>-<N>"` for multipart; non-MD5 opaque value for SSE-KMS / SSE-C objects [META][RESP-HDR]. Do not let any compression/rewrite feature weaken (`W/`) or alter it - clients use it in `If-Match` and CompleteMultipartUpload bodies. |
| `x-amz-version-id` | Put/Get/Head/Delete/Copy/CompleteMPU | Discloses version IDs (needed for permanent delete). `null` when versioning suspended [RESP-HDR]. Log for audit. |
| `x-amz-delete-marker` | Get/Head/Delete | `true` with 404/405 on GET of a delete marker; audit signal. |
| `x-amz-restore`, `x-amz-archive-status`, `x-amz-storage-class`, `x-amz-expiration`, `x-amz-replication-status`, `x-amz-tagging-count`, `x-amz-mp-parts-count`, `x-amz-object-lock-mode`, `x-amz-object-lock-retain-until-date`, `x-amz-object-lock-legal-hold`, `x-amz-object-lock-event-hold*` | HeadObject / GetObject [API-HeadObject] | Internal lifecycle/retention configuration disclosure; usually fine for authenticated callers, consider stripping for anonymous. |
| `x-amz-server-side-encryption`, `x-amz-server-side-encryption-aws-kms-key-id`, `...-bucket-key-enabled`, `...-customer-algorithm`, `...-customer-key-MD5` | object ops | KMS key ARN disclosure (account ID, region, key ID). Can be used to *verify* encryption-at-rest policy on write responses. |
| `x-amz-checksum-*`, `x-amz-checksum-type` | object ops | Integrity; must not be altered. |
| `x-amz-request-charged` | Requester-Pays ops | `requester` - cost signal. |
| `Access-Control-Allow-Origin`, `-Allow-Methods`, `-Allow-Headers`, `-Expose-Headers`, `-Max-Age`, `-Allow-Credentials`, `Vary` | preflight and CORS responses [RESP-HDR][OPTIONS] | Backend bucket CORS config decides; firewall can enforce an origin allow-list by rejecting or stripping `Access-Control-Allow-Origin: *`. Note S3 omits `Allow-Credentials` when origin is `*` [RESP-HDR]. |
| `x-amz-bucket-region`, `x-amz-access-point-alias`, `x-amz-bucket-location-*` | HeadBucket | Topology disclosure. |
| Error bodies (`<Error><Code>..</Code><Resource>..</Resource><RequestId>..</HostId>`) | 4xx/5xx | Contain bucket/key and sometimes `StringToSign`/`CanonicalRequest` (SignatureDoesNotMatch) - reflects request data; sanitise or keep depending on client-debug needs. |

---

## 7. Size and count limits

| Item | Limit | Source / status |
|---|---|---|
| Total request headers (AWS) | "The PUT request header is limited to 8 KB in size" | [META]. Error `RequestHeaderSectionTooLarge` (400): "request header and query parameters ... exceed the maximum allowed size" [ERR]. Whether 8 KB is enforced on non-PUT requests and exactly how it is counted: **UNVERIFIED**. |
| User-defined metadata (AWS) | 2 KB = sum of UTF-8 bytes of each key and value | [META]; error `MetadataTooLarge` (400) [ERR]. Whether the `x-amz-meta-` prefix counts: **UNVERIFIED**. |
| "System-defined metadata" in PUT header (AWS) | 2 KB (US-ASCII bytes of keys+values) | [META] |
| Headers (MinIO) | 8 KiB total (sum of `len(key)+len(first value)` over all headers); user metadata 2 KiB incl. prefix; reject with `MetadataTooLarge` | [MINIO-GH] (code constants `maxHeaderSize`, `maxUserDataSize`) |
| Headers (Ceph RGW, beast frontend) | `max_header_size` default 16384, max 65536 bytes; per-attr limits via `rgw_max_attr_size`, `rgw_max_attr_name_len`, `rgw_max_attrs_num_in_req` (defaults release-dependent - **UNVERIFIED**) | [CEPH-FE][CEPH-CFG] |
| User metadata (StorageGRID) | 24 KiB | [SGRID-PUT] |
| Dell ECS | - | **UNVERIFIED** (not researched to a primary source) |
| Object key | 1024 bytes UTF-8; `KeyTooLongError` (400) | [KEYS][ERR] |
| Request URI / query string length | No documented AWS figure. Bounded in practice by key (1024 bytes -> up to 3072 chars percent-encoded) + query; S3 folds query size into `RequestHeaderSectionTooLarge` [ERR]. | **UNVERIFIED** numeric limit; recommend firewall limit ~8 KB for request line and test per backend. |
| Presigned URL lifetime | `X-Amz-Expires` 1..604800 s | [SIG-QUERY] |
| Object tags | 10 per object; key <= 128, value <= 256 Unicode chars; unique keys; case-sensitive (StorageGRID identical) | [TAG][SGRID-PUT] |
| aws-chunked chunk size | >= 8 KB except last chunk | [SIG-STREAM] |
| POST form | fields before `file` size-limited (`MaxPostPreDataLengthExceededError`); exactly one file (`IncorrectNumberOfFilesInPostRequest`) | [ERR]; 20 KB value **UNVERIFIED**. MinIO: form data up to 64 MiB [MINIO-GH]. |
| List page sizes | `max-keys`/`max-parts`/`max-uploads` <= 1000; `partNumber` 1..10000; DeleteObjects <= 1000 keys | AWS API reference (values not re-fetched in this pass: **UNVERIFIED** here) |
| SSE-C key | 256-bit -> 44 base64 chars; key-MD5 24 chars | derived from [API-PutObject] |
| Header count | No documented S3 limit | **UNVERIFIED**; set a firewall cap (e.g. 100). |

Recommended firewall posture: enforce the *strictest common* limits (8 KB headers, 2 KB metadata, 1024-byte key,
10 tags) unless a backend-specific profile relaxes them, so that a request accepted by the firewall is never
interpreted differently by a laxer backend.

---

## 8. Unknown header / unknown query parameter analysis

| Backend | Unknown `x-amz-*` header | Unknown non-amz header | Unknown query parameter | Known-but-unsupported feature | Status |
|---|---|---|---|---|---|
| AWS S3 | Must be signed; then ignored if not meaningful for the operation (e.g. `x-amz-user-agent`, `x-amz-api-version`). Unsigned -> 403 (HeadersNotSigned). | Ignored. | Ignored but part of the signature (e.g. SDK `x-id=`). Error codes `UnsupportedArgument`/`InvalidArgument` (400) exist for specific bad arguments [ERR]. | `NotImplemented` (501): "A header that you provided implies functionality that is not implemented" [ERR]. | Ignore-behaviour is observed practice, **UNVERIFIED** in docs. |
| MinIO | Ignored unless it matches a reject rule: `X-Minio-Internal-*` -> `ErrUnsupportedMetadata`; `x-amz-write-offset-bytes` on PUT -> error handler; SSE-C headers over non-TLS -> rejected [MINIO-GH][MINIO-RT]. | Ignored (but counted in 8 KiB limit; `x-minio-*` may be *acted on*) [MINIO-HDR]. | Unknown params ignored by router (gorilla/mux matches only declared queries) - **UNVERIFIED** by test; values containing `.`/`..` path segments are rejected for every param except `delimiter` [MINIO-GH]. | Explicit 501 `NotImplemented` for listed APIs: object `?torrent`, DELETE object `?acl`, bucket `?inventory`, `?metrics`, PUT/DELETE `?cors`, `?website`, ... [MINIO-RT]. | Source-verified for the listed rules. |
| Ceph RGW | Ignored (**UNVERIFIED**). | Ignored; attributes in `rgw_extended_http_attrs` are stored [CEPH-CFG]. | Unknown ignored; unknown sub-resource falls through to the default op for that method/level (e.g. `GET /bucket?foo` = ListObjects) (**UNVERIFIED**). | Varies by release. | **UNVERIFIED** - needs lab test. |
| NetApp StorageGRID | Some known-unsupported headers -> 501 `XNotImplemented` ("Request includes unsupported headers"), e.g. `x-amz-website-redirect-location`, `x-amz-security-token` [SGRID-PUT][SGRID-KB]; others listed as "unsupported" without stated error (`x-amz-acl`, `x-amz-sdk-checksum-algorithm`, `x-amz-trailer`, several checksum algos) - presumably ignored (**UNVERIFIED**). `If-Match`/`If-None-Match` on PUT: 501 **or silently non-functional**, config-dependent [SGRID-PUT]. | **UNVERIFIED** | **UNVERIFIED** | 501 `XNotImplemented`. Also: aws-chunked chunk signatures and `x-amz-decoded-content-length` are **not verified** [SGRID-PUT]. | Partly doc-verified. |
| Dell ECS | **UNVERIFIED** | **UNVERIFIED** | **UNVERIFIED** | **UNVERIFIED** | Not researched to a primary source. |

Implications for the default-deny decision:

1. **"Ignored by backend" is the dangerous case, not the safe one.** A header that AWS honours but an on-prem store
   silently ignores (`If-None-Match: *` on StorageGRID, `x-amz-acl` on StorageGRID, `x-amz-object-lock-*` on a store
   without lock support, SSE headers, `x-amz-expected-bucket-owner`) gives the client a false guarantee. The firewall
   should therefore hold a **per-backend capability profile** and reject (not pass) headers the backend does not implement.
2. Unknown `x-amz-*` headers: reject by default. Cost of a false positive is low because the catalog is exhaustive for
   modelled operations and the small n/m set (section 1.1, 3) is enumerable. New AWS features appear several times a
   year (this catalog already contains annotations, event-hold, xxhash checksums, RenameObject, UpdateObjectEncryption,
   bucket ABAC that older stores do not know) -> the allow-list must be regenerated from botocore regularly and versioned.
3. Unknown non-`x-amz-` headers: cannot be default-denied wholesale (browsers and SDKs send `Accept*`, `User-Agent`,
   `amz-sdk-*`, `Sec-Fetch-*`, `Sec-CH-*`, `Referer`, `Origin`, `Pragma`, `DNT`, ...). Use: explicit deny for
   vendor/internal prefixes (`x-minio-`, `x-rgw-`, `x-emc-`, `x-ntap-`, `x-forwarded-`, `x-real-ip`, `forwarded`,
   `x-http-method-override`, `x-original-url`, `x-rewrite-url`), allow-list of benign standard headers, and a
   configurable action (reject / log) for the rest. Stripping is only possible when the header is not in `SignedHeaders`.
4. Unknown query parameters: reject by default *per identified operation* (allowed = that operation's modelled params
   + its marker + the SigV4/SigV2 presign set + `x-id` + hoisted `x-amz-*` allowed for that operation). Stripping is
   impossible (query string is signed). Because backends ignore unknown params, an unknown param can otherwise be used
   to smuggle a second sub-resource that the firewall and backend dispatch differently (e.g. `?acl&uploads`,
   `?versions&list-type=2`, duplicate params, case variants `?ACL`, `?acl=x`) - reject requests with more than one
   marker, duplicate parameter names, or markers with non-empty values where none is defined.
5. Operation/header binding: a header valid for operation A but sent on operation B is ignored by AWS (**UNVERIFIED**)
   - reject under default-deny, since e.g. `x-amz-copy-source` on a "PutObject" is precisely what turns it into a CopyObject.

---

## 9. Open questions

1. Exact AWS behaviour for unsigned/unknown `x-amz-*` headers and unknown query params (ignore vs 4xx) - needs a live test matrix against AWS and each on-prem target; docs are silent.
2. Do MinIO / Ceph RGW / StorageGRID / ECS enforce "response-* only on signed requests"? If not, anonymous XSS via public buckets.
3. Which headers does each in-scope SDK version actually sign (boto3, Java v2, JS v3, Go v2, s5cmd, rclone, mc)? Determines which headers BIG-IP profiles may touch.
4. Does the BIG-IP HTTP profile preserve duplicate-header order/joining and exact `Host:port` when proxying, incl. HTTP/2 front-end?
5. AWS numeric limits: max URL length, header count, 8 KB accounting method, POST pre-file size (20 KB?).
6. Dell ECS and Ceph RGW: full list of proprietary request headers/query params (`x-emc-*`, `x-rgw-*`, `rgwx-*`) and their privilege requirements.
7. Trailer handling: can iRules observe aws-chunked trailers (`x-amz-checksum-*`, `x-amz-trailer-signature`) without buffering the whole body?
8. Is SigV2 (and its different signed-header/sub-resource rules) in scope at all?
9. Are S3 Express (CreateSession, `x-amz-write-offset-bytes`, `x-amz-if-match-*`, RenameObject) and Object Lambda (WriteGetObjectResponse, `x-amz-fwd-*`) in scope? If not, ~50 headers can be dropped from the allow-list.

---

## Firewall requirements derived

1. The firewall SHALL identify the operation first, then validate every request header against the allow-list of that operation taken from `s3_operations.json`, plus a global list of protocol headers (section 1.1, 1.2 n/m rows, section 3).
2. The firewall SHALL reject any request header whose name starts with `x-amz-` and is neither modelled for the identified operation nor in the global signing list (`x-amz-date`, `x-amz-content-sha256`, `x-amz-security-token`, `x-amz-decoded-content-length`, `x-amz-trailer`, `x-amz-user-agent`, `x-amz-api-version`). `x-amz-meta-*` is allowed only on PutObject, CopyObject, CreateMultipartUpload (and POST uploads).
3. The firewall SHALL reject a request that is missing a header or query parameter flagged `required` in the catalog (e.g. `x-amz-copy-source` for CopyObject/UploadPartCopy, `x-amz-object-attributes` for GetObjectAttributes, `uploadId`, `partNumber`, `id`, `annotationName`).
4. For every header/parameter with a catalog enum, the firewall SHALL reject values outside the enum (case-sensitive), further restricted by a per-backend configurable subset (e.g. `x-amz-storage-class`, `x-amz-acl`, `x-amz-server-side-encryption`, `x-amz-sdk-checksum-algorithm`).
5. Typed values SHALL be syntax-checked: booleans `true|false`; integers decimal within documented ranges (`partNumber` 1..10000, `max-keys`/`max-parts`/`max-uploads` 0..1000, `X-Amz-Expires` 1..604800); `x-amz-date` `^\d{8}T\d{6}Z$`; `Content-MD5` and SSE-C key-MD5 24-char base64; SSE-C key 44-char base64; `x-amz-content-sha256` = 64 lowercase hex or one of the six documented literals; `x-amz-expected-bucket-owner`/`x-amz-source-expected-bucket-owner` `^\d{12}$` (AWS profile).
6. The firewall SHALL reject any query parameter that is not: modelled for the identified operation, the operation's marker, a SigV4/SigV2 presign parameter, `x-id`, or a hoisted `x-amz-*` parameter permitted as a header for that operation. Hoisted parameters SHALL be validated with the same rules as the equivalent header.
7. The firewall SHALL reject requests with duplicate query parameter names, more than one sub-resource marker, a marker in the wrong case, or duplicate occurrences of any single-valued security-relevant header (`Authorization`, `Host`, `Content-Length`, `x-amz-content-sha256`, `x-amz-date`, `x-amz-copy-source`, `x-amz-acl`).
8. The firewall SHALL reject requests using more than one authentication mechanism (Authorization header, presign query parameters, POST policy) simultaneously.
9. The firewall SHALL NOT add, remove or modify any header listed in `SignedHeaders`/`X-Amz-SignedHeaders`, SHALL NOT add any `x-amz-*` header, and SHALL NOT alter method, path bytes, query string bytes or `Host` of a signed request. Enforcement actions are limited to pass-unchanged or reject.
10. The firewall SHALL verify that `SignedHeaders` contains `host` and every `x-amz-*` header present (except `x-amz-content-sha256`) and `content-md5` if present; otherwise reject (configurable), independent of backend behaviour.
11. The firewall SHALL remove client-supplied `X-Forwarded-For`, `X-Real-IP`, `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto` when they are not signed, SHALL reject the request when they are signed, and MAY then insert a single trusted `X-Forwarded-For`.
12. The firewall SHALL reject client requests carrying backend-proprietary header prefixes (`x-minio-`, `x-rgw-`, `x-emc-`, `x-ntap-`; configurable list), regardless of backend.
13. The firewall SHALL enforce configurable size limits with defaults: total header block <= 8192 bytes, sum of `x-amz-meta-*` names+values <= 2048 bytes, header count <= 100, request line <= 8192 bytes, object key <= 1024 bytes after one URL-decode.
14. `x-amz-meta-*` names SHALL match `^x-amz-meta-[a-z0-9._-]+$` (case-insensitive on input) and values SHALL contain only printable US-ASCII (or valid RFC 2047 encoded-words if enabled); a configurable deny-list of metadata names SHALL exist (default: `x-amz-meta-snowball-auto-extract`, `x-amz-meta-minio-snowball-*`).
15. `x-amz-tagging` SHALL be parsed as a URL-encoded query string and rejected if > 10 tags, duplicate keys, key > 128 chars, value > 256 chars, or key prefix `aws:`; an optional reserved-key-prefix list SHALL be supported.
16. `x-amz-acl` SHALL be restricted to a configurable set (default `private`, `bucket-owner-full-control`); `x-amz-grant-*` SHALL be rejected by default, and when allowed SHALL be rejected if any grantee is `uri=".../global/AllUsers"`, `uri=".../global/AuthenticatedUsers"` or `emailAddress=`.
17. `x-amz-bypass-governance-retention: true` SHALL be rejected unless the caller's access key ID is on a configured allow-list.
18. SSE-C headers (`x-amz-server-side-encryption-customer-*`, `x-amz-copy-source-server-side-encryption-customer-*`) SHALL be rejected by default; when enabled they SHALL require TLS on client and server side, all three headers present, algorithm `AES256`, and the key value SHALL never be written to any log, HSL stream or AWAF request record.
19. `x-amz-server-side-encryption` and `x-amz-server-side-encryption-aws-kms-key-id` SHALL be checkable against per-bucket required values / key allow-lists (reject on mismatch or absence when "required" is configured).
20. `x-amz-website-redirect-location` SHALL be rejected by default; when enabled only values beginning with `/` or matching a host allow-list are accepted.
21. `x-amz-copy-source` / `x-amz-rename-source` SHALL be URL-decoded exactly once, parsed into source bucket, key and optional `versionId`, rejected if malformed, containing `.`/`..` segments, or an ARN (unless enabled), and the source bucket/key SHALL be evaluated against the same bucket/prefix access policy as a GET on that object.
22. `x-amz-metadata-directive: REPLACE` and `x-amz-tagging-directive: REPLACE` SHALL be separately controllable (allow/deny per bucket).
23. `x-amz-storage-class`, `x-amz-request-payer`, `x-amz-object-lock-mode`, `x-amz-object-lock-retain-until-date` (maximum horizon), `x-amz-object-lock-legal-hold`, `x-amz-write-offset-bytes`, `x-amz-mfa` SHALL each have an explicit allow/deny/value-constraint setting; defaults: storage class `STANDARD` only, request-payer denied, write-offset denied.
24. The `response-content-type`, `response-content-disposition`, `response-content-encoding`, `response-content-language`, `response-cache-control`, `response-expires` parameters SHALL be accepted only on GetObject/HeadObject, only on authenticated (header-signed or presigned) requests, SHALL be rejected if they contain bytes < 0x20 or 0x7F after decoding, and `response-content-type` SHALL be checkable against a MIME allow-list.
25. `Range` SHALL be accepted only on GetObject/HeadObject/GetPart and only as a single `bytes=` range; `x-amz-copy-source-range` only as `bytes=<first>-<last>`.
26. `x-amz-content-sha256` values `UNSIGNED-PAYLOAD` and `STREAMING-UNSIGNED-PAYLOAD-TRAILER` SHALL be controllable per operation class (default: allowed for object data over TLS, denied for operations with XML bodies).
27. When `x-amz-content-sha256` starts with `STREAMING-`, the firewall SHALL require `x-amz-decoded-content-length` (decimal) and `Content-Encoding` containing `aws-chunked`, SHALL use the decoded length for object-size policy, and when it ends with `-TRAILER` SHALL require `x-amz-trailer` whose members all match `x-amz-checksum-<allowed algo>`.
28. Requests with both `Content-Length` and `Transfer-Encoding`, or with `Transfer-Encoding` other than `chunked`, SHALL be rejected. `Expect` SHALL be `100-continue` or absent.
29. `If-None-Match` on PutObject/CompleteMultipartUpload/CopyObject SHALL be exactly `*`; `If-Match`/`If-None-Match` on write operations SHALL be rejected for backends whose capability profile marks conditional writes as unsupported (e.g. StorageGRID), so that clients never get silent non-enforcement.
30. The firewall SHALL maintain a per-backend capability profile (headers, enums, checksum algorithms, operations) and reject requests using features the configured backend does not implement, instead of forwarding them to be ignored.
31. `OPTIONS` requests SHALL be handled by a dedicated rule (not the operation table): require `Origin` and `Access-Control-Request-Method`, validate `Origin` against a per-bucket allow-list, permit no body, and be rate-limitable because they are unauthenticated.
32. `POST` with `Content-Type: multipart/form-data` to a bucket URL SHALL be either rejected (default) or parsed so that form fields (`acl`, `x-amz-*`, `success_action_redirect`, `tagging`, `Content-Type`, `key`, ...) are subjected to the same rules as the equivalent headers; fields before `file` SHALL be size-limited.
33. WriteGetObjectResponse and all `x-amz-fwd-*`, `x-amz-request-route`, `x-amz-request-token` headers SHALL be rejected unless Object Lambda is explicitly enabled; S3 Express-only headers (`x-amz-create-session-mode`, `x-amz-write-offset-bytes`, `x-amz-if-match-size`, `x-amz-if-match-last-modified-time`, `x-amz-if-match-initiated-time`, `x-amz-rename-source*`, `x-amz-client-token`) SHALL be rejected unless a directory-bucket profile is enabled.
34. Logging SHALL mask: `Authorization` signature, `x-amz-security-token`, `X-Amz-Signature`, `X-Amz-Security-Token`, `X-Amz-Credential` secret-adjacent parts as configured, SSE-C keys, `x-amz-mfa`, POST `policy`/`x-amz-signature`.
35. On responses the firewall SHALL be able to: strip a configurable list of backend-identifying headers (default `Server`, `x-minio-*`, `x-rgw-*`, vendor prefixes) while preserving `x-amz-request-id`/`x-amz-id-2`; reject or sanitise `x-amz-meta-*` and `Content-Disposition`/`Content-Type` values containing control characters; add `X-Content-Type-Options: nosniff`; restrict `Location`/`x-amz-website-redirect-location` targets; and enforce a CORS origin allow-list on `Access-Control-Allow-Origin`.
36. The firewall SHALL NOT compress, re-encode or otherwise alter response bodies, `ETag`, `Content-Length`, `Content-Range`, or `x-amz-checksum-*` headers.
37. The header/parameter allow-lists SHALL be generated from the botocore model by a repeatable process, carry the botocore version, and be updatable without changing iRule logic (data-group or external file), with a documented procedure for adding n/m headers.
38. Every rejection SHALL return an S3-style XML error (`<Error><Code>...`) with an appropriate code (`InvalidArgument`, `InvalidRequest`, `AccessDenied`, `NotImplemented`, `MetadataTooLarge`, `RequestHeaderSectionTooLarge`) so SDKs do not retry indefinitely, and SHALL log operation, offending header/parameter name (not secret values) and rule ID.
