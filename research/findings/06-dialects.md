# 06 — S3 dialects: how servers and clients deviate from AWS S3

Research date: 2026-12-09. Scope: protocol-level deviations relevant to an S3 firewall (reverse proxy on F5 BIG-IP) in front of AWS S3 or S3-compatible stores. Research only; no design.

**Evidence marking**

| Mark | Meaning |
|---|---|
| (no mark) | Checked in this session against the cited source (vendor doc, source code, issue tracker). |
| **UNVERIFIED** | From prior knowledge or secondary sources; not confirmed against a primary source in this session. Must be lab-tested or re-checked before it becomes a requirement. |
| **REPORTED** | Seen only in an issue tracker / forum / third-party write-up. |

Vendor docs describe the *current* release; deployed versions differ. Every per-backend statement below is a profile default to be confirmed against the actual backend version.

---

## 1. Cross-cutting dialect dimensions

### 1.1 Addressing

| Style | Form | Notes |
|---|---|---|
| Path | `https://endpoint/bucket/key` | Universal on S3-compatible stores. AWS still serves it for general-purpose buckets. |
| Virtual-hosted | `https://bucket.endpoint/key` | Needs wildcard DNS + wildcard certificate; breaks for bucket names containing dots under TLS (stated by StorageGRID and GCS docs). |
| Tenant/namespace in host | ECS `bucket.namespace.baseurl` or `namespace.baseurl/bucket`; OCI `namespace.compat.objectstorage.region…`; R2 `accountid.r2.cloudflarestorage.com`; HCP `bucket.tenant.hcp-domain` | The host carries more than the bucket. |
| Tenant in header | ECS `x-emc-namespace` | Bucket identity depends on a header. |
| Tenant in path | Ceph RGW `tenant:bucket` (S3) and Swift `/swift/v1/AUTH_tenant/container` | UNVERIFIED for exact S3 syntax. |

Consequence: the firewall cannot derive (tenant, bucket, key) from the URL path alone; the derivation rule is per backend.

### 1.2 Authentication variants seen on the wire

| Variant | Marker | Server support (see matrix) |
|---|---|---|
| SigV4 header | `Authorization: AWS4-HMAC-SHA256 …` + `x-amz-content-sha256` | Universal. |
| SigV4 presigned | `X-Amz-Algorithm`, `X-Amz-Credential`, `X-Amz-Date`, `X-Amz-Expires`, `X-Amz-SignedHeaders`, `X-Amz-Signature` (+ `X-Amz-Security-Token`) | Universal; R2 only on the S3 API hostname, not custom domains. |
| SigV2 header | `Authorization: AWS AKID:sig` | Still accepted by MinIO, Ceph RGW, StorageGRID, FlashBlade, ECS; rejected by Garage, Qumulo, OCI, S3A client. |
| SigV2 presigned | `AWSAccessKeyId`, `Expires`, `Signature` | Same set as SigV2. |
| SigV4A | `AWS4-ECDSA-P256-SHA256`, `X-Amz-Region-Set` | AWS only (MRAP). No S3-compatible store found documenting it. UNVERIFIED as a universal negative. |
| POST policy (browser form) | multipart/form-data with `policy`, `x-amz-signature` | AWS, MinIO, Ceph, Garage, SeaweedFS, FlashBlade; not B2. |
| Anonymous | no auth | Depends on bucket policy/ACL; StorageGRID `OPTIONS /` and ECS `GET /?ping` are unauthenticated by design. |
| STS session | `x-amz-security-token` | MinIO, Ceph, SeaweedFS, R2 temp credentials, StorageGRID (UNVERIFIED), ECS/ObjectScale IAM (UNVERIFIED). |
| Non-AWS auth on same endpoint | GCS `Bearer` OAuth / `GOOG4-…`; IBM COS IAM `Bearer` + `ibm-service-instance-id`; Swift `X-Auth-Token`; MinIO admin/metrics JWT `Bearer` | Present whenever the backend multiplexes other APIs on the S3 port. |

### 1.3 `x-amz-content-sha256` / payload modes

| Value | Body framing | Used by |
|---|---|---|
| hex SHA-256 | plain | Default for small/non-streaming requests; default over plain HTTP in botocore. |
| `UNSIGNED-PAYLOAD` | plain | botocore/CLI streaming uploads over HTTPS (pre-2025), minio-go over TLS, rclone for non-AWS providers, all presigned URLs. |
| `STREAMING-AWS4-HMAC-SHA256-PAYLOAD` | `aws-chunked`, per-chunk signatures | AWS SDK Java v1/v2 default for PutObject/UploadPart (UNVERIFIED), minio-go over plain HTTP. |
| `STREAMING-UNSIGNED-PAYLOAD-TRAILER` | `aws-chunked` + trailing `x-amz-checksum-*` | Default of 2025+ AWS SDKs for streaming uploads over HTTPS (botocore source: trailer mode is chosen for streaming input and only over TLS). |
| `STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER` | `aws-chunked` + signed trailer | SDKs with payload signing enabled or over HTTP (UNVERIFIED which SDKs). |
| `STREAMING-AWS4-ECDSA-P256-SHA256-PAYLOAD[-TRAILER]` | SigV4A streaming | AWS only. UNVERIFIED. |

Source for botocore behaviour: https://github.com/boto/botocore/blob/develop/botocore/httpchecksum.py, https://github.com/boto/botocore/blob/develop/botocore/auth.py

Server acceptance of these values is one of the most variable dialect properties:

- Ceph RGW documents all five SigV4 values (https://docs.ceph.com/en/latest/radosgw/s3/authentication/).
- StorageGRID accepts a hex hash "without validation, as if UNSIGNED-PAYLOAD", and does not verify chunk signatures of `aws-chunked` bodies; lists `x-amz-trailer` and `x-amz-sdk-checksum-algorithm` under "request headers aren't supported" for PutObject (https://docs.netapp.com/us-en/storagegrid/s3/s3-rest-api-supported-operations-and-limitations.html, https://docs.netapp.com/us-en/storagegrid/s3/put-object.html).
- Qumulo: streaming-trailer modes "partial"; CRC32/CRC32C trailers rejected, only CRC64NVME and SHA-256 accepted (https://docs.qumulo.com/administrator-guide/s3-api/supported-s3-functionality-known-limits.html).
- GCS: `x-amz-decoded-content-length` has no equivalent (https://docs.cloud.google.com/storage/docs/migrating); aws-chunked support UNVERIFIED.

### 1.4 The 2025 AWS SDK default-checksum change

| Fact | Source |
|---|---|
| Since January 2025 AWS SDKs/CLI calculate a CRC checksum on every upload by default (`request_checksum_calculation=WHEN_SUPPORTED`) and validate response checksums by default (`response_checksum_validation=WHEN_SUPPORTED`). Opt-out: `WHEN_REQUIRED` (config file, `AWS_REQUEST_CHECKSUM_CALCULATION`, `AWS_RESPONSE_CHECKSUM_VALIDATION`). | https://docs.aws.amazon.com/sdkref/latest/guide/feature-dataintegrity.html |
| Default algorithm: CRC64NVME for AWS CLI v2 and C++ SDK; CRC32 for boto3/CLI v1, Go v2, Java 2.x, JS v3, Kotlin, .NET 3.x/4.x, PHP, Ruby, Rust, Swift. Not implemented in Go v1, Java 1.x, JS v2. | same |
| First versions: boto3/botocore 1.36.0; AWS CLI 2.23.0; Go v2 `service/s3` v1.73.0. Other SDK version numbers UNVERIFIED. | https://bugzilla.redhat.com/show_bug.cgi?id=2394196, https://www.dell.com/support/kbdoc/en-us/000299507/awscli-fails-with-missing-content-md5, https://gitlab.com/gitlab-org/gitlab-runner/-/merge_requests/6691 |
| Wire effect on PutObject/UploadPart: `x-amz-sdk-checksum-algorithm`, and either header `x-amz-checksum-<alg>` or trailer mode (`Content-Encoding: aws-chunked`, `x-amz-trailer: x-amz-checksum-<alg>`, `x-amz-content-sha256: STREAMING-UNSIGNED-PAYLOAD-TRAILER`, `x-amz-decoded-content-length`). | botocore source (above) |
| Wire effect on GetObject: `x-amz-checksum-mode: ENABLED` is sent by default. | sdkref page (response validation); header name UNVERIFIED per SDK |
| Operations that used to carry `Content-MD5` (e.g. DeleteObjects) now carry a CRC checksum header instead; Dell ECS answered "Missing required header for this request: Content-MD5". | Dell KB 000299507 |
| Breakage reported on Ceph RGW (older), Dell ECS, VAST, pre-2025 MinIO, GCS, and others; SDK-side workaround is `when_required`. | https://xuanwo.io/links/2025/02/aws_s3_sdk_breaks_its_compatible_services/, https://bugzilla.redhat.com/show_bug.cgi?id=2370002, AWS C++ SDK doc https://docs.aws.amazon.com/sdk-for-cpp/latest/api/root/html/md_docs_2_m_d5_checksum_fallback.html |
| Ceph RGW: CRC32/CRC32C/CRC64NVME trailers succeed, SHA256 trailer returned 400 InvalidArgument in one tested build. | REPORTED https://bugzilla.redhat.com/show_bug.cgi?id=2394196 |

Firewall relevance: (a) uploads from current SDKs arrive `aws-chunked` framed with a trailer and an unsigned body, so any body inspection must de-frame and cannot rely on a signed payload hash; (b) the firewall must pass through `x-amz-checksum-*`, `x-amz-sdk-checksum-algorithm`, `x-amz-trailer`, `x-amz-checksum-mode`, `x-amz-checksum-type` unchanged; (c) whether the backend accepts them is a backend property the firewall should not try to "fix".

### 1.5 Other recurring deviations

| Area | Deviation | Evidence |
|---|---|---|
| `x-id` query parameter | AWS SDK Go v2 (and JS v3, UNVERIFIED) append `?x-id=<OperationName>`; GCS rejects it, rclone strips it for GCS. | https://github.com/rclone/rclone/blob/master/backend/s3/s3.go (`use_x_id`), `provider/GCS.yaml` |
| `Accept-Encoding` in signature | GCS and Linode/Ceph-based stores alter it; rclone has `sign_accept_encoding: false` for GCS, Ceph, Linode. | rclone `backend/s3/provider/{GCS,Ceph,Linode}.yaml` |
| ListObjects | V2 unsupported or unreliable on some stores → clients pinned to V1 (rclone: Ceph, IBM COS, SeaweedFS, Tencent COS, Huawei OBS, "Other"). `encoding-type=url` not honoured by several (rclone `list_url_encode: false`). Qumulo listings are not alphabetically ordered and only `/` works as delimiter. | rclone provider yamls; Qumulo doc |
| CreateBucket on existing bucket | `BucketAlreadyOwnedByYou` vs `BucketAlreadyExists` vs 200; GCS returns `BucketNameUnavailable`. | rclone `use_already_exists` help text; `GCS.yaml` |
| ETag | Multipart ETag not `md5-N` on R2 ("random"), Alibaba OSS, IBM COS, Tencent COS, SeaweedFS; Qumulo ETag never guaranteed MD5. | rclone `use_multipart_etag`; Qumulo doc |
| Response `x-amz-id-2` | Absent on Ceph RGW and StorageGRID. | Ceph and StorageGRID docs |
| Error codes | Vendor-specific codes: StorageGRID `XNotImplemented`, `XComplianceConflict`, …; Qumulo `Qumulo*`; Ceph `PositionNotEqualToLength`, `ObjectNotAppendable`; R2 numeric codes plus S3 codes. | cited vendor docs |
| Date formats | StorageGRID LastModified precision differs between HeadObject and ListObjects. | https://docs.netapp.com/us-en/storagegrid/s3/operations-on-buckets.html |
| Conditional writes (`If-None-Match: *`, `If-Match` on PUT) | Supported by AWS (2024), R2, ONTAP 9.19.1+, Ceph (fixes in 19.2.7); StorageGRID: "might return 501" or be silently ignored depending on config. | cited vendor docs |
| Region | Any string on most on-prem stores; R2 `auto` (also accepts `us-east-1`/empty); StorageGRID validates `LocationConstraint` against configured regions; S3A forbids `auto`/`sdk`/`ec2`. | R2, StorageGRID, Hadoop docs |
| Long-running copy | SeaweedFS (like AWS) returns 200 early then whitespace, error may appear in a 200 body. | https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API |

---

## 2. Servers

### 2.1 MinIO (community edition and AIStor)

**Status (verified 2026-12):** community edition is no longer developed. Admin features were removed from the community console in May 2025; official binaries/Docker images stopped in October 2025 (source-only; last tag `RELEASE.2025-10-15…`); maintenance mode declared 2025-12-03 (no features/PRs, security fixes case-by-case); `github.com/minio/minio` is archived/read-only (sources give 2026-02-12 and a re-archive on 2026-04-25). MinIO directs users to commercial AIStor (Free single-node / Enterprise). No fork with significant traction was identified. Sources: https://github.com/minio/minio, https://www.infoq.com/news/2025/12/minio-s3-api-alternatives, https://itsfoss.com/news/minio-moves-away-from-open-source/, https://blog.vonng.com/en/db/minio-resurrect/, https://aur.archlinux.org/packages/minio/. Implication: deployed community MinIO is a frozen dialect (and unpatched); AIStor is a separately evolving dialect (https://docs.min.io/aistor/developers/s3-api-compatibility/ — content UNVERIFIED).

The following is from the archived community source (`master`).

| Item | Finding | Source |
|---|---|---|
| Addressing | Path-style default; virtual-hosted only when `MINIO_DOMAIN` is set. | UNVERIFIED (docs); rclone `Minio.yaml` forces path-style |
| Signatures | SigV4 (header, presigned, streaming, trailers) and SigV2. SigV4A: not found. | UNVERIFIED for SigV2 detail |
| Limits | 5 TiB object, 5 MiB min part, 10 000 parts. | `cmd/utils.go` |
| Reserved bucket | `minio` — everything under `/minio/` is not S3 object traffic. | `cmd/generic-handlers.go` (`minioReservedBucket`) |
| Missing vs AWS | ACLs are stubs (policy-based access); no website hosting, logging, analytics/inventory/metrics configs, accelerate, request-payment, torrent, Intelligent-Tiering. | UNVERIFIED (docs) |
| Present | Versioning, object lock/retention/legal hold, lifecycle (incl. tiering), bucket replication, notifications, SSE-S3/KMS/C, tagging, policy, S3 Select, GetObjectAttributes, checksums/trailers, POST policy. | router `cmd/api-router.go` (84 handlers); details UNVERIFIED |

**Non-AWS surface on the S3 port (default 9000)** — from `cmd/*-router.go`:

| Path / marker | Function | Auth |
|---|---|---|
| `/minio/admin/v3/…` | Admin API (`mc admin`): `info`, `service` (restart/stop), `update`, `config`, `add-user`, `add-service-account`, `heal/…`, `pools/decommission`, `profiling/start`, `profile`, `inspect-data`, `speedtest…`, `site-replication/…`, IAM import/export, tiering, trace, logs. | SigV4 with admin credentials |
| `/minio/kms/v1/…` | KMS API | SigV4 |
| `/minio/health/live`, `/ready`, `/cluster`, `/cluster/read` | Health probes | none |
| `/minio/prometheus/metrics` (legacy), `/minio/v2/metrics/{cluster,bucket,node,resource}`, `/minio/metrics/v3…` | Prometheus metrics | JWT bearer, or public if `MINIO_PROMETHEUS_AUTH_TYPE=public` (UNVERIFIED) |
| `/minio/grid/v1` (+ lock route), `/minio/storage/v63/…`, `/minio/peer/v39/…`, bootstrap, lock REST | Internode RPC (WebSocket/HTTP) — same port as S3 | internode JWT |
| `POST /` with `Action=AssumeRole`, `AssumeRoleWithWebIdentity`, `AssumeRoleWithClientGrants`, `AssumeRoleWithLDAPIdentity`, `AssumeRoleWithCertificate`, `AssumeRoleWithCustomToken`, `Version=2011-06-15` | STS on the root path | SigV4 / token / mTLS / LDAP credentials in form body |
| Browser redirect | Anonymous GET/HEAD with `User-Agent` containing `Mozilla` is redirected to the Console (separate listener, default `:9001` via `--console-address`). | none |

**Non-AWS S3-level extensions**

| Extension | Form |
|---|---|
| Zip peek | `x-minio-extract: true` on GET/HEAD/List of `…/archive.zip/inner/path` (`cmd/s3-zip-handlers.go`) |
| Auto-extract tar | `X-Amz-Meta-Snowball-Auto-Extract`, `X-Amz-Meta-Minio-Snowball-Prefix`, `…-Ignore-Dirs`, `…-Ignore-Errors` on PutObject |
| Listen notifications | `GET /?events=…` and `GET /{bucket}?events=…` (long-lived streaming response) |
| List with metadata | `?list-type=2&metadata=true`, `?versions&metadata=true` |
| Replication control | `?replication-reset`, `?replication-reset-status`, `?replication-metrics[=2]`, `?replication-check` |
| Object Lambda | `GET /{bucket}/{key}?lambdaArn=…` |
| Force ops | `x-minio-force-delete` (DeleteBucket with contents), `x-minio-force-create` |
| Replication/internal request headers | `x-minio-source-mtime`, `x-minio-source-etag`, `x-minio-source-deletemarker`, `X-Minio-Source-Replication-Request`, `X-Minio-Source-Proxy-Request`, `x-minio-from-peer`, `X-Minio-Replication-*` |
| Response headers | `x-minio-deployment-id`, `x-minio-server-status`, `x-minio-write-quorum`, `x-minio-read-quorum`, `x-minio-healing-drives`, `x-minio-storage-class-defaults`, `X-Minio-Error-Code`/`-Desc` (UNVERIFIED for the last two) |
| Reserved metadata | `X-Minio-Internal-*` (must never be client-settable) |

Source: https://github.com/minio/minio/blob/master/internal/http/headers.go, `cmd/api-router.go`, `cmd/admin-router.go`, `cmd/healthcheck-router.go`, `cmd/metrics-router.go`, `cmd/kms-router.go`, `cmd/sts-handlers.go`.

### 2.2 Ceph RGW

| Item | Finding | Source |
|---|---|---|
| Addressing | Path-style always; virtual-hosted when `rgw_dns_name` is set (no default). Static website on `rgw_dns_s3website_name`. | https://docs.ceph.com/en/latest/radosgw/config-ref/ |
| Signatures | SigV4 with `x-amz-content-sha256` = hash, `UNSIGNED-PAYLOAD`, `STREAMING-UNSIGNED-PAYLOAD-TRAILER`, `STREAMING-AWS4-HMAC-SHA256-PAYLOAD`, `…-PAYLOAD-TRAILER`; SigV2 "continues to be supported"; presigned V2 and V4 (max 604800 s); `rgw_s3_auth_disable_signature_url` can disable presigned. SigV4A not mentioned. | https://docs.ceph.com/en/latest/radosgw/s3/authentication/ |
| Feature table | Supported: bucket lifecycle, replication (partial, cross-zone only), policy, website, ACLs (different canned ACL set), notifications, versioning, request payment, POST Object, multipart, tagging, storage classes, logging, ownership controls, PublicAccessBlock, GetObjectAttributes (Tentacle+), object lock (retention, legal hold). | https://docs.ceph.com/en/latest/radosgw/s3/ |
| Missing | `x-amz-id-2`; AWS analytics/inventory/metrics/intelligent-tiering/accelerate configs (UNVERIFIED); S3 Select present only as an optional feature (UNVERIFIED). | same |
| Limits | Min part 5 MiB (`rgw_multipart_min_part_size`); others configurable (`rgw_max_put_size`, `rgw_multipart_part_upload_limit` — values UNVERIFIED). | config-ref |
| Checksums | Flexible checksums and trailers present in current releases; SHA256 trailer failure REPORTED; older releases (pre-Squid, UNVERIFIED boundary) rejected the 2025 SDK defaults. | bugzilla links in §1.4 |
| Recent security note | Squid 19.2.6 release notes list a SigV4 verifier flaw allowing injection of arbitrary `x-amz-*` headers (CVE-2026-54330) and an STS token flaw (CVE-2026-39944). Relevant: the backend's own signature check is not a guarantee. | https://docs.ceph.com/en/latest/releases/squid/ |

**Non-S3 surface on the same frontend port.** Default `rgw_enable_apis` = `s3, s3control, s3website, swift, swift_auth, admin, sts, iam, notifications, s3vectors` (config-ref). So, unless disabled, one listener serves:

| Path / marker | Function |
|---|---|
| `/admin/…` (`rgw_admin_entry`, default `admin`) | Admin Ops API: `/admin/info`, `/admin/usage`, `/admin/user` (+`?subuser`, `?key`, `?caps`, `?quota`), `/admin/bucket` (+`?index`, `?object`, `?policy`, `?quota`), `/admin/account`, `/admin/ratelimit`, `/admin/dedup`. S3-signed, needs admin caps. Also used for multisite sync (`/admin/log`, `/admin/metadata`, `/admin/realm`, … — UNVERIFIED list). Source: https://docs.ceph.com/en/latest/radosgw/adminops/ |
| `/swift/v1/…` (`rgw_swift_url_prefix`, default `swift`) | OpenStack Swift API on the same buckets |
| `/auth/v1.0` | Swift v1 auth (`swift_auth`) — returns tokens for subuser/key (UNVERIFIED path) |
| `/swift/healthcheck` | Health probe (UNVERIFIED path) |
| `POST /` with `Action=…` | STS (`AssumeRole`, `AssumeRoleWithWebIdentity`, `GetSessionToken`), IAM (users, roles, policies, OIDC providers, account API), SNS-compatible topics (`CreateTopic`, …) for bucket notifications |
| `/v20180820/…` (UNVERIFIED path) | `s3control` (account PublicAccessBlock) |
| s3vectors | New API enabled by default in `latest` docs; path UNVERIFIED |

**RGW S3-level extensions**

| Extension | Form | Source |
|---|---|---|
| Append object | `PUT /{bucket}/{key}?append&position=N`; response `x-rgw-next-append-position`; errors `PositionNotEqualToLength`, `ObjectNotAppendable`, `InvalidBucketstate` (409) | https://docs.ceph.com/en/latest/radosgw/s3/objectops/ |
| Conditional delete | `x-amz-delete-if-unmodified-since` | same |
| Bucket stats headers | `X-RGW-Object-Count`, `X-RGW-Bytes-Used`, `X-RGW-Quota-*` on HeadBucket | UNVERIFIED |
| Usage | `GET /?usage` | UNVERIFIED |
| Unordered listing | `?allow-unordered=true` | UNVERIFIED |
| Multisite internal params | `rgwx-*` query parameters (e.g. `rgwx-zonegroup`, `rgwx-uid`, `rgwx-source-zone`) between zones | UNVERIFIED |
| Tenant addressing | `tenant:bucket` / `tenant$user` | UNVERIFIED |

### 2.3 NetApp StorageGRID

| Item | Finding | Source |
|---|---|---|
| Addressing | Path and virtual-hosted (needs configured endpoint domain names). | https://docs.netapp.com/us-en/storagegrid/s3/s3-rest-api-supported-operations-and-limitations.html |
| Signatures | SigV2 "full support"; SigV4 with exceptions: payload hash not validated, chunk signatures not verified. With SigV4, `x-amz-date` must be present ("date header is not supported"). Presigned URLs supported. | same; https://docs.netapp.com/us-en/storagegrid/s3/authenticating-requests.html |
| Checksums | Request headers `x-amz-checksum-crc32`, `-crc32c`, `-crc64nvme`, `-sha256` supported; `-md5`, `-sha1`, `-sha512`, `-xxhash*`, `x-amz-sdk-checksum-algorithm`, `x-amz-trailer` listed as not supported on PutObject. `Transfer-Encoding: chunked` only together with `aws-chunked` signing. No default CRC64NVME is computed. | https://docs.netapp.com/us-en/storagegrid/s3/put-object.html |
| Conditional PUT/DELETE | `If-Match` / `If-None-Match` on PutObject and DeleteObject: 501 or silently non-functional depending on configuration. | put-object, operations-on-objects pages |
| Bucket ops present | CORS, encryption (AES256 only), lifecycle (Expiration/NoncurrentVersionExpiration only — no Transition, no AbortIncompleteMultipartUpload), policy, replication (CloudMirror semantics), tagging, versioning, object lock, notifications (SNS/Kafka/webhook URNs only), GetBucketAcl/GetObjectAcl (owner-only answer). | https://docs.netapp.com/us-en/storagegrid/s3/operations-on-buckets.html, …/operations-on-objects.html |
| Missing | PutBucketAcl/PutObjectAcl, website, logging, analytics/inventory/metrics, accelerate, request payment, MFA delete, directory buckets. | absence from the lists above |
| Present object ops | SelectObjectContent, RestoreObject (Cloud Storage Pool), UploadPartCopy, tagging, retention/legal hold. | operations-on-objects |
| Limits | PutObject up to 5 TiB supported, 5 GiB recommended; parts 5 MiB–5 GiB; max 1 000 concurrent MPUs per bucket recommended; 1 000 lifecycle rules; bucket names unique grid-wide. | put-object, multipart pages |
| Errors | All standard codes plus `XBucketLifecycleNotAllowed`, `XBucketPolicyParseException`, `XComplianceConflict`, `XComplianceReducedRedundancyForbidden`, `XMaxBucketPolicyLengthExceeded`, `XMissingInternalRequestHeader`, `XNoSuchBucketCompliance`, `XNotAcceptable` (406), `XNotImplemented` (501). No `x-amz-id-2`. | https://docs.netapp.com/us-en/storagegrid/s3/error-responses.html |

**StorageGRID extensions on the S3 endpoint**

| Extension | Form |
|---|---|
| Storage usage | `GET /?x-ntap-sg-usage` (account and per-bucket usage) |
| Bucket consistency | `GET`/`PUT /{bucket}?x-ntap-sg-consistency`; per-request `Consistency-Control` header (header name UNVERIFIED in this session) |
| Last access time | `GET`/`PUT /{bucket}?x-ntap-sg-lastaccesstime` (UNVERIFIED exact name) |
| Metadata notification (search integration) | `GET`/`PUT`/`DELETE /{bucket}?x-ntap-sg-metadata-notification` (UNVERIFIED exact name) |
| Legacy compliance | `?x-ntap-sg-compliance` (deprecated) |
| Response headers | `x-ntap-sg-bucket-id`, `x-ntap-sg-trace-id` (HeadBucket), `x-ntap-sg-cgr-replication-status` (Get/HeadObject) |
| Reserved bucket tag | `NTAP-SG-ILM-BUCKET-TAG` — deleting it via DeleteBucketTagging changes ILM policy |
| Health | `OPTIONS /` unauthenticated on Storage Node S3 port |

Source: https://docs.netapp.com/us-en/storagegrid/s3/custom-operations-on-buckets.html, …/operations-on-the-service.html, …/get-storage-usage-request.html, …/get-bucket-consistency-request.html.

Management plane: Grid Manager / Tenant Manager and the Grid/Tenant Management APIs (`/api/v3/…`, `/grid`, `/tenant` UI paths) live on Admin Nodes; load-balancer endpoints can be typed "S3 client" or "management interface". Whether a given VIP:port mixes both is deployment-specific. UNVERIFIED in this session (ports 18082/18084 on Storage Nodes, 443/8443/9443 on Admin Nodes).

### 2.4 NetApp ONTAP S3

| Item | Finding | Source |
|---|---|---|
| Operations | Small subset: bucket create/delete/head/list, ACL (get only), CORS, lifecycle (expiration only, 9.13.1+), policy (9.12.1+), versioning (9.11.1+), object lock header on CreateBucket, multipart, CopyObject, tagging, conditional writes/deletes (9.19.1+). | https://docs.netapp.com/us-en/ontap/s3-config/ontap-s3-supported-actions-reference.html |
| Checksums | Flexible checksums only from 9.20.1, only for S3 NAS buckets, only CRC64NVME + `FULL_OBJECT`. | same |
| Common headers | Only `Authorization`, `Connection`, `Content-Length`, `Content-MD5`, `Content-Type`, `Date`, `Expect`, `Host`, `x-amz-date` listed as supported. | same |
| NAS buckets | Versioning, object lock and other features unavailable on multiprotocol (S3 NAS) buckets. | same |
| Addressing / SigV2 / presigned | UNVERIFIED (docs indicate both URL styles and SigV4; SigV2 status unknown). | — |
| Admin on S3 port | None known; management is ONTAP REST on the cluster management LIF. UNVERIFIED. | — |

### 2.5 Dell ECS / ObjectScale

Dell documentation hosts returned HTTP 403 to automated fetches; header and parameter names below are verified from Dell's own client library, semantics are UNVERIFIED unless a Dell page is cited.

| Item | Finding | Source |
|---|---|---|
| Ports | S3 9020 (HTTP) / 9021 (HTTPS). Other heads on the same nodes: Atmos 9022/9023, Swift 9024/9025, management REST 4443 (UNVERIFIED for the last three). | https://www.dell.com/support/kbdoc/en-us/000214715 |
| Addressing | Path; virtual-hosted needs a configured Base URL; namespace may be in the host (`bucket.namespace.baseurl`), or supplied with `x-emc-namespace`. | Dell community/KB (search results); `RestUtil.java` |
| Signatures | SigV2 and SigV4. UNVERIFIED. | — |
| Health | Unauthenticated "S3 Ping" (`GET /?ping`) recommended by Dell for F5/Kemp monitors. | https://infohub.delltechnologies.com/en-au/l/ecs-with-f5-deployment-reference-guide-1/creating-a-custom-s3-monitor |
| 2025 SDK change | AWS CLI ≥ 2.23.0 fails with "Missing required header for this request: Content-MD5". | https://www.dell.com/support/kbdoc/en-us/000299507/awscli-fails-with-missing-content-md5 |
| S3A settings | Hadoop documents a dedicated ECS profile (path-style, arbitrary region, MD5 header on, checksum generation off). | https://hadoop.apache.org/docs/current/hadoop-aws/tools/hadoop-aws/third_party_stores.html |

**ECS extension headers** (`com.emc.object.util.RestUtil`): `x-emc-namespace`, `x-emc-append-offset`, `x-emc-content-md5`, `x-emc-file-system-access-enabled`, `x-emc-mtime`, `x-emc-dataservice-vpool`, `x-emc-is-stale-allowed`, `x-emc-server-side-encryption-enabled`, `x-emc-retention-period`, `x-emc-retention-policy`, `x-emc-metadata-search`, `x-emc-copy-mode`, `x-emc-multipart-copy`, `x-emc-empty-bucket`.

**ECS extension query parameters** (`com.emc.object.s3.S3Constants`): `query` (metadata search on a bucket: `GET /{bucket}?query=<expr>` with `attributes`, `sorted`, `include-older-versions`, `max-keys`, `marker`), `searchmetadata` (list indexed keys), `isstaleallowed`, `endpoint`, `retentionUpdate`.

Source: https://github.com/EMCECS/ecs-object-client-java (`RestUtil.java`, `S3Constants.java`).

**Byte-range extensions** (ECS Data Access Guide "S3 Extensions"): update a range with `PUT` + `Range: bytes=a-b`; append with `Range: bytes=-1-` (response `x-emc-append-offset`); multi-range reads. Syntax UNVERIFIED in this session; the section's existence is confirmed (https://www.dell.com/support/manuals/en-aw/ecs-appliance-software-with-encryption/ecs_pub_data_access_guide_3_3_to_3_6/). A plain `PUT` with a `Range` header is therefore a *partial overwrite* on ECS and a full overwrite (header ignored) on AWS.

ObjectScale: IAM/STS endpoints and port layout UNVERIFIED.

### 2.6 Dell PowerScale (OneFS) S3

| Item | Finding | Source |
|---|---|---|
| Scope | Subset of S3 ("some 25 %") mapped onto file-system directories; a bucket is a directory in an access zone. | https://www.dell.com/en-us/infohub/articles/dell-powerscale-onefs-s3-overview |
| Ports | 9020/9021 by default. UNVERIFIED. | — |
| Missing | Versioning, lifecycle, replication, policy, tagging (UNVERIFIED for current OneFS); older releases lacked DeleteObjects. Object lock/WORM being added. | Dell S3 API guide H18293 (not fetched) |
| ETag | Not MD5 for multipart; MD5 optional. UNVERIFIED. | — |
| Semantics | File and directory with the same name cannot coexist; keys are paths. UNVERIFIED. | — |

### 2.7 Pure Storage FlashBlade (Purity//FB)

Source: "FlashBlade Object Store S3 REST API" guide v2.5 (© 2026) https://support.everpuredata.com/api/khub/documents/r7jEmN1YzenvfF0RucFeuA/content (publicly downloadable, marked "under NDA" in its footer).

| Item | Finding |
|---|---|
| Rule | "Additional parameters shown in the AWS documentation that are not listed here are not supported." |
| Addressing | Path (Host = data VIP) and virtual-hosted. rclone defaults to path-style ("supports vhost but defaults to path-style"). |
| Signatures | SigV2, SigV4, "chunked transfer payloads". Presigned URLs only for PUT Object and GET Object. Anonymous CreateBucket not allowed. |
| Documented operations | Bucket: Create/Delete/Head, ListObjects V1/V2, ListObjectVersions, GetBucketLocation, GetBucketCors, Get/PutBucketPolicy-related (GetBucketPolicy, GetBucketPolicyStatus), GetPublicAccessBlock, Get/PutObjectLockConfiguration, lifecycle (Put/Get/Delete), Get/PutBucketVersioning, ListMultipartUploads. Object: Put/Get/Head/Delete, DeleteObjects, CopyObject, PostObject, retention and legal hold (get/put), all multipart ops incl. UploadPartCopy. |
| Not documented (so unsupported per the rule) | Put/GetBucketAcl and object ACL operations (canned `x-amz-acl` header is accepted on create/put), tagging, replication/notification/website/logging/encryption via S3 (replication and policies are managed through the FlashBlade REST API), S3 Select. PutBucketPolicy via S3 REPORTED unsupported in older releases. |
| Checksums | `x-amz-checksum-crc32`, `-crc32c`, `-sha1`, `-sha256`, `x-amz-sdk-checksum-algorithm`, `x-amz-checksum-mode` documented. CRC64NVME and `x-amz-trailer` not mentioned. |
| Management | FlashBlade REST API 2.x (`/api/…`) is on the management VIP, not the data VIP. UNVERIFIED that nothing administrative is reachable on data VIPs. |

### 2.8 Hitachi HCP / HCP for cloud scale / VSP One Object

| Item | Finding | Source |
|---|---|---|
| HCP (classic) addressing | Tenant in hostname: endpoint is `tenant.hcp-domain`, bucket = namespace; virtual-hosted `namespace.tenant.hcp-domain`. | REPORTED https://dev.to/risdenk/apache-hadoop-s3a-with-hitachi-content-platform-hcp-2aeb |
| HCP signatures | SigV2 and SigV4; additional HCP-native auth (`Authorization: HCP …`) and Active Directory on the same REST gateway. UNVERIFIED. | — |
| HCP extensions | `X-HCP-*` request/response headers (retention, hold, privileged delete); other gateways (native REST `/rest`, management API `/mapi` on 9090) on the same system. UNVERIFIED. | REPORTED |
| HCP for cloud scale | SigV4 fully implemented, SigV2 "deprecated"; versioning always enabled (`PutBucketVersioning` not supported). | https://docs.hitachivantara.com/r/en-us/content-platform-for-cloud-scale/2.6.x/mk-hcpcs008/getting-started/introducing-hcp-for-cloud-scale/support-for-the-amazon-s3-api |
| VSP One Object | UNVERIFIED (successor to HCP for cloud scale; assume the same dialect until tested). | — |

### 2.9 IBM Cloud Object Storage (Cleversafe)

| Item | Finding | Source |
|---|---|---|
| Auth | HMAC SigV4, or IAM `Authorization: Bearer` with `ibm-service-instance-id` header — a non-AWS auth mode on the same endpoint. | https://cloud.ibm.com/apidocs/cos/cos-compatibility |
| Client quirks | rclone: ListObjects V1, path-style, no URL-encoded listings, multipart ETag not MD5-based. | rclone `IBMCOS.yaml` |
| Extensions | `Retention-Period`, `Retention-Expiration-Date`, `Retention-Legal-Hold-ID` headers (legacy retention), `?extended` ListBuckets, Aspera, `ibm-sse-kp-*`. UNVERIFIED. | — |
| On-prem | Accesser exposes S3 on 80/443/8080/8443; Manager API is a separate node. UNVERIFIED. | — |

### 2.10 Scality RING / ARTESCA / CloudServer (Zenko)

Source: https://github.com/scality/cloudserver (`lib/utilities/internalHandlers.js`, `constants.js`), https://github.com/scality/Arsenal (`lib/s3routes/routes.ts`).

| Item | Finding |
|---|---|
| Addressing | Path-style default; virtual-hosted needs configured `restEndpoints`/wildcard DNS (rclone forces path-style). |
| Unsupported bucket subresources (hard-coded) | `accelerate`, `analytics`, `inventory`, `logging`, `metrics`, `policyStatus`, `publicAccessBlock`, `requestPayment`, `torrent`. |
| Internal routes on the S3 port | Any URL starting with `/_/`: `/_/healthcheck`, `/_/healthcheck/deep`, `/_/backbeat/…` (replication/lifecycle data+metadata API), `/_/metadata/…`, `/_/report`, `/_/workflow-engine-operator`, `/_/veeam` (SOSAPI helper, when enabled). |
| Extension headers | `x-scal-request-uids` (request tracing; code comments note size abuse concerns), `x-amz-meta-x-scal-*` reserved user metadata. |
| Metadata search | `GET /{bucket}?search=<expr>` (Zenko). https://zenko.readthedocs.io/en/latest/operation/Metadata_Search/Metadata_Search.html |
| Other services | Vault (IAM/STS, 8500/8600), UTAPI (metrics, 8100) are separate ports in RING S3 Connector. UNVERIFIED. |
| Signatures | SigV2 + SigV4. UNVERIFIED. |

### 2.11 Cloudian HyperStore

| Item | Finding | Source |
|---|---|---|
| Rule | "If it's not listed … HyperStore does not currently support it." Extensions are mostly additional request headers. | https://cloudian.com/wp-content/themes/merged/hyperstore-help/8.2.1/Content/Resources/HyperStoreAWS-APIs_v-8.2.pdf (TOC only seen) |
| Extensions | `x-gmt-*` headers (e.g. policy id, tiering, error codes). UNVERIFIED names. | — |
| Ports | S3 80/443; Admin API 19443, IAM 16080/16443, CMC 8888/8443 — separate listeners. UNVERIFIED. | — |
| Signatures | SigV2 + SigV4. UNVERIFIED. | — |

### 2.12 Nutanix Objects

| Item | Finding | Source |
|---|---|---|
| Features | Versioning, object lock (WORM), lifecycle, replication, notifications, tagging; NFS access to buckets. UNVERIFIED. | — |
| Gaps | IAM/STS-based provisioning not supported for Veeam; compliance-mode retention > 0 days "not supported" in a Veeam test record. | https://www.veeam.com/sys976 |
| Addressing / signatures | Path + virtual-hosted, SigV2 + SigV4. UNVERIFIED. | — |

### 2.13 VAST Data

| Item | Finding | Source |
|---|---|---|
| Scope | Subset of S3 actions; table per release. | https://kb.vastdata.com/documentation/docs/supported-s3-requests |
| Extensions | Rename via CopyObject with `x-amz-copy-disposition: replace`; deletes can go to a trash folder; `tabular-*` headers (`tabular-txid`, `tabular-split`, `tabular-mgmt-command`, …) carry the VAST Database API over the S3 endpoint. | https://kb.vastdata.com/documentation/docs/supported-s3-requests-custom-headers |
| 2025 SDK change | Listed among broken stores at the time. | REPORTED (xuanwo.io link in §1.4) |
| Addressing / signatures | UNVERIFIED. | — |

### 2.14 Qumulo

Source: https://docs.qumulo.com/administrator-guide/s3-api/supported-s3-functionality-known-limits.html

| Item | Finding |
|---|---|
| Addressing | Path-style only. |
| Signatures | SigV4 only (SigV2 → 400 `AuthorizationHeaderMalformed`). Streaming trailer modes partial; trailer checksums only CRC64NVME and SHA-256 — **CRC32/CRC32C rejected** (`QumuloUnsupportedTrailerChecksumFormat`), i.e. the default of most 2025 SDKs fails. |
| Missing | Bucket ACL writes, lifecycle, notifications, logging, website, SSE controls, governance-mode lock, storage classes, temporary credentials. |
| Semantics | Listing not alphabetical; `Prefix` must be a real path; only `/` delimiter; ETag not MD5; `response-*` overrides only on presigned GET/HEAD. |
| Limits | PutObject 5 GiB; MPU up to 48.8 TiB; part sizes multiples of 4 KiB; ListParts unlimited; XML payloads ≤ 10 MiB; DeleteObjects key count nominally unlimited. |
| Errors | `Qumulo*` custom codes. |

### 2.15 SeaweedFS

Source: https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API

| Item | Finding |
|---|---|
| Present | Versioning, object lock, policy, ACL, CORS, tagging, lifecycle (no transitions), SSE-KMS/C/S3, POST policy, `RenameObject`. Stub analytics/metrics/inventory endpoints. |
| Missing | Notifications, replication, website, logging (empty status), torrent, restore, Select, MFA delete; delimiters other than `/`; file+folder with the same path. |
| Same-port extras | STS (`AssumeRole`…), IAM API, S3 Tables, `?seaweedfs-quota` on a bucket. |
| Client quirks | rclone: ListObjects V1, path-style, no URL-encoded listings, multipart ETag differs. |
| Signatures | SigV4 documented; SigV2 UNVERIFIED. |

### 2.16 Garage

Source: https://garagehq.deuxfleurs.fr/documentation/reference-manual/s3-compatibility/

| Item | Finding |
|---|---|
| Addressing | Path and virtual-hosted. |
| Signatures | SigV4 only; SigV2 not implemented. |
| Present | Core object/bucket ops, ListObjects V1/V2, multipart, presigned, PostObject, SSE-C, CORS, website config, lifecycle (expiration + abort-incomplete only). |
| Missing | Versioning (GetBucketVersioning stub), object lock, replication, policies, ACLs (bucket ACL read stub), tagging, notifications. |
| Other ports | Admin API (3903), K2V (3904), web (3902) are separate listeners. UNVERIFIED. |

### 2.17 Cloudflare R2

Source: https://developers.cloudflare.com/r2/api/s3/api/, https://developers.cloudflare.com/r2/api/s3/extensions/, https://developers.cloudflare.com/r2/llms-full.txt

| Item | Finding |
|---|---|
| Endpoint | `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`; jurisdiction buckets only via `https://<ACCOUNT_ID>.eu.r2.cloudflarestorage.com` (one client per jurisdiction). Path-style and virtual-hosted (`bucket.<ACCOUNT_ID>.r2…`). Region `auto` (aliases: empty, `us-east-1`). |
| Signatures | SigV4 only (header or presigned). Presigned URLs do not work on custom domains. SigV2: not offered (UNVERIFIED as explicit statement). |
| Implemented | Bucket: List/Head/Create/Delete, CORS (get/put/delete), lifecycle (get/put), GetBucketLocation, GetBucketEncryption. Object: Head/Get/Put/Delete/DeleteObjects/Copy, ListObjects V1/V2, all multipart incl. UploadPartCopy. SSE-C. Conditional PutObject (`If-Match`/`If-None-Match`, atomic) and CompleteMultipartUpload `If-None-Match: *`. |
| Not implemented | ACLs, bucket policy, versioning, object lock (S3 API), replication, tagging (bucket and object), notifications, website, logging, analytics/inventory/metrics, accelerate, request payment, PublicAccessBlock, ownership controls. `x-amz-expected-bucket-owner`, `x-amz-request-payer`, `x-amz-tagging`, SSE-S3/KMS headers, object-lock headers unsupported on implemented ops. |
| Checksums | CRC64NVME full-object only; CRC32/CRC32C/SHA1/SHA256 composite only. |
| Extensions | `cf-create-bucket-if-missing: true` (PutObject, CreateMultipartUpload — auto-creates a bucket); `cf-copy-destination-if-match` / `-if-none-match` (CopyObject); ListBuckets parameters `cf-prefix`, `cf-start-after`, `cf-continuation-token`, `cf-max-keys` and response `cf-is-truncated`; Unicode metadata keys stripped with `x-amz-missing-meta`. |
| Limits | 5 GiB single PUT, 5 TiB via ≤ 10 000 parts, 5 MiB–5 GiB parts; re-uploading a part number replaces the part and a failed replacement loses the original. |
| Multipart ETag | Not MD5-derived (rclone). |
| Management | Cloudflare REST API is on `api.cloudflare.com`, not on the S3 hostname. No admin surface on the S3 endpoint. |

### 2.18 Google Cloud Storage — XML API interoperability

Source: https://docs.cloud.google.com/storage/docs/interoperability, https://docs.cloud.google.com/storage/docs/migrating, https://docs.cloud.google.com/storage/docs/xml-api/post-bucket

| Item | Finding |
|---|---|
| Endpoint | `https://storage.googleapis.com` with HMAC keys; path-style and `bucket.storage.googleapis.com`. |
| Signatures | SigV4 with HMAC (`AWS4-HMAC-SHA256`), also Google's own `GOOG4-HMAC-SHA256`/`GOOG4-RSA-SHA256` and OAuth `Bearer` on the same endpoint. SigV2-style HMAC: UNVERIFIED (historically accepted). |
| Headers | `x-amz-*` accepted and mapped to `x-goog-*` (`x-amz-acl`, `x-amz-meta-*`, `x-amz-copy-source*`, `x-amz-storage-class`, `x-amz-date`, `x-amz-metadata-directive`). `x-amz-project-id` accepted. No equivalent: `x-amz-decoded-content-length`, `x-amz-website-redirect-location`, `x-amz-copy-source-range`, `x-amz-mfa`, `x-amz-grant-*`. Mixing `x-amz-*` and `x-goog-*` in one request: UNVERIFIED (believed rejected). |
| Not supported | **UploadPartCopy** (400/NotImplemented — breaks S3A/Spark copies); `?policy`, `?notification`, `?requestPayment` (use `?billing`); S3 lifecycle XML (GCS format required); S3 ACL XML (GCS `<Entries>` format); delete markers; conditional multi-delete; governance bypass; object lock (rclone `object_lock_supported: false`). |
| Supported | Multi-object delete (`POST ?delete`, 1 000 keys), multipart uploads, ListObjects V2 (UNVERIFIED), versioning via `x-goog-generation` / `x-amz-version-id` mapping. |
| Client quirks | rclone: `use_x_id: false`, `sign_accept_encoding: false`, `use_accept_encoding_gzip: false` (GCS transcodes gzip), server-side copy cutoff unlimited (no multipart copy), CreateBucket conflict = `BucketNameUnavailable`. |
| GCS-only query parameters / headers on the same endpoint | `?billing`, `?userProject=`, `?compose`, `?generation=`, `?storageClass`, `?encryptionConfig`, resumable uploads (`x-goog-resumable: start`, `?upload_id=`), `x-goog-if-generation-match`, `x-goog-user-project`. UNVERIFIED list. |
| 2025 SDK change | Default CRC32 trailers broke uploads; workaround `when_required`. REPORTED. |

### 2.19 Backblaze B2 (S3-compatible API)

Source: https://www.backblaze.com/docs/cloud-storage-s3-compatible-api

| Item | Finding |
|---|---|
| Endpoint | `s3.<region>.backblazeb2.com`; path and virtual-hosted (UNVERIFIED); SigV4 only (UNVERIFIED — docs historically state "v4 only"). |
| ACLs | Bucket-level only (`private` / `public-read`); object ACL mirrors the bucket; PutBucketAcl only succeeds if the value equals the current one. |
| Tagging | GetObjectTagging returns an empty set; `x-amz-tagging` on Put/Copy is rejected; `x-amz-tagging-directive` ignored. |
| Missing | IAM roles, website config, browser POST uploads. SSE-B2 and SSE-C supported; SSE-KMS not mentioned. |
| Versioning | Always on at the B2 layer (UNVERIFIED): every overwrite creates a version; DeleteObject hides. |
| Native API | B2 Native API is on a different hostname (`api*.backblazeb2.com`). |

### 2.20 Wasabi

Wasabi's "differences from AWS" page returned 404. All UNVERIFIED: path and virtual-hosted; SigV2 and SigV4; versioning, object lock, lifecycle, replication, policies, IAM/STS (separate `iam.wasabisys.com`, `sts.wasabisys.com` hosts); extensions: object **rename** (`MOVE` method with `Destination` header), **compose**, **append** (`?append`). rclone ships no quirks for Wasabi (i.e. AWS-like defaults). A non-standard HTTP method (`MOVE`) is the notable firewall item if confirmed.

### 2.21 OpenStack Swift `s3api` middleware

Source: https://docs.openstack.org/swift/latest/s3_compat.html

| Item | Finding |
|---|---|
| Supported | Object GET/HEAD/PUT/Copy/DELETE, multipart (incl. UploadPartCopy), object and bucket ACLs, bucket PUT/GET/HEAD/DELETE, versioning, GetBucketLocation, multi-delete. |
| Not supported | Lifecycle, policy, notifications, website, tagging (object and bucket), CORS config, logging, replication, torrent, inventory, accelerate, POST form upload, restore. |
| Same port | The native Swift API (`/v1/AUTH_…`), `/info` (cluster capabilities), `/healthcheck`, TempURL, bulk, SLO/DLO, and possibly `/auth/v1.0` (tempauth) are served by the same proxy pipeline. UNVERIFIED for exact defaults. |
| Signatures | SigV2 and SigV4 (Keystone EC2 credentials or tempauth); upstream added validation of additional checksums on upload in 2025 (https://opendev.org/openstack/swift/commit/be56c1e25822a23a6f6ad30d190782a395f3149f). |
| ETag | Multipart ETag semantics differ (SLO). UNVERIFIED. |

### 2.22 Oracle OCI Object Storage — S3 Compatibility API

Source: https://docs.oracle.com/en-us/iaas/Content/Object/Tasks/s3compatibleapi.htm

| Item | Finding |
|---|---|
| Endpoint | Path: `https://<namespace>.compat.objectstorage.<region>.oci.customer-oci.com/<bucket>/<key>`; virtual-hosted: `https://<bucket>.vhcompat.objectstorage.<region>.oci.customer-oci.com/<key>`. |
| Signatures | SigV2 explicitly not supported; SigV4 with "Customer Secret Keys". |
| Streaming | `Content-Encoding: aws-chunked` supported for PutObject and UploadPart, with `Content-Length` or `Transfer-Encoding: chunked`. |
| Differences | No object ACLs; encryption always on; buckets land in a designated compartment; bucket names unique per namespace. Tagging/versioning/checksum details on a separate support page (UNVERIFIED). |

### 2.23 Alibaba OSS / Tencent COS (brief)

All UNVERIFIED except the rclone quirks. Alibaba OSS: S3-compatible mode requires **virtual-hosted style** (path-style rejected), SigV4 (and V2), native `x-oss-*` headers on the same endpoints; multipart ETag differs (rclone `Alibaba.yaml`). Tencent COS: virtual-hosted `<bucket>-<appid>.cos.<region>.myqcloud.com` (APPID is part of the bucket name), native `x-cos-*` headers; rclone pins ListObjects V1, non-MD5 multipart ETag, no `AlreadyOwnedByYou`.

### 2.24 Server comparison matrix

Y = supported, N = not supported, P = partial, ? = UNVERIFIED/unknown. "Admin on S3 port" = management/health/metrics/other-protocol endpoints reachable on the S3 listener by default.

| Server | Path | VHost | SigV2 | SigV4 | Stream/trailer | Versioning | Object lock | Policy | ACL | Lifecycle | Replication cfg | Tagging | Select | Admin on S3 port |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AWS S3 | Y | Y | N (legacy regions only) | Y (+V4A) | Y | Y | Y | Y | Y | Y | Y | Y | deprecated for new customers ? | N |
| MinIO CE | Y | opt-in | Y ? | Y | Y | Y | Y | Y | stub ? | Y | Y | Y | Y | **Y** (`/minio/*`, STS on `/`) |
| Ceph RGW | Y | opt-in | Y | Y | Y | Y | Y | Y | Y | Y | P | Y | P ? | **Y** (`/admin`, `/swift`, `/auth`, STS/IAM/SNS on `/`) |
| StorageGRID | Y | Y | Y | Y (not validated) | P (no `x-amz-trailer`) | Y | Y | Y | read-only | P | Y (CloudMirror) | Y | Y | P (`?x-ntap-sg-*`, `OPTIONS /`) |
| ONTAP S3 | Y ? | Y ? | ? | Y | P (9.20.1, NAS only) | Y (not NAS) | Y | Y | read-only | P | N ? | Y | N ? | N ? |
| ECS / ObjectScale | Y | Y (Base URL) | Y ? | Y ? | broke in 2025 | Y ? | Y ? | Y ? | Y ? | P ? | N (platform-level) ? | Y ? | N ? | P (`?ping`, `?query`, `x-emc-*`) |
| PowerScale | Y ? | Y ? | Y ? | Y ? | ? | N ? | P ? | N ? | P ? | N ? | N ? | N ? | N | ? |
| FlashBlade | Y | Y | Y | Y | chunked Y; trailer ? | Y | Y | P | canned only | Y | via mgmt API | N | N | N ? |
| HCP / cloud scale | Y ? | Y | Y / deprecated | Y | ? | Y (always on in cloud scale) | Y ? | P ? | Y ? | P ? | ? | Y ? | P ? | P ? (`X-HCP-*`, other gateways) |
| IBM COS | Y | Y | ? | Y | ? | Y ? | Y ? | P ? | Y ? | P ? | Y ? | Y ? | N ? | P (IAM bearer mode) |
| Scality | Y | opt-in | Y ? | Y ? | ? | Y | Y | Y | Y | Y | Y | Y | N ? | **Y** (`/_/*`) |
| Cloudian | Y ? | Y ? | Y ? | Y | ? | Y ? | Y ? | Y ? | Y ? | Y ? | Y ? | Y ? | P ? | ? (`x-gmt-*`) |
| Nutanix Objects | Y ? | Y ? | Y ? | Y ? | ? | Y ? | P | P ? | ? | Y ? | Y ? | Y ? | N ? | ? |
| VAST | Y ? | Y ? | ? | Y ? | broke in 2025 | Y ? | Y ? | Y ? | P ? | P ? | P ? | Y ? | N ? | P (`tabular-*`) |
| Qumulo | Y | **N** | **N** | Y | P (no CRC32) | Y | P (compliance only) | Y | read-only | N | N | Y | N | N ? |
| SeaweedFS | Y | ? | ? | Y | ? | Y | Y | Y | Y | P | N | Y | N | **Y** (STS/IAM/Tables, `?seaweedfs-quota`) |
| Garage | Y | Y | **N** | Y | ? | N | N | N | N | P | N | N | N | N ? |
| Cloudflare R2 | Y | Y | N ? | Y | Y ? | N | N | N | N | Y | N | N | N | N (`cf-*` headers) |
| GCS XML | Y | Y | ? | Y | ? | P (generations) | N | N | P (GCS format) | N (GCS format) | N | N ? | N | P (native XML API, OAuth) |
| Backblaze B2 | Y ? | Y ? | N ? | Y | ? | P (always on ?) | Y ? | N ? | P | P ? | P ? | N | N | N |
| Wasabi | Y ? | Y ? | Y ? | Y ? | ? | Y ? | Y ? | Y ? | Y ? | Y ? | Y ? | Y ? | N ? | P ? (`MOVE`, `?append`) |
| Swift s3api | Y | P ? | Y | Y | P | Y | N | N | Y | N | N | N | N | **Y** (Swift API, `/info`, `/healthcheck`) |
| OCI S3 compat | Y | Y | **N** | Y | Y (aws-chunked) | Y ? | P ? | N ? | N | N ? | N ? | P ? | N | N ? |
| Alibaba OSS | **N** ? | Y | Y ? | Y ? | ? | Y ? | P ? | P ? | Y ? | P ? | N ? | Y ? | N | P (`x-oss-*`) |
| Tencent COS | P ? | Y | Y ? | Y ? | ? | Y ? | P ? | P ? | Y ? | P ? | N ? | Y ? | N | P (`x-cos-*`) |

### 2.25 Management / admin / metrics / health / other-protocol endpoints on the S3 port (block-by-default candidates)

| Product | Endpoint on the S3 listener | Type | Auth | Evidence |
|---|---|---|---|---|
| MinIO | `/minio/admin/v3/*` | Admin API (users, config, restart, update, heal, decommission, profiling, inspect) | SigV4 | source |
| MinIO | `/minio/kms/v1/*` | KMS | SigV4 | source |
| MinIO | `/minio/health/{live,ready,cluster,cluster/read}` | Health | none | source |
| MinIO | `/minio/prometheus/metrics`, `/minio/v2/metrics/*`, `/minio/metrics/v3*` | Metrics | JWT or none | source |
| MinIO | `/minio/grid/v1`, `/minio/storage/v*`, `/minio/peer/v*`, bootstrap, lock | Internode RPC | internode token | source |
| MinIO | `POST /?Action=AssumeRole*` | STS | varies | source |
| MinIO | Browser redirect to Console for `Mozilla` UAs | Console | none | source |
| Ceph RGW | `/admin/*` | Admin Ops + multisite | SigV4/V2 + caps | Ceph docs |
| Ceph RGW | `/swift/v1/*`, `/auth/v1.0`, `/swift/healthcheck` | Swift API, Swift auth, health | Swift token / key / none | Ceph config-ref; paths UNVERIFIED |
| Ceph RGW | `POST /` `Action=` (STS, IAM, SNS topics), s3control, s3vectors | Control-plane APIs | SigV4 | Ceph config-ref |
| StorageGRID | `GET /?x-ntap-sg-usage`, `?x-ntap-sg-consistency`, `?x-ntap-sg-lastaccesstime`, `?x-ntap-sg-metadata-notification`, `?x-ntap-sg-compliance` | Tenant/bucket management | SigV4/V2 | NetApp docs |
| StorageGRID | `OPTIONS /` | Health | none | NetApp docs |
| ECS | `GET /?ping` | Health / load factor | none | Dell F5 guide |
| ECS | `GET /{bucket}?query=`, `?searchmetadata`, `x-emc-*` headers | Metadata search, namespace, retention, FS access | SigV4/V2 | EMC client source |
| Scality CloudServer | `/_/healthcheck[/deep]`, `/_/backbeat/*`, `/_/metadata/*`, `/_/report`, `/_/workflow-engine-operator`, `/_/veeam` | Health, internal replication/metadata API, report | varies (service credentials / none for healthcheck — UNVERIFIED) | source |
| SeaweedFS | STS/IAM/S3 Tables on the S3 endpoint, `?seaweedfs-quota` | Control plane | SigV4 | SeaweedFS wiki |
| Swift s3api | `/v1/*`, `/info`, `/healthcheck`, `/auth/v1.0` | Swift API, discovery, health, auth | token / none | UNVERIFIED |
| VAST | `tabular-*` headers | Database API over S3 endpoint | SigV4 | VAST KB |
| GCS | Native XML/JSON API features and OAuth on the same host | Other API | OAuth/HMAC | Google docs |
| IBM COS | IAM bearer mode, `?extended` | Alternate auth | Bearer | IBM docs |
| R2, B2, OCI, Garage, Qumulo, FlashBlade, ONTAP | None found on the S3 hostname/port | — | — | UNVERIFIED negative |

---

## 3. Clients

### 3.1 AWS SDK family

| Client | Default addressing on a custom endpoint | Signing / payload | Notable wire behaviour |
|---|---|---|---|
| boto3 / botocore, AWS CLI v1 | **Path-style** unless `addressing_style=virtual` (botocore `args.py`: `force_path_style = addressing_style != 'virtual'` when `endpoint_url` is set). | SigV4. HTTPS streaming uploads: `UNSIGNED-PAYLOAD` (pre-1.36) or `STREAMING-UNSIGNED-PAYLOAD-TRAILER` + CRC32 trailer (≥ 1.36). Plain HTTP: signed SHA-256 body, checksum in header. | `Expect: 100-continue` on PutObject/UploadPart with file-like bodies. UA `Boto3/x botocore/x …` / `aws-cli/1.x`. `s3 cp/sync` uses ListObjectsV2, HeadObject, multipart at 8 MiB threshold, UploadPartCopy for large copies. SigV2 only via explicit `signature_version='s3'`. Sources: botocore `args.py`, `handlers.py`, `auth.py`, `httpchecksum.py`. |
| AWS CLI v2 | Same as botocore. | As above; default algorithm **CRC64NVME** (≥ 2.23.0). | UA `aws-cli/2.x`; may use CRT transfer client (`preferred_transfer_client`). `s3 ls` = ListBuckets (+ optional region probes); `s3 mb` sends `LocationConstraint`. |
| SDK Java 1.x (EOL 2025-12-31, UNVERIFIED) | Virtual-hosted if bucket is DNS-compatible and endpoint is not an IP; `withPathStyleAccessEnabled`. UNVERIFIED | SigV4; default `STREAMING-AWS4-HMAC-SHA256-PAYLOAD` (aws-chunked, signed chunks) for PutObject/UploadPart unless chunked encoding disabled. SigV2 selectable (`S3SignerType`). No 2025 checksums. UNVERIFIED | `Expect: 100-continue` default on. UA `aws-sdk-java/1.x`. Still embedded in older Hadoop, Elasticsearch < 8.19, many backup products. |
| SDK Java 2.x | **Virtual-hosted** even with `endpointOverride` unless `pathStyleAccessEnabled(true)` / `forcePathStyle`. UNVERIFIED | SigV4; chunked encoding default on; ≥ 2.30.0 adds CRC32 (trailer). CRT-based async client available. UNVERIFIED version | `Expect: 100-continue` default on. UA `aws-sdk-java/2.x`. |
| SDK JS v3 | **Virtual-hosted** unless `forcePathStyle: true`. UNVERIFIED | SigV4; CRC32 default (≥ 3.729.0, UNVERIFIED version). | Adds `?x-id=<Operation>`; `Expect: 100-continue` for larger bodies on Node. Browser use ⇒ CORS preflight `OPTIONS`. UNVERIFIED |
| SDK Go v2 | **Virtual-hosted** unless `UsePathStyle`. UNVERIFIED | SigV4; `service/s3` ≥ v1.73.0 defaults checksums to WhenSupported (CRC32). SigV4A available for MRAP. | Adds `?x-id=<Operation>` (rclone strips it for GCS). `Expect: 100-continue` for PUT bodies above a threshold (UNVERIFIED). |
| SDK Go v1 (EOL) | Path-style on custom endpoint needs `S3ForcePathStyle`; default virtual. UNVERIFIED | SigV4; no 2025 checksums. | Embedded in s5cmd, goofys, older Docker registry, older Loki/Terraform. |
| SDK .NET 3.x/4.x | Virtual-hosted unless `ForcePathStyle`. UNVERIFIED | SigV4; aws-chunked signed streaming default (`UseChunkEncoding`); CRC32 default in 2025 releases. UNVERIFIED | `Expect: 100-continue` on PutObject. |
| SDK Rust | Virtual-hosted unless `force_path_style(true)`. UNVERIFIED | SigV4; CRC32 default. | — |
| AWS CRT (C; used by mountpoint-s3, CLI v2, Java CRT client, boto3 CRT) | As configured by the embedding SDK. | SigV4/SigV4A; auto-splits GET into parallel ranged GETs and PUT into multipart; computes part checksums. UNVERIFIED | Many concurrent connections and ranged GETs per object; high request rate. |
| SDK C++ | UNVERIFIED | CRC64NVME default; AWS documents an MD5 fallback for third-party stores. | https://docs.aws.amazon.com/sdk-for-cpp/latest/api/root/html/md_docs_2_m_d5_checksum_fallback.html |

### 3.2 Generic tools

| Client | Addressing default | Signing / payload | Operation set and quirks | Source |
|---|---|---|---|---|
| MinIO `mc`, minio-go, minio-py | Auto: virtual-hosted only for Amazon/Google/Aliyun endpoints, else path (`BucketLookupAuto`). | SigV4 (SigV2 selectable). TLS: `UNSIGNED-PAYLOAD`; plain HTTP: `STREAMING-AWS4-HMAC-SHA256-PAYLOAD`; trailers only if `TrailingHeaders` enabled. | **GetBucketLocation (`GET /bucket?location`) before first use of a bucket when no region is set**, cached. UA `MinIO (os; arch) minio-go/v7.x [app/ver]`. `mc admin *` → `/minio/admin/v3/*`; `mc ping`/`ready` → `/minio/health/*`; `mc` also uses `?events=` listen, `x-minio-extract`, `?metadata=true`, `x-minio-force-delete` against MinIO. minio-go is embedded in restic, Thanos/Mimir/Loki, GitLab Runner (older), Velero-adjacent tools. | https://github.com/minio/minio-go (`api.go`, `bucket-cache.go`, `pkg/s3utils/utils.go`) |
| s3cmd | Virtual-hosted via `host_bucket` template (`%(bucket)s.s3.amazonaws.com`); path-style when `host_bucket` = `host_base`. | SigV4 default (`signature_v2 = False`), SigV2 switchable; signed payload. | `use_http_expect = False`; multipart 15 MiB chunks; default bucket location `US`; ListObjects V1 (UNVERIFIED); uses ACL calls (`setacl`, `--acl-public`), `?location`, lifecycle, policy, CORS, website commands. | https://github.com/s3tools/s3cmd/blob/master/S3/Config.py |
| s5cmd | Path-style on custom endpoints; virtual for AWS/GCS (UNVERIFIED rule). | SigV4 (aws-sdk-go v1); no 2025 checksums. | ListObjectsV2 with explicit V1 fallback for GCS (`--use-list-objects-v1`); DeleteObjects batches; very high concurrency. | https://github.com/peak/s5cmd/blob/master/storage/s3.go |
| rclone | Per-provider: virtual-hosted default, path-style forced for MinIO, Ceph, R2, FlashBlade, Scality, IBM COS, SeaweedFS, "Other". | SigV4 (aws-sdk-go-v2); `--s3-v2-auth` exists. `UNSIGNED-PAYLOAD` for non-AWS; trailer checksums only for AWS (`use_data_integrity_protections` default false elsewhere). | **CreateBucket/HeadBucket on many operations** unless `no_check_bucket`; HEAD after PUT unless `no_head`; stores mtime in `x-amz-meta-mtime` and MD5 in `x-amz-meta-md5chksum`; ListObjects V1 or V2 per provider; `encoding-type=url`; strips `x-id` for GCS; presigned PUT mode optional; `Accept-Encoding: gzip` handling per provider. UA `rclone/v1.x`. | https://github.com/rclone/rclone/blob/master/backend/s3/s3.go, `backend/s3/provider/*.yaml` |
| Cyberduck / Mountain Duck | Per connection profile: virtual-hosted default; "deprecated path style" profiles for third-party. UNVERIFIED | SigV4; a legacy "AWS2 signature" profile exists. UNVERIFIED | On opening a bucket probes many subresources (`?location`, `?versioning`, `?acl`, `?lifecycle`, `?logging`, `?encryption`, `?accelerate`, …) and tolerates errors; `Expect: 100-continue`; multipart ≥ 100 MiB; presigned URL generation. UNVERIFIED |
| WinSCP | Virtual-hosted for AWS, configurable "URL style" for others. UNVERIFIED | SigV4 (libs3-derived). UNVERIFIED | ListBuckets at login, V1 listing, ACL reads. UNVERIFIED |
| S3 Browser | Configurable (path / virtual). UNVERIFIED | SigV2 or SigV4 selectable per account. UNVERIFIED | Uses ACL, policy, lifecycle, versioning UIs. UNVERIFIED |
| s3fs-fuse | Virtual-hosted; `use_path_request_style` for others. UNVERIFIED | SigV4 with SigV2 fallback options (`sigv2`/`sigv4`). UNVERIFIED | POSIX attrs in `x-amz-meta-{uid,gid,mode,mtime}`; directory marker objects (`dir/`); CopyObject for metadata/rename; UploadPartCopy for in-place edits (`nocopyapi`/`norenameapi` to disable); ListObjects V1 default; libcurl may add `Expect: 100-continue`. UNVERIFIED |
| goofys | Path-style on custom endpoints. UNVERIFIED | SigV4 with automatic fallback to SigV2 on failure; region probe via HEAD bucket. UNVERIFIED | ListObjectsV2 (V1 fallback), ranged GETs, multipart. UNVERIFIED |
| mountpoint-s3 | Virtual-hosted; `--force-path-style`. UNVERIFIED | SigV4 via CRT; uploads are multipart with CRC32C checksums by default (`--upload-checksums off` for stores lacking them). UNVERIFIED | ListObjectsV2, HeadObject, ranged GetObject, GetObjectAttributes (UNVERIFIED), no rename except on Express. |
| restic | minio-go: auto lookup; `-o s3.bucket-lookup=dns|path`. UNVERIFIED | SigV4, `UNSIGNED-PAYLOAD` over TLS. | Put/Get(range)/Head/Delete/ListObjectsV2 (`s3.list-objects-v1` option); no multipart for small packs; HeadBucket/CreateBucket at init. UNVERIFIED |

### 3.3 Backup software

| Client | Addressing | Signing | Operation set and quirks | Source |
|---|---|---|---|---|
| Veeam Backup & Replication | "Adaptive": determined at connection stage; both styles supported; no public switch documented (a registry value `S3ForceVirtualHostedStyle` is REPORTED). | SigV4; registry key `S3UseMd5ContentHash` switches content hashing to MD5 for S3-compatible systems. | Immutability requires **versioning + object lock enabled at bucket creation**; uses ListObjectVersions, Get/PutObjectRetention, GetObjectLockConfiguration, GetBucketVersioning, GetBucketLocation, DeleteObjects with version IDs; lifecycle rules must not be set (UNVERIFIED wording). Very many small objects (block-sized). **SOSAPI**: GETs `.system-d26a9498-cb7c-4a87-a44a-8ae204f5ba6c/system.xml` and `capacity.xml` at bucket root; 404 is normal on non-SOSAPI stores. Optional IAM/STS for per-backup credentials ("provided by IAM/STS object storage capabilities"). | https://helpcenter.veeam.com/docs/vbr/userguide/sosapi.html, https://helpcenter.veeam.com/docs/vbr/userguide/s3_compatible_limitations.html, https://forums.veeam.com/object-storage-f52/veeam-bucket-access-method-t80601.html |
| Commvault | Configurable per cloud library. UNVERIFIED | SigV4 (V2 legacy option). UNVERIFIED | Object lock/WORM with versioning, multipart, DeleteObjects, HeadBucket probes. UNVERIFIED |
| Veritas NetBackup | Path or virtual per cloud instance config. UNVERIFIED | SigV4/V2 selectable per provider template. UNVERIFIED | Object lock (compliance/governance), versioning, multipart; probes bucket lock configuration. UNVERIFIED |
| Rubrik | UNVERIFIED | UNVERIFIED | Archival to S3-compatible; object lock for immutability. UNVERIFIED |
| Cohesity | UNVERIFIED | UNVERIFIED | External target S3-compatible; object lock optional. UNVERIFIED |

### 3.4 Analytics / data platforms

| Client | Addressing | Signing / payload | Operation set and quirks | Source |
|---|---|---|---|---|
| Hadoop S3A (≥ 3.4, AWS SDK v2) | Virtual-hosted unless `fs.s3a.path.style.access=true`. | SigV4 only ("does not support the legacy v2 signing API"); region must be set and must not be `auto`/`sdk`/`ec2`. Checksums: `fs.s3a.checksum.generation`, `fs.s3a.request.md5.header`. | Requires ListObjectsV2 (`fs.s3a.list.version=1` fallback), multipart, bulk delete (`fs.s3a.multiobjectdelete.enable`), ETag preconditions on GET/COPY (`fs.s3a.change.detection.*`), optional conditional create (`fs.s3a.create.conditional.enabled`), CopyObject/UploadPartCopy for rename, directory-marker objects (`dir/`, zero bytes), lists pending multipart uploads for committers, expects lifecycle to abort stale MPUs. Bucket probe at startup disabled by default (`fs.s3a.bucket.probe=0`). Errors must use AWS HTTP status codes. | https://hadoop.apache.org/docs/current/hadoop-aws/tools/hadoop-aws/third_party_stores.html |
| Spark | Via S3A (or EMRFS on AWS). | As S3A. | Rename-heavy commits unless S3A committers (multipart-based) are used. UNVERIFIED |
| Trino (native S3 FS) | `s3.path-style-access` option; default virtual. UNVERIFIED | SigV4, AWS SDK v2. | ListObjectsV2, ranged GETs, multipart, DeleteObjects; `s3.region` mandatory. UNVERIFIED |
| Iceberg `S3FileIO` | `s3.path-style-access`. UNVERIFIED | SigV4, SDK v2; `s3.checksum-enabled`. | Put/Get/DeleteObjects (batched), multipart; no rename, no directory markers. UNVERIFIED |
| Delta Lake | Via S3A. | As S3A. | Needs atomic put-if-absent for the log: DynamoDB LogStore or conditional writes. UNVERIFIED |
| Snowflake (S3-compatible stage) | **Virtual-hosted only; HTTPS with valid certificate; no port number in endpoint; direct credentials.** | SigV4 (not stated on page). | Endpoint must pass Snowflake's public test suite; listed self-tested vendors include Cloudflare, Cloudian, Dell, HCP, IBM Storage Ceph, MinIO, StorageGRID, Nutanix, Pure, Scality, Wasabi, Backblaze. | https://docs.snowflake.com/en/user-guide/data-load-s3-compatible-storage |
| Databricks | Via S3A-style connector for non-AWS endpoints. UNVERIFIED | UNVERIFIED | UNVERIFIED |
| Splunk SmartStore | `remote.s3.url_version` v1 (path) / v2 (virtual). UNVERIFIED | `remote.s3.signature_version` v2 or v4. UNVERIFIED | `remote.s3.list_objects_version` v1/v2; `remote.s3.supports_versioning`; multipart; many ranged GETs. UNVERIFIED |
| Elasticsearch `repository-s3` | `path_style_access` client setting; SDK v1 (older) or v2 (newer). UNVERIFIED | SigV4. | Multipart, DeleteObjects, ListObjectsV2, ListMultipartUploads used for compare-and-exchange registers; newer versions use conditional writes; ships a "repository analysis" API that stress-tests S3 semantics. UNVERIFIED |
| Kafka tiered storage (e.g. Aiven plugin) | `s3.path.style.access.enabled`. UNVERIFIED | SigV4, SDK v2. | Multipart uploads of segments, ranged GETs, DeleteObjects. UNVERIFIED |

### 3.5 Infrastructure tooling

| Client | Addressing | Signing | Operation set and quirks |
|---|---|---|---|
| Terraform / OpenTofu `s3` backend | `use_path_style` (older `force_path_style`). UNVERIFIED | SigV4, SDK Go v2; `skip_s3_checksum` to drop 2025 checksum headers; `skip_credentials_validation`, `skip_requesting_account_id`, `skip_region_validation` avoid STS/EC2 calls. UNVERIFIED | Get/Put/Delete of one state object, ListObjectsV2 for workspaces; locking via DynamoDB or `use_lockfile` (conditional `If-None-Match: *` PUT). UNVERIFIED |
| Velero (AWS plugin) | `s3ForcePathStyle`. UNVERIFIED | SigV4, SDK Go v2; `checksumAlgorithm` setting for stores without checksum support. UNVERIFIED | Put/Get/Head/Delete, ListObjectsV2, multipart, presigned GET URLs handed to the CLI (`publicUrl`). UNVERIFIED |
| Thanos / Mimir / Loki (`objstore`, minio-go) | `bucket_lookup_type` auto/path/virtual-hosted. UNVERIFIED | SigV4, `signature_version2` option. UNVERIFIED | `list_objects_version`; ranged GETs; multipart `part_size`; GetBucketLocation probe (minio-go). Older Loki used aws-sdk-go with `s3forcepathstyle`. UNVERIFIED |
| GitLab (Rails `fog-aws`, Workhorse, Runner cache) | `path_style: true` in connection settings. UNVERIFIED | SigV4 (`aws_signature_version: 4`; V2 possible in fog). | Workhorse direct upload uses multipart or presigned PUT; Runner cache uses **presigned GET/PUT URLs**; Runner's move to SDK Go v2 with checksum defaults caused `SignatureDoesNotMatch` on third-party stores (https://gitlab.com/gitlab-org/gitlab-runner/-/merge_requests/6691). |
| Docker Distribution registry `s3` driver | `forcepathstyle`. UNVERIFIED | SigV4 (`v4auth`), aws-sdk-go v1. UNVERIFIED | ListObjectsV2, multipart with UploadPartCopy for blob moves, HEAD-heavy, optional redirect to presigned GET URLs. UNVERIFIED |
| CSI drivers (mountpoint-s3 CSI, csi-s3, COSI) | As underlying mounter (mountpoint-s3, s3fs, geesefs, rclone). | As underlying. | Provisioners additionally call CreateBucket/DeleteBucket and, for COSI drivers, vendor IAM/admin APIs (e.g. MinIO admin, Ceph admin ops) — a legitimate use of admin endpoints. UNVERIFIED |

### 3.6 Client matrix (condensed)

| Client | Custom-endpoint addressing default | SigV2 capable | Default upload payload mode (HTTPS) | 2025 checksum default | `Expect: 100-continue` | Bucket probing |
|---|---|---|---|---|---|---|
| boto3 / CLI v1 | Path | opt-in | trailer (≥1.36) / UNSIGNED | CRC32 | Y | on demand |
| CLI v2 | Path | N ? | trailer / UNSIGNED | CRC64NVME | Y | on demand |
| Java v1 | VHost (DNS-compat) ? | opt-in | signed aws-chunked ? | none | Y ? | — |
| Java v2 | VHost ? | N | aws-chunked + trailer ? | CRC32 | Y ? | — |
| JS v3 | VHost ? | N | trailer ? | CRC32 | size-based ? | — |
| Go v2 | VHost ? | N | trailer ? | CRC32 | size-based ? | — |
| .NET | VHost ? | opt-in ? | signed aws-chunked ? | CRC32 | Y ? | — |
| Rust | VHost ? | N | trailer ? | CRC32 | ? | — |
| mc / minio-go | Path (auto) | opt-in | UNSIGNED | none (opt-in trailers) | N ? | GetBucketLocation |
| s3cmd | VHost template | opt-in | signed SHA-256 | none | off | `?location` |
| s5cmd | Path ? | N | UNSIGNED ? | none | ? | — |
| rclone | per provider | opt-in | UNSIGNED (non-AWS) | AWS only | ? | CreateBucket/HeadBucket |
| s3fs | VHost ? | opt-in ? | signed ? | none | ? | HeadBucket ? |
| mountpoint-s3 | VHost ? | N | CRT multipart + CRC32C ? | CRC32C ? | ? | HeadBucket/List ? |
| Veeam | adaptive | ? | ? | ? | ? | GetBucketLocation, versioning, lock config, SOSAPI objects |
| S3A | VHost | N | SDK v2 default; tunable | tunable | Y ? | disabled by default |
| Snowflake | VHost (mandatory) | N ? | ? | ? | ? | ? |

---

## 4. Derived sets

### 4.1 Common-core operation subset

Tier 0 — implemented by every server surveyed and sufficient for most sync/backup/analytics data paths:

| Group | Operations |
|---|---|
| Service | ListBuckets |
| Bucket | HeadBucket, CreateBucket, DeleteBucket, GetBucketLocation, ListObjects (V1), ListObjectsV2 |
| Object | GetObject (incl. `Range`, conditional headers, `partNumber`), HeadObject, PutObject, DeleteObject, DeleteObjects, CopyObject |
| Multipart | CreateMultipartUpload, UploadPart, CompleteMultipartUpload, AbortMultipartUpload, ListParts, ListMultipartUploads |
| Auth forms | SigV4 header, SigV4 presigned GET/PUT |

Exceptions even inside Tier 0: ListBuckets absent in Swift s3api's matrix ("GET Bucket service: No"); DeleteObjects absent on older PowerScale; ListObjectsV2 unreliable on several stores; UploadPartCopy (often assumed core) absent on GCS.

Tier 1 — common but not universal; needed by named workloads:

| Feature | Operations | Needed by | Absent on (examples) |
|---|---|---|---|
| UploadPartCopy | UploadPartCopy | S3A rename, s3fs, registry, CLI large copy | GCS |
| Versioning | Get/PutBucketVersioning, ListObjectVersions, `versionId` | Veeam and other immutable backup, replication | R2, Garage, PowerScale ? |
| Object lock | Get/PutObjectLockConfiguration, Get/PutObjectRetention, Get/PutObjectLegalHold, `x-amz-object-lock-*`, `x-amz-bypass-governance-retention` | Backup immutability | R2, Garage, GCS, Swift |
| Tagging | Get/Put/DeleteObjectTagging, bucket tagging, `x-amz-tagging` | Lifecycle filters, governance | R2, Garage, B2 (stub), FlashBlade, Swift |
| Lifecycle | Get/Put/DeleteBucketLifecycle(Configuration) | MPU cleanup, expiry | Qumulo, Swift; partial on StorageGRID, ONTAP, Garage |
| Policy | Get/Put/DeleteBucketPolicy | Access control | R2, Garage, Swift, GCS |
| ACL | Get/PutBucketAcl, Get/PutObjectAcl, `x-amz-acl` | s3cmd, legacy apps, Cyberduck | R2, Garage, OCI; read-only on StorageGRID/ONTAP/Qumulo |
| CORS | Get/Put/DeleteBucketCors, `OPTIONS` preflight | Browser apps | Swift |
| Encryption | Get/PutBucketEncryption, SSE-C/SSE-S3/SSE-KMS headers | Compliance | Varies widely |
| POST Object | browser form upload | Web apps | B2, Swift |
| Conditional writes | `If-None-Match: *`, `If-Match` on PUT/Complete | Terraform lockfile, Delta/Iceberg, Elasticsearch | StorageGRID (501/ignored), older stores |
| Flexible checksums | `x-amz-checksum-*`, trailers, `x-amz-checksum-mode` | 2025+ AWS SDK defaults | Algorithm-specific gaps (Qumulo, StorageGRID, ONTAP, R2) |

Tier 2 — rarely needed through a data-path firewall and unsupported on most non-AWS stores: replication, notification, website, logging, analytics, inventory, metrics, intelligent-tiering, accelerate, request-payment, ownership controls, PublicAccessBlock, Select, Restore, torrent, Object Lambda, directory-bucket `CreateSession`, S3 Tables/Vectors/metadata-table operations.

### 4.2 Dialect-specific items that must be configurable per backend profile

| # | Profile item | Why |
|---|---|---|
| P1 | Addressing: path, virtual-hosted (list of base domains), both; tenant/namespace extraction rule (host label, `x-emc-namespace`, `tenant:bucket`, account-id host) | §1.1 |
| P2 | Accepted auth schemes: SigV4 header, SigV4 presigned, SigV2 header, SigV2 presigned, SigV4A, POST policy, anonymous, non-AWS (Bearer, `GOOG4-*`, Swift token) | §1.2 |
| P3 | Accepted `x-amz-content-sha256` values and whether `aws-chunked` / trailers are allowed | §1.3 |
| P4 | Accepted checksum algorithms (`CRC32`, `CRC32C`, `CRC64NVME`, `SHA1`, `SHA256`, newer `MD5`/`SHA512`/`XXHASH*`) | §1.4, Qumulo, StorageGRID, ONTAP, R2 |
| P5 | Operation allow-list (per bucket/tenant), starting from Tier 0 | §4.1 |
| P6 | Vendor extension query parameters allowed (e.g. `append`+`position`, `x-ntap-sg-*`, `query`/`searchmetadata`, `search`, `events`, `metadata`, `replication-*`, `lambdaArn`, `seaweedfs-quota`, `ping`, `x-id`, `usage`, GCS `billing`/`userProject`/`compose`/`generation`) | §2 |
| P7 | Vendor extension header prefixes allowed inbound and outbound (`x-minio-*`, `x-rgw-*`, `x-ntap-sg-*`, `Consistency-Control`, `x-emc-*`, `x-scal-*`, `cf-*`, `x-goog-*`, `x-hcp-*`, `x-gmt-*`, `tabular-*`, `ibm-*`, `x-oss-*`, `x-cos-*`) | §2 |
| P8 | Reserved path prefixes and their disposition (`/minio/`, `/admin/`, `/swift/`, `/auth/`, `/_/`, `/v20180820/`, Swift `/v1/`, `/info`, `/healthcheck`) | §2.25 |
| P9 | Root-path `POST` with `Action=` (STS/IAM/SNS) allowed or not, and which actions | MinIO, Ceph, SeaweedFS |
| P10 | Additional HTTP methods (`OPTIONS /` health, Wasabi `MOVE` if confirmed, Swift `COPY`/`POST` metadata if Swift is exposed) | StorageGRID, Wasabi, Swift |
| P11 | Semantics of `Range` on `PUT` (ECS partial update) and of append operations | ECS, Ceph, Wasabi |
| P12 | Limits: max single PUT size, part size bounds, max parts, max keys per DeleteObjects, max XML body size, metadata size, key length, presign max expiry | StorageGRID, R2, Qumulo, Ceph |
| P13 | Region string(s) expected in the credential scope (`auto`, `us-east-1`, vendor region list, anything) | R2, StorageGRID, S3A |
| P14 | Listing dialect: V1/V2 availability, `encoding-type=url` support, ordering guarantees, delimiter support | §1.5 |
| P15 | Error dialect: extra error codes, status codes for unsupported operations (501 vs 400 vs 405), presence of `x-amz-request-id`/`x-amz-id-2` | §1.5 |
| P16 | Health-probe endpoint for monitors (`/minio/health/live`, `OPTIONS /`, `GET /?ping`, `/_/healthcheck`, `/swift/healthcheck`) reachable from the BIG-IP only | §2.25 |
| P17 | Reserved object keys / tags the firewall should treat specially (Veeam SOSAPI `.system-d26a9498-…/{system,capacity}.xml`; StorageGRID `NTAP-SG-ILM-BUCKET-TAG`; `X-Minio-Internal-*`, `x-amz-meta-x-scal-*` metadata) | Veeam, StorageGRID, MinIO, Scality |
| P18 | Whether conditional-write headers are honoured, ignored or rejected by the backend | StorageGRID, R2, ONTAP |

### 4.3 Things that must never be assumed

1. That the bucket is the first path segment (virtual-hosted, namespace-in-host, `x-emc-namespace`, `tenant:bucket`).
2. That the backend verifies what the client signed: StorageGRID does not validate the payload hash or chunk signatures; Ceph had a SigV4 verifier flaw in 2026. A firewall that forwards a request it did not itself verify inherits the backend's weakest check.
3. That request bodies are raw object bytes: `aws-chunked` framing with signatures and trailers is the default for current AWS SDKs over HTTPS; POST Object is multipart/form-data.
4. That a body hash is available: `UNSIGNED-PAYLOAD` and `STREAMING-UNSIGNED-PAYLOAD-TRAILER` carry none in the signature.
5. That `Content-MD5` is present on DeleteObjects/lifecycle/CORS PUTs (2025+ SDKs send `x-amz-checksum-*` instead), or conversely that the backend accepts its absence (ECS).
6. That only AWS-defined query parameters appear (`x-id`, vendor parameters, presign parameters, `response-*` overrides).
7. That only AWS-defined paths exist on the port (admin, metrics, health, internode RPC, Swift, STS/IAM).
8. That `PUT` replaces a whole object (ECS range update, Ceph/Wasabi append).
9. That ETag is an MD5 or stable across backends, or that multipart ETags have the `-N` form.
10. That a 200 response means success (CopyObject / CompleteMultipartUpload / UploadPartCopy can return an `<Error>` body after 200 on AWS and SeaweedFS).
11. That unsupported operations fail cleanly: some stores return stubs (Garage GetBucketVersioning, B2 GetObjectTagging, SeaweedFS analytics), ignore headers silently (StorageGRID conditional writes), or return vendor codes.
12. That listings are sorted, URL-encoded on request, or V2-capable.
13. That SigV2 is dead (still default-accepted on MinIO, Ceph, StorageGRID, FlashBlade, ECS; still configurable in s3cmd, Splunk, Thanos, NetBackup, older Java/.NET apps) — or that it is available (Garage, Qumulo, OCI, S3A reject it).
14. That the region in the credential scope is a real AWS region.
15. That clients send a fixed header set: `Expect: 100-continue`, `Transfer-Encoding: chunked`, `x-amz-security-token`, `x-amz-checksum-mode`, `Accept-Encoding` variations and SDK-specific `amz-sdk-*`/`User-Agent` values all vary by client and version.
16. That User-Agent identifies the client (freely settable; MinIO even changes behaviour on `Mozilla`).
17. That community MinIO deployments will receive fixes (archived upstream).
18. That a vendor's documented support matrix matches the deployed version.

---

## 5. Firewall requirements derived

Each requirement is phrased to be testable. "Profile" = per-backend (virtual server / pool) configuration object.

1. **R-ADDR-1** The firewall shall parse path-style and virtual-hosted-style requests and yield the same (bucket, key) for equivalent requests; the set of base domains for virtual-hosted parsing shall be a profile setting.
2. **R-ADDR-2** The profile shall support an optional tenant/namespace extraction rule (host label, fixed host prefix such as account ID, or named header such as `x-emc-namespace`); a request whose tenant cannot be determined under the configured rule shall be rejected.
3. **R-ADDR-3** The profile shall allow restricting accepted addressing styles (path only, virtual only, both); e.g. a Qumulo profile rejects virtual-hosted, a Snowflake-facing profile requires it.
4. **R-AUTH-1** The firewall shall classify every request into exactly one auth scheme: SigV4 header, SigV4 query, SigV2 header, SigV2 query, SigV4A, POST policy, anonymous, other (Bearer/`GOOG4`/Swift token/unknown). The set of permitted schemes shall be a profile setting with default {SigV4 header, SigV4 query}.
5. **R-AUTH-2** Requests carrying more than one auth scheme (e.g. `Authorization` header plus `X-Amz-Signature` query) shall be rejected.
6. **R-AUTH-3** The permitted set of `x-amz-content-sha256` values shall be a profile setting; values outside the set shall be rejected before the body is forwarded.
7. **R-AUTH-4** The credential-scope region and service shall be validated against a profile list (which may be "any"); R2 profile default `auto`/`us-east-1`.
8. **R-AUTH-5** Maximum presigned-URL lifetime (`X-Amz-Expires`, SigV2 `Expires`) shall be enforceable per profile.
9. **R-BODY-1** The firewall shall recognise `aws-chunked` bodies (signed and unsigned, with and without trailers) and either de-frame them for any content inspection or bypass inspection explicitly; it shall never apply content signatures to the framed byte stream as if it were object data.
10. **R-BODY-2** The firewall shall pass trailers (`x-amz-trailer`, trailing `x-amz-checksum-*`, `x-amz-trailer-signature`) to the backend unmodified, and shall not buffer whole objects to do so.
11. **R-BODY-3** The firewall shall forward `Expect: 100-continue` correctly (no premature 100, no dropping of the final response when the backend answers with an error instead of 100).
12. **R-BODY-4** The firewall shall not add, remove or rewrite `Content-MD5`, `x-amz-checksum-*`, `x-amz-sdk-checksum-algorithm`, `x-amz-checksum-mode`, `x-amz-decoded-content-length`, `Content-Encoding` or any header listed in `SignedHeaders`.
13. **R-CSUM-1** The profile shall carry an allow-list of checksum algorithms; a request using a disallowed algorithm may be rejected with an S3-style error (optional), so that failures are attributable (e.g. CRC32 on Qumulo).
14. **R-OPS-1** The firewall shall map every request to a named operation from the AWS catalog (`catalog/s3_operations.md`) or to "unknown"; unknown operations shall be denied by default.
15. **R-OPS-2** The operation allow-list shall be configurable per profile and default to the Tier 0 common core (§4.1); Tier 1 groups (versioning, object lock, tagging, lifecycle, policy, ACL, CORS, encryption, POST Object) shall be individually switchable.
16. **R-OPS-3** Query parameters shall be validated against the union of AWS parameters for the matched operation, presign parameters, `x-id`, and a profile list of vendor parameters; unknown parameters shall be rejected by default (a subresource marker the firewall does not know is a different operation, not noise).
17. **R-OPS-4** `PUT` object requests carrying a `Range` header, and append-style requests (`?append`, `position=`), shall be denied unless the profile enables them.
18. **R-OPS-5** HTTP methods shall be limited to GET, HEAD, PUT, POST, DELETE and (if CORS or StorageGRID health is enabled) OPTIONS; any other method (`MOVE`, `COPY`, `PATCH`, `TRACE`, `CONNECT`) shall be denied unless the profile lists it.
19. **R-ADMIN-1** The following path prefixes shall be denied by default for client traffic, independent of bucket naming: `/minio/` (admin, kms, health, metrics, grid, storage, peer, bootstrap, lock), `/admin/`, `/swift/`, `/auth/`, `/_/`, `/v20180820/`, Swift `/v1/`, `/info`, `/healthcheck`. Each shall be individually re-enabled only by profile and optionally by source-address list.
20. **R-ADMIN-2** `POST` (or `GET`) to the service root with an `Action=` parameter in query or form body (STS/IAM/SNS) shall be denied by default; when enabled, the permitted action names shall be an allow-list.
21. **R-ADMIN-3** Vendor management query markers on service or bucket paths shall be denied by default: `x-ntap-sg-usage`, `x-ntap-sg-consistency`, `x-ntap-sg-lastaccesstime`, `x-ntap-sg-metadata-notification`, `x-ntap-sg-compliance`, `ping`, `usage`, `query`, `searchmetadata`, `search`, `events`, `replication-reset`, `replication-reset-status`, `replication-metrics`, `replication-check`, `lambdaArn`, `seaweedfs-quota`.
22. **R-ADMIN-4** Backend health-probe endpoints shall be usable by BIG-IP monitors while remaining unreachable for clients through the virtual server.
23. **R-ADMIN-5** Bucket names that collide with reserved prefixes for the profile's backend (e.g. `minio`, `admin`, `swift`, `auth`, `_`) shall be rejected in path-style and virtual-hosted form.
24. **R-HDR-1** Inbound request headers with vendor prefixes (`x-minio-*`, `x-rgw-*`, `rgwx-*` parameters, `x-ntap-sg-*`, `Consistency-Control`, `x-emc-*`, `x-scal-*`, `cf-*`, `x-goog-*`, `x-hcp-*`, `x-gmt-*`, `tabular-*`, `ibm-*`, `x-oss-*`, `x-cos-*`) shall be denied by default and allowed by profile; replication/internal headers (`x-minio-source-*`, `X-Minio-Source-Replication-Request`, `x-minio-from-peer`, `x-minio-force-delete`, `X-Minio-Internal-*`, `x-scal-request-uids`) shall never be accepted from clients.
25. **R-HDR-2** Auto-provisioning headers (`cf-create-bucket-if-missing`, `x-minio-force-create`) shall be treated as CreateBucket for authorisation purposes.
26. **R-HDR-3** Response headers that disclose backend internals (`x-minio-deployment-id`, `x-minio-server-status`, `x-ntap-sg-trace-id`, `x-ntap-sg-bucket-id`, `Server`, `x-rgw-*`) shall be optionally strippable per profile without breaking clients; `ETag`, `x-amz-request-id`, `x-amz-version-id`, `x-amz-checksum-*`, `x-amz-delete-marker`, `x-amz-mp-parts-count`, `x-amz-object-lock-*` and `x-amz-meta-*` shall never be stripped.
27. **R-META-1** User metadata keys in reserved namespaces (`x-amz-meta-x-scal-*`, `X-Amz-Meta-Snowball-Auto-Extract`, `X-Amz-Meta-Minio-Snowball-*`) shall be denied by default (server-side archive extraction is a write-amplification and path-traversal surface).
28. **R-LIM-1** The profile shall enforce configurable limits: single-PUT size, part size min/max, part number range (1–10 000 default), keys per DeleteObjects (1 000 default), XML request body size, total user-metadata size, key length, number of tags.
29. **R-ERR-1** Firewall-generated denials shall be S3-style XML errors (`<Error><Code>…`) with an appropriate status (403 `AccessDenied`, 400 `InvalidRequest`, 405 `MethodNotAllowed`, 501 `NotImplemented`) and an `x-amz-request-id`, with empty body for HEAD, so that SDKs surface them instead of retrying indefinitely.
30. **R-ERR-2** The firewall shall not interpret a backend 200 response as final success for CopyObject, UploadPartCopy and CompleteMultipartUpload when logging outcomes (an `<Error>` body may follow).
31. **R-ERR-3** Vendor-specific error codes and missing `x-amz-id-2` shall pass through unmodified.
32. **R-CLI-1** The firewall shall tolerate, without alerting, the benign probe traffic of common clients: GetBucketLocation before first access (minio-go), HeadBucket/CreateBucket-if-missing (rclone), bucket subresource probes that return errors (Cyberduck), Veeam SOSAPI GETs returning 404, `x-id` query parameter (Go v2/JS v3), `x-amz-checksum-mode: ENABLED` on GET.
33. **R-CLI-2** No decision shall depend on `User-Agent` alone.
34. **R-CLI-3** For browser-facing profiles, CORS preflight (`OPTIONS` with `Origin`/`Access-Control-Request-*`) shall be passed to the backend or answered by policy, unauthenticated.
35. **R-TLS-1** For virtual-hosted profiles the firewall shall present certificates covering `*.base-domain` for every configured base domain (and document that bucket names containing dots cannot be served under a single-level wildcard).
36. **R-TLS-2** Because botocore-family clients choose payload mode by URL scheme (HTTPS ⇒ unsigned payload/trailers; HTTP ⇒ signed SHA-256), the client-side scheme shall be the one the security policy is evaluated against; TLS offload shall not alter `Host`, path, query or any signed header.
37. **R-PROF-1** The product shall ship reference profiles at least for: AWS S3, MinIO, Ceph RGW, StorageGRID, ECS/ObjectScale, FlashBlade, R2, GCS XML, and a strict "generic common-core" profile; each reference profile shall be backed by a conformance run against the real backend version.
38. **R-PROF-2** Every profile setting derived from a claim marked UNVERIFIED or REPORTED in this document shall be confirmed by test before release.
39. **R-TEST-1** The acceptance suite shall replay captures from at least: AWS CLI v1 and v2 (pre- and post-2025 checksum default), boto3, Java v1 and v2, JS v3, Go v2, .NET, mc, s3cmd (SigV4 and SigV2), rclone, s5cmd, Veeam, S3A, mountpoint-s3 — in both path and virtual-hosted style, over HTTP and HTTPS client-side.
40. **R-TEST-2** The acceptance suite shall include negative tests for every entry in §2.25 on every reference profile.

---

## 6. Open questions

1. Dell ECS/ObjectScale primary documentation could not be fetched (HTTP 403): byte-range update/append syntax, SigV2 status, ObjectScale IAM/STS endpoint placement, and current checksum support need confirmation from the Data Access Guide or a lab.
2. StorageGRID: exact names of `Consistency-Control`, `x-ntap-sg-lastaccesstime`, `x-ntap-sg-metadata-notification`; whether S3 and management interfaces can share a load-balancer endpoint; STS support.
3. Which backends accept `STREAMING-UNSIGNED-PAYLOAD-TRAILER` with CRC32 vs CRC64NVME today (MinIO CE final release, AIStor, ECS, FlashBlade, HCP, Cloudian, Nutanix, VAST, GCS) — needs a test matrix, vendor docs are incomplete.
4. Ceph RGW: default paths for Swift auth/healthcheck, s3control and s3vectors; the `rgwx-*` parameter list; first release with flexible checksums.
5. SigV4A: is any non-AWS backend or in-scope client expected to use it?
6. AIStor's dialect versus archived community MinIO (admin API version, new endpoints).
7. Wasabi `MOVE`/compose/append extensions and Alibaba/Tencent path-style behaviour.
8. Exact SDK versions for the 2025 checksum default in Java v2, JS v3, .NET, Rust; and which SDKs emit `STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER`.
9. Commvault, NetBackup, Rubrik, Cohesity, Databricks wire behaviour (addressing, signing, probes) — no primary sources checked.
10. Whether the firewall is expected to verify SigV4 itself (requires secret keys) — several requirements (R-AUTH-*, item 2 of §4.3) change materially depending on that decision.
