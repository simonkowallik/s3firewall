# 05 — S3 data transfer mechanics (what a streaming proxy must handle)

Scope: every way object bytes move over HTTP in the S3 API, on AWS and on-prem S3-compatible stores, and what that means for a BIG-IP reverse proxy. Research only.
Date of research: 2026-12-09. Claims without a source that could not be checked are marked **UNVERIFIED**.

AWS doc note: the SigV4 pages moved from `/AmazonS3/latest/API/` to `/AmazonS3/latest/developerguide/` (old URLs now return a redirect stub). Appending `.md` to an AWS doc URL returns markdown.

---

## 1. Size limits (current)

| Limit | AWS S3 (general purpose) | Source |
|---|---|---|
| Max object size | **48.8 TiB** (marketed "50 TB"; = 10,000 x 5 GiB). Raised from 5 TB on 2025-12-02. Not in GovCloud at launch | [qfacts](https://docs.aws.amazon.com/AmazonS3/latest/userguide/qfacts.html), [What's New 2025-12](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-s3-maximum-object-size-50-tb) |
| Single `PutObject` / `UploadPart` / POST Object / append body | **5 GB** (unchanged) | [upload-objects](https://docs.aws.amazon.com/AmazonS3/latest/userguide/upload-objects.html) |
| Part size | **5 MiB – 5 GiB**; last part has no minimum (unchanged, so >5 TB objects need parts >500 MB) | qfacts |
| Parts per upload | 10,000; part numbers 1–10,000 | qfacts |
| `ListParts` / `ListMultipartUploads` page | 1,000 / 1,000 | qfacts |
| Single `CopyObject` source | 5 GB; larger needs `UploadPartCopy` | [CopyObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_CopyObject.html) |
| Single GET response | **5 TB**; whole-object GET of a larger object returns `405 Method Not Allowed`; use `Range` or `partNumber` | [download-objects](https://docs.aws.amazon.com/AmazonS3/latest/userguide/download-objects.html) |
| PUT request header section | 8 KB total; user metadata 2 KB; `RequestHeaderSectionTooLarge` / `MetadataTooLarge` = 400 | [UsingMetadata](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingMetadata.html) |
| POST form fields (excluding file) | 20 KB | [HTTPPOSTForms](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/HTTPPOSTForms.html) |
| Console upload | 160 GB | upload-objects |

On-prem stores do **not** share these caps, so the firewall cannot rely on the backend to bound request size:

| Store | Single PUT max | Part size | Max object | Header limits | Source |
|---|---|---|---|---|---|
| MinIO | **5 TiB** | 5 MiB – **5 TiB** | 50 TiB | 8 KiB headers, 2 KiB user metadata; 10,000 parts returned per ListParts | [minio-limits.md](https://github.com/minio/minio/blob/master/docs/minio-limits.md), `cmd/generic-handlers.go` |
| NetApp StorageGRID | 5 GiB recommended, **5 TiB supported** | 5 MiB – 5 GiB (enforced) | UNVERIFIED | user metadata 24 KiB | [StorageGRID PutObject](https://docs.netapp.com/us-en/storagegrid/s3/put-object.html), [multipart](https://docs.netapp.com/us-en/storagegrid/s3/operations-for-multipart-uploads.html) |
| Ceph RGW | `rgw_max_put_size` (5 GiB default, UNVERIFIED) | `rgw_multipart_min_part_size` default 5Mi | UNVERIFIED | beast `max_header_size` 16384 (max 65536) | [RGW config ref](https://docs.ceph.com/en/latest/radosgw/config-ref/), [frontends](https://docs.ceph.com/en/latest/radosgw/frontends/) |
| Dell ECS | UNVERIFIED | UNVERIFIED | UNVERIFIED | UNVERIFIED | — |

---

## 2. Uploads

### 2.1 Single PutObject

| Aspect | Behaviour | Source |
|---|---|---|
| Wire form | `PUT /{key}` (virtual-hosted) or `PUT /{bucket}/{key}`; body = object bytes (or aws-chunked framing, §2.2) | [PutObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObject.html) |
| Length | Either `Content-Length`, or `Transfer-Encoding: chunked` **together with** `x-amz-decoded-content-length` (aws-chunked). A body with neither gets `411 MissingContentLength`. Short body = `400 IncompleteBody` | [sigv4-streaming](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-streaming.html), [ErrorResponses](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/ErrorResponses.html) |
| Plain `Transfer-Encoding: chunked` without aws-chunked | AWS: rejected as above (inferred from the two rows above; not stated as one sentence by AWS). StorageGRID: "Chunked transfer encoding is supported if aws-chunked payload signing is also used". MinIO/Ceph: UNVERIFIED | StorageGRID PutObject |
| Atomicity | "Amazon S3 never adds partial objects" — an aborted body creates nothing | PutObject |
| `Content-MD5` | Optional base64 MD5 of the body (RFC 1864). Mismatch = `400 BadDigest`; malformed = `400 InvalidDigest`. `Content-MD5` **or** `x-amz-sdk-checksum-algorithm` is required for PUTs with Object Lock retention | PutObject |
| `x-amz-content-sha256` | Hex SHA-256 of body, or `UNSIGNED-PAYLOAD`, or a `STREAMING-*` constant (§2.2). Mismatch = `XAmzContentSHA256Mismatch` | [sigv4-auth-using-authorization-header](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-auth-using-authorization-header.html) |
| ETag | MD5 of body only for single-part plaintext/SSE-S3 objects; not MD5 for SSE-C, SSE-KMS, multipart | [checking-object-integrity-upload](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html) |
| Conditional write | `If-None-Match: *` (create-only) and `If-Match: <etag>`. `412 Precondition Failed` on failed condition; `409 ConditionalRequestConflict` on a concurrent conflicting operation (retry); `404` if `If-Match` target is missing/deleted. In-progress multipart uploads are not considered | [conditional-writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) |
| Append (S3 Express One Zone directory buckets only) | `x-amz-write-offset-bytes: <current object size>`; `0` creates the object. Max 5 GB per append; each append is a part, max 10,000 (`TooManyParts`); `CopyObject` resets the count. Requires `CreateSession` auth | [append](https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-buckets-objects-append.html) |

**Expect: 100-continue**

| Fact | Source |
|---|---|
| S3 honours it: replies `100 Continue` or a final status (e.g. 307, 403) before any body is sent. AWS recommends it for PUT so that a rejected or redirected request does not transmit the body, and guarantees "no redirect error will occur after receiving the provisional 100 continue" | [RESTRedirect](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/RESTRedirect.html) |
| botocore adds `Expect: 100-continue` to every S3 `PUT`/`POST` whose body is a file-like object, then waits **1 second** for a response; on silence it sends the body anyway | [botocore handlers.py `add_expect_header`](https://github.com/boto/botocore/blob/develop/botocore/handlers.py), [awsrequest.py](https://github.com/boto/botocore/blob/develop/botocore/awsrequest.py) |
| s3cmd: `use_http_expect = False` by default | [s3cmd Config.py](https://github.com/s3tools/s3cmd/blob/master/S3/Config.py) |
| Other SDKs (Java, Go, CRT, JS) | UNVERIFIED per-SDK; assume some send it, some do not |

Proxy consequence: if the proxy swallows `Expect` and does not answer, boto-based clients stall 1 s per upload request and then send the body blind; if the proxy answers `100` itself before the backend has authorised the request, the client uploads up to 5 GB that will be rejected.

### 2.2 `aws-chunked` content encoding (SigV4 streaming)

This is an **application-level framing inside the HTTP body**, signalled by `Content-Encoding: aws-chunked`. It is independent of HTTP `Transfer-Encoding: chunked`, although the syntax looks alike.

**`x-amz-content-sha256` values** ([source](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-auth-using-authorization-header.html)):

| Value | Body framing | Chunk signatures | Trailer |
|---|---|---|---|
| `<64 hex>` | raw | — | no |
| `UNSIGNED-PAYLOAD` | raw | — | no |
| `STREAMING-AWS4-HMAC-SHA256-PAYLOAD` | aws-chunked | HMAC-SHA256 chain | no |
| `STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER` | aws-chunked | HMAC-SHA256 chain | yes, signed |
| `STREAMING-UNSIGNED-PAYLOAD-TRAILER` | aws-chunked | none | yes, unsigned |
| `STREAMING-AWS4-ECDSA-P256-SHA256-PAYLOAD` | aws-chunked | SigV4A (ECDSA) | no |
| `STREAMING-AWS4-ECDSA-P256-SHA256-PAYLOAD-TRAILER` | aws-chunked | SigV4A (ECDSA) | yes, signed |

**Required headers**

| Header | Rule | Source |
|---|---|---|
| `Content-Encoding` | Must contain `aws-chunked`; may be combined, e.g. `aws-chunked,gzip`. S3 strips `aws-chunked` before storing; if it was the only value, the object has no `Content-Encoding`. (The trailing-checksum page calls the header "not required" but recommended.) | sigv4-streaming, checking-object-integrity-upload |
| `x-amz-decoded-content-length` | Required on all such requests: object size in bytes without framing | sigv4-streaming |
| `Content-Length` | Size of the **encoded** body (data + all framing). Must be omitted if `Transfer-Encoding` other than `identity` is sent | sigv4-streaming |
| `x-amz-trailer` | Required when a trailer is sent: comma-separated trailer names. Documented supported values: `x-amz-checksum-crc32`, `-crc32c`, `-crc64nvme`, `-sha1`, `-sha256` | checking-object-integrity-upload |

**Signed chunk framing** ([sigv4-streaming](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-streaming.html)):

```
<hex-size>;chunk-signature=<64 hex>\r\n
<chunk-data, exactly hex-size bytes>\r\n
...
0;chunk-signature=<64 hex>\r\n
\r\n                                   (no-trailer variant ends here)
```

- Chunk size: at least **8 KB (8,192 bytes)** for every chunk except the last; AWS recommends >= 64 KB. No stated maximum ("expect all chunks to be smaller than the 5 GB maximum upload size").
- Per-chunk overhead = `len(hex-size) + 85` bytes (17 for `;chunk-signature=`, 64 signature, 4 for two CRLFs). AWS example: 66,560 bytes of data in 64 KiB + 1 KiB + 0 chunks gives `Content-Length: 66824`.
- Chunk string-to-sign: `AWS4-HMAC-SHA256-PAYLOAD \n <x-amz-date> \n <scope> \n <previous-signature> \n SHA256("") \n SHA256(chunk-data)`. The first chunk chains from the seed (header) signature, so chunks cannot be reordered or spliced without the signing key.

**Signed trailer variant** ([sigv4-streaming-trailers](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-streaming-trailers.html)) — after the zero chunk:

```
0;chunk-signature=<sig>\r\n
x-amz-checksum-crc32c:sOO8/Q==\r\n
x-amz-trailer-signature:<64 hex>\r\n
\r\n
```

Trailer string-to-sign: `AWS4-HMAC-SHA256-TRAILER \n <date> \n <scope> \n <zero-chunk-signature> \n SHA256("<name>:<value>\n")`. AWS example `Content-Length: 66946` (= 66,824 + 122) confirms the byte layout above.

**Unsigned trailer variant** (`STREAMING-UNSIGNED-PAYLOAD-TRAILER`) ([checking-object-integrity-upload](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html)):

```
2000\r\n
<8192 bytes>\r\n
400\r\n
<1024 bytes>\r\n
0\r\n
x-amz-checksum-crc32:YABb/g==\r\n     (AWS also accepts "\n\r\n" here; "varies across clients")
\r\n
```

- No chunk extension at all, so it is byte-for-byte parseable as HTTP chunked coding with a trailer section — yet it sits in the entity body.
- Trailer value = base64 of the big-endian checksum. Trailer name must equal `x-amz-trailer` or the request fails. Only one trailer chunk allowed.
- Requires TLS on AWS (unsigned payload over plain HTTP is refused): UNVERIFIED.

**What current SDKs actually emit by default.** botocore, for a streaming body with a default checksum: sets `Transfer-Encoding: chunked`, `Content-Encoding: aws-chunked` (appended to any existing encoding), `X-Amz-Trailer: x-amz-checksum-crc32`, `X-Amz-Decoded-Content-Length` when the length is known, **deletes `Content-Length`**, and frames the body in 1 MiB aws-chunks ending `0\r\n<name>:<b64>\r\n\r\n` ([botocore httpchecksum.py](https://github.com/boto/botocore/blob/develop/botocore/httpchecksum.py)). On the wire this is **double chunking**: HTTP/1.1 chunks whose payload is aws-chunks; the checksum trailer is data inside the HTTP chunks, and the HTTP-level terminator is a plain `0\r\n\r\n` with no HTTP trailer fields. For in-memory (`bytes`) bodies the checksum goes in a request header instead and the body is raw.

Decoded-length relations a proxy can check:

| Mode | Invariant |
|---|---|
| Any aws-chunked | sum of chunk sizes == `x-amz-decoded-content-length` |
| Signed, with `Content-Length` | `Content-Length` == sum(data) + sum(len(hex)+85) [+ trailer bytes] |
| Unsigned, with `Content-Length` | `Content-Length` == sum(data) + sum(len(hex)+4) + trailer bytes + 2 |
| With `Transfer-Encoding: chunked` | no `Content-Length`; only the first invariant is available |

**On-prem verification gaps (the firewall cannot delegate these checks):** StorageGRID documents that with aws-chunked it "doesn't verify the chunk-signature against the chunk data" and "doesn't verify the value that you provide for x-amz-decoded-content-length against the object", and (11.9+) "If present, x-amz-trailer content is ignored" ([PutObject](https://docs.netapp.com/us-en/storagegrid/s3/put-object.html), [API changes](https://docs.netapp.com/us-en/storagegrid/release-notes/changes-to-s3-rest-api.html)). MinIO/Ceph/ECS enforcement: UNVERIFIED.

### 2.3 "Default integrity protections" SDK change (2025)

| Item | Detail | Source |
|---|---|---|
| Service side | From Dec 2024, S3 stores a CRC64NVME full-object checksum for every new object when the client sends none | [SDK ref: data integrity](https://docs.aws.amazon.com/sdkref/latest/guide/feature-dataintegrity.html), [AWS blog](https://aws.amazon.com/blogs/aws/introducing-default-data-integrity-protections-for-new-objects-in-amazon-s3/) |
| SDK release date | 2025-01-15/16 | [Outscale notice](https://docs.outscale.com/en/userguide/AWS-SDK-and-CLI-Compatibility-Warning.html) |
| First affected versions | AWS CLI v1 1.37.0, CLI v2 2.23.0, boto3/botocore 1.36.0, Java v2 2.30.0, JS v3 3.729.0, PHP 3.337.0, Go v2 core 1.33.0 (S3 module v1.73.0) | Outscale notice; [botocore CHANGELOG 1.36.0](https://github.com/boto/botocore/blob/develop/CHANGELOG.rst); [GitLab Runner MR 6691](https://gitlab.com/gitlab-org/gitlab-runner/-/merge_requests/6691) |
| Last unaffected | CLI v1 1.36.40, CLI v2 2.22.35, boto3 1.35.99, Java 2.29.52, JS 3.728.0, PHP 3.336.15, Go 1.32.8 | Outscale notice |
| Settings | `request_checksum_calculation` / `AWS_REQUEST_CHECKSUM_CALCULATION` / `aws.requestChecksumCalculation`; `response_checksum_validation` / `AWS_RESPONSE_CHECKSUM_VALIDATION` / `aws.responseChecksumValidation`. Values `WHEN_SUPPORTED` (default) or `WHEN_REQUIRED` | SDK ref |
| Default algorithm | CRC32 for most SDKs; **CRC64NVME** for AWS CLI v2 and C++ | SDK ref |
| Request-side wire effect (`WHEN_SUPPORTED`) | Every PutObject/UploadPart carries `x-amz-sdk-checksum-algorithm` plus either `x-amz-checksum-<alg>` header (buffered body) or the aws-chunked `STREAMING-UNSIGNED-PAYLOAD-TRAILER` form of §2.2 (streamed body). Operations that used to send `Content-MD5` (e.g. DeleteObjects, PutBucketLifecycleConfiguration) send a CRC header instead | botocore source; [Dell KB 000299507](https://www.dell.com/support/kbdoc/en-us/000299507/awscli-fails-with-missing-content-md5) |
| Response-side wire effect | GetObject requests gain a signed `x-amz-checksum-mode: ENABLED` header; the SDK validates the returned `x-amz-checksum-*` | GitLab Runner MR 6691 |
| `WHEN_REQUIRED` | Checksum only where the operation mandates one or the caller sets an algorithm. It does **not** restore `Content-MD5`; SDKs offer a separate MD5 fallback | [Python SDK guide](https://docs.aws.amazon.com/sdk-for-python/v4/guide/s3-checksums.html), [C++ MD5 fallback](https://docs.aws.amazon.com/sdk-for-cpp/latest/api/aws-cpp-sdk-core/html/md_docs_2_m_d5_checksum_fallback.html) |
| Later | April 2026: S3 added MD5, SHA-512, XXHash3, XXHash64, XXHash128 (`x-amz-checksum-md5`, `-sha512`, `-xxhash3`, `-xxhash64`, `-xxhash128`); composite-only for multipart | [What's New 2026-04](https://aws.amazon.com/about-aws/whats-new/2026/04/s3-five-additional-checksum-algorithms/), [checking-object-integrity](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity.html) |

Stores reported broken, and symptom:

| Store | Symptom / status | Source |
|---|---|---|
| Ceph RGW | Did not recognise `STREAMING-AWS4-HMAC-SHA256-PAYLOAD` trailer forms and `STREAMING-UNSIGNED-PAYLOAD-TRAILER` (Ceph tracker 63153, fixed downstream in ceph-18.2.0-177). Further checksum failures with newer Go SDK (BZ 2367319, tracker 71183, 2025). OpenStack Glance uploads to RGW failed after boto3 1.36 | [RH BZ 2256967](https://bugzilla.redhat.com/show_bug.cgi?id=2256967), [BZ 2367319](https://bugzilla.redhat.com/show_bug.cgi?id=2367319), [BZ 2394196](https://bugzilla.redhat.com/show_bug.cgi?id=2394196) |
| NetApp StorageGRID | 11.9 added SHA-256 checksum headers and "improved" aws-chunked/streaming support (trailer ignored). CRC32/CRC32C/CRC64NVME headers and `x-amz-checksum-type` only from **12.1.0**. Never computes a default CRC64NVME | [API changes](https://docs.netapp.com/us-en/storagegrid/release-notes/changes-to-s3-rest-api.html) |
| NetApp ONTAP S3 | Rejects `x-amz-content-sha256: STREAMING-UNSIGNED-PAYLOAD-TRAILER` | [KB CONTAP-576720](https://kb.netapp.com/on-prem/ontap/da/S3/S3-Issues/CONTAP-576720) |
| Dell ECS | CLI >= 2.23.0: `InvalidRequest: Missing required header for this request: Content-MD5`; CRC64NVME "in a future release" | Dell KB 000299507 |
| MinIO | "pre-2025" releases reported broken (second-hand); current releases compute CRC64NVME by default. Exact fixed release: UNVERIFIED | [xuanwo.io summary](https://xuanwo.io/links/2025/02/aws_s3_sdk_breaks_its_compatible_services/) |
| Others | Cloudflare R2 (`InternalError` on PutObject), Outscale OOS (`400 trailing checksum is not supported`), Tigris, Storj, Vast | xuanwo.io, Outscale notice |

Relevance to the firewall: a proxy that does not parse `STREAMING-UNSIGNED-PAYLOAD-TRAILER` breaks every default-configured 2025+ SDK; and a proxy that normalises the body (strips aws-chunked) must also rewrite `x-amz-content-sha256`, which invalidates the SigV4 signature unless it re-signs.

### 2.4 Multipart upload

| Step | Request | Notes | Source |
|---|---|---|---|
| Create | `POST /{key}?uploads` | Returns `<UploadId>`. All object metadata, SSE settings, `x-amz-checksum-algorithm`, `x-amz-checksum-type` (`COMPOSITE`/`FULL_OBJECT`) are fixed here. S3 snapshots the bucket configuration at this moment. Anonymous users cannot initiate | [CreateMultipartUpload](https://docs.aws.amazon.com/AmazonS3/latest/API/API_CreateMultipartUpload.html), [mpuoverview](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mpuoverview.html) |
| Upload part | `PUT /{key}?partNumber=N&uploadId=ID` | Body up to 5 GiB, same encodings as PutObject. Returns part `ETag`. Re-using a part number overwrites. Parts may arrive in any order, in parallel, non-consecutive numbers allowed (but checksummed uploads must be consecutive from 1) | [UploadPart](https://docs.aws.amazon.com/AmazonS3/latest/API/API_UploadPart.html), mpuoverview |
| Upload part copy | `PUT /{key}?partNumber=N&uploadId=ID` + `x-amz-copy-source` [+ `x-amz-copy-source-range: bytes=first-last`] | **No request body.** Range only if source > 5 MB. Response is XML `<CopyPartResult>` | [UploadPartCopy](https://docs.aws.amazon.com/AmazonS3/latest/API/API_UploadPartCopy.html) |
| List parts | `GET /{key}?uploadId=ID&max-parts=&part-number-marker=` | Max/default 1,000 per page; excludes parts still uploading. AWS: do not build the Complete request from this listing | [ListParts](https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListParts.html) |
| List uploads | `GET /?uploads&prefix=&key-marker=&upload-id-marker=&max-uploads=` | Max 1,000; sorted by key then initiation time | [ListMultipartUploads](https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListMultipartUploads.html) |
| Get part (new) | `GetPart` | Reads one part of an **in-progress** or completed upload; needs `s3:GetObject` + `s3:GetIncompleteUpload`; only for uploads initiated after 2026-11-29; not SSE-C, not directory buckets/access points | [GetPart](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetPart.html) |
| Complete | `POST /{key}?uploadId=ID` with XML `<CompleteMultipartUpload><Part><PartNumber/><ETag/>[checksums]</Part>...` | Parts must be listed ascending (`InvalidPartOrder`); non-last part < 5 MB gives `EntityTooSmall`; bad ETag gives `InvalidPart`. Optional `x-amz-mp-object-size` (mismatch = 400), `x-amz-checksum-*`, `If-Match`, `If-None-Match`. `Content-Type: application/x-www-form-urlencoded` is not allowed | [CompleteMultipartUpload](https://docs.aws.amazon.com/AmazonS3/latest/API/API_CompleteMultipartUpload.html) |
| Abort | `DELETE /{key}?uploadId=ID` | 204. In-flight part uploads may still land, so abort may need repeating; verify with ListParts. `x-amz-if-match-initiated-time` gives conditional abort (412 on mismatch) | [AbortMultipartUpload](https://docs.aws.amazon.com/AmazonS3/latest/API/API_AbortMultipartUpload.html) |

Key properties:

| Topic | Fact | Source |
|---|---|---|
| Upload ID | Opaque string; AWS documents no format or length (doc examples are ~55–90 base64-like chars). On-prem formats differ. Treat as opaque, bound it by length/charset only | CreateMultipartUpload examples |
| Lifetime | "there is no expiry"; parts are billed until Complete or Abort. Only a lifecycle rule `AbortIncompleteMultipartUpload/DaysAfterInitiation` cleans up | mpuoverview, [lifecycle config](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mpu-abort-incomplete-mpu-lifecycle-config.html) |
| Hidden storage | Incomplete parts are invisible to `ListObjects*` and `HeadObject`; visible only via ListMultipartUploads/ListParts (and now GetPart). A writer with `s3:PutObject` can park up to 10,000 x 5 GiB per upload ID, unbounded upload IDs | mpuoverview |
| Multipart ETag | `hex(MD5(concat(binary MD5 of each part))) + "-" + <part count>`; not the MD5 of the object | checking-object-integrity-upload |
| Checksum types | `FULL_OBJECT`: CRC64NVME (always), CRC32, CRC32C. `COMPOSITE` (checksum of part checksums, suffix `-N`): CRC32, CRC32C, SHA1, SHA256, MD5, SHA512, XXHASH64/3/128 | checking-object-integrity-upload |
| Complete response | S3 sends `200 OK` headers immediately, then "periodically sends white space characters to keep the connection from timing out", for up to "several minutes". The final body is either `<CompleteMultipartUploadResult>` or `<Error>` — **HTTP 200 can carry a failure**. Docs example shows `Connection: close` | CompleteMultipartUpload |
| Idempotency | A retried Complete after success may return `404 NoSuchUpload`; SDKs retry embedded errors and 500s | CompleteMultipartUpload |
| Concurrency on one key | Several uploads may run for the same key; with versioning the latest-initiated one becomes current, without versioning last writer wins | mpuoverview |
| StorageGRID | Advises <= 1,000 concurrent multipart uploads per bucket (listing becomes incomplete) | StorageGRID multipart |

State a firewall would need per upload ID, and the cost of not keeping it:

| State | Needed for | If not tracked |
|---|---|---|
| uploadId -> bucket, key, principal, creation time | Binding parts and Complete to the initiator; quota; expiry | Any principal with PutObject on the key can add parts to someone else's upload (backend policy still applies) |
| Declared metadata from Create (Content-Type, SSE mode, checksum type) | Content policy is decided at Create, not at Complete | Policy on Content-Type/encryption must be enforced on the Create request alone |
| Per-part size, verdict, last-N-bytes carry-over | Cross-part scanning (§5) | Signature split across part boundary evades per-request scanning |
| Part count / cumulative bytes | Quota, abuse limits | Hidden-storage abuse unlimited |
| Final part list at Complete | Knowing which scanned parts form the object, in which order | Parts are assembled by part number regardless of upload order; overwritten part numbers replace scanned content |

Deliberately stateless alternative: scan nothing in-line and scan the assembled object after Complete (event/ICAP out of band); the firewall then only rate-limits and bounds sizes.

### 2.5 Browser POST Object

| Aspect | Rule | Source |
|---|---|---|
| Request | `POST /` to the bucket endpoint, `Content-Type: multipart/form-data; boundary=...`. Other enclosure types give `412 RequestIsNotMultiPartContent`; malformed body gives `400 MalformedPOSTRequest` | [ErrorResponses](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/ErrorResponses.html) |
| Auth | In form fields, not headers: `policy` (base64 JSON), `x-amz-algorithm`, `x-amz-credential`, `x-amz-date`, `x-amz-signature` (SigV4), or `AWSAccessKeyId`/`signature` (SigV2). No `Authorization` header | [sigv4-HTTPPOSTForms](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-HTTPPOSTForms.html) |
| Fields | `key` (supports `${filename}`), `acl`, `Content-Type`, `x-amz-meta-*`, `success_action_redirect`, `success_action_status`, `x-amz-server-side-encryption*`, `x-amz-checksum-*`, ... | HTTPPOSTForms |
| `file` | "must be the last field in the form. Any fields below it are ignored." One file per request | [HTTPPOSTForms](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/HTTPPOSTForms.html) |
| Limits | Form data and boundaries excluding the file <= **20 KB**; file <= 5 GB; policy condition `["content-length-range", min, max]` bounds the file | HTTPPOSTForms |
| Success | `success_action_redirect` set and parseable: **303** redirect to that URL with `bucket`, `key`, `etag` query parameters appended (303 status and appended parameters: UNVERIFIED in this pass). Otherwise `success_action_status` 200 / 201 (XML body) / 204 (default). On failure S3 returns an error and does not redirect | HTTPPOSTForms |
| Proxy issues | Key, ACL and metadata are in the body, so header/URI-based policy sees only `POST /bucket`. `success_action_redirect` is an attacker-controllable redirect target unless the signed policy pins it (`starts-with` with empty value allows anything). The body is streamed multipart, so the object starts at an arbitrary offset after <= 20 KB of fields | — |

### 2.6 Server-side copy

| Operation | Wire | Data path | Source |
|---|---|---|---|
| `CopyObject` | `PUT /{dstkey}` + `x-amz-copy-source: /{srcbucket}/{srckey}[?versionId=]` (URL-encoded; or an access-point/Outposts ARN), no body, source <= 5 GB | Bytes never transit the proxy. Source bucket may be a different bucket/account/Region from the URL the proxy sees | [CopyObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_CopyObject.html) |
| `UploadPartCopy` | as §2.4, optional `x-amz-copy-source-range: bytes=a-b` | Same; arbitrary byte ranges of existing objects can be re-assembled into a new object | UploadPartCopy |
| Result | `200 OK` can contain `<Error>` ("the error response is embedded in the 200 OK response"); client must stay connected until the full body is read, otherwise S3 may cancel the copy | CopyObject |
| Related headers | `x-amz-copy-source-if-match` / `-if-none-match` / `-if-modified-since` / `-if-unmodified-since`; `x-amz-copy-source-server-side-encryption-customer-*`; `x-amz-metadata-directive: COPY|REPLACE`; `x-amz-source-expected-bucket-owner` | CopyObject |
| Ceph RGW | Sends progress output inside the copy response (`rgw_copy_obj_progress` default true, every 1 Mi) — the body is not a single XML document until the end | [RGW config ref](https://docs.ceph.com/en/latest/radosgw/config-ref/) |

### 2.7 Client transfer-manager defaults

| Client | Multipart threshold | Part size | Upload concurrency | Download behaviour | Source |
|---|---|---|---|---|---|
| AWS CLI v1/v2 `classic` (s3transfer) | 8 MB | 8 MB | 10 requests (`max_concurrent_requests`) | Ranged GETs, 8 MB, 10 parallel; `io_chunksize` 256 KB | [s3-config](https://github.com/aws/aws-cli/blob/v2/awscli/topics/s3-config.rst) |
| AWS CLI v2 `crt` (`preferred_transfer_client=auto` picks it on CRT-optimised EC2 types, not for S3-to-S3 copy) | as CRT row | as CRT row | as CRT row | as CRT row | s3-config |
| boto3 `TransferConfig` | 8 MB | 8 MB | 10 | 10 parallel ranges; 5 download attempts | [s3transfer manager.py](https://github.com/boto/s3transfer/blob/develop/s3transfer/manager.py) |
| AWS CRT (aws-c-s3) | = part size (min 5 MB) | 8 MB default, auto-scaled up to 5 GiB / memory limit | connections = throughput target / 0.4 Gbps; default target 10 Gbps = **25**, clamp 10–10,000; 5 retries; DNS TTL 5 min; opens new connections freely | Parallel ranged GETs sized automatically | [s3_client.c](https://github.com/awslabs/aws-c-s3/blob/main/source/s3_client.c), [s3_util.c](https://github.com/awslabs/aws-c-s3/blob/main/source/s3_util.c) |
| Java SDK v2 (Java-based multipart client / TransferManager) | 8 MiB | 8 MiB | UNVERIFIED | parallel when multipart enabled | [s3-async-client-multipart](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/s3-async-client-multipart.html) |
| Java SDK v1 TransferManager | 16 MB | 5 MB min | 10 threads | — | [javadoc](https://docs.aws.amazon.com/AWSJavaSDK/latest/javadoc/com/amazonaws/services/s3/transfer/TransferManagerConfiguration.html) (values UNVERIFIED in this pass) |
| Go SDK v2 `manager` | > part size | 5 MiB | 5 | 5 MiB ranges, 5 parallel | [upload.go](https://github.com/aws/aws-sdk-go-v2/blob/main/feature/s3/manager/upload.go), [download.go](https://github.com/aws/aws-sdk-go-v2/blob/main/feature/s3/manager/download.go) |
| JS v3 `lib-storage` Upload | > part size | 5 MiB (or size/10,000) | 4 (`queueSize`) | — | [Upload.ts](https://github.com/aws/aws-sdk-js-v3/blob/main/lib/lib-storage/src/Upload.ts) |
| rclone | 200 MiB (`upload_cutoff`, max 5 GiB) | 5 MiB (`chunk_size`) | 4 per file (`upload_concurrency`) x 4 files (`--transfers`) | multi-thread above 256 MiB: 4 streams, 64 MiB ranges. **HTTP/2 enabled by default** (`disable_http2`) | [backend/s3/s3.go](https://github.com/rclone/rclone/blob/master/backend/s3/s3.go), [fs/config.go](https://github.com/rclone/rclone/blob/master/fs/config.go) |
| s3cmd | > 15 MiB | 15 MiB (`multipart_chunk_size_mb`) | sequential (UNVERIFIED) | single stream; `socket_timeout` 300 s; 64 KiB send/recv chunks; 5 retries | [Config.py](https://github.com/s3tools/s3cmd/blob/master/S3/Config.py) |
| MinIO `mc` / minio-go | 16 MiB | 16 MiB min (5 MiB absolute min, 5 GiB max) | 4 workers | — | [minio-go constants.go](https://github.com/minio/minio-go/blob/master/constants.go) |
| s5cmd | > part size | 50 MiB | 5 per file; 256 global workers; 10 retries | 50 MiB ranges, 5 parallel | [cp.go](https://github.com/peak/s5cmd/blob/master/command/cp.go), [app.go](https://github.com/peak/s5cmd/blob/master/command/app.go) |

Sizing consequence: one client moving one large object typically opens 4–25 concurrent connections, each carrying 5–50 MiB bodies; a parallel job (s5cmd, CRT) can open hundreds.

---

## 3. Downloads

| Feature | Behaviour | Source |
|---|---|---|
| `GET /{key}` | 200 with `Content-Length`, `ETag`, `Last-Modified`, `Accept-Ranges: bytes`, metadata as `x-amz-meta-*` | [GetObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html) |
| `Range` | Single range only: "Amazon S3 doesn't support retrieving multiple ranges of data per GET request." Result 206 + `Content-Range`. Behaviour when a multi-range header is sent (ignore and return 200 full object vs error): UNVERIFIED — test per backend | GetObject |
| Unsatisfiable range | `416 InvalidRange` | ErrorResponses |
| `?partNumber=N` | Ranged GET of one multipart part (206); response has `x-amz-mp-parts-count`. AWS advises GETs aligned to upload part boundaries | GetObject, [performance guidelines](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance-guidelines.html) |
| Conditional | `If-Match` / `If-Unmodified-Since` fail with **412**; `If-None-Match` / `If-Modified-Since` fail with **304**. `If-None-Match` false + `If-Modified-Since` true gives 304; `If-Match` true + `If-Unmodified-Since` false gives 200 | GetObject |
| `response-*` overrides | Query parameters `response-content-type`, `-content-language`, `-expires`, `-cache-control`, `-content-disposition`, `-content-encoding` rewrite the response headers. Request must be signed (header or presigned URL) | GetObject |
| `x-amz-checksum-mode: ENABLED` | Request header; S3 returns `x-amz-checksum-<alg>` (+ `x-amz-checksum-type`). Sent by default by 2025+ SDKs. For ranged/part GETs a checksum is returned only when the range aligns to a single part | GetObject, checking-object-integrity-upload |
| Archived objects | `403 InvalidObjectState` until restored | GetObject |
| `RestoreObject` | `POST /{key}?restore` with XML (Days, Tier Expedited/Standard/Bulk). 202 first time, 200 if already restored, `409 RestoreAlreadyInProgress`, `503 GlacierExpeditedRetrievalNotAvailable`. No object data in either direction | [RestoreObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_RestoreObject.html) |
| `HeadObject` | Same headers as GET including `Content-Length`, **no body**; errors carry no XML body (generic 400/403/404/405/412/304) | [HeadObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadObject.html) |
| Parallel download | SDK transfer managers issue many concurrent ranged GETs (table §2.7) on separate connections; AWS: "no limits for the number of connections made to your bucket" | performance guidelines |
| `SelectObjectContent` | `POST /{key}?select&select-type=2`, XML request; response is `Transfer-Encoding: chunked` carrying binary event-stream messages (below). Closed to new AWS customers. StorageGRID implements it | [SelectObjectContent](https://docs.aws.amazon.com/AmazonS3/latest/API/API_SelectObjectContent.html), [S3 Select notice](https://docs.aws.amazon.com/AmazonS3/latest/userguide/selecting-content-from-objects.html) |
| `GetObjectTorrent` | `GET /{key}?torrent`; objects < 5 GB, not SSE-C; returns a bencoded .torrent. Availability to new customers/Regions: UNVERIFIED | [GetObjectTorrent](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObjectTorrent.html) |
| S3 Object Lambda | GET to `*.s3-object-lambda.<region>.amazonaws.com` (signing service `s3-object-lambda`); a Lambda returns the body via `WriteGetObjectResponse`. `Range`/`partNumber` are passed to the function, not applied by S3. Since 2025-11-07 existing customers only | [transforming-objects](https://docs.aws.amazon.com/AmazonS3/latest/userguide/transforming-objects.html), [range-get-olap](https://docs.aws.amazon.com/AmazonS3/latest/userguide/range-get-olap.html) |

**Select event-stream message** ([appendix](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/RESTSelectObjectAppendix.html)), all integers big-endian:

| Bytes | Field |
|---|---|
| 4 | total message length (including this field) |
| 4 | headers length |
| 4 | prelude CRC32 |
| n | headers: 1-byte name length, name, 1-byte value type (always 7 = string), 2-byte value length, value. Names `:message-type` (`event`/`error`), `:event-type` (`Records`, `Cont`, `Progress`, `Stats`, `End`), `:error-code`, `:error-message` |
| m | payload = total − headers − 16 |
| 4 | message CRC32 |

Errors arrive as an `error` message after a 200 status. `Cont` messages are keep-alives. A response-scanning proxy must de-frame this to see record data.

Status codes a proxy must pass through unmodified: 200, 204, 206, 301, 304, 307, 400, 403, 404, 405, 409, 411, 412, 416, 500, 501, 503 (`SlowDown`). 304 and HEAD responses have headers describing a body that is not sent.

---

## 4. HTTP-layer concerns

| Topic | AWS S3 | On-prem | Source |
|---|---|---|---|
| HTTP version | HTTP/1.1 only at the S3 endpoint; no AWS statement of HTTP/2 support found (CloudFront is the documented way to get h2/h3) | MinIO serves HTTP/2 over TLS (rclone ships a `disable_http2` workaround "specifically minio"). StorageGRID documents HTTP/1.1 and "does not support HTTP/1.1 pipelining". Ceph RGW beast, ECS: UNVERIFIED | [re:Post](https://repost.aws/questions/QU22F0GAPNRfmTPdW283_i7A/does-amazon-s3-support-http-2), rclone s3.go, [StorageGRID S3](https://docs.netapp.com/us-en/storagegrid-117/s3/) |
| Keep-alive | Supported; S3 closes idle connections after about **5 s** (CRT source comment). Clients pool connections and open many in parallel | RGW `request_timeout_ms` default 65,000 ms | aws-c-s3 `s3_client.c`, Ceph frontends |
| Pipelining | Not used by SDKs; UNVERIFIED on AWS | StorageGRID: not supported | — |
| Slow/idle body | `400 RequestTimeout` "Your socket connection to the server was not read from or written to within the timeout period". Exact interval (commonly cited 20 s): UNVERIFIED | RGW 65 s | ErrorResponses |
| Client stall detection | CRT declares a connection dead after 30 s without activity; s3cmd 300 s | — | aws-c-s3 |
| HTTP trailers | Not used. aws-chunked trailers are entity-body bytes (§2.2), even under `Transfer-Encoding: chunked` | same | botocore source |
| Redirects | `307 TemporaryRedirect` (bucket DNS not yet propagated; body has `<Endpoint>`; do not cache), `301 PermanentRedirect` (wrong endpoint/Region; "Send all future requests to this endpoint"; presence of `Location` / `x-amz-bucket-region` headers: UNVERIFIED). Clients must replay the whole request, body included, to another host | n/a for a single-site store | [UsingRouting](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/UsingRouting.html), RESTRedirect |
| Retries | SDKs retry 5xx, 503 `SlowDown`, timeouts and embedded-200 errors with backoff; AWS advises retrying on a **new connection with fresh DNS**; retry small requests after 2 s then 4 s | — | [design patterns](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance-design-patterns.html) |
| Idempotency | PUT object, UploadPart (same part number), DELETE, Abort are idempotent. Not idempotent / state-dependent: CreateMultipartUpload (new ID each time), CompleteMultipartUpload after success, append with write offset, conditional writes, POST Object in versioned buckets | — | derived |
| Long silent responses | CompleteMultipartUpload and copies: 200 header, then whitespace or nothing for minutes | RGW copy progress stream | §2.4, §2.6 |
| HEAD / 304 | `Content-Length` present, no body | same | HeadObject |
| Signed headers | SigV4 covers `host`, all `x-amz-*` headers (incl. `x-amz-content-sha256`, `x-amz-decoded-content-length`, `x-amz-trailer`), usually `content-encoding` and sometimes `content-length`, plus the query string; any proxy rewrite of a signed header breaks auth | same | sigv4-streaming examples |

Request-smuggling / desync surfaces specific to S3:

| Ambiguity | Why it matters |
|---|---|
| `Content-Length` + `Transfer-Encoding` both present | AWS says CL must be omitted when TE is sent; backends differ in which wins |
| aws-chunked looks like HTTP chunked | A proxy that mistakes one layer for the other mis-frames the body. Unsigned aws-chunked + TE chunked gives two nested, syntactically identical chunk streams |
| `x-amz-decoded-content-length` != real decoded size | StorageGRID does not check it. Front-end sees N bytes of "object", backend stores M |
| aws-chunk size line vs data | Oversized hex size, missing CRLF, chunk < 8 KB, extra chunks after the zero chunk, bytes after the trailer: backends differ on rejection |
| Trailer line endings | AWS accepts `\n\r\n` and `\r\n` after the checksum value |
| `Content-Encoding: aws-chunked` absent but `STREAMING-*` present (or the reverse) | AWS treats the header as optional for trailer uploads; a proxy keyed only on `Content-Encoding` misses framed bodies |
| POST Object fields after `file` | Ignored by S3; a scanner that parses them sees data S3 does not |
| `Expect: 100-continue` with early final response | If the proxy forwards the body after the backend already answered 4xx, the leftover bytes can be parsed as a new request on a reused server-side connection |
| BIG-IP chunk handling | In `sustain`/`rechunk` modes "Any chunk extensions are lost" (HTTP-level extensions only; aws-chunked signatures are body data and survive unless the body is rewritten) |

DoS considerations: 5 GB (AWS) to 5 TiB (MinIO, StorageGRID) single bodies; 10,000-part uploads; slow-body senders holding connections up to the backend timeout; many parallel connections per legitimate client (so naive per-IP connection caps hurt real users); orphaned multipart uploads as unbounded hidden storage; 100-continue used to hold server-side connections open without sending a body; whitespace-padded Complete responses holding proxy connections for minutes.

### BIG-IP constraints found

| Area | Documented behaviour | Source |
|---|---|---|
| HTTP profile header limits | `max-header-size` default **32768** bytes (request line + all headers); `max-header-count` default **64**; exceeding either drops/resets the connection unless `oversize-client-headers` / `excess-client-headers` pass-through is enabled. Larger than S3's 8 KB, so the profile will not enforce S3's limit by default | [tmsh ltm profile http (17.0)](https://docs.f5.com/cli/tmsh-reference/17.0.0/modules/ltm/ltm_profile_http/) |
| `max-requests` | default 0 (unlimited per connection) | same |
| Pipelining | `enforcement pipeline` allow (default) / reject / pass-through | same |
| Unknown methods | `unknown-method` allow (default) / reject / pass-through | same |
| Chunking | `request-chunking` and `response-chunking` default **sustain** (15.0+): chunked messages stay chunked; `rechunk` unchunks, processes, re-chunks and re-adds trailer headers; `unchunk` (response) removes chunking and closes the connection. "Any chunk extensions are lost" | same; [Services Profiles 15.0](https://techdocs.f5.com/en-us/bigip-15-0-0/big-ip-local-traffic-management-profiles-reference/services-profiles.html) |
| HTTP trailers | Before 16.1.0 trailers on HTTP/HTTP2 virtuals were dropped or ignored (Bug ID 942105, fixed 16.1.0). Not needed for S3 (see above) but relevant if a client uses real HTTP trailers | [ID942105](https://cdn.f5.com/product/bugtracker/ID942105.html) |
| `HTTP::collect` | Buffers body in TMM memory. Tcl variable max 4 MB (v9/v10), **32 MB** (v11+); F5 warns 32 MB per connection "can quickly exhaust TMM memory"; community guidance ~8 MB when manipulating payload. Without a length argument, processing stalls until `HTTP::release`. One outstanding collect per connection across iRules | [HTTP::collect](https://docs.f5.com/cli/tmsh-reference/17.0.0/modules/ltm/ltm_rule_command_http_collect/), [DevCentral codeshare](https://community.f5.com/kb/codeshare/http-payload-collection/277166) |
| Expect: 100-continue | No HTTP-profile setting found. Related defects: ID851857 (100 Continue split across packets), ID1489657 (100 Continue from HTTP/2 server side, fixed 16.1.5), ID557508 (ASM handled 100-continue only for POST until fixed). Default LTM behaviour (forward `Expect`, relay `100`): UNVERIFIED — must be lab-tested, including with `HTTP::collect` | [ID851857](https://cdn.f5.com/product/bugtracker/ID851857.html), [ID557508](https://cdn.f5.com/product/bugtracker/ID557508.html) |
| ASM/AWAF buffering | A "long request" is anything above `request_buffer_size` (10 KB default); ASM buffers at most `long_request_buffer_size` = **10 MB default, 30 MB maximum**; beyond that the violation is "Request length exceeds defined buffer size" (block or pass uninspected). ASM antivirus-over-ICAP is bounded by the same buffer (~20 MB cited) and disabling that violation bypasses scanning. No my.f5.com K-article was retrieved in this pass; figures are from DevCentral and OPSWAT | [DevCentral](https://community.f5.com/discussions/technicalforum/asm-too-many-concurrent-long-requests/319569), [OPSWAT KB](https://www.opswat.com/docs/mdicap/v5.16.1/knowledge-base/why-do-large-files-fails-to-upload-to-icap-via-f5-bigip-asm-), [ASM/ICAP thread](https://community.f5.com/discussions/technicalforum/asm-and-icap-file-scanning/252664) |
| LTM request-adapt / response-adapt + ICAP | HTTP virtual -> request-adapt profile -> internal virtual -> ICAP profile -> ICAP pool; streams rather than using the ASM buffer. `preview-size` default 1024 (0 disables the fallback copy), `timeout`, `service-down-action` ignore/drop/reset. No documented body-size limit found; large bodies need raised timeouts | [Content adaptation (17.0)](https://techdocs.f5.com/en-us/bigip-17-0-0/big-ip-local-traffic-manager-implementations/configuring-content-adaptation-for-http-requests.html), [REST ref](https://clouddocs.f5.com/api/icontrol-rest/APIRef_tm_ltm_profile_request-adapt.html) |
| Idle timeout | TCP profile idle timeout default 300 s — shorter than a slow Complete/copy can be silent only if the backend sends no keep-alive whitespace | [IP::idle_timeout](https://clouddocs.f5.com/api/irules/IP__idle_timeout.html) |
| `max-header-size` with HTTP/2 | Very large values with HTTP/2 or HTTP/3 profiles can crash TMM (ID2298069) | [ID2298069](https://cdn.f5.com/product/bugtracker/ID2298069.html) |

---

## 5. Content inspection (malware / DLP via ICAP)

| Obstacle | Detail | Consequence |
|---|---|---|
| Size vs buffers | Objects up to 5 GB per request (AWS) or 5 TiB (MinIO/StorageGRID); `HTTP::collect` <= 32 MB, ASM <= 30 MB | In-line buffer-and-scan is impossible for large bodies; only streaming ICAP (request-adapt) or out-of-band scanning scales |
| Hold-until-verdict | PutObject is atomic on the backend, but a streaming proxy has already forwarded most bytes when a late signature matches | The proxy must be able to abort the backend connection before the final byte/zero chunk so the object is never committed; for multipart it must also Abort the upload or block Complete |
| aws-chunked | Body bytes include size lines, signatures and a trailer | Scanner must be fed de-framed data. De-framing for the backend as well breaks SigV4 unless the proxy re-signs |
| Double chunking | TE chunked outside, aws-chunked inside | Two de-framing stages; BIG-IP handles only the outer one |
| Multipart | Each part is an independent request, any order, parallel connections, possibly different client IPs; part numbers can be overwritten; final order is by part number | Per-request scanning sees fragments. A signature or archive split across a part boundary, or parts uploaded out of order, evades it. Reliable detection needs reassembly or a post-Complete scan |
| UploadPartCopy / CopyObject | No body on the wire; ranges of existing (possibly individually clean) objects are concatenated server-side | In-line scanning cannot see the result at all |
| GetPart (new, 2026) | Parts of an in-progress upload are readable before Complete | Unscanned data can be exfiltrated/shared without ever becoming an object |
| Client-side encryption | S3 Encryption Client, rclone crypt, etc.: ciphertext on the wire | Opaque; policy can only allow or deny |
| SSE-C | Body is plaintext on the wire (key in `x-amz-server-side-encryption-customer-key` header), so uploads are scannable; later reads require the same key header | A post-upload/out-of-band scanner cannot read the object without the customer key |
| `Content-Encoding: gzip` etc. | Object stored compressed; `aws-chunked,gzip` is legal | Scanner must decompress after de-framing; compression bombs |
| Ranged GET | Clients fetch 5–64 MiB ranges in parallel | Download scanning sees fragments, same as multipart upload |
| Select / Object Lambda | Content is transformed or framed in event-stream | Needs its own de-framer or must be blocked |
| POST Object | File is a MIME part after <= 20 KB of fields | Scanner must parse multipart/form-data and stop at the file part's closing boundary |
| ICAP latency | Scanner time adds to the body-idle clock of both client (CRT 30 s) and backend (RGW 65 s, AWS `RequestTimeout`) | Verdict must arrive well inside those limits or the proxy must trickle |

---

## 6. Firewall requirements derived

Wire-format handling
1. Accept and forward, without altering any SigV4-signed header or body byte, all seven `x-amz-content-sha256` modes in §2.2, including `STREAMING-UNSIGNED-PAYLOAD-TRAILER` with `Transfer-Encoding: chunked` and no `Content-Length` (test: default-config boto3 >= 1.36, AWS CLI >= 2.23, Java 2.30, Go S3 >= 1.73, rclone uploads succeed and the stored checksum matches).
2. Detect aws-chunked framing from **either** `Content-Encoding` containing `aws-chunked` **or** an `x-amz-content-sha256` value starting `STREAMING-`; reject requests where exactly one of the two indicates framing only if the backend does (configurable per backend).
3. Parse aws-chunked strictly: hex size line, optional `;chunk-signature=<64 hex>`, CRLF, exactly N data bytes, CRLF; zero chunk; optional trailer lines limited to names listed in `x-amz-trailer`; optional `x-amz-trailer-signature`; final CRLF; no bytes after. Reject anything else with 400.
4. Enforce sum of aws-chunk data sizes == `x-amz-decoded-content-length`, and, when `Content-Length` is present, the encoded-length invariant of §2.2. This must hold even when the backend (StorageGRID) does not check.
5. Enforce minimum aws-chunk size 8,192 bytes for non-final chunks (configurable) and a configurable maximum chunk size.
6. Reject requests carrying both `Content-Length` and `Transfer-Encoding`; reject body-bearing PUT/POST with neither `Content-Length` nor (`Transfer-Encoding: chunked` + `x-amz-decoded-content-length`) with 411.
7. Never treat aws-chunked trailers as HTTP trailer fields, and never emit HTTP trailer fields towards the backend.
8. If chunk signatures are to be verified, implement the chained HMAC of §2.2 for `...-PAYLOAD` and `...-PAYLOAD-TRAILER`; state explicitly that ECDSA (SigV4A) chunk signatures are verified, passed unverified, or rejected.

Size and resource limits
9. Per-backend configurable maxima, defaulting to AWS values: single PUT/UploadPart/POST body 5 GiB; part number 1–10,000; object size 48.8 TiB; request header section 8 KB and user metadata 2 KB (BIG-IP's default 32,768/64 does not enforce this). On-prem backends accept far larger single PUTs, so the firewall is the only bound.
10. Enforce a minimum body data rate and a body idle timeout shorter than the backend's (RGW 65 s; AWS value to be measured), returning `400 RequestTimeout`-compatible XML.
11. Do not impose per-source-IP connection caps below ~64 without an allow-list: default clients open 4–25 connections per transfer and tools such as s5cmd up to 256.
12. Bound the number of concurrent in-flight bodies and total buffered bytes per client and globally; no code path may buffer a full object body in TMM memory (`HTTP::collect` only for bounded XML/form control bodies, e.g. <= 1 MB for CompleteMultipartUpload with 10,000 parts — measure the real maximum).

Expect / responses / connections
13. Forward `Expect: 100-continue` to the backend and relay the backend's interim `100` or early final status; never synthesise `100 Continue` before the request has passed header-level policy and the backend has answered. Test: a PUT that the backend rejects with 403 transfers zero body bytes; boto3 does not incur its 1 s fallback delay.
14. When the backend sends a final status before the request body is complete, close (do not reuse) the server-side connection.
15. Pass through `200 OK` responses whose body is delayed by minutes and preceded by whitespace (CompleteMultipartUpload, CopyObject, UploadPartCopy, RGW copy progress) without buffering, without idle-timing them out, and without rewriting; logging/metrics must classify the outcome from the XML root element (`<Error>` vs result), not from the status code.
16. Pass 206, 304, 307, 301, 412, 416, 503 and HEAD responses unmodified (no added body, no altered `Content-Length`); for AWS backends decide and document whether 307/301 `Location`/`<Endpoint>` values are rewritten, followed, or blocked.
17. Server-side connection reuse must tolerate the backend closing idle connections after ~5 s (AWS) without surfacing errors to clients; retried requests must use a new connection.
18. State HTTP/2 policy explicitly: client-side h2 either disabled or translated to HTTP/1.1 towards AWS S3; verify aws-chunked uploads and 100-continue behave identically through the h2 gateway.

Multipart, copy, POST
19. Classify the seven multipart operations plus GetPart by method + query (`uploads`, `uploadId`, `partNumber`, `x-amz-copy-source`) and apply object-write policy to CreateMultipartUpload (where metadata, SSE and checksum type are fixed) and again to CompleteMultipartUpload.
20. Decide and document one of: (a) stateful multipart tracking (uploadId -> principal, bucket, key, created, part sizes/verdicts, cumulative bytes) with a bounded table and expiry, or (b) stateless with compensating controls (mandatory backend lifecycle `AbortIncompleteMultipartUpload`, per-principal rate limits on Create/UploadPart, post-Complete scanning). Mixed designs must say which checks rely on state.
21. Provide a control for incomplete-upload abuse: limit on open uploads and parked bytes per principal/bucket (if stateful) or a monitored report from ListMultipartUploads (if stateless).
22. Treat `x-amz-copy-source` (CopyObject, UploadPartCopy) as a second resource: parse bucket/key/versionId/ARN forms after URL-decoding, apply read policy to the source and write policy to the destination, and be able to deny cross-bucket copies and `x-amz-copy-source-range` assembly.
23. For POST Object, parse multipart/form-data fields up to 20 KB before the `file` part to extract `key`, `acl`, `Content-Type`, `policy`, `success_action_redirect`, `success_action_status`; apply the same policy as PutObject; validate or deny `success_action_redirect` targets; ignore everything after the file part exactly as S3 does; or block POST Object entirely.
24. Be able to block individually: GetPart, SelectObjectContent, GetObjectTorrent (`?torrent`), Object Lambda endpoints, append (`x-amz-write-offset-bytes`), and multi-range `Range` headers.
25. Pass conditional-write headers (`If-Match`, `If-None-Match`) and their 412/409/404 outcomes unmodified; never retry a non-idempotent request (Create/CompleteMultipartUpload, append, conditional writes, POST Object) on the client's behalf.

Content inspection
26. If payloads are scanned in-line, the scanner must receive de-framed object bytes (HTTP chunking removed, aws-chunked removed, multipart/form-data file part isolated) while the backend receives the original bytes unchanged.
27. A blocking verdict must prevent commit: abort the backend request before the last byte/zero chunk for single PUTs; for multipart, deny the part and either abort the upload or deny Complete.
28. Document the multipart evasion limit: per-part scanning cannot detect content split across parts or assembled by UploadPartCopy; if that risk is in scope, require either reassembly-order carry-over state or a post-Complete scan with quarantine, and block GetPart on unscanned uploads.
29. Define explicit policy for unscannable content: client-side-encrypted bodies, SSE-C (scannable in transit, unreadable later), `Content-Encoding` other than identity/aws-chunked, bodies above the scanner's size limit — each must map to allow, deny, or allow-and-tag, never to silent bypass.
30. ICAP path must be the streaming LTM request-adapt/response-adapt design, not the ASM antivirus buffer (10 MB default, 30 MB max); verify the largest allowed body, the preview/`service-down-action` behaviour, and that scanner latency stays inside client (30 s CRT) and backend idle limits.

Compatibility matrix to test before design freeze
31. Run default-config and `WHEN_REQUIRED`-config uploads/downloads (single, multipart, ranged) from AWS CLI v2 (classic and CRT), boto3, Java v2, Go v2, JS v3, rclone, s3cmd, mc, s5cmd against each target backend through the firewall, recording for each: body framing seen, `Expect` use, connection count, HTTP version, and result.

## 7. Open questions

- AWS `RequestTimeout` interval and exact behaviour for multi-range `Range` headers (ignored vs rejected) on AWS, MinIO, RGW, StorageGRID, ECS.
- Whether AWS rejects plain `Transfer-Encoding: chunked` PUTs lacking `x-amz-decoded-content-length` with 411 in all cases, and what each on-prem store does.
- BIG-IP default handling of `Expect: 100-continue` (LTM alone, with `HTTP::collect`, with request-adapt, with HTTP/2 client side) on the target TMOS version; no authoritative K-article retrieved.
- BIG-IP behaviour for a request with nested chunking when an iRule inspects `HTTP::payload` in `sustain` mode (is the iRule given dechunked data, in what increments).
- Which MinIO, Ceph (upstream Reef/Squid point release) and ECS versions fully accept unsigned-trailer uploads and CRC64NVME; whether they validate chunk signatures and decoded length.
- Dell ECS limits and HTTP behaviour (nothing verified here).
- Whether the firewall will terminate and re-sign SigV4 (enables body normalisation) or stay signature-transparent (forbids any body or signed-header rewrite) — decides requirements 1, 26.
- Maximum real size of a 10,000-part CompleteMultipartUpload XML body with all checksum elements (drives the control-body buffer limit).
