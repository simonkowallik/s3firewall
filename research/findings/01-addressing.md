# 01 - S3 request addressing (bucket / key / operation identification)

Research date: 2026-12-09. Scope: how an inline proxy identifies bucket, key and operation for every S3 request, on AWS S3 and on S3-compatible stores (MinIO, Ceph RGW, NetApp StorageGRID, Dell ECS). Research only; no design.

Conventions:
- A claim is followed by a source key in brackets; keys resolve to URLs in section 0.
- **UNVERIFIED** = not confirmed against a primary source in this research session (stated from general knowledge or inference; must be tested).
- "Catalog" = `/home/user/s3firewall/research/catalog/` (generated from botocore 1.44.21, API 2006-03-01, 119 operations).
- `[BC:...]` = read directly from botocore 1.44.21 source/data (file named after the colon).

## 0. Sources

| Key | Source |
|---|---|
| VH | https://docs.aws.amazon.com/AmazonS3/latest/userguide/VirtualHosting.html |
| BLOG | https://aws.amazon.com/blogs/aws/amazon-s3-path-deprecation-plan-the-rest-of-the-story/ |
| BN | https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucketnamingrules.html |
| DBN | https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-bucket-naming-rules.html |
| OK | https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-keys.html |
| SIG | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sig-v4-header-based-auth.html (the old `/API/sig-v4-header-based-auth.html` URL now redirects to the API index) |
| SIGQ | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-query-string-auth.html |
| SIG2 | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/RESTAuthentication.html |
| IAMSIG | https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-create-signed-request.html |
| POST | https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-HTTPPOSTForms.html |
| WEB | https://docs.aws.amazon.com/AmazonS3/latest/userguide/WebsiteEndpoints.html |
| AP | https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-naming.html |
| APR | https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-restrictions-limitations-naming-rules.html |
| APD | https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-directory-buckets.html |
| MRAP | https://docs.aws.amazon.com/AmazonS3/latest/userguide/MultiRegionAccessPointRequests.html |
| OLAP | https://docs.aws.amazon.com/AmazonS3/latest/userguide/olap-use.html |
| WGOR | https://docs.aws.amazon.com/AmazonS3/latest/API/API_WriteGetObjectResponse.html |
| XNET | https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-express-networking.html |
| XEP | https://docs.aws.amazon.com/AmazonS3/latest/userguide/endpoint-directory-buckets-AZ.html |
| XDIFF | https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-express-differences.html |
| ACC | https://docs.aws.amazon.com/AmazonS3/latest/userguide/transfer-acceleration-getting-started.html |
| OUT | https://docs.aws.amazon.com/AmazonS3/latest/s3-outposts/S3OutpostsWorkingBuckets.html |
| PL | https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html |
| GR | https://docs.aws.amazon.com/general/latest/gr/s3.html |
| COPY | https://docs.aws.amazon.com/AmazonS3/latest/API/API_CopyObject.html |
| REN | https://docs.aws.amazon.com/AmazonS3/latest/API/API_RenameObject.html |
| DELS | https://docs.aws.amazon.com/AmazonS3/latest/API/API_DeleteObjects.html |
| LV2 | https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListObjectsV2.html |
| BC | https://github.com/boto/botocore (v1.44.21): `botocore/data/s3/2006-03-01/{service-2,endpoint-rule-set-1}.json.gz`, `botocore/data/s3control/2018-08-20/*`, `botocore/{auth,handlers,serialize,utils,endpoint_provider}.py` |
| JSV3 | https://github.com/aws/aws-sdk-js-v3/blob/main/clients/client-s3/src/schemas/schemas_0.ts |
| MINIO-CFG | https://docs.min.io/aistor/reference/aistor-server/settings/core/ (`MINIO_DOMAIN`; the former min.io/docs community URL redirects here) |
| MINIO-SRC | https://github.com/minio/minio (master): `cmd/api-router.go`, `cmd/handler-utils.go`, `cmd/generic-handlers.go`, `cmd/object-api-utils.go`, `cmd/signature-v4.go`; https://github.com/minio/minio-go `pkg/s3utils/utils.go` |
| CEPH-S3 | https://docs.ceph.com/en/latest/radosgw/s3/commons/ |
| CEPH-CFG | https://docs.ceph.com/en/latest/radosgw/config-ref/ |
| CEPH-MT | https://docs.ceph.com/en/latest/radosgw/multitenancy/ |
| CEPH-STS | https://docs.ceph.com/en/latest/radosgw/STS/ |
| SG-DOM | https://docs.netapp.com/us-en/storagegrid/admin/configuring-s3-api-endpoint-domain-names.html |
| SG-API | https://docs.netapp.com/us-en/storagegrid/s3/s3-rest-api-supported-operations-and-limitations.html |
| SG-BKT | https://docs.netapp.com/us-en/storagegrid/s3/operations-on-buckets.html |
| ECS-KB | https://www.dell.com/support/kbdoc/en-ca/000062997/ecs-missing-baseurl-causing-400-404-errors-during-read-write-operations (the ECS Data Access Guide itself returned HTTP 403 to automated fetch) |
| RFC9112 | https://www.rfc-editor.org/rfc/rfc9112#section-3.2.2 (not fetched in this session) |

## 1. Path-style vs virtual-hosted-style

### 1.1 AWS rule (normative text)

AWS interprets the `Host` header as follows [VH, "HTTP Host header bucket specification"]:

| # | Condition on `Host` | Bucket | Key |
|---|---|---|---|
| 1 | omitted (HTTP/1.0 only) or equal to the endpoint (`s3.<region>.amazonaws.com`) | first slash-delimited component of the Request-URI | rest of the Request-URI |
| 2 | ends in `.s3.<region>.amazonaws.com` | leading part of `Host` up to that suffix | the Request-URI |
| 3 | anything else (CNAME case) | the **lowercased whole `Host` value** | the Request-URI |

- Rule 3 means AWS never falls back to path-style for an unknown host: the host *is* the bucket name. "Amazon S3 sees only the original hostname ... and is unaware of the CNAME mapping" [VH].
- URL formats: path-style `https://s3.<region>.amazonaws.com/<bucket>/<key>`; virtual-hosted `https://<bucket>.s3.<region>.amazonaws.com/<key>` [VH].

### 1.2 Deprecation status of path-style on AWS

| Date | Status | Source |
|---|---|---|
| Original plan (2019) | path-style support ends 2020-09-30 | BLOG |
| Revised plan (2019) | path-style keeps working for buckets created on or before 2020-09-30; later buckets virtual-hosted only | BLOG |
| Update 2020-09-23 | deprecation **delayed indefinitely**; AWS will give "at least one full year" notice after it ships virtual-host support for dotted bucket names | BLOG |
| Today (doc text as fetched 2026-12-09) | "Currently, Amazon S3 supports both virtual-hosted-style and path-style URL access in all AWS Regions." | VH |

Path-style is **not** available for: access points, MRAP, Object Lambda, Outposts access points, Transfer Acceleration, S3 Express zonal endpoints (section 2). SDKs default to virtual-hosted and automatically fall back to path-style when the bucket name is not a valid single DNS label (section 3.4) [BC: endpoint-rule-set-1.json, `aws.isVirtualHostableS3Bucket`].

### 1.3 Extraction procedure implied by the above (to be confirmed per backend)

Inputs: effective host `H` (section 6.1), raw request path `P` (bytes before `?`, never normalized), configured endpoint-domain list `E`.

1. `H` := lowercase, strip `:port`, strip one trailing `.`.
2. If `H` equals an entry of `E` -> **path-style**. `P` = `/` -> service level (no bucket). Otherwise bucket = bytes between the 1st `/` and the 2nd `/` (or end of path); key = everything after the 2nd `/`, percent-decoded exactly once; empty key (`/bucket` or `/bucket/`) -> bucket-level request. (That AWS treats `/bucket` and `/bucket/` identically is **UNVERIFIED** in docs; botocore renders bucket-level URIs as `/{Bucket}` [BC: service-2.json].)
3. Else if `H` = `<x>.<e>` for some `e` in `E` (longest matching `e` wins) -> **virtual-hosted**: bucket = `<x>`; key = `P` minus the single leading `/`, percent-decoded exactly once; `P` = `/` -> bucket-level request.
4. Else -> not addressable under the configured domains. AWS would apply rule 3 (bucket = host); on-prem stores generally fall back to path-style (1.4). A proxy cannot guess; see hazard H2 (section 6).

Notes:
- In virtual-hosted style the first path segment is always part of the key. `GET /b/k` with `Host: b.s3.<region>.amazonaws.com` addresses key `b/k` in bucket `b` [VH rule 2].
- Service-level requests (ListBuckets) exist only in path-style form (`GET /` on the bare endpoint) [BC: service-2.json, `ListBuckets` uri `/`].
- SDKs percent-encode the bucket segment in path-style (`{uri_encoded_bucket}`) [BC: endpoint-rule-set-1.json]; a legal bucket name never contains a character that needs encoding (section 3), so `%` inside the bucket segment is always anomalous.

### 1.4 How on-prem stores decide

| Store | Mechanism | Behaviour when Host does not match | Source |
|---|---|---|---|
| MinIO | `MINIO_DOMAIN` = comma-separated FQDN list. Unset -> path-style only. Needs wildcard DNS `*.domain` and wildcard TLS cert. | Router registers `Host("{bucket:.+}." + domain)` per domain (greedy: bucket part may contain dots), then a path-style router; non-matching hosts are handled as path-style (`getResource` returns the path unchanged when no domain suffix matches). Host `minio.<domain>` is excluded (reserved bucket name `minio`). Host is taken from the absolute-form request-target if present, else `Host` (`getHost`). | MINIO-CFG, MINIO-SRC `cmd/api-router.go`, `cmd/handler-utils.go` |
| Ceph RGW | `rgw_dns_name` (comma-separated FQDNs) or zonegroup `hostnames`; wildcard DNS required. Optional `rgw_resolve_cname` (DNS CNAME lookup for unknown hosts, "vanity domains"). Static-website API must use a separate domain, `rgw_dns_s3website_name`. Docs: "behind a proxy, use the proxy's DNS name". | Path-style (documented default mode: `Host: cname.domain.com`, bucket in path). Exact fallback logic when Host is unknown and `rgw_resolve_cname` is off: **UNVERIFIED** (not read from source). | CEPH-S3, CEPH-CFG |
| Ceph RGW multitenancy | Bucket of another tenant addressed as `tenant:bucket` in **path-style only** ("Hostnames cannot contain colons"). | n/a | CEPH-MT |
| NetApp StorageGRID | Grid-wide list "S3 endpoint domain names" (Grid Manager; also per load-balancer endpoint). Empty list -> virtual-hosted-style disabled. Certificate must carry the endpoint and its wildcard SAN. IP addresses as endpoint domain names unsupported. Both styles supported. | Path-style (implied by "disabled"); exact parsing **UNVERIFIED**. | SG-DOM, SG-API |
| Dell ECS | "Base URL" objects configured per VDC (not replicated between VDCs); option "Use with Namespace" lets ECS parse the namespace from the hostname. | **UNVERIFIED** (primary guide not fetchable): hostname forms `<bucket>.<baseurl>` and `<bucket>.<namespace>.<baseurl>`; `x-emc-namespace` request header selects namespace; default base URL `s3.amazonaws.com`; no base URL match -> path-style. | ECS-KB (partial) |

Consequence for all on-prem stores: the virtual-host domain list in the proxy must be identical to the backend's list, otherwise proxy and backend can disagree on bucket/key for the same request (H2).

## 2. AWS endpoint hostname forms

`<sfx>` = partition DNS suffix (`amazonaws.com`, `amazonaws.com.cn`, ...). `[x]` = optional. Host templates are taken from botocore's endpoint rule set unless another source is given.

| Class | Host pattern | Bucket/resource location | Addressing | SigV4 signing name | Notes / source |
|---|---|---|---|---|---|
| Regional | `s3.<region>.<sfx>` / `<bucket>.s3.<region>.<sfx>` | path / host | both | `s3` | HTTP and HTTPS [GR, VH] |
| Legacy global | `s3.<sfx>` / `<bucket>.s3.<sfx>` | path / host | both | `s3` | Routes to us-east-1 by default; path-style to other regions -> 301; regions launched after 2019-03-20 -> 400 [VH] |
| Legacy dash-region | `s3-<region>.<sfx>` / `<bucket>.s3-<region>.<sfx>` | path / host | both | `s3` | Only "some older Regions" [VH]. `s3-external-1.amazonaws.com`: **UNVERIFIED** |
| Dual-stack | `s3.dualstack.<region>.<sfx>` / `<bucket>.s3.dualstack.<region>.<sfx>` | path / host | both | `s3` | [GR, BC] |
| FIPS | `s3-fips[.dualstack].<region>.<sfx>` / `<bucket>.s3-fips[.dualstack].<region>.<sfx>` | path / host | both | `s3` | HTTPS only [GR] |
| Transfer Acceleration | `<bucket>.s3-accelerate[.dualstack].<sfx>` | host | **virtual only** | `s3` | No region in host. Bucket must be DNS-compliant with no periods [ACC]. SDK: "Path-style addressing cannot be used with S3 Accelerate" [BC] |
| Access point | `<ap-name>-<account-id>.s3-accesspoint[-fips][.dualstack].<region>.<sfx>` | host | **virtual only**, HTTPS only, SigV4 only | `s3` | [AP, APR]. Account id = last hyphen-separated token (12 digits); AP name may itself contain hyphens [AP]. In SDK calls the bucket parameter is the ARN `arn:aws:s3:<region>:<acct>:accesspoint/<name>` |
| Access point alias | any regular S3 bucket endpoint; alias used as bucket name | host or path | as regular | `s3` | Alias `<ap-name>-<metadata>-s3alias` (or `-ext-s3alias`); valid bucket-name syntax; data-plane ops only [AP] |
| Multi-Region Access Point | `<alias>.accesspoint.s3-global.<sfx>`, alias ends in `.mrap` | host | virtual only | `s3`, **SigV4A**, region set `*` | No account id, no region in host. ARN `arn:aws:s3::<acct>:accesspoint/<alias>` [MRAP, BC]. No FIPS/dual-stack/accelerate [BC rule errors] |
| Object Lambda access point | `<ap-name>-<account-id>.s3-object-lambda[-fips].<region>.<sfx>` | host | virtual only | `s3-object-lambda` | ARN service `s3-object-lambda`; alias `<prefix>-<metadata>--ol-s3` [OLAP, BC] |
| Object Lambda response | `<RequestRoute>.s3-object-lambda.<region>.<sfx>`, `POST /WriteGetObjectResponse` | none (route token in host + `x-amz-request-route`/`x-amz-request-token` headers) | n/a | `s3-object-lambda`, unsigned body | Service-level op, no bucket/key [WGOR, BC `hostPrefix`] |
| S3 Express zonal (data plane) | `<bucket>.s3express[-fips]-<zone-id>[.dualstack].<region>.<sfx>` | host | **virtual only** ("Path-style requests are not supported") | `s3express` | Object ops + `CreateSession`; session auth via `x-amz-s3session-token` [COPY, XEP, BC `auth.py`] |
| S3 Express regional (control plane) | `s3express-control[-fips][.dualstack].<region>.<sfx>` + `/<bucket>` | path | path-style | `s3express` | Bucket-level/config ops and `ListDirectoryBuckets` (75 catalog ops carry `UseS3ExpressControlEndpoint`) [XNET, BC] |
| Outposts access point | `<ap-name>-<account-id>.<outpost-id>.s3-outposts.<region>.<sfx>` | host | virtual only | `s3-outposts` | ARN `arn:aws:s3-outposts:<region>:<acct>:outpost/<op-id>/accesspoint/<name>` [OUT, BC] |
| Outposts bucket alias | `<alias>.ec2.s3-outposts.<region>.<sfx>` or `<alias>.op-<outpost-id>.s3-outposts.<region>.<sfx>`; alias contains `--op-s3` | host | virtual only | `s3-outposts` | [BC endpoint rules]; user-guide confirmation **UNVERIFIED** |
| PrivateLink interface endpoint | `bucket.vpce-<id>.s3.<region>.vpce.<sfx>`, `accesspoint.vpce-<id>...`, `control.vpce-<id>...`; wildcard DNS `*.vpce-<id>.s3.<region>.vpce.<sfx>` | path, or host prefix before `bucket.` | both | `s3` | [PL]. Exact virtual-hosted form `<bucket>.bucket.vpce-...` **UNVERIFIED** |
| Website endpoint | `<bucket>.s3-website-<region>.<sfx>` or `<bucket>.s3-website.<region>.<sfx>` (region-dependent) | host (or CNAME = bucket name) | virtual only | none | See 2.1 [WEB] |
| S3 Control (account-level API) | `<account-id>.s3-control[-fips][.dualstack].<region>.<sfx>`; Outposts control: `s3-outposts[-fips].<region>.<sfx>` | no bucket/key addressing | n/a | `s3` | Separate API, see 2.2 [BC s3control] |
| Custom endpoint (SDK `endpoint_url`) | `<bucket>.<authority>` or `<authority>/<bucket>`; AP ARN -> `<ap-name>-<account-id>.<authority>` | host / path | both | `s3` | [BC]. This is what on-prem clients send. FIPS, dual-stack, accelerate cannot be combined with a custom endpoint [BC rule errors] |

### 2.1 Website endpoints vs REST endpoints [WEB]

| Aspect | REST API endpoint | Website endpoint |
|---|---|---|
| Access control | public and private content | publicly readable content only (no request authentication) |
| Methods | all bucket and object operations | **GET and HEAD on objects only** |
| TLS | supported | **not supported (HTTP only)**; access points not supported |
| `GET /` on bucket | ListObjects XML | index document from website configuration |
| Errors | XML | HTML document |
| Redirects | n/a | object-level and bucket-level redirects (routing rules, `x-amz-website-redirect-location`) |
| Requester Pays | supported | always 403 |

On-prem equivalents: Ceph serves the s3website API on a separate domain (`rgw_dns_s3website_name`) [CEPH-S3]. MinIO/StorageGRID/ECS website support: **UNVERIFIED**.

### 2.2 S3 Control

- Distinct service model (`s3control`, API version 2018-08-20, endpoint prefix `s3-control`, 97 operations). Every operation URI starts with `/v20180820/` [BC: s3control service-2.json].
- Account id is carried twice: host prefix `{AccountId}.` and header `x-amz-account-id` [BC, e.g. `GetAccessPoint`: `GET /v20180820/accesspoint/{name}`].
- Resources (access points, MRAPs, jobs, Storage Lens, access grants, Outposts buckets) are named in path segments, sometimes as URL-encoded ARNs; no `/<bucket>/<key>` semantics. The S3 dispatch procedure in section 5 does not apply.
- On-prem stores do not implement this API (**UNVERIFIED**; none of the four vendors document it).

## 3. Bucket naming rules

### 3.1 General purpose buckets (current rules) [BN]

| # | Constraint |
|---|---|
| G1 | Length 3..63 |
| G2 | Characters: lowercase `a-z`, `0-9`, `.`, `-` only |
| G3 | First and last character: letter or digit |
| G4 | No two adjacent periods (`..`) |
| G5 | Not formatted as an IPv4 address (e.g. `192.168.5.4`) |
| G6 | Must not start with `xn--`, `sthree-`, `amzn-s3-demo-` |
| G7 | Must not end with `-s3alias`, `--ol-s3`, `.mrap`, `--x-s3`, `--table-s3` |
| G8 | May end with `-an` only in the account-regional namespace: `<prefix>-<12-digit-account>-<region>-an`, created with header `x-amz-bucket-namespace: account-regional` |
| G9 | Transfer Acceleration buckets: no periods |

Equivalent check: `^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$` AND no `..` AND not `^(\d+\.){3}\d+$` AND G6/G7/G8. The current rule list does not prohibit `.-` or `-.` adjacency; StorageGRID is stricter (each dot-separated label must start and end with a letter or digit) [SG-BKT].

Incoming requests can legitimately carry reserved-suffix names (they are aliases, not real buckets): `...-s3alias`, `...--ol-s3`, `...--x-s3`, `...--xa-s3` (directory-bucket access point [APD]), `...--op-s3` [BC].

### 3.2 Legacy us-east-1 rules

- Buckets created in us-east-1 before 2018-03-01 could be up to 255 characters and include uppercase letters and underscores [BN].
- botocore's client-side validator still accepts `^[a-zA-Z0-9.\-_]{1,255}$` (or an access-point/outpost ARN) [BC: handlers.py `VALID_BUCKET`, `VALID_S3_ARN`]. Legacy minimum length 3: **UNVERIFIED**.
- Such names are not valid DNS labels (uppercase, `_`), so they are reachable only path-style; virtual-host lookups lowercase the host [VH rule 3], so a mixed-case bucket cannot be addressed by host.
- On-prem: Ceph `rgw_relaxed_s3_bucket_names` enables the relaxed (US-region) rules [CEPH-CFG]; StorageGRID: "Bucket name restrictions follow the AWS US Standard region restrictions, but you should further restrict them to DNS naming conventions" while its rule list requires 3..63 DNS-compliant lowercase labels [SG-BKT]; minio-go non-strict regex `^[A-Za-z0-9][A-Za-z0-9\.\-\_\:]{1,61}[A-Za-z0-9]$`, strict `^[a-z0-9][a-z0-9\.\-]{1,61}[a-z0-9]$` [MINIO-SRC s3utils]; Ceph tenant form `tenant:bucket` contains `:` [CEPH-MT].

### 3.3 Directory buckets (S3 Express One Zone) [DBN]

| # | Constraint |
|---|---|
| D1 | Format `<base-name>--<zone-id>--x-s3` (zone-id = Availability Zone id such as `usw2-az1`, or a Local Zone id) |
| D2 | Total length 3..63 including the suffix |
| D3 | Lowercase letters, digits, hyphens only (**no periods**) |
| D4 | Begin and end with a letter or digit |
| D5 | Must not start with `xn--`, `sthree-`, `sthree-configurator`, `amzn-s3-demo-` |
| D6 | Must not end with `-s3alias`, `--ol-s3`, `.mrap` |
| D7 | Unique within the zone (not globally) |

The SDK routes by suffix: a bucket name ending `--x-s3` selects the `s3express` endpoints, and the zone id is extracted from the name to build the host [BC endpoint rules: literals `--x-s3`, `--xa-s3`, `--op-s3`]. Exact zone-id grammar for Local Zones: **UNVERIFIED**.

### 3.4 Access point names [APR]

3..50 characters; begin with a digit or lowercase letter; no leading/trailing hyphen; no underscores, uppercase, spaces or periods; must not end with `-s3alias` or `-ext-s3alias`; unique per account+region. Directory-bucket access points: `<name>--<zone-id>--xa-s3` [APD].

### 3.5 Implications for virtual hosting

| Fact | Source |
|---|---|
| The AWS wildcard certificate matches only buckets without dots; dotted buckets over HTTPS virtual-host fail certificate validation ("use HTTP or write your own certificate-verification logic") | VH, BN |
| SDK decision: over HTTPS use virtual-host only if the bucket is 3..63 chars, all lowercase, not IPv4-shaped and a single valid host label `^(?!-)[a-zA-Z\d-]{1,63}(?<!-)$`; otherwise fall back to path-style. Over HTTP, dotted names are allowed (each label validated) | BC endpoint_provider.py `aws_is_virtual_hostable_s3_bucket`, rule set arg `false`/`true` |
| Therefore dotted, uppercase, underscore or >63-char bucket names arrive at a TLS proxy as path-style requests from standard SDKs | derived from the two rows above |
| A proxy terminating TLS for virtual-hosted style needs a certificate with `<endpoint>` and `*.<endpoint>` SANs; one wildcard covers exactly one label, so dotted bucket names cannot be covered | SG-DOM, MINIO-CFG; RFC 6125 single-label wildcard rule **UNVERIFIED** (not fetched) |
| With virtual-hosted style the bucket name appears in TLS SNI and DNS queries in clear text | derived |
| Any hostname CNAMEd to S3 with no bucket of the same name can be claimed by another account | VH |

## 4. Object key rules

### 4.1 Validity

| Property | Rule | Source |
|---|---|---|
| Encoding / length | Sequence of Unicode characters, UTF-8 encoded, max **1024 bytes**; min 1 | OK; BC service-2.json `ObjectKey` min 1 |
| Case | Case sensitive | OK |
| Structure | Flat namespace; `/` has no server-side meaning except as list delimiter; "folders" are zero-byte objects whose key ends with `/` | OK |
| Allowed characters | "You can use any UTF-8 character" | OK |
| Safe set | `0-9 a-z A-Z ! - _ . * ' ( )` | OK |
| Need special handling | `& $ @ = ; / : + , ?`, space, ASCII 0x00-0x1F and 0x7F | OK |
| Avoid | backslash, `{ } ^ % [ ] " < > ~ #`, grave accent, vertical bar, "non-printable ASCII characters (128-255 decimal)" | OK |
| Relative segments | Keys containing `../` are valid only if, parsed left to right, the count of `..` segments never exceeds the count of preceding non-relative segments. `videos/2014/../../video1.wmv` valid; `videos/../../video1.wmv` invalid. Applies to REST API, SDKs, CLI, console | OK |
| Period-only segments | `.` and `..` segments are legal but "can cause unexpected behavior" in tools that normalize | OK |
| Key `soap` | Not supported for virtual-hosted-style requests; path-style required | OK |
| XML transport | In XML bodies (e.g. DeleteObjects) `' " & < > \r \n` must be entity-encoded; XML end-of-line normalization turns bare CR into LF | OK |
| Sort order | Lexicographic by UTF-8 bytes | OK |
| Directory buckets | Listing not lexicographic; prefixes must end in the delimiter and only `/` is a valid delimiter | XDIFF |

### 4.2 How S3 interprets the path (AWS)

| Input | Interpretation | Status |
|---|---|---|
| `//` inside key | Significant, not collapsed: "an object named `my-object//example//photo.user`... Normalizing the path changes the object name... This is an incorrect path for that object." | SIG |
| `.` / `..` segments | Not resolved by S3; stored literally (subject to the validity rule in 4.1) | SIG ("You do not normalize URI paths for requests to Amazon S3") + OK; literal storage itself is inferred, **UNVERIFIED** by test |
| Trailing slash | Part of the key: `a/` and `a` are different objects | OK (console folder objects) |
| Leading slash | Legal first key character. Key `/a` is `/<bucket>//a` path-style and `//a` virtual-hosted. AWS's own DeleteObjects example uses key `/some/prefix/...` | OK |
| `%XX` | Decoded exactly once to obtain key bytes; `%2F` and `/` therefore address the same key; `%252F` yields the literal three characters `%2F` | derived from SIG UriEncode definition; server-side single decode **UNVERIFIED** by test |
| Hex case in `%XX` | Canonical form requires uppercase ("%1A"). Whether AWS accepts lowercase hex on the wire: **UNVERIFIED**. MinIO re-encodes the decoded path itself, so either case verifies | SIG; MINIO-SRC `signature-v4.go` (`s3utils.EncodePath(req.URL.Path)`) |
| `+` in path | RFC 3986: literal plus. AWS historically decoding `+` in the path as a space is widely reported but **UNVERIFIED** in primary docs. SDKs never send a bare `+` in the path (they send `%2B` for plus and `%20` for space) | BC utils.py `percent_encode` |
| `+` in query | SigV4 canonical form requires space as `%20`, never `+`. MinIO rewrites `+` to `%20` in the query before verifying, i.e. treats query `+` as space | SIG; MINIO-SRC `signature-v4.go` |
| `?`, `#` in key | Must be sent as `%3F`, `%23`; a raw `?` ends the path | RFC 3986 generic syntax (not fetched) |
| `;` `\` `:` `@` `=` | No special meaning to S3; ordinary key bytes | OK (listed only as "special handling") |
| Unicode normalization (NFC/NFD) | None; keys compared as bytes | inferred from OK sort-order text, **UNVERIFIED** |

### 4.3 How SDKs encode

| Item | botocore behaviour | Source |
|---|---|---|
| Key in path (`{Key+}`) | UTF-8, then percent-encode every byte except `A-Z a-z 0-9 - . _ ~` and `/`; uppercase hex | BC serialize.py `_render_uri_template` (`safe='/~'`), utils.py `SAFE_CHARS = '-._~'` |
| Bucket in path | Same but `/` is also encoded | BC serialize.py, endpoint rules `uriEncode` |
| Canonical URI for signing | The already-encoded path **as sent**: S3 signer does not normalize and does not encode a second time (`S3SigV4Auth._normalize_url_path` returns the path unchanged; the generic `SigV4Auth` runs `remove_dot_segments` and quotes again) | BC auth.py |
| `x-amz-copy-source` | `bucket/key` percent-encoded with safe set `-._~/`; `?versionId=<id>` suffix appended unencoded; string input is split on regex `\?versionId=[^\s]+$`; ARN source rendered as `<arn>/object/<key>` | BC handlers.py `_quote_source_header*`, `VERSION_ID_SUFFIX` |
| Extra query parameter | Smithy-generated SDKs (JS v3 verified; others **UNVERIFIED**) append `x-id=<OperationName>` to the query, e.g. `PUT /{Key+}?x-id=CopyObject`. It is a client hint, not part of the S3 API | JSV3 |

### 4.4 Signed vs sent

| Element | What is signed (SigV4) | Source |
|---|---|---|
| CanonicalURI | URI-encoded absolute path from the `/` after the host up to `?`. `UriEncode`: every byte except `A-Za-z0-9-._~`; space = `%20`; uppercase hex; `/` not encoded in the object key | SIG |
| Normalization | None for S3 (other AWS services normalize per RFC 3986 and double-encode) | SIG; BC auth.py |
| CanonicalQueryString | Each name and value URI-encoded individually, sorted by name after encoding; a valueless sub-resource is signed as `acl=` | SIG |
| Host | `host` header (HTTP/1.1) or `:authority` (HTTP/2) must be signed, plus all `x-amz-*` headers | IAMSIG |
| Presigned URL | Same canonical request with `X-Amz-Algorithm`, `X-Amz-Credential`, `X-Amz-Date`, `X-Amz-Expires` (1..604800 s), `X-Amz-SignedHeaders` in the signed query; payload hash is the constant `UNSIGNED-PAYLOAD` | SIGQ |
| SigV2 (legacy) | CanonicalizedResource = `/<bucket>` + path + the sub-resources `acl, lifecycle, location, logging, notification, partNumber, policy, requestPayment, uploadId, uploads, versionId, versioning, versions, website` plus `response-*` overrides (sorted). Bucket is prefixed even for virtual-hosted requests | SIG2 |

Consequences:
- Bytes of path, query string and Host that the verifier sees must be exactly what the client signed. A proxy that rewrites any of them (dot-segment removal, `//` collapse, `%XX` re-casing or re-encoding, decoding `%2F`, `+` to `%20`, query re-ordering, Host rewrite, style conversion) breaks SigV4 at the backend.
- Normalization hazards observed in backends themselves: MinIO **rejects** keys with `.` or `..` segments (after trimming whitespace in the segment; `\` also counted as separator), keys containing `//`, keys containing NUL, invalid UTF-8, and paths over 32 KiB; `IsValidObjectName` rejects a trailing `/` [MINIO-SRC `hasBadPathComponent`, `IsValidObjectPrefix`, `IsValidObjectName`]. So the set of legal keys is backend-specific; AWS accepts keys MinIO refuses. Ceph/StorageGRID/ECS key rules: **UNVERIFIED**.

## 5. Operation dispatch

### 5.1 Inputs

| Input | Values |
|---|---|
| Method | GET, HEAD, PUT, POST, DELETE (catalog); OPTIONS (CORS preflight, not in catalog) |
| Level | `service` (no bucket), `bucket` (bucket, empty key), `object` (bucket + non-empty key) from section 1.3 |
| Marker | Query parameter **names** that select a sub-resource (table 5.2). Value is empty except the two valued discriminators `list-type=2` and `select-type=2` |
| Discriminating query parameters | `uploadId`, `partNumber`, `id`, `annotationName` |
| Discriminating headers | `x-amz-copy-source` (CopyObject / UploadPartCopy) |
| Endpoint class | regular S3, `s3express-control`, `s3-object-lambda` (section 2) |
| Content-Type | `multipart/form-data` on bucket-level POST = browser form upload (5.5) |

Catalog facts used below: 119 operations; 42 distinct marker names; no optional query parameter shares a name with a marker; the only service-level URIs are `/` and `/WriteGetObjectResponse`.

### 5.2 Marker table (generated from `s3_operations.json`)

`-` = no such operation (request must be treated as unknown). Deprecated wire-identical aliases are folded (5.4).

| Level | Marker | GET | PUT | POST | DELETE |
|---|---|---|---|---|---|
| bucket | `abac` | GetBucketAbac | PutBucketAbac | - | - |
| bucket | `accelerate` | GetBucketAccelerateConfiguration | PutBucketAccelerateConfiguration | - | - |
| bucket | `acl` | GetBucketAcl | PutBucketAcl | - | - |
| bucket | `analytics` | GetBucketAnalyticsConfiguration (with `id`) / ListBucketAnalyticsConfigurations (without) | PutBucketAnalyticsConfiguration | - | DeleteBucketAnalyticsConfiguration |
| bucket | `cors` | GetBucketCors | PutBucketCors | - | DeleteBucketCors |
| bucket | `default-storage-class` | GetBucketDefaultStorageClass | PutBucketDefaultStorageClass | - | - |
| bucket | `delete` | - | - | DeleteObjects | - |
| bucket | `encryption` | GetBucketEncryption | PutBucketEncryption | - | DeleteBucketEncryption |
| bucket | `intelligent-tiering` | GetBucketIntelligentTieringConfiguration (with `id`) / ListBucketIntelligentTieringConfigurations (without) | PutBucketIntelligentTieringConfiguration | - | DeleteBucketIntelligentTieringConfiguration |
| bucket | `inventory` | GetBucketInventoryConfiguration (with `id`) / ListBucketInventoryConfigurations (without) | PutBucketInventoryConfiguration | - | DeleteBucketInventoryConfiguration |
| bucket | `lifecycle` | GetBucketLifecycleConfiguration | PutBucketLifecycleConfiguration | - | DeleteBucketLifecycle |
| bucket | `location` | GetBucketLocation | - | - | - |
| bucket | `logging` | GetBucketLogging | PutBucketLogging | - | - |
| bucket | `metadataAnnotationTable` | - | UpdateBucketMetadataAnnotationTableConfiguration | - | - |
| bucket | `metadataConfiguration` | GetBucketMetadataConfiguration | - | CreateBucketMetadataConfiguration | DeleteBucketMetadataConfiguration |
| bucket | `metadataInventoryTable` | - | UpdateBucketMetadataInventoryTableConfiguration | - | - |
| bucket | `metadataJournalTable` | - | UpdateBucketMetadataJournalTableConfiguration | - | - |
| bucket | `metadataTable` | GetBucketMetadataTableConfiguration | - | CreateBucketMetadataTableConfiguration | DeleteBucketMetadataTableConfiguration |
| bucket | `metrics` | GetBucketMetricsConfiguration (with `id`) / ListBucketMetricsConfigurations (without) | PutBucketMetricsConfiguration | - | DeleteBucketMetricsConfiguration |
| bucket | `notification` | GetBucketNotificationConfiguration | PutBucketNotificationConfiguration | - | - |
| bucket | `object-lock` | GetObjectLockConfiguration | PutObjectLockConfiguration | - | - |
| bucket | `ownershipControls` | GetBucketOwnershipControls | PutBucketOwnershipControls | - | DeleteBucketOwnershipControls |
| bucket | `policy` | GetBucketPolicy | PutBucketPolicy | - | DeleteBucketPolicy |
| bucket | `policyStatus` | GetBucketPolicyStatus | - | - | - |
| bucket | `publicAccessBlock` | GetPublicAccessBlock | PutPublicAccessBlock | - | DeletePublicAccessBlock |
| bucket | `replication` | GetBucketReplication | PutBucketReplication | - | DeleteBucketReplication |
| bucket | `requestPayment` | GetBucketRequestPayment | PutBucketRequestPayment | - | - |
| bucket | `session` | CreateSession | - | - | - |
| bucket | `tagging` | GetBucketTagging | PutBucketTagging | - | DeleteBucketTagging |
| bucket | `uploads` | ListMultipartUploads | - | - | - |
| bucket | `versioning` | GetBucketVersioning | PutBucketVersioning | - | - |
| bucket | `versions` | ListObjectVersions | - | - | - |
| bucket | `website` | GetBucketWebsite | PutBucketWebsite | - | DeleteBucketWebsite |
| object | `acl` | GetObjectAcl | PutObjectAcl | - | - |
| object | `annotation` | GetObjectAnnotation (with `annotationName`) / ListObjectAnnotations (without) | PutObjectAnnotation | - | DeleteObjectAnnotation |
| object | `attributes` | GetObjectAttributes | - | - | - |
| object | `encryption` | - | UpdateObjectEncryption | - | - |
| object | `legal-hold` | GetObjectLegalHold | PutObjectLegalHold | - | - |
| object | `part` | GetPart | - | - | - |
| object | `renameObject` | - | RenameObject | - | - |
| object | `restore` | - | - | RestoreObject | - |
| object | `retention` | GetObjectRetention | PutObjectRetention | - | - |
| object | `select` (+ `select-type=2`) | - | - | SelectObjectContent | - |
| object | `tagging` | GetObjectTagging | PutObjectTagging | - | DeleteObjectTagging |
| object | `torrent` | GetObjectTorrent | - | - | - |
| object | `uploads` | - | - | CreateMultipartUpload | - |
| bucket | (none) + `list-type=2` | ListObjectsV2 | - | - | - |

### 5.3 Decision procedure

Apply in order. "REJECT/UNKNOWN" means: not an operation in the catalog; policy decides (default deny).

1. **Endpoint class.** If the host is an `s3-control`/Outposts-control host -> not this API (section 2.2). If website endpoint -> website semantics (2.1), only GET/HEAD object-level.
2. **Method.** `OPTIONS` -> CORS preflight (5.5). Methods other than GET/HEAD/PUT/POST/DELETE -> REJECT/UNKNOWN.
3. **Level** from section 1.3.
4. **Parse the query** into (name, value) pairs after one percent-decode of each; names are case-sensitive. Collect `M` = set of names that are markers in table 5.2.
5. If `|M| > 1` -> REJECT/UNKNOWN (no catalog operation carries two markers; `select` + `select-type` is one marker plus a valued discriminator).
6. **Service level:**
   - `GET`, `M` empty -> `ListDirectoryBuckets` if endpoint class is `s3express-control`, else `ListBuckets`.
   - `POST /WriteGetObjectResponse` on an `s3-object-lambda` host -> `WriteGetObjectResponse`.
   - anything else -> REJECT/UNKNOWN (see 5.5 for non-S3 APIs that on-prem stores expose here).
7. **`|M| = 1`:** look up (level, marker, method) in table 5.2; `-` -> REJECT/UNKNOWN. Then:
   - marker in {`analytics`, `intelligent-tiering`, `inventory`, `metrics`} and method GET: `id` present -> `GetBucket<X>Configuration`; absent -> `ListBucket<X>Configurations`.
   - marker `annotation`, method GET: `annotationName` present -> `GetObjectAnnotation`; absent -> `ListObjectAnnotations`.
   - marker `select`: require `select-type=2`, else REJECT/UNKNOWN.
   - marker `part` (GET object): `GetPart`; requires `uploadId` and `partNumber`.
8. **`M` empty, bucket level:**
   - `GET`: `list-type=2` -> `ListObjectsV2`; `list-type` absent -> `ListObjects` (V1); `list-type` with any other value -> REJECT/UNKNOWN (AWS behaviour for other values **UNVERIFIED**).
   - `HEAD` -> `HeadBucket`; `PUT` -> `CreateBucket`; `DELETE` -> `DeleteBucket`.
   - `POST` with `Content-Type: multipart/form-data` -> POST Object form upload (5.5); otherwise REJECT/UNKNOWN.
9. **`M` empty, object level** (let `U` = `uploadId` present, `N` = `partNumber` present, `C` = `x-amz-copy-source` header present):

   | Method | Condition | Operation |
   |---|---|---|
   | GET | `U` | `ListParts` |
   | GET | not `U` (with or without `N`, `versionId`, `response-*`) | `GetObject` |
   | HEAD | not `U` | `HeadObject` |
   | HEAD | `U` | REJECT/UNKNOWN |
   | DELETE | `U` | `AbortMultipartUpload` |
   | DELETE | not `U` | `DeleteObject` |
   | POST | `U` | `CompleteMultipartUpload` |
   | POST | not `U` | REJECT/UNKNOWN |
   | PUT | `U` and `N` and `C` | `UploadPartCopy` |
   | PUT | `U` and `N` and not `C` | `UploadPart` |
   | PUT | exactly one of `U`, `N` | REJECT/UNKNOWN (AWS behaviour **UNVERIFIED**) |
   | PUT | neither, `C` | `CopyObject` |
   | PUT | neither, not `C` | `PutObject` |

This procedure was executed against all 119 catalog operations (each built from its markers, required query parameters and required headers, and again with every optional query parameter added): 0 mismatches.

Server-side precedence when a request violates the assumptions above (two markers; a marker with a non-empty value such as `?acl=x`; marker names in different case such as `?ACL`, `?uploadid`; duplicated parameters; `x-amz-copy-source` on a sub-resource PUT) is **UNVERIFIED for every backend** and may differ between AWS, MinIO, Ceph, StorageGRID and ECS. These are the inputs where a proxy and a backend can classify the same request differently.

### 5.4 Resolution of every group in `dispatch_ambiguities.json`

| Group | Operations | Discriminator |
|---|---|---|
| `DELETE object ?` | AbortMultipartUpload, DeleteObject | `uploadId` query parameter present -> Abort |
| `PUT object ?` | CopyObject, PutObject, UploadPart, UploadPartCopy | `uploadId`+`partNumber` (part ops) x `x-amz-copy-source` header (copy ops); step 9 |
| `GET object ?` | GetObject, ListParts | `uploadId` present -> ListParts. (`partNumber` alone stays GetObject: it reads one part of a completed object) |
| `GET object ?annotation` | GetObjectAnnotation, ListObjectAnnotations | `annotationName` present -> Get |
| `GET bucket ?analytics` | Get.../List...AnalyticsConfiguration(s) | `id` present -> Get |
| `GET bucket ?intelligent-tiering` | Get.../List...IntelligentTieringConfiguration(s) | `id` present -> Get |
| `GET bucket ?inventory` | Get.../List...InventoryConfiguration(s) | `id` present -> Get |
| `GET bucket ?metrics` | Get.../List...MetricsConfiguration(s) | `id` present -> Get |
| `GET bucket ?lifecycle` | GetBucketLifecycle, GetBucketLifecycleConfiguration | **Not distinguishable on the wire.** GetBucketLifecycle is a deprecated SDK alias (catalog `deprecated: true`); treat as GetBucketLifecycleConfiguration |
| `PUT bucket ?lifecycle` | PutBucketLifecycle, PutBucketLifecycleConfiguration | Same request line; deprecated alias. Both bodies have root `LifecycleConfiguration` (old schema: rule-level `Prefix`; new: `Filter`). Treat as PutBucketLifecycleConfiguration and accept both body shapes |
| `GET bucket ?notification` | GetBucketNotification, GetBucketNotificationConfiguration | Not distinguishable; deprecated alias; treat as ...Configuration |
| `PUT bucket ?notification` | PutBucketNotification, PutBucketNotificationConfiguration | Same request line; deprecated alias; body root `NotificationConfiguration` in both (old schema: single `TopicConfiguration`/`QueueConfiguration`/`CloudFunctionConfiguration`); treat as ...Configuration |
| `GET service ?` | ListBuckets, ListDirectoryBuckets | Endpoint host: `s3express-control...` -> ListDirectoryBuckets; otherwise ListBuckets. On-prem: always ListBuckets |

A fourteenth, implicit group not listed in the file because one member has a valued marker: `GET bucket` with no marker = ListObjects (V1) vs `list-type=2` = ListObjectsV2 (step 8).

### 5.5 Requests that exist on the wire but not in the botocore catalog

| Request | Recognition | Notes | Source |
|---|---|---|---|
| POST Object (browser form upload) | `POST` at bucket level, `Content-Type: multipart/form-data`, no marker | Bucket from URL; **key is the form field `key` in the body**; `${filename}` in any field is replaced by the uploaded file's name (text after the last `/` or `\`); auth is in form fields (`policy`, `x-amz-signature`...), not headers; without `policy` the request is anonymous; `file` must be the last field; `success_action_redirect` makes S3 redirect the client to an arbitrary URL | POST |
| CORS preflight | `OPTIONS` on any bucket/object path with `Origin` and `Access-Control-Request-Method` | Unauthenticated by design; evaluated against the bucket CORS configuration | legacy page removed from docs; details **UNVERIFIED** |
| Presigned requests | Any catalog operation with `X-Amz-Algorithm`/`X-Amz-Signature` (SigV4) or `AWSAccessKeyId`/`Signature`/`Expires` (SigV2) in the query instead of an `Authorization` header | These names are not markers; dispatch is unchanged | SIGQ, SIG2 |
| `x-id=<Op>` query parameter | Present on most requests from Smithy-based SDKs | Must be ignored for dispatch; it is client-controlled and can name a different operation than the one dispatched | JSV3 |
| `response-*` query parameters | GetObject/HeadObject only | Override response headers (`response-content-type`, `-disposition`, `-encoding`, `-language`, `-cache-control`, `-expires`) | catalog; SIG2 |
| Vendor/extension APIs on the same listener | MinIO: everything under `/minio/` (reserved bucket name; admin, health, metrics); STS as `POST /` with form `Action=AssumeRole...`. Ceph: "S3, IAM and STS APIs can be accessed via the same endpoint"; Swift API under `rgw_swift_url_prefix`; admin API | Not S3 operations; fall to REJECT/UNKNOWN in 5.3 unless explicitly modelled. Path prefixes and defaults other than the quoted Ceph sentence and MinIO's reserved bucket are **UNVERIFIED** | MINIO-SRC, CEPH-STS, CEPH-CFG |
| Marker names newer than the catalog, or vendor-specific markers | unknown query name on a known path | Backend may dispatch on it while the proxy sees a plain GetObject/PutObject/ListObjects. Vendor-specific sub-resources (e.g. StorageGRID, ECS, Ceph extensions) not enumerated: **UNVERIFIED / open** | - |

## 6. Ambiguity and confusion hazards

| # | Hazard | Detail | Source |
|---|---|---|---|
| H1 | Multiple sources of "host" | TLS SNI, HTTP/1.1 `Host`, HTTP/2 `:authority`, absolute-form request-target (`GET http://other/...`), `X-Forwarded-Host`. They can differ in one request. SigV4 signs `host`/`:authority`. MinIO prefers the absolute-form URL host over `Host` (`getHost`). RFC 9112 3.2.2 requires servers to prefer the absolute-form authority. Also: port suffix, trailing dot, upper case, IPv4/IPv6 literal hosts | MINIO-SRC `api-router.go`; IAMSIG; RFC9112 (not fetched) |
| H2 | Style confusion (bucket in both host and path) | (a) Virtual-hosted request `Host: A.<endpoint>`, path `/B/k` = key `B/k` in bucket A, not bucket B. (b) Host not under any domain the proxy knows: AWS -> bucket = whole host; MinIO -> path-style. If the proxy's domain list differs from the backend's, one side reads bucket A and the other bucket B. (c) Overlapping domains (`s3.example.com` and `eu.s3.example.com`): bucket `eu` vs endpoint. (d) MinIO's `{bucket:.+}` host match accepts dotted prefixes | VH; MINIO-SRC |
| H3 | Path normalization by the proxy | Any of: resolving `.`/`..`, collapsing `//`, stripping the trailing `/`, decoding `%2F`, re-casing `%xx`, converting `\` to `/`, stripping `;params`, decoding twice, treating `+` as space. Each changes the addressed key and/or breaks the signature (4.2, 4.4). Conversely a policy evaluated on the raw (undecoded) path is bypassable with `%2F`, `%2E%2E`, mixed-case hex, etc. Keys starting with `/` produce request-targets starting with `//` | SIG; OK |
| H4 | `x-amz-copy-source` (CopyObject, UploadPartCopy) | Names a second bucket/key that must be authorized for read. Forms: `<bucket>/<key>`, `/<bucket>/<key>` (pattern `\/?.+\/.+`), `arn:aws:s3:<region>:<acct>:accesspoint/<ap>/object/<key>`, `arn:aws:s3-outposts:<region>:<acct>:outpost/<op-id>/object/<key>`; optional `?versionId=<id>` suffix; "The value must be URL-encoded". Source may be a directory bucket (`...--x-s3/<key>`). Bucket = text before the first `/` after one percent-decode (for ARN forms: up to `/object/`). Companion headers: `x-amz-copy-source-range`, `-if-*`, `x-amz-copy-source-server-side-encryption-customer-*`, `x-amz-source-expected-bucket-owner`. Whether backends accept an unencoded value, or decode `+` as space here: **UNVERIFIED** | COPY; BC handlers.py |
| H5 | `x-amz-rename-source` (RenameObject, `PUT ?renameObject`) | Same pattern `\/?.+\/.+`; source key is moved (read + delete on source). Whether it carries the bucket or only the key: **UNVERIFIED** | REN; catalog |
| H6 | Keys inside bodies | `POST /<bucket>?delete` (DeleteObjects): up to 1000 `<Object><Key>...</Key><VersionId>` entries, XML-entity-encoded; the URL carries no key, so URL-based key policy does not see them. POST Object form: key in form field (5.5). `CompleteMultipartUpload`: part list only (key in URL) | DELS; OK; POST |
| H7 | Other buckets / external resources inside bodies | `PutBucketReplication`: `Rule/Destination/Bucket` (ARN), `Destination/Account`, `Role`, `ReplicaKmsKeyID`. `PutBucketLogging`: `LoggingEnabled/TargetBucket` (+ `TargetPrefix`, grants). `PutBucketInventoryConfiguration` / `PutBucketAnalyticsConfiguration`: `.../S3BucketDestination/Bucket` (ARN) + account id. `PutBucketNotificationConfiguration`: SNS/SQS/Lambda ARNs. `RestoreObject`: `OutputLocation/S3/BucketName` (+ prefix, ACL, KMS). `PutBucketWebsite`: `RedirectAllRequestsTo/HostName`, routing-rule `Redirect/HostName`, `ErrorDocument/Key`. `PutBucketPolicy`: JSON with principals and resource ARNs. ACL bodies: grantee IDs/URIs. `PutBucketEncryption`, `UpdateObjectEncryption`: KMS key ids. Metadata-table ops: `TableBucketArn`, `Role`, `KmsKeyArn`. `CreateBucket`: location/tags | catalog `s3_xml_bodies.json` |
| H8 | ARNs as bucket identifiers | SDK-level `Bucket=arn:...` is converted to a hostname (section 2); "Path-style addressing cannot be used with ARN buckets". ARNs do appear, percent-encoded (`:` = `%3A`, `/` = `%2F`), in `x-amz-copy-source` and in S3 Control paths. With a custom endpoint the SDK sends `Host: <ap-name>-<account-id>.<endpoint>` for an access-point ARN, which a naive virtual-host parser reads as bucket `<ap-name>-<account-id>`. Aliases (`-s3alias`, `--ol-s3`, `--op-s3`, `--xa-s3`) look like bucket names but resolve to a different underlying bucket | BC endpoint rules; AP |
| H9 | Query parameters that select or reference resources | `versionId` (targets a specific version; on GET/HEAD/DELETE object and most object sub-resources), `uploadId`, `partNumber`, list scoping (`prefix`, `delimiter`, `marker`, `start-after`, `key-marker`, `version-id-marker`, `upload-id-marker`, `continuation-token`, `encoding-type`), `id`, `annotationName`, `response-*`, `bucket-region`, `x-id`, presign parameters. List operations address many keys through `prefix` rather than the path | catalog `query_to_operations.json` |
| H10 | Headers that reference other resources or widen effect | `x-amz-copy-source*`, `x-amz-rename-source*`, `x-amz-website-redirect-location` (stored redirect target), `x-amz-grant-*` and `x-amz-acl` (ACL change inside a PutObject/CreateBucket/Copy), `x-amz-server-side-encryption-aws-kms-key-id`, `x-amz-expected-bucket-owner`, `x-amz-source-expected-bucket-owner`, `x-amz-bucket-namespace`, `x-amz-request-route`/`-token` (Object Lambda), `x-emc-namespace` (ECS, **UNVERIFIED**), `x-amz-account-id` (S3 Control) | catalog `header_to_operations.json`; BC s3control |
| H11 | Same wire request, different operation per endpoint | `GET /` = ListBuckets vs ListDirectoryBuckets; website endpoint `GET /` = index document vs ListObjects; S3 Control and Object Lambda hosts use different APIs | section 2 |
| H12 | Legacy/relaxed bucket names | Uppercase, `_`, `:` (Ceph tenant), >63 chars are legal on some backends; a proxy validating only against current AWS rules rejects valid legacy traffic, and case-folding a path-style bucket name changes the target (bucket names are case-sensitive in path-style on backends that allow uppercase; **UNVERIFIED** per backend) | BN; CEPH-MT; SG-BKT |
| H13 | Redirect responses | Wrong-region path-style requests return 301 / virtual-hosted 307 pointing to another endpoint; clients may follow them around the proxy | VH |
| H14 | XML-unsafe keys | Control characters cannot be represented in XML 1.0 lists/bodies; listings need `encoding-type=url` (then keys in responses are URL-encoded); CR/LF handling needs entities | OK; LV2 |

## 7. Open questions (need lab tests against each target backend)

1. AWS and each on-prem store: behaviour for two markers, marker with value, marker-name case variants, duplicate query names, `list-type` other than 2, exactly one of `uploadId`/`partNumber` on PUT.
2. `+` in the path, lowercase `%xx`, `%2F` vs `/`, double-encoded sequences, invalid UTF-8, NUL: accepted? how canonicalized for signature verification? (per backend)
3. `/bucket` vs `/bucket/` vs `/bucket//`; empty path with absolute-form target.
4. Ceph, StorageGRID, ECS: exact host-matching algorithm and fallback when Host matches no configured domain; ECS namespace-in-host and `x-emc-namespace`.
5. Vendor-specific sub-resource markers, headers and non-S3 APIs on the same listener (MinIO admin/STS, Ceph Swift/admin/STS/IAM, StorageGRID and ECS extensions) - complete enumeration.
6. `x-amz-copy-source` parsing per backend (unencoded values, leading slash, `+`, Ceph `tenant:bucket`, versionId placement) and `x-amz-rename-source` content.
7. HTTP/2 to the proxy: `:authority` vs `Host` precedence on BIG-IP and what BIG-IP forwards; whether BIG-IP exposes the raw, un-normalized request-target bytes to policy code (not researched here).
8. CORS preflight (`OPTIONS`) exact semantics; current AWS documentation page for it not located.

## Firewall requirements derived

1. The firewall MUST hold an explicit, per-listener list of endpoint domains (and their addressing mode: path-only, or path + virtual-hosted) that is identical to the backend's configured list (`MINIO_DOMAIN`, `rgw_dns_name`/zonegroup hostnames, StorageGRID S3 endpoint domain names, ECS base URLs, or the AWS endpoint patterns of section 2). Test: for each configured domain `d`, `Host: d` parses as path-style and `Host: b.d` as virtual-hosted with bucket `b`.
2. The firewall MUST reject (default) any request whose effective host is neither a configured endpoint domain nor `<bucket>.<configured domain>`; it MUST NOT silently fall back to path-style or to "bucket = host". Test: `Host: x.unknown.tld` with path `/victim/key` is rejected.
3. The effective host MUST be derived by one documented precedence (absolute-form request-target authority, else `Host`/`:authority`), then lowercased, port and one trailing dot removed. Requests where SNI, `Host`/`:authority` and absolute-form authority are not consistent (same host after normalization) MUST be rejected. Test: absolute-form target with a different `Host` header is rejected.
4. The firewall MUST ignore `X-Forwarded-Host` and similar client-supplied headers for addressing and MUST NOT forward them in a way the backend could use for addressing. Test: request with `X-Forwarded-Host: other-bucket.<domain>` is classified by `Host` only.
5. When several configured domains match as suffixes, the longest MUST win; the bucket label(s) are the remainder. Test: domains `s3.x` and `eu.s3.x`, `Host: eu.s3.x` = endpoint (path-style), `Host: b.eu.s3.x` = bucket `b`.
6. In virtual-hosted style the entire path after the first `/` is the key; the first path segment MUST NOT be interpreted as a bucket. Test: `Host: a.<d>`, `GET /b/k` yields bucket `a`, key `b/k`.
7. In path-style the bucket is the bytes between the first and second `/`; `/` alone is service level; `/<bucket>` and `/<bucket>/` are bucket level; anything after the second `/` (including a further leading `/`) is the key. Test vectors: `/`, `/b`, `/b/`, `/b//`, `/b//k`, `/b/k/`.
8. The firewall MUST extract bucket and key from the raw request-target bytes and MUST NOT apply dot-segment removal, duplicate-slash collapsing, trailing-slash stripping, backslash conversion, path-parameter stripping or case folding before extraction or before forwarding. Test: keys `a//b`, `a/./b`, `a/../b`, `/a`, `a/`, `a\b`, `a;b` reach the backend byte-identical and are reported verbatim to policy.
9. The key presented to policy MUST be the result of exactly one percent-decode of the raw key bytes; policy MUST NOT be evaluated on the undecoded form. Test: `%2F`, `%2f`, `%2E%2E`, `%252F`, `%00` decode to `/`, `/`, `..`, `%2F`, NUL respectively and prefix rules behave accordingly.
10. The request line (path and query string) and the Host value MUST be forwarded byte-for-byte unchanged (no re-encoding, no hex re-casing, no parameter re-ordering, no `+`/`%20` substitution, no style conversion), unless the firewall re-signs the request. Test: SigV4 signature computed by the client verifies at the backend for the key set of requirement 8 plus keys containing space, `+`, `%`, `?`, `#`, `&`, `=`, non-ASCII UTF-8.
11. The firewall MUST reject requests with malformed percent-encoding in path or query (`%` not followed by two hex digits) and MUST have a configurable policy (default reject) for decoded keys that are not valid UTF-8, exceed 1024 bytes, are empty where a key is required, or contain NUL/control characters.
12. A bare `+` in the path MUST be handled by a configurable policy with default reject (its meaning is backend-dependent); it MUST never be rewritten. Test: `GET /b/a+b` is rejected by default; `GET /b/a%2Bb` and `GET /b/a%20b` yield keys `a+b` and `a b`.
13. The firewall MUST validate the extracted bucket name against a configurable profile: (a) current AWS general-purpose rules G1-G8, (b) directory-bucket rules D1-D6, (c) alias suffixes (`-s3alias`, `--ol-s3`, `--op-s3`, `--xa-s3`), (d) legacy/relaxed `^[A-Za-z0-9._-]{1,255}$`, (e) Ceph `tenant:bucket`. Default profile (a). A `%` in the path-style bucket segment MUST be rejected. Test: `Ab`, `a_b`, `a..b`, `192.168.5.4`, `xn--a`, `a%2Fb` rejected under (a).
14. Bucket names MUST be compared case-sensitively as extracted in path-style, and as lowercased host labels in virtual-hosted style; the firewall MUST NOT case-fold a path-style bucket. Test: `/Bucket/k` is not matched by a rule for `bucket`.
15. For TLS virtual-hosted service the listener certificate MUST cover `<domain>` and `*.<domain>` for every configured domain; the firewall MUST support dotted bucket names via path-style and document that they cannot be served virtual-hosted over TLS.
16. Operation identification MUST follow the decision procedure of section 5.3 using method, level, query marker names, `uploadId`/`partNumber`/`id`/`annotationName` presence, `list-type`/`select-type` values, `x-amz-copy-source` presence and endpoint class. Test: every one of the 119 catalog operations, built from its catalog definition, is identified correctly (reference harness: 0 mismatches).
17. Requests that do not map to exactly one operation MUST be classified UNKNOWN and denied by default: more than one marker; marker not defined for that method/level; unknown method; `POST` object without `uploads`/`uploadId`/marker; `PUT` object with exactly one of `uploadId`/`partNumber`; `list-type` not equal to 2; `select` without `select-type=2`.
18. Query parameter names MUST be matched case-sensitively after one percent-decode; a request containing a case variant of a known marker or discriminator (`ACL`, `Uploads`, `uploadid`, `versionid`, `partnumber`), a duplicated marker/discriminator name, or a marker with a non-empty value MUST be rejected by default. Test: `?ACL`, `?acl&acl`, `?acl=x`, `?uploadId=a&uploadId=b`, `?%61cl` (decodes to `acl`, treated as marker).
19. Query parameter names that are neither in the catalog (markers + parameters), nor presign parameters, nor an explicitly allowlisted extension MUST cause UNKNOWN classification (default deny), so that sub-resources newer than the catalog or vendor-specific ones cannot be smuggled as plain object/bucket operations. The allowlist MUST be configurable per backend type.
20. The `x-id` query parameter MUST be ignored for dispatch and MUST NOT be exposed to policy as the operation name. Test: `PUT /b/k?x-id=GetObject` is PutObject.
21. Deprecated aliases MUST be folded: `?lifecycle` GET/PUT = Get/PutBucketLifecycleConfiguration; `?notification` GET/PUT = Get/PutBucketNotificationConfiguration. `GET /` MUST be ListBuckets except on an `s3express-control` endpoint class (ListDirectoryBuckets).
22. For CopyObject and UploadPartCopy the firewall MUST parse `x-amz-copy-source`: strip one optional leading `/`; split an optional trailing `?versionId=<id>`; percent-decode once; recognise the plain form (`<bucket>/<key>`, split at the first `/`) and the ARN forms (`.../accesspoint/<name>/object/<key>`, `.../outpost/<id>/object/<key>`); validate the source bucket per requirement 13; and evaluate read policy on (source bucket, source key, source version) in addition to write policy on the destination. Unparseable values MUST be rejected. Multiple `x-amz-copy-source` headers MUST be rejected. Test vectors: `b/k`, `/b/k`, `b/a%2Fb`, `b/k?versionId=v`, `b/k%3FversionId%3Dv` (key contains the literal text), AP ARN form, missing key, empty bucket.
23. The same requirement applies to `x-amz-rename-source` on `PUT ?renameObject` (source needs read+delete policy).
24. For `POST ?delete` (DeleteObjects) the firewall MUST parse the XML body, XML-entity-decode each `<Key>` (and `<VersionId>`), and evaluate delete policy per key against the URL's bucket; bodies that cannot be fully parsed, exceed 1000 objects, or exceed a configured size MUST be rejected. Test: a body mixing an allowed and a denied key is denied (or filtered) according to policy, never passed unchecked.
25. For bucket-level `POST` with `multipart/form-data` (POST Object) the firewall MUST either deny by default or parse the form and take the key from the `key` field (applying `${filename}` substitution from the file part's filename, text after the last `/` or `\`), and treat form-field credentials as the authentication. Test: form upload with `key=secret/${filename}` is evaluated as key `secret/<filename>`.
26. Operations whose bodies reference other buckets or external resources (`PutBucketReplication`, `PutBucketLogging`, `PutBucketInventoryConfiguration`, `PutBucketAnalyticsConfiguration`, `PutBucketNotificationConfiguration`, `RestoreObject` with `OutputLocation`, `PutBucketWebsite`, `PutBucketPolicy`, ACL puts, metadata-table configuration ops) MUST be individually addressable in policy (allow/deny per operation), and where allowed the referenced target (destination bucket ARN, `TargetBucket`, `BucketName`, redirect `HostName`) MUST be extractable for policy. Default: deny.
27. Headers that change scope beyond the addressed object MUST be visible to policy and deniable: `x-amz-website-redirect-location`, `x-amz-acl`, `x-amz-grant-*`, `x-amz-server-side-encryption-aws-kms-key-id`, `x-amz-copy-source-*`, vendor namespace/tenant headers (e.g. `x-emc-namespace`).
28. List operations MUST expose `prefix`, `delimiter`, start markers and `versionId`-family parameters to policy after one percent-decode, because they select keys not present in the path. `versionId` on object operations MUST be exposed as part of the addressed resource.
29. Hosts of non-data-plane or differently-structured AWS APIs (`*.s3-control*`, `s3-outposts.*`, `*.s3-object-lambda.*`, `*.s3-website[-.]*`, `*.accesspoint.s3-global.*`, `*.s3-accesspoint*`, `*.s3express-*`, `*.s3-accelerate*`) MUST each be either explicitly modelled with their own bucket/resource extraction (section 2) or rejected; they MUST NOT be parsed with the generic virtual-hosted rule. Test: `Host: ap-123456789012.s3-accesspoint.us-east-1.amazonaws.com` is not classified as bucket `ap-123456789012`.
30. With a custom (on-prem) endpoint, hosts of the form `<name>-<12 digits>.<domain>` produced by SDKs for access-point ARNs MUST be rejected unless access points are explicitly enabled for that backend.
31. Non-S3 APIs reachable on the same listener (MinIO `/minio/...` and STS `POST /`, Ceph Swift/admin/STS/IAM, vendor management paths) MUST be denied by default and only enabled through explicit, separately modelled rules. Test: `GET /minio/health/live`, `POST /` with `Action=AssumeRole`, `GET /swift/v1` are denied in the default profile.
32. `OPTIONS` requests MUST be handled by an explicit rule (allow as CORS preflight without authentication, or deny); they MUST NOT be dispatched through the S3 operation table.
33. Website-endpoint semantics (unauthenticated GET/HEAD, index documents, redirects) MUST NOT be reachable through an S3 API listener; if a website domain is configured it MUST be a separate profile restricted to GET/HEAD at object level.
34. The firewall MUST log, for every request, the raw host, raw path, raw query, the derived (style, bucket, decoded key, operation, secondary resources from requirements 22-26) so that proxy/backend classification differences can be audited against backend access logs.
35. Every behaviour marked UNVERIFIED in this document that affects classification (section 7 items 1-6) MUST be resolved by a differential test (same request to the firewall parser and to each supported backend) before the corresponding backend type is declared supported.
