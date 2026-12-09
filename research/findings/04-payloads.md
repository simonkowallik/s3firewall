# 04 — S3 request payload structures (non-object-data bodies)

Research phase only. Structure ground truth: `research/catalog/s3_operations.json` and `s3_xml_bodies.json` (botocore 1.44.21, 119 operations). Limits and semantics: AWS docs fetched 2026-12-09; on-prem behaviour from MinIO `master` and Ceph `main` source read the same day. Source tags like [S3] refer to section 9.

Marking convention:
- **UNVERIFIED** = not confirmed from a primary source in this session; test in lab before relying on it.
- "catalog" = taken from the botocore model, not independently tested against a live endpoint.
- `*` after an element name = required by the model.

Three facts shape everything below:

1. **The body is signature-bound.** SigV4 `x-amz-content-sha256` and `Content-MD5` / `x-amz-checksum-*` cover the exact bytes, so the firewall can validate-then-forward or block, but cannot rewrite or canonicalise a body.
2. **The parser must be chosen by operation, not by `Content-Type`.** The operation is identified by method + path level + query marker (e.g. `PUT /{bucket}?lifecycle`); S3 does not require `Content-Type: application/xml` on XML bodies (UNVERIFIED for AWS; MinIO and Ceph handlers do not check it per source).
3. **The backends parse differently.** MinIO (Go `encoding/xml`) and Ceph RGW (expat, no namespace processing) disagree on duplicates, prefixes, encodings and trailing content (section 5.2). The firewall must accept only the subset every parser reads identically.

---

## 1. Operations with an XML request body

39 catalog entries carry a structured body: 38 XML plus `PutBucketPolicy`, which the model types as a string payload and which is JSON on the wire (section 3.1).

Column notes:
- **Body req.** = `required` on the payload member in the model. "practical" notes say what servers actually need.
- **Checksum req.** = catalog `httpChecksum.requestChecksumRequired`. `true` means `Content-MD5` or an `x-amz-checksum-*` header must be present. `false` means checksum supported but optional. `–` means no `httpChecksum` trait.
- **Documented limit** = stated by AWS. **Suggested cap** = my derived buffering ceiling, not an AWS number.

### 1.1 Bucket-level configuration

| Operation | Method + URI | Root element | Body req. | Required children | Documented limit | Suggested cap | Checksum req. |
|---|---|---|---|---|---|---|---|
| CreateBucket | `PUT /{b}` | `CreateBucketConfiguration` | no | none (`LocationConstraint`, `Location`, `Bucket`, `Tags`) | none stated | 16 KB | – |
| PutBucketAcl | `PUT /{b}?acl` | `AccessControlPolicy` | no (body or `x-amz-acl` / `x-amz-grant-*` headers) | none in model; `Grantee@xsi:type*` | 100 grants [ACL] | 128 KB | true |
| PutBucketCors | `PUT /{b}?cors` | `CORSConfiguration` | yes | `CORSRule*` → `AllowedMethod*`, `AllowedOrigin*` | 100 rules; document ≤ 64 KB [CORS] | 64 KB | true |
| PutBucketEncryption | `PUT /{b}?encryption` | `ServerSideEncryptionConfiguration` | yes | `Rule*` → `ApplyServerSideEncryptionByDefault/SSEAlgorithm*` | none stated | 8 KB | true |
| PutBucketLifecycleConfiguration (and deprecated PutBucketLifecycle, same route) | `PUT /{b}?lifecycle` | `LifecycleConfiguration` | no in model; practical: yes | `Rule*` → `Status*` | 1,000 rules, not adjustable; rule ID ≤ 255 chars [LC] | 1 MB | true |
| PutBucketLogging | `PUT /{b}?logging` | `BucketLoggingStatus` | yes | none; if `LoggingEnabled`: `TargetBucket*`, `TargetPrefix*` | none stated | 64 KB | true |
| PutBucketNotificationConfiguration | `PUT /{b}?notification` | `NotificationConfiguration` | yes (empty root disables) | per entry `Topic*` / `Queue*` / `CloudFunction*`, `Event*` | 100 event notifications per bucket [GR] | 256 KB | – |
| PutBucketNotification (deprecated, same route) | `PUT /{b}?notification` | `NotificationConfiguration` | yes | as above | as above | 256 KB | true |
| PutBucketOwnershipControls | `PUT /{b}?ownershipControls` | `OwnershipControls` | yes | `Rule*` → `ObjectOwnership*` | none stated | 4 KB | true |
| PutBucketPolicy | `PUT /{b}?policy` | none — JSON document | yes | see 3.1 | 20 KB [GR][POL] | 20 KB (20,480 B) | true |
| PutBucketReplication | `PUT /{b}?replication` | `ReplicationConfiguration` | yes | `Role*`, `Rule*` → `Status*`, `Destination/Bucket*` | 1,000 rules [REP][GR] | 1 MB | true |
| PutBucketRequestPayment | `PUT /{b}?requestPayment` | `RequestPaymentConfiguration` | yes | `Payer*` | – | 1 KB | true |
| PutBucketTagging | `PUT /{b}?tagging` | `Tagging` | yes | `TagSet*` → `Tag/Key*`, `Value*` | 50 tags; key ≤ 128, value ≤ 256 chars [GR][TAG] | 64 KB | true |
| PutBucketVersioning | `PUT /{b}?versioning` | `VersioningConfiguration` | yes | none (`Status`, `MfaDelete`) | – | 1 KB | true |
| PutBucketWebsite | `PUT /{b}?website` | `WebsiteConfiguration` | yes | none; `IndexDocument/Suffix*`, `ErrorDocument/Key*`, `RedirectAllRequestsTo/HostName*`, `RoutingRule/Redirect*` | 50 routing rules; request ≤ 128 KB [WEB] | 128 KB | true |
| PutPublicAccessBlock | `PUT /{b}?publicAccessBlock` | `PublicAccessBlockConfiguration` | yes | none (4 booleans) | – | 1 KB | true |
| PutObjectLockConfiguration | `PUT /{b}?object-lock` | `ObjectLockConfiguration` | no | none | – | 2 KB | true |
| PutBucketAccelerateConfiguration | `PUT /{b}?accelerate` | `AccelerateConfiguration` | yes | none (`Status`) | – | 1 KB | false |
| PutBucketAnalyticsConfiguration | `PUT /{b}?analytics&id=` | `AnalyticsConfiguration` | yes | `Id*`, `StorageClassAnalysis*` | 1,000 configs per bucket (one per request) | 16 KB | – |
| PutBucketIntelligentTieringConfiguration | `PUT /{b}?intelligent-tiering&id=` | `IntelligentTieringConfiguration` | yes | `Id*`, `Status*`, `Tiering*` | 1,000 configs per bucket | 16 KB | – |
| PutBucketInventoryConfiguration | `PUT /{b}?inventory&id=` | `InventoryConfiguration` | yes | `Destination*`, `IsEnabled*`, `Id*`, `IncludedObjectVersions*`, `Schedule*` | 1,000 configs per bucket | 16 KB | – |
| PutBucketMetricsConfiguration | `PUT /{b}?metrics&id=` | `MetricsConfiguration` | yes | `Id*` (≤ 64 chars) | 1,000 configs per bucket | 16 KB | – |
| PutBucketAbac | `PUT /{b}?abac` | `AbacStatus` | yes | none (`Status`) | – | 1 KB | false |
| PutBucketDefaultStorageClass | `PUT /{b}?default-storage-class` | `DefaultStorageClassConfiguration` | yes | `DefaultStorageClass*` | – | 1 KB | true |
| CreateBucketMetadataConfiguration | `POST /{b}?metadataConfiguration` | `MetadataConfiguration` | yes | `JournalTableConfiguration*` | – | 8 KB | true |
| CreateBucketMetadataTableConfiguration | `POST /{b}?metadataTable` | `MetadataTableConfiguration` | yes | `S3TablesDestination*` | – | 8 KB | true |
| UpdateBucketMetadataAnnotationTableConfiguration | `PUT /{b}?metadataAnnotationTable` | `AnnotationTableConfiguration` | yes | `ConfigurationState*` | – | 4 KB | true |
| UpdateBucketMetadataInventoryTableConfiguration | `PUT /{b}?metadataInventoryTable` | `InventoryTableConfiguration` | yes | `ConfigurationState*` | – | 4 KB | true |
| UpdateBucketMetadataJournalTableConfiguration | `PUT /{b}?metadataJournalTable` | `JournalTableConfiguration` | yes | `RecordExpiration*` → `Expiration*` | – | 4 KB | true |

### 1.2 Object-level and multi-object

| Operation | Method + URI | Root element | Body req. | Required children | Documented limit | Suggested cap | Checksum req. |
|---|---|---|---|---|---|---|---|
| DeleteObjects | `POST /{b}?delete` | `Delete` | yes | `Object*` → `Key*` (min 1 char) | 1,000 keys per request [DEL]; key ≤ 1,024 bytes UTF-8 [KEY] | 2 MB (see note a) | true (docs: `Content-MD5` required on general purpose buckets) |
| CompleteMultipartUpload | `POST /{b}/{k}?uploadId=` | `CompleteMultipartUpload` | no in model; practical: yes | none in model (`Part` → `PartNumber`, `ETag`, optional `Checksum*`) | 10,000 parts; parts in ascending order [GR][MPU] | 4 MB (note b) | – |
| PutObjectAcl | `PUT /{b}/{k}?acl` | `AccessControlPolicy` | no (body or headers) | as PutBucketAcl | 100 grants | 128 KB | true |
| PutObjectTagging | `PUT /{b}/{k}?tagging` | `Tagging` | yes | `TagSet*` → `Key*`, `Value*` | 10 tags; key ≤ 128, value ≤ 256 chars [TAG] | 16 KB | true |
| PutObjectLegalHold | `PUT /{b}/{k}?legal-hold` | `LegalHold` | no | none (`Status` ON/OFF) | – | 1 KB | true |
| PutObjectRetention | `PUT /{b}/{k}?retention` | `Retention` | no | none (`Mode`, `RetainUntilDate`, `EventHold`…) | – | 1 KB | true |
| RestoreObject | `POST /{b}/{k}?restore` | `RestoreRequest` | no | none at root; `SelectParameters` requires `InputSerialization*`, `ExpressionType*`, `Expression*`, `OutputSerialization*` | none stated | 300 KB (carries a Select expression) | false |
| SelectObjectContent | `POST /{b}/{k}?select&select-type=2` | `SelectObjectContentRequest` | yes | `Expression*`, `ExpressionType*`, `InputSerialization*`, `OutputSerialization*` | expression ≤ 256 KB; record ≤ 1 MB [SEL] | 300 KB | – |
| UpdateObjectEncryption | `PUT /{b}/{k}?encryption` | `ObjectEncryption` | yes | `SSE-KMS/KMSKeyArn*` (20–2048 chars, ARN pattern in model) | – | 4 KB | true |

Notes:
- (a) DeleteObjects worst case is 1,000 × (1,024-byte key, inflated up to about 6× by character references) plus version IDs. Backend ceilings differ widely: MinIO accepts up to `2 * 100000 * 1024` bytes (about 195 MiB) before parsing [MINIO-BH]; Ceph reads most XML bodies through `rgw_max_put_param_size`, default 1 MiB [CEPH-OPT]. Whether Ceph's multi-delete uses exactly that limit is UNVERIFIED.
- (b) A minimal `Part` entry is about 100 bytes, so 10,000 parts is about 1 MB; with per-part checksums it is 2–3 MB.
- AWS does not publish a byte limit for most config bodies. The generic rejections are `MaxMessageLengthExceeded` ("Your request was too large", 400) and `MalformedXML` (400) [ERR]. Which one fires at what size is UNVERIFIED.
- Exceeding a count limit: MinIO returns `MalformedXML` for 0 or more than 1,000 delete keys [MINIO-BH]. AWS returning `MalformedXML` for more than 1,000 keys is UNVERIFIED (from memory).
- Maximum element depth across all catalog schemas is 8 (PutBucketReplication). The only attribute in any schema is `xsi:type` on `Grantee` (ACL, logging `TargetGrants`, restore output ACL), plus the namespace declarations.

### 1.3 On-prem deviations seen in source or vendor docs

| Store | Finding | Source |
|---|---|---|
| MinIO | `PutBucketAcl` / `PutObjectAcl` accept only a single `FULL_CONTROL` grant or `x-amz-acl: private`; anything else is `NotImplemented`. ACL grants are not an exposure path on MinIO. | [MINIO-ACL] |
| MinIO | Bucket policy cap is 20 KiB (`PolicyTooLarge`, 400). | [MINIO-POL] |
| MinIO | Lifecycle is capped at 1,000 rules, but the handler passes `r.Body` to the parser with no size limit below the global 5 TiB + 64 MiB request cap. Most other XML handlers limit only to the request's own `Content-Length`. The firewall is the only small cap. | [MINIO-LC][MINIO-GH] |
| MinIO | `Content-MD5`/checksum enforced on DeleteObjects and PutBucketLifecycle (`MissingContentMD5`). | [MINIO-BH][MINIO-LC] |
| MinIO | Notification targets must be `arn:minio:sqs:<region>:<id>:<type>`; `TopicConfiguration` and `CloudFunctionConfiguration` are parsed but rejected as unsupported. Webhook URLs live in server config, not in the S3 body. | [MINIO-EV] |
| Ceph RGW | Defaults: 1,000 delete keys, 100 CORS rules, 50 website routing rules, 1,000 lifecycle rules, 10,000 parts, 1 MiB for "certain RESTful requests" bodies. All are operator-tunable, so the backend limit may be higher than AWS's. | [CEPH-OPT] |
| Ceph RGW | `Content-MD5` is no longer required on PutBucketLifecycle (verified if supplied). | [CEPH-OP] |
| Ceph RGW | S3 Select is disabled by default (`rgw_disable_s3select: true`). | [CEPH-OPT] |
| StorageGRID | Lifecycle ≤ 1,000 rules. Notification and replication destinations must be URNs of pre-created StorageGRID endpoints (400 `InvalidArgument` otherwise). `Role` in replication XML is ignored. Bucket tag `NTAP-SG-ILM-BUCKET-TAG` must not be removed. `GetBucketAcl` always returns owner full control. | [SG] |
| StorageGRID | Extra bucket bodies on custom subresources (consistency, last access time, metadata notification, compliance). Exact query names and schemas not captured: UNVERIFIED. | [SG-C] |
| Dell ECS | Supported bodies, limits and parser behaviour: UNVERIFIED (Data Access Guide not retrievable in this session). | – |

---

## 2. XML namespace `http://s3.amazonaws.com/doc/2006-03-01/`

| Question | Finding |
|---|---|
| Do clients send it? | The model declares the namespace on every XML payload, so AWS SDKs emit `xmlns="http://s3.amazonaws.com/doc/2006-03-01/"` on the root (catalog). Non-SDK clients and some AWS doc examples omit it. |
| Does AWS require or check it? | UNVERIFIED. No AWS statement found. `MalformedXML` is documented only as "not well formed or did not validate against our published schema" [ERR]. Needs a live test: no namespace, wrong namespace, prefixed namespace. |
| MinIO | Go `encoding/xml` struct tags without a namespace match an element of that local name in any namespace. Namespace is effectively not checked, and prefixed elements (`<x:Key>`) are still read. Per Go stdlib semantics plus MinIO struct tags such as `xml:"Grant"` [MINIO-ACL]; not verified struct by struct. |
| Ceph RGW | Parser is created with `XML_ParserCreate(nullptr)`, i.e. no namespace processing [CEPH-XML]. `xmlns` is just an attribute and is ignored; elements are matched by literal qualified name. A prefixed element (`<s3:Key>`) is therefore an unknown element and is skipped. |
| Consequence | The same prefixed document is read as "has Key" by MinIO and "no Key" by Ceph. The firewall should accept only: no namespace, or the default (unprefixed) S3 namespace on the root; plus `xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"` on `Grantee`. Reject every other prefix or namespace declaration. |

---

## 3. Non-XML bodies

### 3.1 PutBucketPolicy — JSON policy document

- Route: `PUT /{b}?policy`. Body is the raw JSON policy. Checksum required (catalog). Header `x-amz-confirm-remove-self-bucket-access` exists (catalog).
- Size: 20 KB on AWS [GR][POL]; 20 KiB on MinIO [MINIO-POL]. Ceph and StorageGRID limits: UNVERIFIED.
- Structure (IAM policy grammar): `Version` (`2012-10-17` or `2008-10-17`; MinIO rejects an empty Version [MINIO-POL]), optional `Id`, `Statement` (object or array). Each statement: optional `Sid`, `Effect` (`Allow`/`Deny`), `Principal` or `NotPrincipal`, `Action` or `NotAction`, `Resource` or `NotResource`, optional `Condition` (`{operator: {key: value | [values]}}`).
- AWS error for an invalid principal: `MalformedPolicy` 400 [ERR].

Statements a firewall policy may want to flag or block:

| Pattern | Why |
|---|---|
| `Effect: Allow` with `Principal: "*"`, `{"AWS": "*"}` or `{"AWS": ["*"]}` and no fixed-value condition | Public access. AWS treats a policy as public unless every grant is limited to fixed values (no wildcard, no policy variable) such as account principals or `aws:SourceIp` CIDRs [PAB]. On MinIO `"*"` means anonymous access. |
| `NotPrincipal` with `Allow` | Grants to everyone except the listed principals. |
| Principal account IDs / ARNs outside an allowlist | Cross-account exfiltration path. |
| `Action: "s3:*"` or `"*"`, or `NotAction` with `Allow` | Over-broad grant. |
| `Effect: Deny` to `Principal: "*"` with a narrow exception (`aws:PrincipalArn`, `aws:SourceIp`, `aws:SourceVpce`) | Lock-out or extortion: the legitimate owner is denied, the attacker excepted. |
| Deny statements on `s3:PutBucketPolicy`, `s3:DeleteBucketPolicy`, `s3:PutBucketVersioning`, `s3:PutLifecycleConfiguration` being removed | Guard-rail removal; needs comparison with the current policy (stateful). |
| `Resource` not under `arn:aws:s3:::{bucket}` | Malformed or probing. |

JSON parser-differential hazards (the firewall must JSON-decode, never string-match):

| Hazard | Detail |
|---|---|
| Unicode escapes | `"*"` is `*`; `"Principal"` is `Principal`. |
| Duplicate keys | Go `encoding/json` keeps the last value; other parsers keep the first or reject. MinIO's own POST-policy code strips duplicates explicitly "to ensure that duplicate keys in JSON are merged" [MINIO-PP], which shows the risk is real. AWS behaviour on duplicate keys: UNVERIFIED. |
| Key case | Go `encoding/json` matches struct fields case-insensitively (stdlib behaviour), so `"principal"` may be honoured by MinIO. Whether MinIO's policy package relies on that: UNVERIFIED. |
| Shape polymorphism | `Statement`, `Action`, `Resource`, principals and condition values may each be a scalar or an array. |
| Encoding | BOM, UTF-16, invalid UTF-8 (Go replaces with U+FFFD), trailing data after the top-level value, deep nesting. |

### 3.2 PutObject / UploadPart / PutObjectAnnotation — opaque blobs

| Operation | Body | Size limits | Checksum |
|---|---|---|---|
| PutObject `PUT /{b}/{k}` | opaque object bytes | AWS quotas: max part 5 GB, max object 48.8 TB, up to 10,000 parts [GR]. Single-PUT ceiling as commonly stated is 5 GB (not re-read this session). MinIO max object 5 TiB [MINIO-U]. | optional (`requestChecksumRequired: false`) |
| UploadPart `PUT /{b}/{k}?partNumber=&uploadId=` | opaque part bytes | 5 MiB – 5 GiB, last part may be smaller; part numbers 1–10,000 [MPU] | optional |
| PutObjectAnnotation `PUT /{b}/{k}?annotation&annotationName=` | opaque named payload | 1 byte – 1 MiB; ≤ 1,000 annotations per object; name ≤ 512 bytes [ANN] | optional |

- `PUT /{b}/{k}` with no query marker is ambiguous between PutObject, CopyObject, UploadPart and UploadPartCopy (`dispatch_ambiguities.json`); the copy variants have no body and are selected by `x-amz-copy-source`.
- The wire framing may be plain `Content-Length`, or `Content-Encoding: aws-chunked` with `x-amz-content-sha256: STREAMING-…` (chunk signatures and optional trailing checksum). Framing detail belongs to the headers/auth topic. Whether any backend accepts `aws-chunked` framing on XML config operations is UNVERIFIED; if it does, an XML parser fed the raw bytes sees chunk headers, so the firewall should refuse that framing on config operations.
- PutObjectAnnotation is small enough to buffer, but its content is opaque. On-prem support: UNVERIFIED (new AWS operation).

### 3.3 POST Object (browser upload) — `multipart/form-data`

Route: `POST /{b}` (virtual-host style: `POST /`) with `Content-Type: multipart/form-data; boundary=…`. Not in the botocore model. Authentication is carried in form fields, not headers.

| Rule | Detail | Source |
|---|---|---|
| Ordering | "The file or content must be the last field in the form. Any fields below it are ignored." | [POST-F2][POST] |
| Pre-file size | Form data and boundaries excluding the file content cannot exceed 20 KB on AWS; error `MaxPostPreDataLengthExceededError` 400. | [POST-F4][ERR] |
| Pre-file size on MinIO | Up to 1 MiB per field and about 20 MiB of field data in total — far above AWS. | [MINIO-BH][MINIO-G] |
| One file | Exactly one file part; `IncorrectNumberOfFilesInPostRequest` 400. | [ERR] |
| Wrong enclosure | Non-multipart bucket POST: `RequestIsNotMultiPartContent` 412. Malformed multipart: `MalformedPOSTRequest` 400. | [ERR] |
| Encoding | Form and policy must be UTF-8. | [POST-F4] |

Form fields (AWS POST Object reference [POST]):

| Field | Notes |
|---|---|
| `key` (required) | May contain `${filename}`, replaced by the uploaded file name. Variables are expanded before the policy is checked. |
| `file` (required, last) | Object bytes. |
| `policy` | Base64 of the UTF-8 JSON policy. Optional: an anonymous POST to a publicly writable bucket has none. |
| `x-amz-algorithm`, `x-amz-credential`, `x-amz-date`, `x-amz-signature`, `x-amz-security-token` | SigV4 fields. SigV2 uses `AWSAccessKeyId` + `signature`. |
| `acl` | Canned ACL, e.g. `public-read`. |
| `success_action_redirect` (deprecated alias `redirect`), `success_action_status` | Redirect target after upload; status 200/201/204. |
| `Cache-Control`, `Content-Type`, `Content-Disposition`, `Content-Encoding`, `Expires` | Stored object headers. |
| `x-amz-meta-*`, `x-amz-storage-class`, `x-amz-website-redirect-location` (≤ 2 KB) | Metadata. |
| `tagging` | An XML `<Tagging>` document inside a form field (nested XML). |
| `x-amz-server-side-encryption*`, including `…-customer-algorithm` / `-customer-key` / `-customer-key-MD5` | SSE-KMS and SSE-C through the form. |
| `x-amz-checksum-algorithm`, `x-amz-checksum-*` | Integrity. |
| `x-ignore-*` | Ignored by S3 and exempt from policy coverage. |

POST policy JSON [POST-P]:
- Shape: `{"expiration": "<ISO8601 UTC>", "conditions": [ … ]}`.
- Condition forms: exact `{"field": "value"}` or `["eq", "$field", "value"]`; prefix `["starts-with", "$field", "prefix"]` (empty prefix matches anything); size `["content-length-range", min, max]`.
- Every form field except `x-amz-signature`, `file`, `policy` and `x-ignore-*` must be covered by a condition.
- `\\` and `\$` (and others) must be escaped inside the policy.
- MinIO rejects unknown top-level keys (`DisallowUnknownFields`) and de-duplicates keys before parsing [MINIO-PP].

Inspection points: fields placed after `file` (ignored by AWS and, per the handler loop, by MinIO — the firewall must not treat them as authoritative, and should reject them); `acl` granting public access; SSE-C fields; `success_action_redirect` to a foreign host; a `starts-with` condition with an empty prefix on `key`, `acl` or `success_action_redirect`; a missing `content-length-range`; a far-future `expiration`; a `bucket` condition that does not match the request bucket.

### 3.4 SelectObjectContent

- Request: `POST /{b}/{k}?select&select-type=2`, XML `SelectObjectContentRequest` (section 1.2). `Expression` is SQL up to 256 KB; input/output records up to 1 MB [SEL].
- Response: HTTP 200 with a binary event stream (events `Records`, `Stats`, `Progress`, `Cont`, `End` [SELAPI]); catalog `response_streaming: true`. Errors can arrive as an event after the 200 status line. The response is not XML and cannot be buffered.
- Availability: "Amazon S3 Select is no longer available to new customers" [ERR]. Ceph: disabled by default [CEPH-OPT]. MinIO: implemented. StorageGRID lists it as supported [SG-O].
- Inspection: operation allow/deny per bucket, expression length, `ScanRange`. SQL content analysis is out of scope for a body validator.

### 3.5 WriteGetObjectResponse

- `POST /WriteGetObjectResponse`, service-level path, blob body, unsigned payload (`auth: v4-unsigned-body` in the catalog). Routing data is in headers `x-amz-request-route` and `x-amz-request-token`, plus `x-amz-fwd-*` response headers [WGOR].
- It is the S3 Object Lambda callback, addressed to an Object Lambda host. No on-prem implementation known (UNVERIFIED).
- Firewall stance: default deny. The path collides with an object key named `WriteGetObjectResponse` only in path-style addressing of a bucket-less request.

### 3.6 RestoreObject

- `POST /{b}/{k}?restore`, XML `RestoreRequest`, body optional in the model, checksum optional.
- Plain restore: `Days`, `GlacierJobParameters/Tier*` or `Tier`.
- Select-type restore (`Type` = `SELECT`): `Days` must not be given; `SelectParameters` plus `OutputLocation/S3` with `BucketName*`, `Prefix*`, `Encryption` (`EncryptionType*`, `KMSKeyId`, `KMSContext`), `CannedACL`, `AccessControlList`, `Tagging`, `UserMetadata`, `StorageClass` [RESTORE].
- Inspection: `OutputLocation/S3/BucketName` (writes results to another bucket), `CannedACL` and grants (public exposure of output), `Encryption/KMSKeyId` (foreign key).
- On-prem: meaningful only where a cold tier exists. Support: UNVERIFIED.

### 3.7 STS / IAM / SNS / Admin APIs sharing the S3 endpoint

| Store | Surface on the S3 listener | Body | Source |
|---|---|---|---|
| MinIO STS | `POST /` with `Content-Type: application/x-www-form-urlencoded*` and no query string (AssumeRole additionally requires a SigV4 `Authorization` header). Also query-string forms `POST /?Action=AssumeRoleWith…&Version=2011-06-15`. | Form fields `Action` (`AssumeRole`, `AssumeRoleWithWebIdentity`, `AssumeRoleWithClientGrants`, `AssumeRoleWithLDAPIdentity`, `AssumeRoleWithCertificate`, `AssumeRoleWithCustomToken`), `Version=2011-06-15`, `DurationSeconds`, `Policy` (session policy ≤ 2,048 chars), `WebIdentityToken`, `LDAPUsername`, `LDAPPassword`. Body limit 10 MiB. Credentials can travel in the body or the query string. | [MINIO-STS] |
| MinIO admin and others | Reserved path prefix `/minio/` (admin `/minio/admin/…`, health, metrics, KMS, console API). `minio` is a reserved bucket name. | JSON or binary; some admin payloads are encrypted client-side (UNVERIFIED), so not inspectable. | [MINIO-GH] |
| Ceph RGW | Default `rgw_enable_apis`: `s3, s3control, s3website, swift, swift_auth, admin, sts, iam, notifications, s3vectors`. Admin ops under `/admin/` (`rgw_admin_entry`). | STS, IAM and SNS-compatible topic APIs are `POST /` with a form-encoded `Action=…` body. | [CEPH-OPT] |
| Ceph RGW topics | `Action=CreateTopic&Name=…&push-endpoint=<URL>…` | `push-endpoint` is an arbitrary HTTP/AMQP/Kafka URL: the notification exfiltration and SSRF destination on Ceph lives in this form body, not in PutBucketNotification XML (which only references the topic ARN). | [CEPH-PS] |
| StorageGRID | Tenant/Grid Management API is separate from the S3 endpoint; S3 endpoint adds custom bucket subresources. | See 1.3. | [SG-C] |
| Dell ECS | UNVERIFIED. | – | – |

Firewall implication: `POST /` (service level) is multiplexed between POST Object in virtual-host style (multipart), STS/IAM/SNS (form-encoded) and nothing else. The form-encoded body must be parsed (duplicate parameter names, `Action` case, parameters split between query and body) or the whole surface denied.

---

## 4. Security-relevant body content to inspect

Published research referenced below:
- **Halcyon, "Codefinger" (13 Jan 2025).** Compromised keys with `s3:GetObject` + `s3:PutObject` re-encrypt objects with SSE-C (`x-amz-server-side-encryption-customer-algorithm` header, attacker-held AES-256 key), then "files are marked for deletion within seven days using the S3 Object Lifecycle Management API" [HALCYON].
- **Rhino Security Labs, "S3 Ransomware Part 1/2".** Objects are replaced with copies encrypted under an attacker-controlled cross-account KMS key, then key access is withdrawn [RHINO1][RHINO2].
- **MITRE ATT&CK T1485.001, Lifecycle-Triggered Deletion.** `PutBucketLifecycle` with a one-day expiration to destroy data or logs [MITRE].
- **AWS response.** Since April 2026 SSE-C is disabled by default on new general purpose buckets; it is re-enabled or blocked through `PutBucketEncryption` `BlockedEncryptionTypes` [SSEC-FAQ][SSEC-BLOCK].
- Further technique surveys: Trend Micro S3 ransomware variants (2025) [TREND]; Elastic detection rule for external KMS keys [ELASTIC].

SSE-C itself is carried in headers (and POST form fields), not in an XML body; it is listed here only where a body enables it.

| # | Body / element path | What to inspect or constrain | Threat |
|---|---|---|---|
| 1 | PutBucketAcl, PutObjectAcl: `AccessControlList/Grant/Grantee[@xsi:type='Group']/URI` | `http://acs.amazonaws.com/groups/global/AllUsers`, `…/global/AuthenticatedUsers`; `…/s3/LogDelivery` only where expected [ACL]. Also `Permission` in `WRITE`, `WRITE_ACP`, `FULL_CONTROL` to non-owners; `Grantee/ID` and `EmailAddress` against an allowlist; `Owner/ID` change. | Public read/write; ACL takeover. |
| 2 | PutBucketPolicy JSON | Section 3.1 patterns. | Public or cross-account access; lock-out. |
| 3 | PutPublicAccessBlock: `BlockPublicAcls`, `IgnorePublicAcls`, `BlockPublicPolicy`, `RestrictPublicBuckets` | Any value other than `true`, or an element missing (all four are optional in the model; absent = false). Also the body-less `DeletePublicAccessBlock`. | Removal of the public-access guard. |
| 4 | PutBucketReplication: `Rule/Destination/Bucket`, `Destination/Account`, `AccessControlTranslation/Owner`, `EncryptionConfiguration/ReplicaKmsKeyID`, `Role`, `DeleteMarkerReplication/Status`, `ExistingObjectReplication/Status` | Destination bucket ARN and account against an allowlist; ownership translation to the destination; replica KMS key. On StorageGRID the destination is an endpoint URN [SG]. | Continuous exfiltration to an attacker bucket. |
| 5 | PutBucketLogging: `LoggingEnabled/TargetBucket`, `TargetPrefix`, `TargetGrants` | Target bucket allowlist; an empty `BucketLoggingStatus` (disables logging); public `TargetGrants`. | Audit evasion; log redirection. |
| 6 | PutBucketNotificationConfiguration: `TopicConfiguration/Topic`, `QueueConfiguration/Queue`, `CloudFunctionConfiguration/CloudFunction`, `EventBridgeConfiguration`, `Event` | ARN account/region allowlist; an empty `NotificationConfiguration` (removes detections); header `x-amz-skip-destination-validation`. MinIO: only `arn:minio:sqs:…` targets defined server-side [MINIO-EV]. Ceph: the URL is in `CreateTopic` (3.7). | Event exfiltration; disabling security automation. |
| 7 | PutBucketLifecycleConfiguration: `Rule/Status`, `Filter` (empty or absent = whole bucket), `Expiration/Days` or `Date`, `ExpiredObjectDeleteMarker`, `NoncurrentVersionExpiration/NoncurrentDays`, `NewerNoncurrentVersions`, `AbortIncompleteMultipartUpload/DaysAfterInitiation` | Minimum allowed `Days` / `NoncurrentDays`; `Date` in the past or near future; whole-bucket scope; combination of current-version expiry with short non-current expiry (defeats versioning). | Wiper / ransom timer [HALCYON][MITRE]. |
| 8 | DeleteObjects: `Quiet`, `Object` count, `Object/Key`, `Object/VersionId` | Key count per request and per client rate; keys under protected prefixes; `VersionId` present (permanent version deletion rather than delete marker); `Quiet=true` suppresses per-key results in the response; headers `x-amz-bypass-governance-retention`, `x-amz-mfa`. | Mass deletion. |
| 9 | PutBucketWebsite: `RedirectAllRequestsTo/HostName`, `Protocol`; `RoutingRules/RoutingRule/Redirect/HostName`, `ReplaceKeyPrefixWith`, `ReplaceKeyWith`, `HttpRedirectCode` | Redirect host allowlist; `Protocol` = `http` downgrade. | Open redirect; phishing under the bucket's hostname. |
| 10 | PutBucketCors: `CORSRule/AllowedOrigin`, `AllowedMethod`, `AllowedHeader`, `ExposeHeader`, `MaxAgeSeconds` | `AllowedOrigin` = `*` (or wildcard patterns) combined with `PUT`/`POST`/`DELETE`; CR, LF or other control characters in any value (see CVE-2020-10753 / CVE-2021-3524 in 5.3). | Cross-origin data access; response-header injection. |
| 11 | PutBucketEncryption: `Rule/ApplyServerSideEncryptionByDefault/SSEAlgorithm`, `KMSMasterKeyID`, `BucketKeyEnabled`, `BlockedEncryptionTypes/EncryptionType` | `KMSMasterKeyID` account allowlist (a key alias resolves in the requester's account [ENC]); `BlockedEncryptionTypes` no longer containing `SSE-C` (re-enables SSE-C) [SSEC-BLOCK]; downgrade from KMS to `AES256`. Also body-less `DeleteBucketEncryption`. | KMS ransomware [RHINO1]; SSE-C ransomware enablement [HALCYON]. |
| 12 | UpdateObjectEncryption: `SSE-KMS/KMSKeyArn` | Key ARN account allowlist. AWS documents that the key must be owned by the bucket's account [UOE]; on-prem behaviour UNVERIFIED. | In-place re-encryption under another key. |
| 13 | PutObjectLockConfiguration: `ObjectLockEnabled`, `Rule/DefaultRetention/Mode`, `Days`, `Years` | Removal of `Rule`; `COMPLIANCE` → `GOVERNANCE`; shorter period; or the reverse abuse — very long `COMPLIANCE` retention on attacker-written data. | Weakening immutability; storage-cost or lock-in abuse. |
| 14 | PutObjectRetention: `Mode`, `RetainUntilDate`; PutObjectLegalHold: `Status` | Earlier `RetainUntilDate`; mode downgrade; `Status=OFF`; header `x-amz-bypass-governance-retention`. | Preparing deletion of protected versions. |
| 15 | PutBucketVersioning: `Status`, `MfaDelete` | `Status=Suspended`; `MfaDelete=Disabled`; header `x-amz-mfa`. Only the bucket owner may enable MFA delete [VER]. | Makes deletes and overwrites unrecoverable. |
| 16 | PutBucketOwnershipControls: `Rule/ObjectOwnership` | Change from `BucketOwnerEnforced` to `ObjectWriter` / `BucketOwnerPreferred`. | Re-enables ACLs. |
| 17 | PutBucketInventoryConfiguration: `Destination/S3BucketDestination/Bucket`, `AccountId`, `OptionalFields`; PutBucketAnalyticsConfiguration: `StorageClassAnalysis/DataExport/Destination/S3BucketDestination/Bucket`, `BucketAccountId` | Destination bucket and account allowlist. | Metadata (full key listing) exfiltration. |
| 18 | RestoreObject: `OutputLocation/S3/*` | Section 3.6. | Data copy to a foreign or public location. |
| 19 | CreateBucket: `LocationConstraint`, `Location`, `Bucket`, `Tags`; headers for ACL and object lock | Region/placement allowlist. | Policy bypass by placement. |
| 20 | PutBucketTagging / PutObjectTagging: `TagSet/Tag` | Protected tag keys (ABAC conditions, lifecycle tag filters, StorageGRID `NTAP-SG-ILM-BUCKET-TAG` [SG]); duplicate keys; `aws:` prefix. PutBucketAbac `Status`. | Changing which policy or lifecycle rule applies. |
| 21 | PutBucketRequestPayment: `Payer`; PutBucketAccelerateConfiguration; PutBucketDefaultStorageClass; metadata-table configurations (`EncryptionConfiguration/KmsKeyArn`, `Role`, `ConfigurationState`) | Low risk; allow/deny per operation. KMS key and role ARNs as in row 11. | Cost; metadata export. |
| 22 | CompleteMultipartUpload: `Part/PartNumber`, `ETag` | Count ≤ 10,000, ascending order, numbers 1–10,000. No security content. | DoS only. |

---

## 5. XML parsing hazards

### 5.1 Backend parsers

| Backend | Parser | Relevant properties |
|---|---|---|
| MinIO | Go `encoding/xml` via `xmlDecoder()` | `CharsetReader` is a no-op: "Ignore any encoding set in the XML body" [MINIO-U]. Reads the first root element only. Unknown elements ignored. No DTD processing; undefined entity references are syntax errors in strict mode (Go stdlib semantics, not re-tested). |
| Ceph RGW | libexpat via `RGWXMLParser` | `XML_ParserCreate(nullptr)`; only start/end/character-data handlers are installed [CEPH-XML]. No external-entity handler, so external entities are not fetched. Internal DTD entities are expanded by expat by default (UNVERIFIED for RGW's build). Lookup by element name returns the first match (`find(name).get_next()`) [CEPH-XMLH]. |
| AWS S3 | undisclosed | Documented only as `MalformedXML`: "not well formed or did not validate against our published schema" [ERR]. All AWS cells below are UNVERIFIED unless a source is given. |
| StorageGRID, ECS | undisclosed | UNVERIFIED. |

### 5.2 Hazard matrix and parser differentials

| Hazard | MinIO (Go) | Ceph RGW (expat) | Firewall handling |
|---|---|---|---|
| `<!DOCTYPE>` / internal entities | Directive skipped; custom `&ent;` fails to parse | Internal entities expanded (UNVERIFIED) | Reject any `<!DOCTYPE`, `<!ENTITY`, and any entity reference other than the five predefined ones and numeric character references. No S3 body needs a DTD. |
| External entities (XXE) | Not supported | Not fetched (no handler installed) | Same rule; also ensure the firewall's own parser never resolves external entities. |
| Entity expansion (billion laughs) | Not applicable | Depends on libexpat version: amplification limits exist from 2.4.0 (CVE-2013-0340); recursion stack overflow CVE-2024-8176 fixed in 2.7.0 (both from prior knowledge, not re-fetched: UNVERIFIED) | Covered by the DOCTYPE ban. |
| Oversized body | Mostly bounded only by `Content-Length`; lifecycle unbounded [MINIO-LC] | 1 MiB default for most [CEPH-OPT] | Per-operation byte cap (section 1), enforced before buffering completes; reject chunked/unknown-length config bodies beyond the cap. |
| Deep nesting | Go stack exhaustion CVE-2022-30633 fixed in Go 1.17.12 / 1.18.4 [GO-CVE] | expat recursion is bounded by input size | Max depth 8 (catalog maximum); suggest limit 10. |
| Huge element counts | Allocates per element | Allocates per element | Per-operation count limits: 1,000 keys, 10,000 parts, 1,000 rules, 100 CORS rules, 100 grants, 50 routing rules, 50/10 tags. |
| Duplicate singleton elements (e.g. two `<Status>`, two `<Quiet>`) | Last value wins (Go stdlib semantics, UNVERIFIED by test) | First value wins [CEPH-XMLH] | Reject duplicates of any element the schema does not mark as a list. |
| Unknown elements | Ignored | Ignored (lookup by name) | AWS likely rejects (UNVERIFIED). Default: reject unknown elements; allow a per-backend extension list. |
| Namespace prefixes | Local name matched in any namespace | Prefixed name is a different, unknown element | Reject prefixes (section 2). |
| Element name case | Case-sensitive | Case-sensitive | Exact-case match against the schema. |
| Encoding declaration, BOM, UTF-16 | Declaration ignored; bytes always read as UTF-8 [MINIO-U] | Declaration and BOM honoured (expat supports UTF-8, UTF-16, ISO-8859-1, US-ASCII) | Require UTF-8. Reject an encoding declaration other than `UTF-8`, any UTF-16/32 BOM, NUL bytes and invalid UTF-8. A byte-pattern match (iRule `contains`) on a UTF-16 body sees nothing. |
| Comments, CDATA, processing instructions inside values | Text concatenated around them (`All<!-- -->Users` = `AllUsers`) | Same | Either reject comments/CDATA/PIs inside the root, or inspect only parser-normalised text. Never pattern-match raw bytes. |
| Numeric character references (`&#x41;llUsers`) | Decoded | Decoded | Compare decoded values. References to characters illegal in XML 1.0 (below 0x20 except tab, LF, CR) are rejected by conforming parsers; AWS behaviour UNVERIFIED. |
| Keys with characters not representable in XML 1.0 | Cannot be named in DeleteObjects XML | Same | Such keys can only be deleted singly (`DELETE /{b}/{k}`). The catalog shows no `EncodingType` on the DeleteObjects request; `encoding-type=url` applies to list responses and the DeleteObjects response only [LIST]. |
| Whitespace and line endings | String values keep surrounding whitespace | String trimming UNVERIFIED | CR and CRLF in text are normalised to LF by any XML parser; a literal CR in a key must be sent as `&#13;` [KEY]. Treat leading/trailing whitespace in enum and boolean values as invalid; treat whitespace in `Key` as significant. |
| Trailing content after the root, or a second root | Ignored (decoder stops after first element; no trailing-data check seen in `xmlDecoder`) | Parse error | Require exactly one root element followed only by whitespace. |
| Wrong root element for the route | Per-struct; UNVERIFIED | UNVERIFIED | Root must equal the catalog root for the operation. |
| Attributes | Unknown attributes ignored | Stored, unused | Allow only `xmlns`, `xmlns:xsi` and `xsi:type` (on `Grantee`). |
| Empty body where one is required | `MissingRequestBodyError` / `MalformedXML` | varies | AWS: `MissingRequestBodyError` 400 "You sent an empty XML document as a request" [ERR]. |
| `Content-Type` mismatch | Not checked | Not checked | Do not use `Content-Type` to decide whether to parse. |
| Body on body-less operations (GET/HEAD/DELETE, CopyObject) | UNVERIFIED | UNVERIFIED | Reject or strip-by-block; AWS has `UnexpectedContent` 400 [ERR]. Request-smuggling aspect belongs to the HTTP topic. |

### 5.3 Known CVEs in S3-compatible servers related to body parsing

| CVE | Product | Summary | Relevance |
|---|---|---|---|
| CVE-2020-12059 | Ceph RGW | Crafted XML payload on a POST request crashes RGW (DoS); fixed in 13.2.10 [CEPH-CVE][RH-12059] | Malformed XML reaching the backend is a DoS vector. |
| CVE-2020-10753 | Ceph RGW | HTTP header injection via CORS configuration [CEPH-CVE] | Newline in a PutBucketCors value becomes a response-header injection. |
| CVE-2021-3524 | Ceph RGW | Incomplete fix of the above: `\r` in the CORS `ExposeHeader` tag still injected headers [CEPH-3524] | Reject control characters in every CORS string. |
| CVE-2023-28434 | MinIO | Crafted requests bypass metadata bucket-name checking and write to any bucket while processing `PostPolicyBucket`; fixed RELEASE.2023-03-20; in CISA KEV [NVD-28434] | POST Object form handling; block reserved bucket names (`minio`, `.minio.sys`). |
| CVE-2023-28432 | MinIO | Information disclosure of environment variables via a cluster bootstrap endpoint under `/minio/` (prior knowledge, not re-fetched: UNVERIFIED) | Block `/minio/*` from untrusted clients. |
| CVE-2022-30633, CVE-2022-28131 | Go `encoding/xml` (MinIO's parser) | Stack exhaustion on deeply nested XML; fixed Go 1.17.12 / 1.18.4 [GO-CVE] (28131 not re-fetched) | Depth limit at the firewall. |

No XXE CVE was found for MinIO or Ceph RGW in this session. Dell ECS and StorageGRID: not searched exhaustively (UNVERIFIED).

---

## 6. Response bodies and block responses

### 6.1 Responses that may need inspection

| Response | Format | Note |
|---|---|---|
| ListObjects / ListObjectsV2 / ListObjectVersions / ListMultipartUploads | XML | Keys can contain characters XML 1.0 cannot carry; clients request `encoding-type=url`, and then keys, prefixes and delimiters in the response are percent-encoded [LIST]. A response filter (e.g. hiding prefixes) must decode per the echoed `EncodingType`. |
| DeleteObjects result | XML `DeleteResult` with `Deleted` / `Error` entries; empty of successes in Quiet mode | HTTP 200 even when individual keys failed. |
| CompleteMultipartUpload | XML; HTTP 200 may contain an `<Error>` body | "A 200 OK response can contain either a success or an error" [CMU]. Status code alone is not the outcome. |
| SelectObjectContent | Binary event stream | Not XML; errors in-stream. |
| GetBucketPolicy | JSON | Needed for stateful policy comparison. |
| Error responses | XML `<Error>` | Format below. |

### 6.2 Error format for firewall-generated blocks

AWS REST error format [ERR]:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Error>
  <Code>AccessDenied</Code>
  <Message>Access Denied</Message>
  <Resource>/mybucket/myfoto.jpg</Resource>
  <RequestId>4442587FB7D0A2F9</RequestId>
</Error>
```

- Response headers: `Content-Type: application/xml`, an appropriate 3xx/4xx/5xx status [ERR]. AWS also sends `x-amz-request-id` and `x-amz-id-2`; SDKs surface these in exceptions (header requirement for SDK parsing: UNVERIFIED, recommended anyway).
- MinIO adds `HostId`, `BucketName`, `Key`, `Region` elements [MINIO-ERR]; clients tolerate extra elements.
- HEAD responses must carry no body; SDKs derive the error from the status code.
- Send `Content-Length`, and `Connection: close` if the request body was not fully read.
- The root element is `Error` with no namespace.

Codes to emit (all from [ERR]):

| Situation | Code | HTTP | AWS message text |
|---|---|---|---|
| Policy block (content not permitted) | `AccessDenied` | 403 | Access Denied |
| Operation not allowed on this resource | `MethodNotAllowed` | 405 | The specified method is not allowed against this resource. |
| Structurally invalid or disallowed XML | `MalformedXML` | 400 | The XML that you provided was not well formed or did not validate against our published schema. |
| Body over the cap (config) | `MaxMessageLengthExceeded` | 400 | Your request was too large. |
| Object over size policy | `EntityTooLarge` | 400 | Your proposed upload exceeds the maximum allowed object size. |
| Missing required body | `MissingRequestBodyError` | 400 | You sent an empty XML document as a request. |
| Missing `Content-Length` | `MissingContentLength` | 411 | You must provide the Content-Length HTTP header. |
| Missing/invalid/mismatching checksum | `InvalidDigest` / `BadDigest` | 400 | The Content-MD5 or checksum value that you specified is not valid / did not match what the server received. |
| Body on a body-less operation | `UnexpectedContent` | 400 | This request contains unsupported content. |
| Generic invalid request | `InvalidRequest` | 400 | (reason-specific) |
| Invalid bucket policy | `MalformedPolicy` | 400 | (reason-specific) |
| Bad POST form | `MalformedPOSTRequest` 400; `MaxPostPreDataLengthExceededError` 400; `IncorrectNumberOfFilesInPostRequest` 400; `RequestIsNotMultiPartContent` 412; `InvalidPolicyDocument` 400 | – | – |
| Feature disabled by policy | `NotImplemented` | 501 | A header that you provided implies functionality that is not implemented. |

MinIO uses a missing-checksum code `MissingContentMD5` that is not in the AWS list above [MINIO-BH].

### 6.3 What SDKs retry

Per the AWS SDK reference [RETRY] (standard mode, default 3 attempts):

| Class | Retried? | Members |
|---|---|---|
| Transient | yes | Error codes `RequestTimeout`, `RequestTimeoutException`, `InternalError`, `IDPCommunicationError`; I/O failures (connection reset, DNS failure, socket timeout); any HTTP 500, 502, 503, 504 without a recognised code |
| Throttling | yes, longer backoff | `Throttling`, `ThrottlingException`, `ThrottledException`, `RequestThrottledException`, `TooManyRequestsException`, `ProvisionedThroughputExceededException`, `TransactionInProgressException`, `LimitExceededException`, `PriorRequestNotComplete`, `RequestThrottled`, `EC2ThrottledException`, `RequestLimitExceeded`, `SlowDown`, `BandwidthLimitExceeded` |
| Everything else | no | e.g. 400 `MalformedXML`, 403 `AccessDenied`, 405 `MethodNotAllowed` |

Consequences for a block response:
- Classification is by error code first, then status. A 400 carrying `RequestTimeout` is retried; a 403 `AccessDenied` is not.
- A TCP reset or a silent drop is an I/O failure and is retried. Blocking by RST multiplies attack traffic and delays the client's failure. Always answer with a complete HTTP error.
- Never block with 5xx: `NotImplemented` 501 is not in the retried status list, but 500/502/503/504 are.
- Legacy retry modes differ per SDK [RETRY]; third-party clients (rclone, s3cmd, MinIO SDKs) not checked: UNVERIFIED.

---

## 7. Feasibility: buffer vs stream

| Class | Operations | Size | Handling |
|---|---|---|---|
| Tiny fixed configs | versioning, public access block, accelerate, request payment, legal hold, retention, object lock, ownership controls, ABAC, default storage class, metadata-table updates, UpdateObjectEncryption | < 4 KB | Buffer fully, validate, forward. |
| Bounded configs | policy (20 KB), CORS (64 KB), website (128 KB), ACLs, tagging, encryption, logging, notification, inventory/analytics/metrics/tiering, CreateBucket, RestoreObject, SelectObjectContent request (≤ ~300 KB) | ≤ 300 KB | Buffer fully. |
| Large lists | lifecycle and replication (1,000 rules), DeleteObjects (1,000 keys), CompleteMultipartUpload (10,000 parts) | up to 1–4 MB | Buffer with per-operation cap; the largest bodies in the validated set. Sizing of concurrent buffers is a capacity question for the design phase. |
| POST Object | multipart form | pre-file part ≤ 20 KB (AWS); file part up to object size | Buffer and validate only the parts before `file`; stream the file part. Requires knowing where the file part starts without buffering it. |
| Form-encoded STS/IAM/SNS | `POST /` | small (MinIO allows 10 MiB) | Buffer with a small cap (e.g. 64 KB) or deny. |
| Object data | PutObject, UploadPart, WriteGetObjectResponse | up to 5 GB per request | Stream; no content validation. Size policy via `Content-Length` / `x-amz-decoded-content-length`. |
| PutObjectAnnotation | blob | ≤ 1 MiB | Could be buffered; content opaque. |
| Responses | GetObject, Select event stream | unbounded | Stream. List and error XML could be buffered if response filtering is required. |

Every body that carries security-relevant structure (section 4) is in a buffer-able class. The only structured content that sits in front of an unbounded stream is the POST Object form.

---

## 8. Firewall requirements derived

1. Identify the operation from method + path level + query markers (catalog `query_markers`) and select the body parser from that, never from `Content-Type`.
2. For each XML-body operation, the root element must equal the catalog root; otherwise respond `MalformedXML` 400.
3. Enforce a per-operation maximum body size (section 1 "Suggested cap", configurable); over the cap respond `MaxMessageLengthExceeded` 400 without forwarding any bytes to the backend.
4. Config operations must carry `Content-Length`; reject otherwise with `MissingContentLength` 411. Refuse `aws-chunked` / `STREAMING-*` payload framing on config operations unless lab tests show a backend needs it.
5. Reject any XML body containing `<!DOCTYPE`, `<!ENTITY`, or an entity reference other than `&lt; &gt; &amp; &apos; &quot;` and numeric character references.
6. Accept only UTF-8: reject UTF-16/32 BOMs, NUL bytes, invalid UTF-8, and an XML encoding declaration other than `UTF-8` (case-insensitive).
7. Reject namespace prefixes on elements and any namespace declaration other than default `http://s3.amazonaws.com/doc/2006-03-01/` on the root and `xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"`; allow a missing default namespace.
8. Reject attributes other than `xmlns`, `xmlns:xsi`, and `xsi:type` on `Grantee`.
9. Reject element names not in the catalog schema for that operation (exact case), with a per-backend allowlist for vendor extensions.
10. Reject repeated occurrences of any element the schema does not define as a list.
11. Require exactly one root element; reject non-whitespace content after it.
12. Enforce element depth ≤ 10 and per-operation counts: DeleteObjects `Object` 1–1,000; CompleteMultipartUpload `Part` 1–10,000 with ascending `PartNumber` in 1–10,000; lifecycle and replication `Rule` ≤ 1,000; `CORSRule` ≤ 100; `Grant` ≤ 100; `RoutingRule` ≤ 50; bucket `Tag` ≤ 50; object `Tag` ≤ 10.
13. Enforce required children and enum values from the catalog (e.g. `Status` in `Enabled|Suspended`), with no surrounding whitespace in enum, boolean and integer values.
14. Evaluate policy rules only on parser-decoded text (character references resolved, comments/CDATA removed), or reject comments, CDATA and processing instructions outright; never match on raw bytes.
15. Enforce string limits: object key ≤ 1,024 bytes; tag key ≤ 128 and value ≤ 256 characters; lifecycle rule ID ≤ 255; metrics ID ≤ 64; reject CR, LF and other control characters in all CORS, website, logging and notification string values.
16. For operations with `requestChecksumRequired: true`, require `Content-MD5` or an `x-amz-checksum-*` header (configurable per backend, since Ceph does not require it for lifecycle); optionally verify it against the buffered body and respond `BadDigest` 400 on mismatch.
17. Never modify a request body; outcomes are forward-unchanged or block.
18. ACL bodies: block grants whose `Grantee/URI` is `…/global/AllUsers` or `…/global/AuthenticatedUsers` (configurable), and grantee IDs outside an allowlist.
19. Bucket policy: parse as strict JSON (reject duplicate keys, wrong-case keys, trailing data, size > 20,480 bytes); block `Allow` statements with wildcard principal lacking an allowlisted fixed-value condition, `NotPrincipal` with `Allow`, and principals outside an account allowlist (all configurable).
20. PutPublicAccessBlock: block unless all four settings are present and `true` (configurable); provide a matching control for `DeletePublicAccessBlock`.
21. Replication, inventory, analytics, logging, notification and RestoreObject output: validate every destination bucket, account ID and ARN against per-tenant allowlists.
22. Lifecycle: block enabled rules whose `Expiration/Days` or `NoncurrentVersionExpiration/NoncurrentDays` is below a configured minimum, whose `Expiration/Date` is earlier than now + minimum, or that apply to the whole bucket (configurable).
23. Encryption: validate `KMSMasterKeyID`, `ReplicaKmsKeyID`, `KMSKeyArn`, `KeyId` against a key/account allowlist; block a PutBucketEncryption that omits `SSE-C` from `BlockedEncryptionTypes` where SSE-C is prohibited.
24. Versioning, object lock, retention, legal hold, ownership controls: provide per-operation rules that can block `Status=Suspended`, `MfaDelete=Disabled`, `LegalHold Status=OFF`, retention shortening or mode downgrade, and `ObjectOwnership` other than `BucketOwnerEnforced`.
25. DeleteObjects: enforce a configurable maximum key count per request below 1,000, protected key prefixes, a rule for entries carrying `VersionId`, and logging of the key list (or its count and prefix summary) regardless of `Quiet`.
26. Website and CORS: validate redirect `HostName` values against an allowlist; block `AllowedOrigin` `*` combined with state-changing methods (configurable).
27. POST Object: parse multipart fields up to the `file` part with a 20 KB cap on pre-file data; require `key` before `file`; reject any part after `file`; reject more than one file part; decode and validate `policy` (base64 → strict JSON) when rules reference it; apply the same ACL/SSE-C/redirect rules to form fields as to headers; stream the file part.
28. `POST /` with `application/x-www-form-urlencoded` (STS/IAM/SNS): deny by default; if enabled, parse the form with a small cap, reject duplicate parameters and parameters split between query and body, and allowlist `Action` values; inspect Ceph `CreateTopic` `push-endpoint` against a URL allowlist.
29. Deny vendor management paths on the S3 listener by default: MinIO `/minio/*`, Ceph `/admin/*` and Swift entry points, `POST /WriteGetObjectResponse`; reject reserved bucket names (`minio`, `.minio.sys`).
30. Reject request bodies on operations the catalog defines without one (configurable strictness), responding `UnexpectedContent` 400.
31. Block responses must be complete HTTP responses: status 4xx (never 500/502/503/504, never a TCP reset), `Content-Type: application/xml`, `Content-Length`, body `<Error><Code/><Message/><Resource/><RequestId/></Error>` with a firewall-generated request ID also sent as `x-amz-request-id`; no body for HEAD.
32. Block responses must not use any error code in the SDK retry lists (section 6.3).
33. Treat a 200 response to CompleteMultipartUpload (and DeleteObjects) as possibly containing errors; outcome logging must not rely on status alone.
34. Every rule in 18–26 must be switchable per bucket/tenant between block, log-only and off, and each block must log operation, bucket, key, rule ID and the offending element path.
35. Provide a parser-differential regression suite: each hazard row in section 5.2 as a test request, with expected firewall verdict and recorded behaviour of every supported backend version.

---

## 9. Sources

AWS (fetched 2026-12-09):
- [ERR] https://docs.aws.amazon.com/AmazonS3/latest/developerguide/ErrorResponses.html
- [RETRY] https://docs.aws.amazon.com/sdkref/latest/guide/feature-retry-behavior.html
- [GR] https://docs.aws.amazon.com/general/latest/gr/s3.html (service quotas table)
- [POL] https://docs.aws.amazon.com/AmazonS3/latest/userguide/add-bucket-policy.html
- [ACL] https://docs.aws.amazon.com/AmazonS3/latest/userguide/acl-overview.html
- [PAB] https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html
- [KEY] https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-keys.html
- [TAG] https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-tagging.html and https://docs.aws.amazon.com/AmazonS3/latest/userguide/CostAllocTagging.html
- [LC] https://docs.aws.amazon.com/AmazonS3/latest/userguide/intro-lifecycle-rules.html and https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutBucketLifecycleConfiguration.html
- [CORS] https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutBucketCors.html
- [WEB] https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutBucketWebsite.html
- [REP] https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutBucketReplication.html
- [DEL] https://docs.aws.amazon.com/AmazonS3/latest/API/API_DeleteObjects.html
- [CMU] https://docs.aws.amazon.com/AmazonS3/latest/API/API_CompleteMultipartUpload.html
- [MPU] https://docs.aws.amazon.com/AmazonS3/latest/userguide/qfacts.html
- [SEL] https://docs.aws.amazon.com/AmazonS3/latest/userguide/selecting-content-from-objects.html
- [SELAPI] https://docs.aws.amazon.com/AmazonS3/latest/API/API_SelectObjectContent.html
- [RESTORE] https://docs.aws.amazon.com/AmazonS3/latest/API/API_RestoreObject.html
- [WGOR] https://docs.aws.amazon.com/AmazonS3/latest/API/API_WriteGetObjectResponse.html
- [ANN] https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObjectAnnotation.html
- [UOE] https://docs.aws.amazon.com/AmazonS3/latest/API/API_UpdateObjectEncryption.html
- [ENC] https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutBucketEncryption.html
- [VER] https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutBucketVersioning.html
- [LIST] https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListObjectsV2.html
- [POST] https://docs.aws.amazon.com/AmazonS3/latest/developerguide/RESTObjectPOST.html
- [POST-F4] https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-HTTPPOSTForms.html
- [POST-F2] https://docs.aws.amazon.com/AmazonS3/latest/developerguide/HTTPPOSTForms.html
- [POST-P] https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-HTTPPOSTConstructPolicy.html
- [SSEC-FAQ] https://docs.aws.amazon.com/AmazonS3/latest/userguide/default-s3-c-encryption-setting-faq.html
- [SSEC-BLOCK] https://docs.aws.amazon.com/AmazonS3/latest/userguide/blocking-unblocking-s3-c-encryption-gpb.html

Note: the POST Object, POST policy and error-code reference pages now live under `/AmazonS3/latest/developerguide/`; the older `/API/…` URLs redirect to the API welcome page.

Threat research:
- [HALCYON] https://www.halcyon.ai/blog/abusing-aws-native-services-ransomware-encrypting-s3-buckets-with-sse-c
- [RHINO1] https://rhinosecuritylabs.com/aws/s3-ransomware-part-1-attack-vector/
- [RHINO2] https://rhinosecuritylabs.com/penetration-testing/s3-ransomware-part-2-prevention-and-defense/
- [MITRE] https://attack.mitre.org/techniques/T1485/001/
- [TREND] https://www.trendmicro.com/en_us/research/25/k/s3-ransomware.html (located by search, not read)
- [ELASTIC] https://www.elastic.co/guide/en/security/current/aws-s3-object-encryption-using-external-kms-key.html (located by search, not read)

On-prem source and docs (read 2026-12-09, branch heads):
- [MINIO-BH] https://github.com/minio/minio/blob/master/cmd/bucket-handlers.go (DeleteObjects limits, POST form handling)
- [MINIO-U] https://github.com/minio/minio/blob/master/cmd/utils.go (`xmlDecoder`, size constants)
- [MINIO-POL] https://github.com/minio/minio/blob/master/cmd/bucket-policy-handlers.go
- [MINIO-LC] https://github.com/minio/minio/blob/master/cmd/bucket-lifecycle-handlers.go and `internal/bucket/lifecycle/lifecycle.go`
- [MINIO-ACL] https://github.com/minio/minio/blob/master/cmd/acl-handlers.go
- [MINIO-EV] https://github.com/minio/minio/blob/master/internal/event/arn.go and `internal/event/config.go`
- [MINIO-STS] https://github.com/minio/minio/blob/master/cmd/sts-handlers.go
- [MINIO-GH] https://github.com/minio/minio/blob/master/cmd/generic-handlers.go
- [MINIO-G] https://github.com/minio/minio/blob/master/cmd/globals.go
- [MINIO-PP] https://github.com/minio/minio/blob/master/cmd/postpolicyform.go
- [MINIO-ERR] https://github.com/minio/minio/blob/master/cmd/api-errors.go
- [CEPH-OPT] https://github.com/ceph/ceph/blob/main/src/common/options/rgw.yaml.in
- [CEPH-XML] https://github.com/ceph/ceph/blob/main/src/rgw/rgw_xml.cc
- [CEPH-XMLH] https://github.com/ceph/ceph/blob/main/src/rgw/rgw_xml.h
- [CEPH-OP] https://github.com/ceph/ceph/blob/main/src/rgw/rgw_op.cc
- [CEPH-PS] https://github.com/ceph/ceph/blob/main/src/rgw/rgw_rest_pubsub.cc
- [SG] https://docs.netapp.com/us-en/storagegrid/s3/operations-on-buckets.html
- [SG-O] https://docs.netapp.com/us-en/storagegrid/s3/operations-on-objects.html
- [SG-C] https://docs.netapp.com/us-en/storagegrid/s3/custom-operations-on-buckets.html

CVEs:
- [CEPH-CVE] https://docs.ceph.com/en/reef/security/cves/
- [CEPH-3524] https://docs.ceph.com/en/squid/security/CVE-2021-3524/
- [RH-12059] https://access.redhat.com/security/cve/CVE-2020-12059
- [NVD-28434] https://nvd.nist.gov/vuln/detail/CVE-2023-28434
- [GO-CVE] https://nvd.nist.gov/vuln/detail/CVE-2022-30633

## 10. Open questions (need lab tests or vendor input)

1. AWS behaviour for: missing/wrong/prefixed namespace, unknown elements, duplicate elements, DOCTYPE, UTF-16, trailing content, and the exact error and threshold for oversized config bodies.
2. Go `encoding/xml` and expat behaviours stated from library semantics (duplicate handling, entity handling, trailing content, string whitespace) need confirmation against the MinIO and Ceph versions actually deployed.
3. Dell ECS: everything (supported bodies, limits, parser, STS/IAM surface). StorageGRID: parser behaviour, policy size limit, custom subresource schemas.
4. Does any backend accept `aws-chunked` framing or `UNSIGNED-PAYLOAD` on XML config operations?
5. Which of the newer AWS operations in the catalog (annotations, ABAC, default storage class, metadata tables, UpdateObjectEncryption) exist on any on-prem store? Default-deny is assumed until shown otherwise.
6. MinIO upstream repository status and which MinIO build (community vs AIStor) the on-prem estate runs; source findings here are for `minio/minio` `master`.
7. Whether SDKs other than the AWS ones (rclone, s3cmd, MinIO SDKs, boto legacy mode) retry on 4xx block responses.
