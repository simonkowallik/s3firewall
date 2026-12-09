# 10 — Which S3 operations the open-source S3 servers implement (from router source)

Research date: 2026-12-09. Scope: for each of the 119 operations in `catalog/s3_operations.json`, does the server have a handler, a stub, or no route — and if no route, which operation the request lands on instead. Plus the S3-like operations the servers add that are not in the catalog. Machine-readable result: `catalog/backend_support.json`. This document does not repeat the feature matrix in `../firewall-tests/findings/06-dialects.md`.

**Evidence marking**

| Mark | Meaning |
|---|---|
| (no mark) | Read in the router/dispatch source at the cited commit in this session. Not lab-tested. |
| **UNVERIFIED** | Inferred (e.g. from a class name, a doc comment or an unread branch) or not checked at the cited release. Needs a lab test. |

"Source-read" means: the dispatch decision was traced in code. It does not prove the handler finishes successfully (permissions, body parsing and backend state still apply). Every fall-through below needs a lab test before it becomes a test case for the product.

**Status values in the JSON and matrix**

| Value | Meaning |
|---|---|
| `yes` | A route reaches a handler that does the operation. |
| `partial` | Handler exists but only part of the semantics, or only with a non-default config (noted per backend). |
| `stub` | Route exists, but it returns NotImplemented, MethodNotAllowed, a fixed "not configured" answer, or a fixed value. |
| `no` | No route for this operation. `fallthrough` in the JSON names what the request reaches instead. |

---

## 1. Method

1. Shallow clones (`git clone --depth 1`) under the session scratchpad. Nothing was built or run.
2. For each server, the dispatch code was read (router table, switch statements or handler chains). For servers whose release differs from the default branch, the dispatch file at the release tag was fetched and diffed.
3. Each catalog operation was put through the dispatch logic using its method, level (service, bucket or object) and query markers from `s3_operations.json`, plus its required query parameters. For MinIO this was done with a small script that parses `cmd/api-router.go` and applies first-match order. For the other servers it was done by hand from the dispatch code.
4. Where an operation has no route, the operation that catches the request was recorded. If that operation is in a different access class (from `access_classes.json`), the case is a **parser differential**: a firewall that classifies by the AWS operation and the backend that executes the request disagree.

| Backend | Commit / tag analysed | Dispatch source |
|---|---|---|
| MinIO (community, archived) | `RELEASE.2025-10-15T17-29-55Z` (9e49d5e). `cmd/api-router.go` is identical on archived master 7aac2a2 (2026-02-12) apart from one middleware line. | https://github.com/minio/minio/blob/RELEASE.2025-10-15T17-29-55Z/cmd/api-router.go , `cmd/routers.go`, `cmd/sts-handlers.go`, `cmd/dummy-handlers.go`, `cmd/acl-handlers.go` |
| Ceph RGW | main abacc73 (2026-12-09). Dispatch is identical in v21.2.0 (57d64ff). v20.2.5 (4e773c3) and v19.2.3 were diffed (differences in §2.2). | https://github.com/ceph/ceph/blob/main/src/rgw/rgw_rest_s3.cc (`RGWHandler_REST_*_S3::op_*`, `RGWRESTMgr_S3::get_handler`), `src/rgw/rgw_common.cc` (`RGWHTTPArgs::append`), `src/rgw/rgw_rest_s3.h` |
| SeaweedFS | master e9261c4 (2026-12-09). Handler/query sequence identical to release 4.57 (7ccf7ed). | https://github.com/seaweedfs/seaweedfs/blob/4.57/weed/s3api/s3api_server.go (`registerRouter`), `s3api_bucket_handlers.go`, `s3api_path_validation.go`, `s3api_subresource_ambiguity.go`, `s3api_tables.go` |
| Garage | v2.6.0 (08af0e1). `router.rs` is identical on main c2ee618. | https://git.deuxfleurs.fr/Deuxfleurs/garage/src/tag/v2.6.0/src/api/s3/router.rs , `src/api/s3/api_server.rs`, `src/api/common/router_macros.rs` |
| Zenko CloudServer | cloudserver 9.6.4 (34479b1) + Arsenal 8.6.8 (0ff723a) | https://github.com/scality/Arsenal/tree/8.6.8/lib/s3routes/routes , https://github.com/scality/cloudserver/blob/9.6.4/constants.js , `lib/utilities/validateQueryAndHeaders.js`, `lib/api/api.js`, `lib/utilities/internalHandlers.js` |
| Versity Gateway | main b62e585 (2026-12-08). Latest tag v1.12.0 not diffed (UNVERIFIED that it is equal). | https://github.com/versity/versitygw/blob/main/s3api/router.go , `s3api/middlewares/router-utilities.go`, `s3api/admin-router.go`, `embedgw/embedgw.go` |
| RustFS | main 827a4fd (2026-12-09), which routes through `rustfs/gateway` 9927168. The latest release 1.0.7 (8902bb8) instead uses s3s 5761ddf; its operation set is UNVERIFIED. | https://github.com/rustfs/rustfs/blob/main/rustfs/src/server/gateway_handlers/mod.rs , https://github.com/rustfs/gateway/blob/99271689c945141a48683028cd2a83f760c4edf5/crates/core/src/route/legacy_rustfs.rs , `generated/routes.rs`, https://github.com/s3s-project/s3s/blob/5761ddfe4c509fcac87e3b99fd5bd9e176b442c0/crates/s3s/src/ops/mod.rs |
| OpenStack Swift s3api (brief) | master 8f86452 (2026-12-07); tag 2.38.3 not diffed | https://opendev.org/openstack/swift/src/branch/master/swift/common/middleware/s3api/s3request.py (`S3Request.controller`), `controllers/` |
| Apache Ozone S3 Gateway (brief) | master 6d3b951 (2026-12-09); release ozone-2.2.2 not diffed | https://github.com/apache/ozone/tree/master/hadoop-ozone/s3gateway/src/main/java/org/apache/hadoop/ozone/s3/endpoint |

---

## 2. Per-backend evidence

### 2.1 MinIO (community)

- **Dispatch model.** Uses `github.com/minio/mux` v1.9.2, a fork of gorilla/mux where the first registered route that matches wins. Within each bucket router the order is: rejected object APIs, then object routes (with `Path("/{object:.+}")`), then bucket routes (no Path matcher), then the `rejectedBucketAPIs` loop (NotImplemented), then the ListObjectsV1 catch-all.
- **Key defect: rejected-API shadowing.** `PutBucketHandler` (any `PUT /{bucket}`, line 568) and `DeleteBucketHandler` (any `DELETE /{bucket}`, line 600) are registered *before* the `rejectedBucketAPIs` loop (line 618). So the NotImplemented entries for PUT/DELETE are never reached, and `PutBucketHandler` does not look at the query (bucket-handlers.go:720). Results (source-read, UNVERIFIED by test):
  - `PUT /b?website|logging|accelerate|requestPayment|publicAccessBlock|ownershipControls|intelligent-tiering|analytics|inventory|metrics|abac|default-storage-class|metadata*Table` runs **CreateBucket**.
  - `DELETE /b?publicAccessBlock|ownershipControls|intelligent-tiering|analytics|inventory|metrics|logging|accelerate|requestPayment|metadataConfiguration|metadataTable` runs **DeleteBucket**. That deletes the bucket if it is empty. With `x-minio-force-delete: true` it also deletes a non-empty bucket.
  - GET entries are not shadowed: the rejected GETs are registered before the ListObjectsV1 catch-all, so `GET ?inventory|metrics|analytics|intelligent-tiering|publicAccessBlock|ownershipControls` returns 501. `HEAD /b?acl` is shadowed by HeadBucket.
- **Unknown sub-resources.** An unknown GET on a bucket goes to ListObjectsV1, PUT to CreateBucket, DELETE to DeleteBucket. On an object, an unknown GET goes to GetObject, PUT to PutObject (or CopyObject when `x-amz-copy-source` is present), and DELETE to DeleteObject. `POST /b/k?unknown` returns 404, unless it is multipart/form-data with a POST policy, which goes to PostPolicy. Bucket routes have no Path matcher, so they also catch `/{bucket}/{key}` paths that no object route claimed: `POST /b/k?delete` runs DeleteObjects on bucket `b` (UNVERIFIED by test).
- **Stubs.** In `cmd/dummy-handlers.go`: GetBucketWebsite (NoSuchWebsiteConfiguration), DeleteBucketWebsite (returns success, does nothing), GetBucketAccelerate, GetBucketRequestPayment (BucketOwner), GetBucketLogging, GetBucketCors (NoSuchCORSConfiguration), Put/DeleteBucketCors (501). The ACL handlers accept only `private` or a single FULL_CONTROL grant (`acl-handlers.go`).
- **STS on every path.** `registerSTSRouter` is registered before `registerAPIRouter` (`cmd/routers.go`) on `PathPrefix("/")`. Any POST with `Content-Type: application/x-www-form-urlencoded*` and an empty query string is STS: AssumeRole if `Authorization` starts with `AWS4-HMAC-SHA256`, otherwise AssumeRoleWithSSO. Any POST with `?Action=AssumeRoleWith{ClientGrants,WebIdentity,LDAPIdentity,Certificate,CustomToken}&Version=2011-06-15` is also STS. **This holds on every path, `/bucket/key` included** (`cmd/sts-handlers.go` lines 144-187).

### 2.2 Ceph RGW

- **Dispatch model.** Uses if/else chains in `RGWHandler_REST_{Service,Bucket,Obj}_S3::op_{get,head,put,delete,post}`. The final `else` is the plain operation: ListBucket, CreateBucket, DeleteBucket, RGWPostObj, GetObj, PutObj/CopyObj or DeleteObj. Two different tests are used: `sub_resource_exists()` only knows the names listed in `RGWHTTPArgs::append` (rgw_common.cc:943), while `args.exists()` matches any key. Note: `sub_resource_exists("encryption")` is always false because "encryption" is not in that list, so the early `return nullptr` at the top of op_get/op_put/op_delete is dead code and `is_bucket_encryption_op()` handles encryption.
- **Unknown sub-resources** become the plain operation. Request-level parser differentials:
  - GET `?accelerate|analytics|inventory|metrics|intelligent-tiering|abac|default-storage-class|metadata*|session` returns an **object listing** (ListObjects).
  - PUT on the same keys **creates the bucket**; DELETE on them **deletes the bucket**.
  - POST `?metadataConfiguration|metadataTable` goes to RGWPostObj (browser upload).
  - Object `PUT ?annotation|renameObject|encryption` goes to **PutObject**, `DELETE ?annotation` to **DeleteObject**, and `GET ?annotation` to GetObject.
- **Config-dependent.** `?notification` is routed only when the `notifications` API is enabled; otherwise it falls through as above. `?website` returns `nullptr` (an error) unless `rgw_enable_static_website=true` (default `false`, `src/common/options/rgw.yaml.in`). PUT `?replication` returns `nullptr` when the zonegroup uses legacy sync policy.
- **Release differences.**
  - v20.2.5 has no OwnershipControls: GET `?ownershipControls` lists, PUT creates the bucket, DELETE deletes it.
  - v19.2.3: GET `?attributes` is GetObject, POST `?restore` goes to RGWPostObj, and PUT/DELETE `?logging` are rejected.
  - From v20, the `logging` check was removed from `op_delete`, so `DELETE /b?logging` now runs **DeleteBucket**.
- **Guard.** `exist_obj_excl_sub_resource()` rejects bucket-level requests that carry `append`, `torrent`, `uploadId`, `partNumber` or `versionId`.
- **No-bucket POST.** The body is read and parsed for `Action=`, which dispatches to STS, IAM or SNS topics (`RGWRESTMgr_S3::get_handler`).

### 2.3 SeaweedFS

- **Dispatch model.** gorilla/mux, first match, same object-before-bucket layout as MinIO.
- **Hardening (present in 4.50 and 4.57; earlier releases UNVERIFIED):**
  - `rejectAmbiguousSubresource` returns 400 when more than one operation sub-resource is present.
  - A bucket GET, PUT or DELETE carrying a query key that no route claimed returns **501**: `unroutedBucketSubresource` in the ListObjects catch-all, and `unroutedSubresource` in `PutBucketHandler` and `DeleteBucketHandler`. Bucket-level fall-through is therefore closed.
- **Not hardened: object level.** `GET ?torrent|annotation` goes to GetObject, `PUT ?annotation|encryption` to **PutObject**, and `DELETE ?annotation` to **DeleteObject**. Object POST without `uploads`/`uploadId` has no route, so RestoreObject and SelectObjectContent return 404.
- **Credential-scope routing.** S3 Tables routes (`/buckets`, `/namespaces/{arn}`, `/tables/...`, `/tag/{arn}`, `/get-table`, or `POST /` with `X-Amz-Target: S3Tables.*`) and the S3 Vectors router run on the S3 port. They are selected by the **service field of the SigV4 credential scope** (`s3tables`/`s3vectors`), not by path alone (`isS3TablesSignedRequest`, `command/s3.go`).
- **Stubs** (`s3api_bucket_handlers_misc.go`, `s3api_bucket_config_stubs.go`): accelerate (Suspended), logging (empty), requestPayment (BucketOwner), replication GET (not found), website GET (not found), and analytics/inventory/metrics/intelligent-tiering GET/List (NoSuchConfiguration).

### 2.4 Garage

- **Dispatch model.** A single parser, `Endpoint::from_request` (router.rs). Known keywords are matched per method and per level (key vs no key). If **two keywords** are present, the request gets 400 `Multiple keywords`. A keyword that is invalid for the method or level gets 400 `Invalid endpoint`. **Unknown query keys are ignored**: `router_macros.rs from_query`, `_ =>` arm, only logged at debug level. `x-id` is only compared and logged.
- **Implemented set.** Defined by `is_implemented_{read,write,owner}`. Every other parsed endpoint gets NotImplemented before dispatch, so Garage has many `stub`s.
- **Fall-through** happens only for keys that are not Garage keywords:
  - `abac`, `default-storage-class`, `metadata*` and `session` go to ListObjects (GET), CreateBucket (PUT) or DeleteBucket (DELETE).
  - Any bucket POST without `?delete` is **PostObject**.
  - On objects, `annotation` and `renameObject` go to GetObject, PutObject or DeleteObject.
  - `PUT /b/k?encryption` gets 400 because `encryption` is a keyword that is not valid on objects.
- `GetBucketVersioning` always answers "unversioned". `GetBucketAcl` is synthesised from the key's permissions. `DeleteObject` parses `versionId` and then ignores it.

### 2.5 Zenko CloudServer (Arsenal routes)

- **Dispatch model.** if/else chains per method in Arsenal `routeGET/PUT/POST/DELETE/HEAD.ts`, with a final default: `bucketGet`, `bucketPut`, `bucketDelete`, NotImplemented (POST), `objectGet`, `objectPut`/`objectCopy` or `objectDelete`. Before any API call, `validateQueryAndHeaders` returns **501 for any request**, at any level, that carries one of `accelerate, analytics, inventory, metrics, policyStatus, publicAccessBlock, requestPayment, torrent` (`constants.js unsupportedQueries`).
- **Fall-through** for keys not in that list and not routed:
  - `intelligent-tiering`, `ownershipControls`, `abac`, `default-storage-class`, `metadata*` and `session` go to **bucketGet (list)**, **bucketPut (CreateBucket)** or **bucketDelete (DeleteBucket)**.
  - On objects, `annotation`, `renameObject` and `encryption` go to objectPut or objectDelete.
- There is no browser POST upload and no SelectObjectContent: a bucket or object POST with no known key returns 501.

### 2.6 Versity Gateway

- **Dispatch model.** fiber routes in registration order, guarded by `MatchQueryArgs`/`MatchHeader`/`MatchQueryArgWithValue` (router-utilities.go). There are explicit 501 routes for most AWS sub-resources it does not support, object annotations and `renameObject` included. A request with `?uploads` and `?uploadId` together gets 400 on every route. `x-amz-copy-source` on GET, HEAD, DELETE or bucket POST gets 400.
- **Fall-through.** Only for keys without an explicit route:
  - Bucket GET `?abac|default-storage-class|metadata*|session` goes to ListObjects; PUT to **CreateBucket**; DELETE `?metadata*` to **DeleteBucket**.
  - Bucket POST without `?delete` is **POSTObject** (browser upload).
  - Object `PUT ?encryption` (UpdateObjectEncryption) goes to **PutObject**.
- **Admin API on the S3 port.** When `--admin-port` is unset, the admin API is mounted on the S3 listener (`embedgw/embedgw.go`: `len(cfg.AdminPorts)==0` → `WithAdminServer`), optionally under `--admin-path-prefix`. It uses **PATCH** (`/create-user`, `/delete-user`, `/update-user`, `/list-users`, `/change-bucket-owner`, `/list-buckets`, `/{bucket}/create`).
- Support for versioning, lock, ACL and policy depends on the storage backend (posix, scoutfs, azure, s3 proxy). That dependency is UNVERIFIED.

### 2.7 RustFS

- **Dispatch model (main).** `rustfs/gateway` with `rustfs_profile()` (`server/gateway_stack.rs`). That profile enables `select_operations_as_legacy_rustfs()` (`builder/operation_selection.rs`, `builder/rustfs_profile.rs:306`).
  - **A single `x-id` query value picks the operation** among those valid for the request's method and target. It overrides every sub-resource key. The source's own examples: `GET /bkt?x-id=GetBucketVersioning&acl` is GetBucketVersioning, and `PUT /bkt/obj?x-id=PutObjectTagging` stores tags instead of an object.
  - An `x-id` that is repeated, unknown, or valid only for another method or target gets 400.
  - Without `x-id`, the first key present in a fixed order per method wins (`legacy_rustfs.rs` partitions).
  - The comment calls this legacy-compat that "can turn a write into another write" (`Selection::RustfsLegacy` doc).
- **Release 1.0.7 (s3s 5761ddf).** s3s `resolve_oir` also treats `x-id` as the authoritative operation when `S3Config.operation_id_routing` is true. **That is the default** (`config.rs:370`). No override was found in 1.0.7 `http.rs`, so 1.0.7 most likely behaves the same (UNVERIFIED by test).
- **Operation set.** The route table knows every AWS operation in the model. Operations without a handler row in `gateway_handlers/mod.rs OPERATIONS` get **501**. RustFS therefore has almost no fall-through for catalog operations, except:
  - `default-storage-class` is not a routing key (`generated/subresource_bits.rs`), so GET goes to ListObjects and PUT to CreateBucket.
  - `part` is not a routing key, so GetPart goes to ListParts.
- **DELETE guard.** `reject_unsupported_delete_bucket_query` (`bucket_core.rs`) returns 501 for `DELETE /b` with `?notification|logging|requestPayment|accelerate` or any unknown key. Without it, the pinned gateway would fall back to DeleteBucket, as the code comment states.
- **Extension rows.** MinIO-compatible extensions (`replication-*`, `lambdaArn`, `events`, `metadata=true` listings) and `POST /{bucket}?x-rustfs-engine-op=<op>`.

### 2.8 OpenStack Swift s3api (brief)

- **Dispatch model.** `S3Request.controller`. Any request carrying one of `notification, policy, publicAccessBlock, requestPayment, torrent, website, cors, restore` goes to UnsupportedController (501). After that, only `acl, delete, location, logging, partNumber, uploadId, uploads, versioning, tagging, object-lock` select a controller. **Everything else goes to BucketController or ObjectController.**
- **Fall-through.** This makes Swift the worst case among the servers reviewed:
  - `DELETE /b?lifecycle|encryption|replication|ownershipControls|analytics|inventory|metrics|intelligent-tiering|metadata*` **deletes the container** (`BucketController.DELETE` does not look at the query).
  - `PUT` with the same keys creates the bucket; GET with them lists.
  - **`PUT /b/k?retention` and `PUT /b/k?legal-hold` go to ObjectController.PUT and overwrite the object with the XML body**, because neither key selects a controller.
- Tagging, object-lock and logging are stubs.

### 2.9 Apache Ozone S3 Gateway (brief)

- **Dispatch model.** JAX-RS endpoints with handler chains. `BucketOperationNotImplementedHandler` and `ObjectOperationNotImplementedHandler` return 501 for a long explicit list (abac ... website, session; annotation, encryption, legal-hold, renameObject, retention). Fall-through is therefore small: `default-storage-class` (UNVERIFIED), and object POST other than `?uploads`, which reaches `completeMultipartUpload` (RestoreObject and Select: UNVERIFIED).

---

## 3. Condensed matrix (operations × backends)

Legend: `Y` = yes, `P` = partial, `S` = stub (501, MethodNotAllowed or fixed answer), `N→x` = no route, the request reaches x:

| x | Request reaches |
|---|---|
| `LO` | ListObjects |
| `CB` | CreateBucket |
| `DB` | DeleteBucket |
| `PO` | PutObject (overwrites the object) |
| `DO` | DeleteObject |
| `GO` | GetObject |
| `LP` | ListParts |
| `LB` | ListBuckets |
| `FORM` | browser POST upload |
| `501` / `404` / `400` | error |
| `?MD`, `?CMU` | Ozone POST handlers (multi-delete, complete-multipart), UNVERIFIED |

`class` is the access class from `access_classes.json`. SWFS = SeaweedFS, Zenko = CloudServer.

| Operation | class | MinIO | Ceph | SWFS | Garage | Zenko | Versity | RustFS | Swift | Ozone |
|---|---|---|---|---|---|---|---|---|---|---|
| AbortMultipartUpload | data-delete | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| CompleteMultipartUpload | data-write | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| CopyObject | data-write | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| CreateBucket | bucket-lifecycle | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| CreateBucketMetadataConfiguration | bucket-config-write | N→404 | N→FORM | N→404 | N→FORM | N→501 | N→FORM | S | N→501 | N→?MD |
| CreateBucketMetadataTableConfiguration | bucket-config-write | N→404 | N→FORM | N→404 | N→FORM | N→501 | N→FORM | S | N→501 | N→?MD |
| CreateMultipartUpload | data-write | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| CreateSession | session | N→LO | N→LO | N→501 | N→LO | N→LO | N→LO | S | N→LO | S |
| DeleteBucket | bucket-lifecycle | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| DeleteBucketAnalyticsConfiguration | bucket-config-write | N→DB | N→DB | N→501 | S | S | S | S | N→DB | S |
| DeleteBucketCors | bucket-config-write | S | Y | Y | Y | Y | Y | Y | S | S |
| DeleteBucketEncryption | bucket-config-write | Y | Y | Y | S | Y | S | Y | N→DB | S |
| DeleteBucketIntelligentTieringConfiguration | bucket-config-write | N→DB | N→DB | N→501 | S | N→DB | S | S | N→DB | S |
| DeleteBucketInventoryConfiguration | bucket-config-write | N→DB | N→DB | N→501 | S | S | S | S | N→DB | S |
| DeleteBucketLifecycle | bucket-config-write | Y | Y | Y | Y | Y | S | Y | N→DB | Y |
| DeleteBucketMetadataConfiguration | bucket-config-write | N→DB | N→DB | N→501 | N→DB | N→DB | N→DB | S | N→DB | S |
| DeleteBucketMetadataTableConfiguration | bucket-config-write | N→DB | N→DB | N→501 | N→DB | N→DB | N→DB | S | N→DB | S |
| DeleteBucketMetricsConfiguration | bucket-config-write | N→DB | N→DB | N→501 | S | S | S | S | N→DB | S |
| DeleteBucketOwnershipControls | bucket-config-write | N→DB | Y | Y | S | N→DB | Y | S | N→DB | S |
| DeleteBucketPolicy | bucket-config-write | Y | Y | Y | S | Y | Y | Y | S | S |
| DeleteBucketReplication | bucket-config-write | Y | Y | N→501 | S | Y | S | Y | N→DB | S |
| DeleteBucketTagging | bucket-config-write | Y | Y | Y | S | Y | Y | Y | S | Y |
| DeleteBucketWebsite | bucket-config-write | S | P | N→501 | Y | Y | Y | Y | S | S |
| DeleteObject | data-delete | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| DeleteObjectAnnotation | object-meta-write | N→DO | N→DO | N→DO | N→DO | N→DO | S | S | N→DO | S |
| DeleteObjectTagging | object-meta-write | Y | Y | Y | S | Y | Y | Y | S | Y |
| DeleteObjects | data-delete | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| DeletePublicAccessBlock | bucket-config-write | N→DB | Y | Y | S | S | S | Y | S | S |
| GetBucketAbac | bucket-config-read | N→LO | N→LO | N→501 | N→LO | N→LO | N→LO | S | N→LO | S |
| GetBucketAccelerateConfiguration | bucket-config-read | S | N→LO | S | S | S | S | Y | N→LO | S |
| GetBucketAcl | bucket-config-read | P | Y | Y | P | Y | Y | Y | Y | Y |
| GetBucketAnalyticsConfiguration | bucket-config-read | S | N→LO | S | S | S | S | S | N→LO | S |
| GetBucketCors | bucket-config-read | S | Y | Y | Y | Y | Y | Y | S | S |
| GetBucketDefaultStorageClass | bucket-config-read | N→LO | N→LO | Y | N→LO | N→LO | N→LO | N→LO | N→LO | N→LO |
| GetBucketEncryption | bucket-config-read | Y | Y | Y | S | Y | S | Y | N→LO | S |
| GetBucketIntelligentTieringConfiguration | bucket-config-read | S | N→LO | S | S | N→LO | S | S | N→LO | S |
| GetBucketInventoryConfiguration | bucket-config-read | S | N→LO | S | S | S | S | S | N→LO | S |
| GetBucketLifecycle | bucket-config-read | Y | Y | Y | Y | Y | S | Y | N→LO | Y |
| GetBucketLifecycleConfiguration | bucket-config-read | Y | Y | Y | Y | Y | S | Y | N→LO | Y |
| GetBucketLocation | list | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| GetBucketLogging | bucket-config-read | S | Y | S | S | Y | S | Y | S | S |
| GetBucketMetadataConfiguration | bucket-config-read | N→LO | N→LO | N→501 | N→LO | N→LO | N→LO | S | N→LO | S |
| GetBucketMetadataTableConfiguration | bucket-config-read | N→LO | N→LO | N→501 | N→LO | N→LO | N→LO | S | N→LO | S |
| GetBucketMetricsConfiguration | bucket-config-read | S | N→LO | S | S | S | S | S | N→LO | S |
| GetBucketNotification | bucket-config-read | Y | P | Y | S | Y | S | Y | S | S |
| GetBucketNotificationConfiguration | bucket-config-read | Y | P | Y | S | Y | S | Y | S | S |
| GetBucketOwnershipControls | bucket-config-read | S | Y | Y | S | N→LO | Y | S | N→LO | S |
| GetBucketPolicy | bucket-config-read | Y | Y | Y | S | Y | Y | Y | S | S |
| GetBucketPolicyStatus | bucket-config-read | Y | Y | Y | S | S | Y | Y | N→LO | S |
| GetBucketReplication | bucket-config-read | Y | Y | S | S | Y | S | Y | N→LO | S |
| GetBucketRequestPayment | bucket-config-read | S | Y | S | S | S | S | Y | S | S |
| GetBucketTagging | bucket-config-read | Y | Y | Y | S | Y | Y | Y | S | Y |
| GetBucketVersioning | bucket-config-read | Y | Y | Y | S | Y | Y | Y | Y | S |
| GetBucketWebsite | bucket-config-read | S | P | S | Y | Y | Y | Y | S | S |
| GetObject | data-read | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| GetObjectAcl | object-meta-read | P | Y | Y | S | Y | Y | Y | Y | S |
| GetObjectAnnotation | object-meta-read | N→GO | N→GO | N→GO | N→GO | N→GO | S | S | N→GO | S |
| GetObjectAttributes | data-read | Y | Y | Y | N→GO | Y | Y | Y | N→GO | Y |
| GetObjectLegalHold | object-meta-read | Y | Y | Y | S | Y | Y | Y | N→GO | S |
| GetObjectLockConfiguration | bucket-config-read | Y | Y | Y | S | Y | Y | Y | S | S |
| GetObjectRetention | object-meta-read | Y | Y | Y | S | Y | Y | Y | N→GO | S |
| GetObjectTagging | object-meta-read | Y | Y | Y | S | Y | Y | Y | S | Y |
| GetObjectTorrent | data-read | S | Y | N→GO | S | S | S | Y | S | S |
| GetPart | data-read | N→LP | N→LP | Y | N→LP | N→LP | Y | N→LP | N→LP | N→LP |
| GetPublicAccessBlock | bucket-config-read | S | Y | Y | S | S | S | Y | S | S |
| HeadBucket | list | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| HeadObject | data-read | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| ListBucketAnalyticsConfigurations | bucket-config-read | S | N→LO | S | S | S | S | S | N→LO | S |
| ListBucketIntelligentTieringConfigurations | bucket-config-read | S | N→LO | S | S | N→LO | S | S | N→LO | S |
| ListBucketInventoryConfigurations | bucket-config-read | S | N→LO | S | S | S | S | S | N→LO | S |
| ListBucketMetricsConfigurations | bucket-config-read | S | N→LO | S | S | S | S | S | N→LO | S |
| ListBuckets | list | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| ListDirectoryBuckets | list | N→LB | N→LO | N→LB | N→LB | N→LB | N→LB | N→LB | N→LB | P |
| ListMultipartUploads | list | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| ListObjectAnnotations | object-meta-read | N→GO | N→GO | N→GO | N→GO | N→GO | S | S | N→GO | S |
| ListObjectVersions | list | Y | Y | Y | S | Y | Y | Y | Y | P |
| ListObjects | list | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| ListObjectsV2 | list | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| ListParts | list | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| PutBucketAbac | bucket-config-write | N→CB | N→CB | N→501 | N→CB | N→CB | N→CB | S | N→CB | S |
| PutBucketAccelerateConfiguration | bucket-config-write | N→CB | N→CB | S | S | S | S | Y | N→CB | S |
| PutBucketAcl | bucket-config-write | P | Y | Y | S | Y | Y | Y | Y | P |
| PutBucketAnalyticsConfiguration | bucket-config-write | N→CB | N→CB | N→501 | S | S | S | S | N→CB | S |
| PutBucketCors | bucket-config-write | S | Y | Y | Y | Y | Y | Y | S | S |
| PutBucketDefaultStorageClass | bucket-config-write | N→CB | N→CB | Y | N→CB | N→CB | N→CB | N→CB | N→CB | N→CB |
| PutBucketEncryption | bucket-config-write | Y | Y | Y | S | Y | S | Y | N→CB | S |
| PutBucketIntelligentTieringConfiguration | bucket-config-write | N→CB | N→CB | N→501 | S | N→CB | S | S | N→CB | S |
| PutBucketInventoryConfiguration | bucket-config-write | N→CB | N→CB | N→501 | S | S | S | S | N→CB | S |
| PutBucketLifecycle | bucket-config-write | Y | Y | Y | Y | Y | S | Y | N→CB | Y |
| PutBucketLifecycleConfiguration | bucket-config-write | Y | Y | Y | Y | Y | S | Y | N→CB | Y |
| PutBucketLogging | bucket-config-write | N→CB | Y | N→501 | S | Y | S | Y | S | S |
| PutBucketMetricsConfiguration | bucket-config-write | N→CB | N→CB | N→501 | S | S | S | S | N→CB | S |
| PutBucketNotification | bucket-config-write | Y | P | Y | S | Y | S | Y | S | S |
| PutBucketNotificationConfiguration | bucket-config-write | Y | P | Y | S | Y | S | Y | S | S |
| PutBucketOwnershipControls | bucket-config-write | N→CB | Y | Y | S | N→CB | Y | S | N→CB | S |
| PutBucketPolicy | bucket-config-write | Y | Y | Y | S | Y | Y | Y | S | S |
| PutBucketReplication | bucket-config-write | Y | P | N→501 | S | Y | S | Y | N→CB | S |
| PutBucketRequestPayment | bucket-config-write | N→CB | Y | S | S | S | S | Y | S | S |
| PutBucketTagging | bucket-config-write | Y | Y | Y | S | Y | Y | Y | S | Y |
| PutBucketVersioning | bucket-config-write | Y | Y | Y | S | Y | Y | Y | P | S |
| PutBucketWebsite | bucket-config-write | N→CB | P | N→501 | Y | Y | Y | Y | S | S |
| PutObject | data-write | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| PutObjectAcl | object-meta-write | P | Y | Y | S | Y | Y | Y | Y | S |
| PutObjectAnnotation | object-meta-write | N→PO | N→PO | N→PO | N→PO | N→PO | S | S | N→PO | S |
| PutObjectLegalHold | object-meta-write | Y | Y | Y | S | Y | Y | Y | N→PO | S |
| PutObjectLockConfiguration | bucket-config-write | Y | Y | Y | S | Y | Y | Y | S | S |
| PutObjectRetention | object-meta-write | Y | Y | Y | S | Y | Y | Y | N→PO | S |
| PutObjectTagging | object-meta-write | Y | Y | Y | S | Y | Y | Y | S | Y |
| PutPublicAccessBlock | bucket-config-write | N→CB | Y | Y | S | S | S | Y | S | S |
| RenameObject | data-write | N→PO | N→PO | Y | N→PO | N→PO | S | S | N→PO | S |
| RestoreObject | data-write | Y | Y | N→404 | S | Y | Y | Y | S | N→?CMU |
| SelectObjectContent | data-read | Y | Y | N→404 | S | N→501 | Y | Y | N→501 | N→?CMU |
| UpdateBucketMetadataAnnotationTableConfiguration | bucket-config-write | N→CB | N→CB | N→501 | N→CB | N→CB | N→CB | S | N→CB | S |
| UpdateBucketMetadataInventoryTableConfiguration | bucket-config-write | N→CB | N→CB | N→501 | N→CB | N→CB | N→CB | S | N→CB | S |
| UpdateBucketMetadataJournalTableConfiguration | bucket-config-write | N→CB | N→CB | N→501 | N→CB | N→CB | N→CB | S | N→CB | S |
| UpdateObjectEncryption | object-meta-write | N→PO | N→PO | N→PO | N→400 | N→PO | N→PO | S | N→PO | S |
| UploadPart | data-write | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| UploadPartCopy | data-write | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| WriteGetObjectResponse | data-write | N→404 | N→FORM | N→404 | N→FORM | N→501 | N→FORM | S | N→501 | N→?MD |

INTER7 21 ['AbortMultipartUpload', 'CompleteMultipartUpload', 'CopyObject', 'CreateBucket', 'CreateMultipartUpload', 'DeleteBucket', 'DeleteObject', 'DeleteObjects', 'GetBucketAcl', 'GetBucketLocation', 'GetObject', 'HeadBucket', 'HeadObject', 'ListBuckets', 'ListMultipartUploads', 'ListObjects', 'ListObjectsV2', 'ListParts', 'PutObject', 'UploadPart', 'UploadPartCopy']
UNION7 84
INTER9 21 ['AbortMultipartUpload', 'CompleteMultipartUpload', 'CopyObject', 'CreateBucket', 'CreateMultipartUpload', 'DeleteBucket', 'DeleteObject', 'DeleteObjects', 'GetBucketAcl', 'GetBucketLocation', 'GetObject', 'HeadBucket', 'HeadObject', 'ListBuckets', 'ListMultipartUploads', 'ListObjects', 'ListObjectsV2', 'ListParts', 'PutObject', 'UploadPart', 'UploadPartCopy']

Operations in the same row pair that share one wire form are resolved identically by every server: GetBucketLifecycle/GetBucketLifecycleConfiguration, PutBucketLifecycle/PutBucketLifecycleConfiguration, GetBucketNotification/GetBucketNotificationConfiguration, PutBucketNotification/PutBucketNotificationConfiguration, ListBuckets/ListDirectoryBuckets (see `dispatch_ambiguities.json`).

---

## 4. Union and intersection

Counted as supported = `yes` or `partial`.

| Set | Count | Operations |
|---|---|---|
| Intersection, all 9 servers (and also the 7 primary ones) | 21 | AbortMultipartUpload, CompleteMultipartUpload, CopyObject, CreateBucket, CreateMultipartUpload, DeleteBucket, DeleteObject, DeleteObjects, GetBucketAcl, GetBucketLocation, GetObject, HeadBucket, HeadObject, ListBuckets, ListMultipartUploads, ListObjects, ListObjectsV2, ListParts, PutObject, UploadPart, UploadPartCopy |
| Intersection of MinIO, Ceph, SeaweedFS, CloudServer, Versity, RustFS (no Garage/Swift/Ozone) | 43 | the 21 above + Get/Put/DeleteBucketPolicy, Get/Put/DeleteBucketTagging, Get/PutBucketVersioning, ListObjectVersions, Get/PutBucketAcl, Get/PutObjectAcl, Get/Put/DeleteObjectTagging, GetObjectAttributes, Get/PutObjectLegalHold, Get/PutObjectRetention, Get/PutObjectLockConfiguration |
| Union, 7 primary servers | 84 | — |
| Union, all 9 | 85 | adds ListDirectoryBuckets (Ozone, partial, UNVERIFIED) |
| Supported by **no** server reviewed | 34 | CreateSession; all `*Abac*` (2); all analytics (4), inventory (4), metrics (4), intelligent-tiering (4); all S3 Metadata (`CreateBucketMetadata*` 2, `GetBucketMetadata*` 2, `DeleteBucketMetadata*` 2, `UpdateBucketMetadata*` 3); all object annotations (4); UpdateObjectEncryption; WriteGetObjectResponse |
| Supported by only one or two | 10 | Get/PutBucketAccelerateConfiguration (RustFS only); Get/PutBucketDefaultStorageClass (SeaweedFS only); Get/PutBucketRequestPayment (Ceph, RustFS); GetObjectTorrent (Ceph, RustFS); GetPart (SeaweedFS, Versity); RenameObject (SeaweedFS only) |

Consequence: for the non-AWS ecosystem, 34 catalog operations are never legitimate traffic. A firewall that allows them gains nothing. Worse, on most servers these requests **execute as a different operation** (§5).

---

## 5. Parser differentials: catalog operations that execute as something else

Fall-through cases where the access class of the operation that actually runs differs from the access class of the catalog operation:

| Catalog class → executed class | Cases | Typical request | Servers |
|---|---|---|---|
| bucket-config-write → **bucket-lifecycle (DeleteBucket)** | DELETE with an unrouted sub-resource | `DELETE /b?metadataTable`, `?inventory&id=x`, `?ownershipControls`, `?publicAccessBlock`, `?lifecycle` (Swift) | MinIO (incl. AWS-standard `?publicAccessBlock`, `?ownershipControls`, `?analytics`, `?inventory`, `?metrics`, `?intelligent-tiering`), Ceph (analytics/inventory/metrics/IT/metadata; `?logging` on v20+, `?ownershipControls` on v20.2.5), Garage (metadata), CloudServer (IT, ownershipControls, metadata), Versity (metadata), Swift (lifecycle, encryption, replication, ownershipControls, analytics, inventory, metrics, IT, metadata) |
| bucket-config-write → **bucket-lifecycle (CreateBucket)** | PUT with an unrouted sub-resource | `PUT /b?website`, `?logging`, `?publicAccessBlock`, `?metadataJournalTable` | MinIO (website, logging, accelerate, requestPayment, publicAccessBlock, ownershipControls, IT, analytics, inventory, metrics, abac, default-storage-class, metadata), Ceph, Garage, CloudServer, Versity, Swift, RustFS (default-storage-class only) |
| bucket-config-read → **list (ListObjects)** | GET with an unrouted sub-resource returns an object listing | `GET /b?accelerate`, `?inventory`, `?metadataConfiguration`, `?session`, `?lifecycle` (Swift) | Ceph, Garage, CloudServer, Versity, MinIO (abac, default-storage-class, metadata, session), Swift (also lifecycle, encryption, replication, policyStatus), RustFS/Ozone (default-storage-class) |
| object-meta-write → **data-write (PutObject)** | Object PUT with an unrouted sub-resource replaces the object body | `PUT /b/k?annotation`, `PUT /b/k?encryption` (UpdateObjectEncryption), `PUT /b/k?retention`, `PUT /b/k?legal-hold` (Swift) | MinIO, Ceph, SeaweedFS, Garage (annotation), CloudServer, Versity (encryption), Swift |
| object-meta-write → **data-delete (DeleteObject)** | Object DELETE with an unrouted sub-resource deletes the object | `DELETE /b/k?annotation` | MinIO, Ceph, SeaweedFS, Garage, CloudServer, Swift |
| object-meta-read → data-read | Object GET with an unrouted sub-resource returns the object body | `GET /b/k?annotation`, `GET /b/k?retention` (Swift) | MinIO, Ceph, SeaweedFS, Garage, CloudServer, Swift |
| bucket-config-write → data-write (browser upload) | Bucket POST with an unrouted key | `POST /b?metadataConfiguration` with multipart/form-data | Ceph, Garage, Versity |
| session → list | `GET /b?session` lists objects | — | MinIO, Ceph, Garage, CloudServer, Versity, Swift |
| data-write (RenameObject) → data-write (PutObject) | Same class, different effect: the key named in the URL is created or overwritten with the (usually empty) body, and `x-amz-rename-source` is ignored | `PUT /b/k?renameObject` | MinIO, Ceph, Garage, CloudServer, Swift |

Further differentials that are not plain fall-through:

1. **RustFS `x-id` override.** On main, and by s3s default on 1.0.7 (UNVERIFIED by test), `x-id` chooses the operation and overrides the sub-resource keys. A firewall that ignores `x-id`, as AWS does, misclassifies these requests. Example: `PUT /b/k?x-id=PutObjectAcl` looks like PutObject (data-write) but is PutObjectAcl (permissions); `PUT /b?x-id=PutBucketPolicy` looks like CreateBucket but is PutBucketPolicy. Garage only logs a mismatched `x-id`. MinIO, Ceph, SeaweedFS, CloudServer and Versity do not read it (no reference found in their dispatch code).
2. **Multiple sub-resources** are resolved differently by each server:

   | Server | Behaviour |
   |---|---|
   | SeaweedFS | 400 |
   | Garage | 400 |
   | MinIO | first registered route wins |
   | Ceph | if/else order: `?acl` before `?policy`, etc. |
   | CloudServer | if/else order |
   | Versity | registration order |
   | RustFS | legacy order table |

   `PUT /b/k?tagging&acl` is PutObjectAcl on Ceph and RustFS but PutObjectTagging on MinIO (route order: acl at line 340 comes before tagging at line 348, so MinIO → PutObjectACL; UNVERIFIED by test).
3. **MinIO STS on any path.** A form-urlencoded POST with an empty query string to `/bucket/key` is AssumeRole or AssumeRoleWithSSO, not an S3 operation.
4. **SeaweedFS credential-scope routing.** The same path is S3, S3 Tables or S3 Vectors depending on the service field of the SigV4 credential scope.
5. **Ceph S3 Vectors.** `POST /<OperationName>` with `application/json` and no query string is an S3 Vectors call (LanceDB builds), not a bucket POST.

---

## 6. Extra (non-catalog) S3-level operations and proposed access class

Full list with selectors in `backend_support.json` → `extra`. The ones that matter for classification:

| Server | Operation | Method / selector | Mutates | Proposed class | Why it matters |
|---|---|---|---|---|---|
| MinIO, RustFS | ValidateBucketReplicationCreds / CheckReplication | `GET /b?replication-check` | **yes (remote)** | bucket-config-write | **A GET that writes.** On MinIO it does `PutObject` and `RemoveObject` of `minio/<node>/deleteme` on every replication target and needs only s3:GetReplicationConfiguration (`cmd/bucket-replication-handlers.go` ~line 573). The RustFS behaviour is UNVERIFIED. |
| MinIO, RustFS | ResetBucketReplicationStart | `PUT /b?replication-reset` | yes | bucket-config-write | Re-sends existing data to the replication target. |
| MinIO, RustFS | ListenNotification / ListenBucketNotification | `GET /?events=…`, `GET /b?events=…` | no | list (admin-only) | Long-lived stream exposing every key written; MinIO exempts it from throttling. |
| MinIO, RustFS | List…WithMetadata | `?list-type=2&metadata=true`, `?versions&metadata=true` | no | list + object-meta-read | A listing that returns user metadata and tags. |
| MinIO, RustFS | GetObjectLambda | `GET /b/k?lambdaArn=…` | no | data-read (deny by default) | Server-side outbound call. |
| MinIO | PutObjectExtract | `PUT` + `X-Amz-Meta-Snowball-Auto-Extract: true` | yes | data-write (multi-key) | One PUT writes many keys under the prefix. The keys are inside the tar, so key/prefix allowlists cannot see them. |
| MinIO | Force delete / force create | `x-minio-force-delete: true`, `x-minio-force-create: true` | yes | bucket-lifecycle + data-delete | DeleteBucket that removes all contents. |
| MinIO | Zip peek | `x-minio-extract: true` | no | data-read | The URL key is not the stored key. |
| Ceph | AppendObject | `PUT /b/k?append&position=n` | yes | data-write | Append-write (not a PutObject replace). |
| Ceph | Bucket logging flush | `POST /b?logging` | yes | bucket-config-write | POST on a bucket sub-resource that AWS does not define. |
| Ceph | DeleteBucketNotification | `DELETE /b?notification[=id]` | yes | bucket-config-write | DELETE of a sub-resource that AWS does not define. |
| Ceph | MetaSearch | `GET/POST/DELETE /b?mdsearch` | POST/DELETE | GET bucket-config-read; POST/DELETE bucket-config-write | `rgw_enable_mdsearch` defaults to true. |
| Ceph | GetUsage | `GET /?usage` | no | admin (deny) | Account usage data on the S3 path. |
| Ceph | GetObjLayout | `GET /b/k?layout` | no | admin (deny) | RADOS layout; needs the admin cap. |
| Ceph | System params | `rgwx-*` query keys | — | deny | Multisite internals; honoured for system users. |
| Ceph | S3 Vectors | `POST /<Op>` + `application/json` | yes | separate service | Path segment is not a bucket. |
| SeaweedFS | Bucket quota | `GET/PUT /b?seaweedfs-quota` | PUT | bucket-config-read / -write | — |
| SeaweedFS | S3 Tables, S3 Vectors | credential scope `s3tables` / `s3vectors` | yes | separate service | Same port and paths overlap bucket names `buckets`, `namespaces`, `tables`, `tag`. |
| CloudServer | metadataSearch | `GET /b?search=<expr>` | no | list + object-meta-read | Query over metadata. |
| CloudServer | Quota / rate-limit | `GET/PUT/DELETE /b?quota`, `?rate-limit` | PUT/DELETE | bucket-config-read / -write | — |
| RustFS | Bucket engine op | `POST /b?x-rustfs-engine-op=<op>` | yes (opaque) | bucket-config-write (deny) | Opaque custom operation. |
| RustFS | Delete notification / logging config | DELETE (selector UNVERIFIED) | yes | bucket-config-write | Not AWS operations. |
| All with form POST (MinIO, Ceph, SeaweedFS, Garage, Versity, RustFS) | PostObject / PostPolicy | `POST /b` multipart/form-data | yes | data-write | Key and ACL come from the body, not the URL. Garage, Ceph and Versity treat *any* POST to a bucket as a form upload. |

Writes through unexpected methods:

| Case | Example | Section |
|---|---|---|
| GET that writes | MinIO `?replication-check` | above |
| PUT on a config sub-resource that writes object data | `?annotation`, `?encryption`, Swift `?retention`/`?legal-hold` | §5 |
| DELETE on a config sub-resource that deletes a bucket | various | §5 |
| PATCH (admin) | Versity | §2.6 |
| POST to any path (STS) | MinIO | §2.1 |

No POST-that-only-reads was found outside the catalog's own SelectObjectContent, except vendor APIs that are not S3: S3 Vectors QueryVectors and Ceph `POST ?mdsearch` (config).

---

## 7. Fall-through for unknown sub-resources, per backend

"Unknown" = a query key that the server does not route on (e.g. `?foo`, or an AWS key the server does not know).

| Backend | GET bucket | PUT bucket | DELETE bucket | POST bucket | GET object | PUT object | DELETE object | POST object | 2+ op keys |
|---|---|---|---|---|---|---|---|---|---|
| MinIO | ListObjectsV1 | **CreateBucket** (even for AWS keys MinIO lists as rejected) | **DeleteBucket** (same) | 404, or PostPolicy if form | GetObject | PutObject / CopyObject | DeleteObject | 404 | first route wins |
| Ceph RGW | ListObjects | **CreateBucket** | **DeleteBucket** | RGWPostObj (form) | GetObject | PutObject / CopyObject | DeleteObject | RGWPostObj | if/else order |
| SeaweedFS ≥4.50 | **501** | **501** | **501** | 404 / PostPolicy if form | GetObject | PutObject | DeleteObject | 404 | **400** |
| Garage | ListObjects | **CreateBucket** | **DeleteBucket** | PostObject | GetObject | PutObject | DeleteObject | 400 (bad keyword) or completes MPU if uploadId | **400** |
| CloudServer | bucketGet | **bucketPut** | **bucketDelete** | 501 | objectGet | objectPut / objectCopy | objectDelete | 501 | if/else order |
| Versity | ListObjects | **CreateBucket** | **DeleteBucket** | POSTObject (form) | GetObject | PutObject / CopyObject | DeleteObject | no route (UNVERIFIED code) | registration order |
| RustFS (main) | ListObjects | CreateBucket | **501** (guard) | PostObject if form, else 501 | GetObject | PutObject | DeleteObject | 501 | legacy order; `x-id` overrides |
| Swift s3api | list | **CreateBucket** | **DeleteBucket** | 501 | GetObject | **PutObject** | DeleteObject | 501 | controller order |
| Ozone | list (UNVERIFIED) | CreateBucket (UNVERIFIED) | DeleteBucket (UNVERIFIED) | multi-delete | GetObject | PutObject | DeleteObject | complete-MPU | — |

An unknown query key on a plain request (`?foo=1` on GetObject or PutObject) behaving like the plain operation matches AWS, which ignores unknown parameters. The risk lies in **AWS-defined sub-resources that the backend does not know**: the firewall classifies them as a config operation while the backend runs CreateBucket, DeleteBucket, PutObject, DeleteObject or ListObjects.

---

## 8. Non-S3 endpoints on the same listener (brief)

Not S3 operations. Listed only so the firewall can deny them by path, method or body before S3 classification. See `../firewall-tests/findings/06-dialects.md` §2.25 for details.

| Backend | Endpoint | Discriminator |
|---|---|---|
| MinIO | Admin, KMS, health, metrics, internode RPC | path prefix `/minio/` |
| MinIO | STS | form-urlencoded POST with no query, on **any path**; or `?Action=AssumeRoleWith…` on any path |
| Ceph RGW | STS, IAM, SNS | POST with no bucket and `Action=` in the body |
| Ceph RGW | Admin, Swift, Swift auth | `/admin`, `/swift`, `/auth` |
| Ceph RGW | s3control, website | s3control; website host |
| SeaweedFS | Health | `/status`, `/healthz`, `/readyz` (GET/HEAD/OPTIONS) |
| SeaweedFS | STS | `POST /?Action=AssumeRole…|GetCallerIdentity|GetFederationToken` |
| SeaweedFS | IAM | any signed `POST /` (UnifiedPostHandler) |
| SeaweedFS | S3 Tables, Vectors | SigV4 credential scope |
| SeaweedFS | Iceberg REST and Lance | separate ports 8181/9101 |
| Garage | Admin, K2V, web | separate ports (not on the S3 port) |
| CloudServer | Internal handlers | `/_/backbeat/*`, `/_/metadata/*`, `/_/report`, `/_/healthcheck[/deep]`, `/_/workflow-engine-operator`, `/_/veeam` |
| Versity | Admin API | PATCH routes on the S3 port when `--admin-port` is unset |
| RustFS | Admin API | `/rustfs/admin/*` (UNVERIFIED path) |
| RustFS | Console | reserved console paths (501 when console is not native) |
| RustFS | S3 Tables, Vectors | dispatch wraps the S3 service |
| Swift | Native Swift API, discovery, health | `/v1/AUTH_*`, `/info`, `/healthcheck` |
| Ozone | STS, S3 secret management | endpoints in the same module; port placement UNVERIFIED |

---

## 9. Firewall requirements derived

Each requirement is testable against a backend profile. "Deny" means the firewall answers with an error itself and does not forward.

1. **R-OPS-1 (closed operation vocabulary).** The firewall shall classify each request into exactly one catalog operation, or one profile-declared extra operation, before forwarding. A request that matches none shall be denied. Test: `GET /b?foo` and `PUT /b?inventory&id=1` with a profile that does not list InventoryConfiguration → denied by the firewall, not forwarded.
2. **R-OPS-2 (per-backend supported set).** Each backend profile shall carry the set of operations with status `yes`/`partial` from `backend_support.json`. Requests for any other catalog operation shall be denied, including ones whose backend status is `stub`. Test: for each server, every catalog operation with status `no` is denied, and the backend access log shows no request.
3. **R-OPS-3 (no fall-through forwarding).** A request carrying any AWS-defined operation sub-resource key that the profile does not support shall be denied, even when the profile allows the plain operation for that method and level. Test cases:
   - (a) MinIO profile, identity allowed CreateBucket: `PUT /b?website` → denied.
   - (b) MinIO or Swift profile, identity allowed DeleteBucket: `DELETE /b?publicAccessBlock`, `DELETE /b?lifecycle` (Swift) → denied.
   - (c) Ceph/Garage/CloudServer/Versity profiles: `GET /b?accelerate`, `?metadataTable`, `?session` → denied; not answered with a listing.
4. **R-OPS-4 (object sub-resource integrity).** On object PUT/DELETE/GET, the firewall shall deny any operation-selecting key that the profile does not route. This covers `annotation`, `annotationName`, `encryption`, `renameObject`, `attributes`, `torrent`, `part`, and on Swift also `retention` and `legal-hold`. Test: an identity with only object-meta-write (tagging) sends `PUT /b/k?annotation`, `PUT /b/k?encryption` or `DELETE /b/k?annotation` → denied. Body and existence of `b/k` are unchanged.
5. **R-OPS-5 (one selector per request).** A request carrying more than one operation-selecting query key (catalog `query_markers` plus profile extras) shall be denied with 400. The exceptions are the defined combinations: `list-type`+listing parameters, `select`+`select-type`, `partNumber`+`uploadId`, `analytics|inventory|metrics|intelligent-tiering`+`id`, `annotation`+`annotationName`, and `versions`+`metadata` where the profile allows it. Test: `PUT /b/k?tagging&acl` → 400 for every profile.
6. **R-OPS-6 (`x-id`).** The firewall shall treat `x-id` as operation-selecting. If present, it must be unique and must equal the operation the firewall derived from method, path, query and headers, otherwise the request is denied. If the profile forbids `x-id` (RustFS, s3s-based), it is denied outright. Test: `PUT /b/k?x-id=PutObjectAcl` (no `?acl`) → denied. `GET /b?x-id=GetBucketVersioning&acl` → denied. `GET /b?list-type=2&x-id=ListObjectsV2` → allowed.
7. **R-OPS-7 (access class from the backend's dispatch, not from AWS).** Where a backend executes an operation under a different access class, the profile shall map the request to the stricter class, or deny it. Test: a read-only identity (data-read, list, config-read) cannot obtain an object listing through `GET /b?<config-subresource>` on Ceph, Garage, CloudServer, Versity or Swift. Either the config-read operation is supported and allowed, or the request is denied.
8. **R-OPS-8 (GETs that mutate).** Extra operations that mutate despite a safe method shall be classified as writes and denied by default. Minimum set: MinIO/RustFS `GET ?replication-check`. Test: a read-only identity sends `GET /b?replication-check` → denied; no `deleteme` object appears on the replication target.
9. **R-OPS-9 (vendor extras default-deny).** Every operation in the `extra` list of the active profile shall be denied unless explicitly enabled per identity. This includes `?events`, `?metadata=true`, `?replication-*`, `?lambdaArn`, Snowball auto-extract headers, `x-minio-force-delete`, `x-minio-force-create`, `x-minio-extract`, `?append&position`, `?mdsearch`, `?usage`, `?layout`, `?seaweedfs-quota`, `?search`, `?quota`, `?rate-limit`, `?x-rustfs-engine-op` and `rgwx-*`. Test: each extra selector sent by a full read-write identity → denied when not enabled.
10. **R-OPS-10 (bucket POST).** A POST to a bucket shall be forwarded only if (a) it carries `?delete` and DeleteObjects is allowed, or (b) it is `multipart/form-data` and PostObject is allowed for the identity, with the key and policy taken from the form for authorisation. Any other bucket POST shall be denied. Test: `POST /b?metadataConfiguration` with a form body to Ceph, Garage or Versity → denied.
11. **R-OPS-11 (non-S3 by method/body).** The firewall shall deny, before S3 classification:
    - (a) any POST whose `Content-Type` is `application/x-www-form-urlencoded`, on any path (MinIO STS on any path, RGW STS/IAM/SNS on `/`), unless an STS profile is enabled;
    - (b) any `?Action=` query;
    - (c) PATCH, and any method outside GET/HEAD/PUT/POST/DELETE/OPTIONS;
    - (d) the path prefixes in `../firewall-tests/findings/06-dialects.md` R-ADMIN-1, plus `/status`, `/healthz`, `/readyz` (SeaweedFS) and Versity's admin paths.

    Test: `POST /bucket/key` with a form-urlencoded body to MinIO → denied at the firewall.
12. **R-OPS-12 (credential-scope service).** The firewall shall parse the SigV4 credential scope (header and query forms) and deny unless the service is `s3`, or the profile explicitly enables `s3tables`/`s3vectors`/`sts`/`iam`. Test: a correctly formatted request with scope `…/s3tables/aws4_request` to SeaweedFS → denied.
13. **R-OPS-13 (RenameObject).** RenameObject (`?renameObject` or `x-amz-rename-source`) shall be allowed only on profiles with status `yes` (SeaweedFS). Elsewhere it shall be denied, because the backend creates or overwrites the URL key instead. Test: `PUT /b/k?renameObject` + `x-amz-rename-source` to a MinIO profile → denied.
14. **R-OPS-14 (version-pinned profiles).** Profiles shall be keyed to backend version where dispatch differs. Ceph v19.2 / v20.2 / v21.2 differ in `?logging`, `?ownershipControls`, `?attributes` and `?restore`. SeaweedFS before and after 4.50 differs in bucket fall-through. RustFS 1.0.x (s3s) and main (gateway) differ. A profile check shall fail closed for an unknown version. Test: Ceph v20.2.5 profile denies `PUT/DELETE /b?ownershipControls`; v21.2 profile allows them when configured.
15. **R-OPS-15 (lab verification).** Before release, each `no`/fall-through cell in `backend_support.json` for MinIO, Ceph, SeaweedFS, Garage, CloudServer, Versity and RustFS shall be confirmed by sending the request directly to a disposable backend. This defines the negative test corpus for R-OPS-3 to R-OPS-6.

---

## 10. Open questions and UNVERIFIED items

- None of the fall-through results were lab-tested. In particular, MinIO `DELETE /b?publicAccessBlock` deleting an empty bucket, and Swift `PUT /b/k?retention` overwriting the object, need confirmation.
- RustFS 1.0.7 (s3s) operation set and `x-id` behaviour were inferred from the s3s default. The selector for RustFS `DeleteBucketNotificationConfiguration` / `DeleteBucketLogging` was not traced.
- Versity v1.12.0, Swift 2.38.3 and Ozone 2.2.2 were not diffed against their default branches. Ozone results are mostly from handler names.
- The SeaweedFS hardening was confirmed in 4.50 and 4.57 only. Older deployed versions likely fall through to CreateBucket/DeleteBucket, as MinIO does.
- Whether RustFS `?replication-check` mutates remote storage as MinIO's does is unknown.
- MinIO AIStor (commercial) was not examined. Its router may have fixed or kept the shadowing.

