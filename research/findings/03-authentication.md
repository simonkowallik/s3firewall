# 03 — S3 Authentication (SigV4 and everything adjacent)

Research date: 2026-12-09. Scope: requirements research for an S3 firewall on F5 BIG-IP in front of AWS S3 / MinIO / Ceph RGW / StorageGRID / ECS. No design, no code.

Conventions
- `[Sn]` = source, listed in section 10. Claims without a tag are direct consequences of the cited grammar.
- **UNVERIFIED** = not confirmed against a primary source in this session (reason given).
- **VERIFIED-BY-COMPUTATION** = recomputed locally against AWS's published test vectors (header GET example, presigned GET example, first streaming chunk); all three signatures matched.
- Note on URLs: the AWS S3 SigV4 pages formerly under `/AmazonS3/latest/API/sig*.html` returned a redirect to the API index during this session; the same content was read from `/AmazonS3/latest/developerguide/<page>.md`. Citations use the developerguide path.

---

## 1. Authentication carriers

### 1.1 Carrier detection matrix (what a firewall sees)

| # | Carrier | Discriminator on the wire | Access key location | Status |
|---|---|---|---|---|
| A | SigV4 header | `Authorization: AWS4-HMAC-SHA256 ...` | `Credential=` | Current standard [S1] |
| B | SigV4 query (presigned URL) | query has `X-Amz-Algorithm=AWS4-HMAC-SHA256` + `X-Amz-Signature` | `X-Amz-Credential` | Current [S2] |
| C | SigV4A header / query | `AWS4-ECDSA-P256-SHA256`, `X-Amz-Region-Set` | `Credential=` (no region in scope) | AWS only (MRAP) [S3][S4] |
| D | SigV2 header | `Authorization: AWS <AKID>:<base64>` | before `:` | Legacy [S5] |
| E | SigV2 query | query has `AWSAccessKeyId`, `Signature`, `Expires` | `AWSAccessKeyId` | Legacy [S5] |
| F | POST form (browser upload) | `POST` to bucket URL, `Content-Type: multipart/form-data`; auth fields are in the **body** | form field `x-amz-credential` (V4) / `AWSAccessKeyId` (V2) | Current [S6][S7] |
| G | Anonymous | none of the above | — | Allowed only where bucket policy/ACL permits |
| H | STS session token (modifier of A–F) | `x-amz-security-token` header / `X-Amz-Security-Token` query / form field | — | Current [S1][S2][S7] |
| I | S3 Express session (modifier of A/B/F) | `x-amz-s3session-token` header / `X-Amz-S3session-Token` query | — | AWS directory buckets only [S8][S9] |
| J | STS API call on the S3 endpoint | `POST /` (or query) with `Action=AssumeRole*&Version=2011-06-15` | none (web identity) or SigV4 service `sts` | MinIO, Ceph RGW [S10][S11] |
| K | Other schemes on same port | `Authorization: Bearer <JWT>` (MinIO internal/admin) | — | MinIO-specific [S12] |

Reference detection order used by MinIO (`getRequestAuthType`): SigV2 header → SigV2 presign (`AWSAccessKeyId` in query) → streaming signed (`x-amz-content-sha256` value + PUT) → streaming signed trailer → streaming unsigned trailer → SigV4 header → SigV4 presign (`X-Amz-Credential` in query) → JWT → POST policy (`multipart/form-data` + POST) → STS (`Action` in query) → anonymous (no `Authorization` header) → unknown [S12]. Lesson: the *payload-mode header* participates in auth-type selection; see section 7 for the bypasses this caused.

### 1.2 SigV4 Authorization header (A)

```
Authorization   = "AWS4-HMAC-SHA256" SP Credential "," [SP] SignedHeaders "," [SP] Signature
Credential      = "Credential=" AccessKeyId "/" Date "/" Region "/" Service "/aws4_request"
SignedHeaders   = "SignedHeaders=" header-name *( ";" header-name )      ; lowercase, sorted
Signature       = "Signature=" 64HEXDIG-lowercase
Date            = YYYYMMDD            ; must equal date part of x-amz-date
Service         = "s3" | "s3express" | "s3-object-lambda" | "s3-outposts" | "sts"
```
- No comma between algorithm and `Credential`; the other elements are comma-separated [S13]. AWS's own examples show both `", "` and `","` separators [S1][S14]; a parser must accept optional whitespace after commas. MinIO strips all spaces before parsing [S12].
- `Signature` is "64 lowercase hexadecimal characters" [S1].
- Request time is taken from `x-amz-date` (`YYYYMMDD'T'HHMMSS'Z'`) or HTTP `Date`; "If both headers are present, `x-amz-date` takes precedence" [S1].
- `x-amz-content-sha256` "is required for all AWS Signature Version 4 requests" to S3 [S14].
- Element order other than Credential/SignedHeaders/Signature: **UNVERIFIED** whether AWS accepts it (all SDKs emit this order).
- S3 Object Lambda requests are signed with service `s3-object-lambda` [S15].

### 1.3 SigV4 query string / presigned URL (B)

| Parameter | Format |
|---|---|
| `X-Amz-Algorithm` | `AWS4-HMAC-SHA256` |
| `X-Amz-Credential` | `<AKID>/<YYYYMMDD>/<region>/<service>/aws4_request`, `/` sent as `%2F` |
| `X-Amz-Date` | `YYYYMMDD'T'HHMMSS'Z'` |
| `X-Amz-Expires` | integer seconds, min 1, max 604800 |
| `X-Amz-SignedHeaders` | `host[;h2;...]`, `;` often sent as `%3B` |
| `X-Amz-Signature` | 64 lowercase hex |
| `X-Amz-Security-Token` | present iff STS credentials; must be in the URL "if using credentials sourced from the STS service" |

Source: [S2]. Canonical-request differences vs header auth [S2]: payload hash is the constant `UNSIGNED-PAYLOAD`; canonical query string contains **all** query parameters except `X-Amz-Signature`; `host` must be signed; "If you add a signed header that is also a signed query parameter, and they differ in value, you will receive an `InvalidRequest` error".

### 1.4 SigV4A (C)

- Algorithm token `AWS4-ECDSA-P256-SHA256`; credential scope is `YYYYMMDD/<service>/aws4_request` (no region); regions carried in signed header/param `X-Amz-Region-Set` = comma-separated list, `*` wildcards allowed (e.g. `us-west-*`, `*`) [S3][S13].
- Key pair is derived deterministically from the secret access key (`AWS4A` || secret, KDF counter loop over P-256) — so the verifier needs the secret key or the derived public key [S3].
- Required for S3 Multi-Region Access Points: "Multi-Region Access Point requests must be signed by using Signature Version 4A" [S4].
- Streaming variants: `STREAMING-AWS4-ECDSA-P256-SHA256-PAYLOAD[-TRAILER]` [S1].
- Signature is `base16(ECDSA-Sign(k, string-to-sign))` [S3]. Encoding detail (DER, variable length ~140–144 hex chars, therefore not 64 hex): **UNVERIFIED** (from aws-c-auth knowledge, not re-fetched).
- On-prem stores: no evidence found of SigV4A support in MinIO / Ceph RGW docs or MinIO source (`signV4Algorithm` is the only V4 algorithm accepted in the presign parser [S12]). A firewall for on-prem backends can reject it; for AWS MRAP it must pass it.

### 1.5 SigV2 (D, E)

```
Authorization = "AWS" SP AWSAccessKeyId ":" Base64( HMAC-SHA1( SecretKey, StringToSign ) )
StringToSign  = HTTP-Verb "\n" Content-MD5 "\n" Content-Type "\n" Date "\n"
                CanonicalizedAmzHeaders CanonicalizedResource
Query form    : ?AWSAccessKeyId=<akid>&Expires=<unix-epoch-seconds>&Signature=<urlencoded base64>
                (StringToSign uses Expires in place of Date)
```
Source: [S5]. Security-relevant properties:
- HMAC-SHA1; the secret key is used directly (no derived scoped key).
- `Host` is **not** signed for path-style requests; only a fixed allow-list of sub-resources / `response-*` query parameters is signed (botocore `QSAOfInterest`) — all other query parameters are unsigned [S5][S16].
- `Expires` is an absolute epoch with **no maximum** in the protocol (a V2 presigned URL can be valid for years). StorageGRID KB documents presigned URLs "not expiring as expected" for V2/V4 [S17].
- Header-auth timestamp must be within 15 minutes of server time (`RequestTimeTooSkewed`) [S5].

Status:
| Store | SigV2 | Source |
|---|---|---|
| AWS S3 | Regions launched after 2014-01-30 are V4-only; older Regions documented as still accepting V2 [S18]. IAM troubleshooting doc says "Services, such as Amazon S3, and Regions no longer support SigV2 signing" [S19]. The two AWS statements conflict → treat as "may still work on old-Region buckets", **UNVERIFIED** live. |
| MinIO | Accepted (header, presign, POST) — `authTypeSignedV2`, `authTypePresignedV2` in source | [S12] |
| Ceph RGW | "RGW continues to support these signatures, though AWS has deprecated them"; V2 presign params `AWSAccessKeyId`, `Expires`, `Signature` | [S20] |
| NetApp StorageGRID | "supports Signature version 2 and Signature version 4" | [S21] |
| Dell ECS | V2 and V4 both supported — **UNVERIFIED** (no primary source retrieved) | — |

Consequence: on every on-prem backend SigV2 is live unless something in front rejects it.

### 1.6 Browser POST upload with policy (F)

Request: `POST /` on the bucket host (virtual-hosted) or `POST /<bucket>` (path-style), `multipart/form-data`. Auth material is inside the multipart body, not in headers or query. Form data excluding file content is limited to 20 KB; `file` must be the last field [S7].

SigV4 form fields [S6][S7]:
| Field | Notes |
|---|---|
| `key` | required; `${filename}` is substituted by the server before policy evaluation |
| `policy` | Base64(UTF-8 JSON). Absent ⇒ request "is assumed to be anonymous" |
| `x-amz-algorithm` | `AWS4-HMAC-SHA256` |
| `x-amz-credential` | `<AKID>/<date>/<region>/s3/aws4_request` |
| `x-amz-date` | ISO8601 basic |
| `x-amz-signature` | `Hex(HMAC-SHA256(SigningKey, Base64Policy))` — **the string to sign is the base64 policy itself**, no canonical request |
| `x-amz-security-token` | when using session credentials |
| `acl`, `Cache-Control`, `Content-Type`, `Content-Disposition`, `Content-Encoding`, `Expires`, `success_action_redirect`/`redirect`, `success_action_status`, `x-amz-meta-*`, other `x-amz-*`, `file` | optional |

SigV2 POST uses `AWSAccessKeyId`, `policy`, `signature` (Base64 HMAC-SHA1 of the base64 policy) [S16].

Policy document [S6]:
```
{ "expiration": "<ISO8601 e.g. 2013-08-01T12:00:00.000Z>",
  "conditions": [
     {"<field>": "<value>"}                      ; exact match  (also ["eq", "$field", "value"])
     ["starts-with", "$<field>", "<prefix>"]     ; "" prefix = any value
     ["content-length-range", <min>, <max>]      ; bytes, inclusive
  ] }
```
- "Each form field that you specify in a form (except `x-amz-signature`, `file`, `policy`, and field names that have an `x-ignore-` prefix) must appear in the list of conditions" [S6].
- Match types per element [S6]: `bucket` exact only; `key`, `acl`, `Cache-Control`/`Content-Type`/`Content-Disposition`/`Content-Encoding`/`Expires`, `success_action_redirect`, `x-amz-meta-*` exact or starts-with; `success_action_status`, `x-amz-algorithm`, `x-amz-credential`, `x-amz-date`, other `x-amz-*` exact only; `content-length-range` range only.
- `starts-with` on `Content-Type` with commas is evaluated per list element [S6].
- The policy must itself contain `x-amz-algorithm`, `x-amz-credential`, `x-amz-date` conditions [S7b].
- What POST policy can bind that a presigned PUT cannot: object size (`content-length-range`), key prefix instead of exact key, Content-Type prefix, redirect target, expiry as absolute time.
- No protocol-defined maximum for `expiration`. **UNVERIFIED** whether AWS caps it at 7 days from `x-amz-date` in practice (signing key validity is 7 days [S14]).

### 1.7 STS temporary credentials (H)

- Token carriers: header `x-amz-security-token` (must be a signed header because it is `x-amz-*`) [S14]; query `X-Amz-Security-Token` (signed as part of canonical query) [S2]; POST form field `x-amz-security-token` [S7].
- AWS access key ID prefixes: `AKIA` long-term, `ASIA` temporary [S22]. On-prem stores do not follow this convention.
- AWS lifetimes: AssumeRole default 1 h; GetSessionToken/GetFederationToken default 12 h, range 15 min–36 h; root 1 h [S23]. A presigned URL "expires when the credential you used to create it is revoked, deleted, or deactivated … even if the URL was created with a later expiration time" [S24].
- The session token is opaque to a proxy; its validity cannot be checked without the issuer.

### 1.8 S3 Express One Zone (I)

- `CreateSession` = `GET /?session` on the zonal endpoint `bucket.s3express-<zone-id>.<region>.amazonaws.com` (virtual-hosted only), optional `x-amz-create-session-mode: ReadOnly|ReadWrite`; returns AccessKeyId/SecretAccessKey/SessionToken/Expiration [S8].
- Session credentials "expire after 5 minutes" [S9].
- Subsequent data requests are SigV4 with header `x-amz-s3session-token` (query: `X-Amz-S3session-Token`); "S3Express does not support STS' X-Amz-Security-Token" (botocore `S3ExpressAuth`) [S16].
- Signing service name is `s3express`: **UNVERIFIED** against a primary doc in this session (consistent with IAM action namespace `s3express:` [S8] and botocore auth type `v4-s3express` [S16]).
- Not implemented by on-prem stores (no evidence found). Relevant only if the firewall fronts AWS directory buckets.

### 1.9 STS API on the S3 endpoint (J) — MinIO, Ceph RGW

- MinIO `AssumeRoleWithWebIdentity`: request to the S3 endpoint root with `Action=AssumeRoleWithWebIdentity&WebIdentityToken=<JWT>&Version=2011-06-15[&DurationSeconds=N][&RoleArn][&Policy]`; `DurationSeconds` 900–31536000 (default 3600); "does not require the use of MinIO root or IAM credentials" (the JWT authenticates) [S10]. MinIO classifies any request with `Action` in the query (and no S3 auth) as STS [S12]. MinIO also exposes `AssumeRoleWithLDAPIdentity`, `AssumeRoleWithCertificate`, `AssumeRoleWithCustomToken`, and SigV4-signed `AssumeRole` (exact parameter sets: **UNVERIFIED**, not fetched).
- Ceph RGW: `AssumeRole`, `AssumeRoleWithWebIdentity`, `GetCallerIdentity`; "both S3 and STS APIs can be accessed via the same endpoint"; default session 3600 s; requires `rgw_s3_auth_use_sts=true` and `rgw_sts_key` [S11].
- Firewall consequences: (1) these are **unauthenticated-by-signature** POSTs to `/` that mint credentials — an authentication-endpoint in its own right (brute force: CVE-2026-33419; JWT confusion: CVE-2026-33322, CVE-2024-48916, see section 7); (2) the response body contains a secret key; (3) must be distinguishable from S3 `POST /` operations (POST-policy upload to a bucket at `/` in virtual-hosted style, `POST /?delete`).

---

## 2. Exact SigV4 computation for S3

### 2.1 Algorithm

```
CanonicalRequest =
    HTTPMethod "\n"
    CanonicalURI "\n"
    CanonicalQueryString "\n"
    CanonicalHeaders "\n"          ; each header line itself ends in "\n" => blank line follows
    SignedHeaders "\n"
    HashedPayload

StringToSign =
    "AWS4-HMAC-SHA256" "\n"
    RequestDateTime "\n"           ; YYYYMMDD'T'HHMMSS'Z'
    Scope "\n"                     ; YYYYMMDD/region/service/aws4_request
    Hex(SHA256(CanonicalRequest))

DateKey              = HMAC-SHA256("AWS4" + SecretAccessKey, YYYYMMDD)
DateRegionKey        = HMAC-SHA256(DateKey, region)
DateRegionServiceKey = HMAC-SHA256(DateRegionKey, service)
SigningKey           = HMAC-SHA256(DateRegionServiceKey, "aws4_request")
Signature            = Hex(HMAC-SHA256(SigningKey, StringToSign))      ; lowercase hex
```
Source: [S14]; **VERIFIED-BY-COMPUTATION** against the three AWS examples.

Component rules [S14][S13]:
- **CanonicalURI**: URI-encoded absolute path, `/` not encoded, empty path → `/`. S3-specific: "You do not normalize URI paths for requests to Amazon S3" (no `//` merging, no `.`/`..` removal) [S14]; botocore: "For S3, we do not normalize the path" [S16]. S3 encodes the path **once**; other AWS services sign a double-encoded path (**UNVERIFIED** in this session for the "double" half; the single-encoding half is shown by AWS example `/test%24file.text` [S14]).
- **UriEncode**: every byte except `A-Z a-z 0-9 - . _ ~` becomes `%XX` with **uppercase** hex; space is `%20` never `+`; applied to the UTF-8 bytes [S14].
- **CanonicalQueryString**: URI-encode each name and each value individually; sort by encoded name ("The sorting occurs after encoding"); join `name=value` with `&`; parameter without value → `name=` (e.g. `?acl` → `acl=`); no query → empty line [S14]. Repeated names: sort by name then by value (botocore comment and code) [S16].
- **CanonicalHeaders**: `Lowercase(name) ":" Trim(value) "\n"`, sorted by lowercase name. Values: trim leading/trailing spaces, "convert sequential spaces to a single space", "separate the values for a multi-value header using commas" [S13].
- **SignedHeaders**: the same names, lowercase, sorted, `;`-joined.
- **HashedPayload**: lowercase hex SHA-256 of the body, or one of the literals in section 3. Must equal the `x-amz-content-sha256` header value [S14].

### 2.2 Minimum set of signed headers

| Source | Rule |
|---|---|
| S3 doc [S14] | must include `host`; `Content-MD5` if present; every `x-amz-*` header present. "the host header and all `x-amz-*` headers, excluding `x-amz-content-sha256`, are required" — signing `x-amz-content-sha256` is optional because its value is already the last line of the canonical request |
| IAM doc [S13] | must include `host` (HTTP/1.1) or `:authority` (HTTP/2); `Content-Type` if present; every `x-amz-*`; `X-Amz-Region-Set` for SigV4A |
| Presigned [S2] | `host` plus any `x-amz-*` headers that will be sent |
| Streaming [S25] | additionally `content-encoding`, `x-amz-decoded-content-length` (and `content-length` in AWS's example; `x-amz-trailer` when trailers are used [S26]) |

Divergence to record: S3 doc says `Content-MD5` must be signed, IAM doc says `Content-Type` must be signed. Ceph ≥ 19.2.6/20.2.4 enforced "Content-Type must be signed when present" and then walked it back as a regression (19.2.7) [S27][S28]. A firewall rule "Content-Type must be signed" will break real clients (GitLab Runner cache uploads [S28]) and must be optional.

Headers SDKs deliberately do **not** sign (botocore blacklist): `connection`, `expect`, `keep-alive`, `proxy-authenticate`, `proxy-authorization`, `te`, `trailer`, `transfer-encoding`, `upgrade`, `user-agent`, `x-amzn-trace-id`, `baggage`, `traceparent`, `tracestate` [S16]; AWS gives the same guidance for hop-by-hop headers [S13]. A proxy may alter these safely *for botocore-family clients*; other clients can sign anything they like.

### 2.3 Edge cases that break naive implementations

| # | Edge case | Correct behaviour / hazard | Source |
|---|---|---|---|
| 1 | Hex case | `%XX` in canonical URI/query **uppercase**; hash and signature hex **lowercase** | [S14] |
| 2 | Space | `%20`, never `+` | [S14] |
| 3 | `~` | unreserved, must stay literal (Java `URLEncoder` emits `%7E`) | [S14] |
| 4 | `*` | must be `%2A` (Java `URLEncoder` leaves it literal) | [S14] (unreserved set) |
| 5 | `+` in raw query | Ambiguous: form-decoding turns `+` into space before re-encoding (`%20`), raw handling gives `%2B`. Go `url.ParseQuery` (used by MinIO) decodes `+` as space [S12]. AWS behaviour **UNVERIFIED**. A proxy must never decode/re-encode the query. | [S12] |
| 6 | `/` in path vs query | literal in path; `%2F` in query names/values (e.g. `prefix=a%2Fb`, `X-Amz-Credential`) | [S14][S2] |
| 7 | `%2F` inside an object key | Is part of the key; decoding it to `/` changes the canonical URI and the addressed object | [S14] |
| 8 | Path normalisation | None for S3: `//`, `/./`, `/../` are significant | [S14][S16] |
| 9 | UTF-8 keys | encode UTF-8 bytes; no Unicode normalisation (NFC vs NFD are different keys and different signatures) | [S14] (byte-wise rule) |
| 10 | Empty query value | `?acl` → `acl=`; `?a=` and `?a` canonicalise identically | [S14] |
| 11 | Duplicate query names | sort by (name, value) | [S16] |
| 12 | Sort order | byte order of the **encoded** strings, not locale order and not order of decoded strings | [S14] |
| 13 | Duplicate headers | values joined with `,` in order of appearance, each trimmed | [S13][S16] |
| 14 | Whitespace | trim + collapse runs of spaces; botocore/MinIO collapse any whitespace (`split()` / `strings.Fields`) | [S13][S16][S12] |
| 15 | Obsolete line folding / CR LF in values | Not defined by SigV4; must be rejected or unfolded before canonicalisation (header-injection vector, cf. CVE-2020-1760) | [S29] |
| 16 | Host with port | The literal Host value is signed. botocore omits the port only when it is the scheme default (80/443) and brackets IPv6 | [S16] |
| 17 | Host case | botocore signs lowercase host; server must use the value as received | [S16] |
| 18 | HTTP/2 | `:authority` takes the role of `host` in the canonical headers | [S13] |
| 19 | Header order on the wire | irrelevant; canonical form is sorted | [S14] |
| 20 | Header name case | irrelevant; lowercased | [S14] |
| 21 | `Expect`, `Transfer-Encoding`, `Content-Length` signed but consumed by the HTTP stack | MinIO special-cases all three because Go's server strips them | [S12] |
| 22 | Signed header supplied as a query parameter | MinIO resolves a signed header name from the query string if the header is absent; AWS returns `InvalidRequest` if both exist and differ | [S12][S2] |
| 23 | Empty body | hash of empty string `e3b0c442…b855`, not an empty field | [S14] |
| 24 | `x-amz-date` vs `Date` | `x-amz-date` wins when both present; scope date must equal its date part | [S1][S14] |
| 25 | Trailing newline | canonical headers block ends with `\n` then a separating `\n`; string-to-sign has no trailing newline | [S14][S13] |
| 26 | AWS doc test-vector defect | In the trailer example the printed `Authorization` header lists `content-length` and omits `x-amz-trailer`, contradicting the canonical request above it | [S26] |

---

## 3. `x-amz-content-sha256` modes

### 3.1 Values

| Value | Body framing | Payload bound to signature? | Source |
|---|---|---|---|
| 64 lowercase hex | plain | Yes — hash is in the canonical request; server recomputes | [S1][S14] |
| `UNSIGNED-PAYLOAD` | plain | **No** | [S1][S14] |
| `STREAMING-AWS4-HMAC-SHA256-PAYLOAD` | aws-chunked, per-chunk signatures | Yes, chained per chunk | [S25] |
| `STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER` | aws-chunked + signed trailer | Yes, incl. trailer checksum | [S26] |
| `STREAMING-UNSIGNED-PAYLOAD-TRAILER` | aws-chunked, no chunk signatures, unsigned trailer checksum | **No** (only an unkeyed checksum, which an attacker can recompute) | [S1][S15] |
| `STREAMING-AWS4-ECDSA-P256-SHA256-PAYLOAD` | aws-chunked, SigV4A chunk signatures | Yes | [S1] |
| `STREAMING-AWS4-ECDSA-P256-SHA256-PAYLOAD-TRAILER` | same + trailer | Yes | [S1] |
| (header absent) | — | Presigned URL: implicit `UNSIGNED-PAYLOAD` [S2]. Header auth on AWS: header is required [S14]. MinIO: for presigned requests looks for `X-Amz-Content-Sha256` in the query, then header, else unsigned [S12] | |

### 3.2 Required headers for streaming modes [S25][S15]

```
x-amz-content-sha256: STREAMING-…
Content-Encoding: aws-chunked[,<other>]        ; e.g. "aws-chunked,gzip"; S3 strips aws-chunked from stored metadata
x-amz-decoded-content-length: <object bytes>
Content-Length: <bytes on the wire incl. chunk metadata>   ; or Transfer-Encoding (then no Content-Length)
x-amz-trailer: x-amz-checksum-<alg>             ; only for *-TRAILER modes
```
Supported trailer names: `x-amz-checksum-crc32 | crc32c | crc64nvme | sha1 | sha256` [S15].

### 3.3 Chunk framing

Signed [S25]:
```
chunk        = hex(chunk-size) ";chunk-signature=" 64hex CRLF chunk-data CRLF
final-chunk  = "0;chunk-signature=" 64hex CRLF CRLF
```
Signed with trailer [S26][S15]:
```
… "0;chunk-signature=" sig CRLF
trailer-name ":" base64-value CRLF
"x-amz-trailer-signature:" 64hex CRLF
CRLF
```
Unsigned with trailer [S15]:
```
chunk        = hex(chunk-size) CRLF chunk-data CRLF
final        = "0" CRLF
trailer      = "x-amz-checksum-<alg>:" base64 CRLF CRLF      ; AWS also documents the variant ":" base64 "\n" CRLF CRLF
```
- Chunk size ≥ 8192 bytes of data for every chunk except the last data chunk [S25][S15]. A small-chunk flood is therefore a protocol violation a firewall can drop.
- `aws-chunked` is a *content* encoding inside the HTTP body; it may additionally be wrapped in HTTP/1.1 `Transfer-Encoding: chunked` (two nested chunk layers).

### 3.4 Signature chaining [S25][S26]

```
seed-signature        = Signature of the headers (canonical request with HashedPayload = the STREAMING-… literal)

chunk-string-to-sign  = "AWS4-HMAC-SHA256-PAYLOAD" "\n"
                        RequestDateTime "\n"
                        Scope "\n"
                        previous-signature "\n"          ; seed for chunk 1
                        Hex(SHA256("")) "\n"
                        Hex(SHA256(chunk-data))
chunk-signature       = Hex(HMAC-SHA256(SigningKey, chunk-string-to-sign))

trailer-string-to-sign = "AWS4-HMAC-SHA256-TRAILER" "\n"
                         RequestDateTime "\n"
                         Scope "\n"
                         previous-signature "\n"         ; signature of the 0-byte chunk
                         Hex(SHA256( trailer-name ":" trailer-value "\n" ))
```
First-chunk vector **VERIFIED-BY-COMPUTATION**. Chaining fixes order and prevents chunk reuse across requests; it does not by itself stop truncation unless the server enforces `x-amz-decoded-content-length` and requires the signed zero-length final chunk (cf. CVE-2021-21390, section 7).

### 3.5 HTTP vs HTTPS

- Client-side policy (botocore): payload SHA-256 signing is disabled implicitly only when the URL is `https` **and** a checksum header is present; over plain HTTP the body is always signed [S16]. Trailer-checksum uploads use `STREAMING-UNSIGNED-PAYLOAD-TRAILER` [S16]. MinIO SDKs "automatically disable chunked encoding signature when the server endpoint is configured with TLS" [S30].
- Server-side: whether AWS S3 *rejects* `UNSIGNED-PAYLOAD` or `STREAMING-UNSIGNED-PAYLOAD-TRAILER` over plain HTTP is **UNVERIFIED** (no primary statement found). AWS offers the bucket-policy condition `s3:x-amz-content-sha256` = `UNSIGNED-PAYLOAD` to deny unsigned payloads; "this condition key doesn't support the `x-amz-content-sha256` header as a query string parameter" (i.e. it does not cover presigned URLs) [S31].
- A firewall that terminates TLS knows the client-side scheme and can enforce "unsigned modes only over TLS" itself.

### 3.6 Consequences for a firewall

| Mode | Consequence |
|---|---|
| hex hash | Body integrity is cryptographically bound, but checking it needs a full-body SHA-256 before forwarding (buffer or trust the backend to reject after streaming). A firewall that **modifies** the body (e.g. content disarm) invalidates the signature. |
| `UNSIGNED-PAYLOAD` | Anyone on-path between client and TLS terminator, or the firewall itself, can replace the body without detection. AWS: "An unauthorized party who has access to a signed request can modify the unsigned portions of the request without affecting the request's validity in the 15 minute window" [S18]. Conversely this is the only mode in which a firewall may alter the body. |
| signed streaming | Body must be de-framed to inspect content (signatures are interleaved in the data stream). Chunk signatures need the signing key. Any re-chunking invalidates. |
| unsigned streaming trailer | Same de-framing need; no integrity; and it is the code path of four MinIO signature bypasses (section 7). Blocking this value is the vendor-recommended workaround [S32][S33]. |
| presigned | Always unsigned payload; no size limit bound. |

---

## 4. Time and replay

- Header auth: request timestamp must be within **15 minutes** of server time, else `RequestTimeTooSkewed` (403) [S18][S5][S34]. (IAM generic text says five minutes "in most cases" [S35]; S3 is 15.) MinIO: `globalMaxSkewTime`, applied in both directions [S12].
- Presigned: valid from `X-Amz-Date` for `X-Amz-Expires` seconds; 1 ≤ Expires ≤ 604800 [S2]; MinIO enforces `> 604800 → ErrMaximumExpires`, negative → error, and rejects `X-Amz-Date` more than the skew window in the future (`ErrRequestNotReadyYet`) [S12]. AWS behaviour for a future-dated `X-Amz-Date`: **UNVERIFIED**.
- Expiry is evaluated when the request starts: a long transfer begun before expiry continues after it [S24].
- Effective limits below 7 days: temporary credentials cap the URL at the credential lifetime (role session, typically ≤ 1–12 h; EC2 instance role ~6 h) [S24]; the S3 console caps at 12 h [S24]; `s3:signatureAge` bucket-policy condition (milliseconds) can force any lower bound on AWS [S31].
- No nonce, no request counter: any captured header-auth request is replayable for the remaining skew window, and any presigned URL is replayable until expiry ("You can use the presigned URL multiple times") [S24][S18]. Idempotent replays (GET, PUT of the same body) are harmless only if the payload was signed.
- The SigV4 signing key is date-scoped; "Signing key is valid for up to seven days" [S14].
- SigV2 presign: absolute `Expires`, no cap (section 1.5).
- POST policy: absolute `expiration`, no documented cap (section 1.6).
- S3 Express session: 5 min [S9].

What a firewall can enforce with no secret (all values are in cleartext):
1. Maximum `X-Amz-Expires` (e.g. ≤ 3600) and maximum remaining lifetime `X-Amz-Date + X-Amz-Expires − now`.
2. Maximum skew of `x-amz-date`/`Date` for header auth (≤ 15 min, or tighter) and reject future-dated presigned URLs.
3. Scope date == date part of `x-amz-date`/`X-Amz-Date`.
4. Reject SigV2 in all three forms; cap SigV2 `Expires − now` if SigV2 must be allowed.
5. Restrict scope `region` and `service` to configured values (`s3`; `sts` only on the STS path), terminator == `aws4_request`.
6. Access-key allow/deny lists and per-key policy (methods, buckets, source IPs, carriers).
7. Require signed payload (hex or signed streaming) for selected keys/buckets/methods; forbid `UNSIGNED-PAYLOAD` / `STREAMING-UNSIGNED-PAYLOAD-TRAILER`.
8. Require specific signed headers (see 5a).
9. Cap POST-policy `expiration − now`; require `content-length-range` and a `key` condition.
10. One-time-use presigned URLs (replay cache keyed on `X-Amz-Signature`) — possible statefully on a proxy, not offered by S3 itself.

Caveat for items 1–9: without the secret the firewall validates *claims*. An attacker who does not hold the key can still craft a syntactically perfect request; the backend remains the only signature verifier. Structural checks reduce attack surface and enforce policy on legitimate key holders; they are not authentication.

---

## 5. What a proxy can and cannot do

### 5a. Structural validation without the secret key

Possible:
- Classify the carrier (section 1.1) and reject ambiguous/mixed carriers.
- Parse and syntax-check every field (grammar 1.2/1.3; lengths; charset; exactly one occurrence of each auth parameter/header).
- Extract the access key ID → per-identity policy, rate limits, logging (note: also extractable from POST form body, at the cost of parsing multipart up to the `file` part, ≤ 20 KB [S7]).
- Scope checks (date, region, service, terminator) and expiry/skew checks (section 4).
- Signed-header coverage checks:
  - `host` ∈ SignedHeaders (MinIO: mandatory, else `ErrUnsignedHeaders` [S12]).
  - every `x-amz-*` request header ∈ SignedHeaders — **the single most valuable structural check**: its absence in the backend is CVE-2026-54330 (Ceph), CVE-2026-97731 and CVE-2026-122267 (MinIO lineage); "a reverse proxy that blocks requests carrying unsigned x-amz-* headers" is the published workaround [S27][S36][S37]. Exception to allow: `x-amz-content-sha256` may be unsigned (AWS rule [S14]; Ceph regression fixed in 19.2.7 [S27]).
  - every name in SignedHeaders is actually present in the request (else the backend cannot rebuild the canonical request).
  - optional policy: `content-type`, `content-md5`, `x-amz-content-sha256`, `range`, `content-length` signed.
- `x-amz-content-sha256` value ∈ allowed set; consistency with `Content-Encoding: aws-chunked`, `x-amz-decoded-content-length`, `x-amz-trailer`, method (streaming modes only on PUT/UploadPart).
- Body hash check: if the mode is a hex hash the firewall can compute SHA-256 of the body and compare with the header **without any key** (cost: full-body hashing; the comparison only proves body↔header consistency, the header↔signature binding is still checked by the backend).
- aws-chunked framing validation without keys: sizes, minimum chunk size, sum of chunk sizes == `x-amz-decoded-content-length`, presence/shape of chunk signatures, trailer name == `x-amz-trailer`, trailer checksum recomputation (unkeyed).
- POST policy: base64-decode and JSON-parse the policy, check expiration, check that form fields satisfy conditions, enforce local minimum conditions.

Not possible without the secret: knowing whether the signature is valid, whether the key exists/is enabled, whether the session token is valid, or which principal/policies the key maps to.

### 5b. Full verification (requires the secret key)

- Needs, per access key: the secret key, or a **derived signing key** per (date, region, service). AWS explicitly describes distributing derived signing keys instead of the secret: "you share the signing key with those servers; you don't have to keep a copy of your secret access key on each server", valid for up to seven days [S14]. A derived key limits blast radius to one day/region/service scope but must be refreshed daily.
- Key-distribution problem by backend:
  - AWS IAM: secrets are not retrievable after creation; STS temporary secrets are never visible to a third party → full verification of AWS-issued credentials by an independent proxy is **not possible** in general.
  - MinIO / Ceph / StorageGRID / ECS: secrets are retrievable or settable through admin APIs, so a sync is technically possible, but STS/OIDC-issued temporary credentials are minted at runtime and would have to be captured (the proxy sees the STS response if it carries that traffic).
  - SigV4A needs the secret (to derive the P-256 key) or the derived public key [S3].
- Compute cost per request, header auth, key cached: 1× SHA-256 over the canonical request (hundreds of bytes) + 1× HMAC-SHA256. Uncached: + 4× HMAC for key derivation. Indicative measurement in this session: ~5×10^5 HMAC-SHA256/s on one core in Python/OpenSSL for a short message — the cryptography is negligible; canonicalisation correctness (section 2.3) and payload hashing dominate. Payload verification costs a full-body SHA-256 (hex mode) or one SHA-256 + one HMAC per ≥ 8 KiB chunk (streaming mode). BIG-IP iRule throughput for these primitives: **UNVERIFIED** (belongs to the platform topic).
- A verifier that differs from the backend in any canonicalisation detail yields false rejects (availability) or, worse, accepts something the backend interprets differently. Dual verification creates a parser-differential surface; it does not remove the backend's own verification.
- The secret store on the firewall becomes the highest-value target in the system.

### 5c. Re-signing proxy (terminate client auth, re-sign with backend credentials)

- Client credentials are proxy-local; backend only knows the proxy's credentials. Requires 5b for the client leg (otherwise the proxy would launder unauthenticated requests into authenticated ones — exactly the failure in CVE-2026-88018 / CVE-2026-79787, section 7).
- Frees the proxy to rewrite host, path, headers, query and body, and removes parser differentials on the client leg.
- Costs: backend authorisation and audit logs see only the proxy identity unless one backend identity per client is used; presigned URLs issued by the backend are no longer usable (the proxy must issue/validate its own); POST-policy uploads must be validated at the proxy and re-expressed; streaming-signed bodies must be de-framed and re-signed or forwarded as `UNSIGNED-PAYLOAD` over TLS; STS flows must be proxied or re-implemented; `x-amz-security-token` semantics change.

### 5d. Modifications that invalidate a client signature (pass-through model)

| Change by proxy | Effect | Basis |
|---|---|---|
| Rewrite `Host` (name, case-insensitively different value, add/remove port) | **Breaks** SigV4 (host always signed). SigV2 path-style: not broken (host unsigned); SigV2 virtual-hosted: bucket is derived from Host | [S14][S5] |
| HTTP/2 `:authority` ↔ HTTP/1.1 `Host` translation with identical value | Safe | [S13] |
| Path rewrite, prefix add/strip, `%XX` decode/re-encode, `//` merge, dot-segment removal, case change | **Breaks** (and may address a different object) | [S14] |
| Virtual-hosted ↔ path-style conversion | **Breaks** (changes both host and path) | [S14] |
| Add / remove / modify any query parameter | **Breaks**: all query parameters are in the canonical query string (header auth and presigned) | [S14][S2] |
| Reorder query parameters | Safe (sorted) — provided bytes of each name/value are untouched | [S14] |
| Modify or remove a signed header | **Breaks** | [S14] |
| Whitespace-only change in a signed header value (trim, collapse), header-name case, header order | Safe | [S13] |
| Merge duplicate signed headers into one comma-joined line (or split) | Safe only if order is kept and no space is introduced that survives trimming (`a,b` ≠ `a, b`) | [S13][S16] |
| Add an unsigned non-`x-amz-*` header (`X-Forwarded-For`, `Via`, …) | Safe on AWS/MinIO; Ceph 19.2.6/20.2.4 rejected unsigned `Content-Type` (regression, fixed 19.2.7) | [S27][S28] |
| Add an unsigned `x-amz-*` header | **Rejected** by AWS (rule in [S13]; observed behaviour reported as 403 in [S36]), by Ceph ≥ 19.2.6/20.2.4 [S27], by patched MinIO forks [S36][S37]; silently **honoured** by unpatched Ceph/MinIO (privilege-relevant) | |
| Change `Content-Length`, re-chunk, switch to/from `Transfer-Encoding: chunked` | Breaks when `content-length` is signed (AWS streaming example signs it [S25]) and always breaks aws-chunked framing if the body is re-framed | [S25] |
| Change `Accept-Encoding`, `User-Agent`, `Expect`, `Connection` | Safe for botocore-family clients (blacklisted from signing [S16]); other SDKs may sign them — **UNVERIFIED** per SDK | [S16] |
| Modify body | Breaks for hex / signed-streaming modes; **undetected** for unsigned modes | section 3 |
| Compress/decompress body | as "modify body" | |
| Add trailers / strip `x-amz-trailer` | Breaks trailer modes | [S26] |

---

## 6. Presigned URL specifics and risks

- **Bearer semantics**: "presigned URLs are bearer tokens that grant access to those who possess them" [S24]. The request carries the signer's authority; the sender is anonymous to S3 apart from network attributes.
- **Leak channels**: the credential is in the URL → access logs (including the firewall's own logs and BIG-IP request logging), `Referer` of pages that embed or are served from the URL, browser history, proxies, chat/e-mail link scanners, analytics. Firewall logs must redact `X-Amz-Signature`, `X-Amz-Security-Token`, `Signature`, `X-Amz-S3session-Token`.
- **Bound by the signature** (SigV4): method; host (so bucket in virtual-hosted style); full path (bucket/key); every query parameter present at signing time including `versionId`, `partNumber`, `uploadId`, `response-*`, `X-Amz-Expires`, `X-Amz-Date`, token; every header listed in `X-Amz-SignedHeaders` [S2].
- **Not bound**: body (always `UNSIGNED-PAYLOAD`) [S2]; body size (no `content-length-range` equivalent; limit is the 5 GB single-PUT maximum [S15]); `Content-Type` and other standard headers unless signed; client IP; number of uses [S24].
- **Unsigned `x-amz-*` headers on a presigned request**: must be refused. Where the backend does not refuse them, the URL holder can add e.g. `x-amz-copy-source` (turns PUT into CopyObject as the signer — cross-bucket read), `x-amz-acl`, `x-amz-meta-*`, `x-amz-tagging`, `x-amz-storage-class`, SSE-C headers, object-lock headers [S27][S36][S37].
- **Extra unsigned query parameters**: under the specification every query parameter is part of the canonical query string, so appending one changes the canonical request → `SignatureDoesNotMatch` on a conforming server (live AWS test **UNVERIFIED**). MinIO rebuilds the query from the known auth params and then "Add[s] missing query parameters if any provided in the request URL" before comparing, i.e. extras are included in the canonical string [S12]. SigV2 presigned URLs differ: only allow-listed sub-resources are signed, so **arbitrary extra query parameters are accepted** [S5][S16].
- **`response-*` overrides** (`response-content-type`, `-content-disposition`, `-content-encoding`, `-content-language`, `-cache-control`, `-expires`): must be signed; "These parameters cannot be used with an unsigned (anonymous) request" [S38]. In SigV4 they can only be present if the signer included them. They let a signer make the store emit attacker-chosen `Content-Type`/`Content-Disposition` (XSS / drive-by download from the storage origin); CVE-2020-1760 is the Ceph case where anonymous requests could use them, with CR/LF injection [S29].
- **Presigned PUT**: no size limit, no content-type restriction unless `content-type` was signed, overwrite of the existing key ("Amazon S3 replaces the existing object") [S24]; checksums can be requested via signed `x-amz-checksum-*`/`x-amz-sdk-checksum-algorithm` headers [S24].
- **Presigned POST (policy) vs presigned PUT**: section 1.6 — POST can bind size range, key prefix, content-type prefix and redirect; PUT binds exact key and method only.
- **Presigned multipart**: each `UploadPart` is a separately presigned `PUT ?partNumber=N&uploadId=…` (both parameters are signed query params); `CreateMultipartUpload` (`POST ?uploads`) and `CompleteMultipartUpload` (`POST ?uploadId=`) need their own signatures. Part bodies are unsigned; the completion XML decides which ETags form the object. Size per part is unbounded up to the part limit.
- **Recognition**: query contains `X-Amz-Signature` (+ `X-Amz-Algorithm`, `X-Amz-Credential`, `X-Amz-Date`, `X-Amz-Expires`, `X-Amz-SignedHeaders`) or SigV2 triple `AWSAccessKeyId`+`Signature`+`Expires`. MinIO requires all six V4 parameters, else `ErrInvalidQueryParams` [S12]; it classifies on the mere presence of `X-Amz-Credential` [S12] — the partial-parameter case is where CVE-2026-41145 lived. Parameter names are case-sensitive in the canonical string; whether backends match them case-insensitively is **UNVERIFIED** and should be treated as a differential risk (reject non-canonical case).
- **Mixed carriers** (Authorization header + query auth, or V2 + V4 parameters, or POST form auth + header): AWS returns an error — exact code/message "Only one auth mechanism allowed" is **UNVERIFIED** (from memory, not found in the fetched error list); the generic codes are `AuthorizationQueryParametersError` / `AuthorizationHeaderMalformed` / `InvalidRequest` (400) [S34][S2]. Backends differ in precedence (MinIO: fixed order in 1.1). A firewall must reject mixed carriers itself, otherwise it may evaluate policy on one carrier while the backend authenticates on the other.
- **Ceph kill switch**: `rgw_s3_auth_disable_signature_url=true` denies all presigned requests [S20]. AWS equivalent: bucket policy on `s3:authType` = `REST-QUERY-STRING` [S31].
- **Auditability**: on AWS, requests made with a presigned URL are attributable to the signing principal [S24]; the firewall is the only place that sees the real client and can correlate URL → client.

---

## 7. Known vulnerabilities and bypasses

| ID | Product | One-line description | Lesson for the firewall | Source |
|---|---|---|---|---|
| CVE-2026-54330 (GHSA-rmjq-ffrm-j6vj) | Ceph RGW < 19.2.6 / < 20.2.4 | SigV4 handler ignored `x-amz-*` headers not listed in SignedHeaders; holder of a presigned PUT URL attaches arbitrary `x-amz-*` headers that RGW applies | Reject any request with an `x-amz-*` (or `host`) header not in SignedHeaders. Fix caused regressions (unsigned Content-Type / x-amz-content-sha256 rejected until 19.2.7) → rule needs an exception list. `rgw_sigv4_insecure=true` re-opens it. | [S27][S28] |
| CVE-2026-97731 | MinIO ≤ 7aac2a2 (archived repo) and forks | Same class: unsigned `x-amz-copy-source` on a presigned PUT triggers CopyObject as the signer | Same rule; additionally block `x-amz-copy-source` on presigned requests | [S36] |
| CVE-2026-122267 (GHSA-48rv-pgqh-mhjg) | MinIO (Chainguard fork) < 2026-09-22 | Unsigned `x-amz-*` headers escalate presigned PUT into cross-bucket read | Same | [S37] |
| CVE-2026-41145 (GHSA-hv4r-mvr4-25vw) | MinIO 2023-05-18 … < 2026-04-11 | `X-Amz-Content-Sha256: STREAMING-UNSIGNED-PAYLOAD-TRAILER` + `X-Amz-Credential` in the **query** and no `Authorization` header → signature never checked; any valid access key writes without the secret | Reject incomplete presign parameter sets; reject streaming modes on query-auth requests; allow-list `x-amz-content-sha256` values | [S32] |
| CVE-2026-40344 (GHSA-9c4q-hq6p-c237) | MinIO, same range | Same mode + `X-Amz-Meta-Snowball-Auto-Extract: true` → handler without signature check; invalid signature accepted | Block vendor extension headers (`x-amz-meta-snowball-auto-extract`, `x-minio-*`) unless needed; block the unsigned-trailer mode | [S33] |
| CVE-2025-31489 | MinIO, fixed by PR #21103 (fixed release tag not confirmed) | Unsigned-trailer upload: signature component not validated; "any arbitrary secret" works for a key with write permission | Vendor workaround: "reject requests at the load balancer layer that use `x-amz-content-sha256: STREAMING-UNSIGNED-PAYLOAD-TRAILER`" — must be a switchable firewall rule | [S39] |
| CVE-2021-21390 | MinIO < 2021-03-17 | aws-chunked chunk-signature bypass by declaring a chunk size larger than the data sent | Validate aws-chunked framing: chunk sizes vs. bytes, sum == `x-amz-decoded-content-length`, final zero chunk | [S30] |
| CVE-2023-28434 | MinIO < 2023-03-20 | Crafted PostPolicy request bypasses the bucket-name check and writes to any bucket; exploited in the wild together with CVE-2023-28432 | For POST uploads, check the `bucket` condition in the policy against the bucket actually addressed (host/path); disable POST uploads where unused | [S40][S41] |
| CVE-2023-43040 | Ceph RGW < 17.2.7 etc. | "rgw: improperly verified POST keys": POST form `bucket` field matching the signed bucket let the holder write to other buckets reachable by the key | Same: form `bucket` field, policy `bucket` condition and URL bucket must agree | [S42] |
| CVE-2021-21362 | MinIO < 2021-03-04 | `multipart/form-data` upload (POST policy) bypasses a read-only policy; workaround: block that Content-Type with a proxy | Ability to block carrier F entirely, per bucket | [S30] |
| CVE-2020-11012 | MinIO (2020; fixed release tag not confirmed) | Admin API accepted requests knowing only the admin access key (no valid secret) | Do not expose admin/STS/console paths (`/minio/…`) through the S3 virtual server | [S40] |
| CVE-2020-1760 | Ceph RGW | Anonymous GET with `response-content-disposition` etc. incl. CR/LF → header injection / XSS | Reject `response-*` parameters on unsigned requests and any `%00–%1F` in them (DigitalOcean's HAProxy mitigation) | [S29] |
| CVE-2024-36107 | MinIO (2024; fixed release tag not confirmed) | Anonymous conditional requests (`If-Modified-Since` …) disclose object existence/metadata | Anonymous requests need the same scrutiny as signed ones; optionally strip conditionals on anonymous requests | [S40] |
| CVE-2024-48916 | Ceph RGW ≤ 19.2.3 | STS/OIDC: JWT with `alg: none` accepted, signature not checked | Treat `AssumeRoleWithWebIdentity` as an auth endpoint; JWT `alg` allow-list is checkable at the proxy without secrets | [S43] |
| CVE-2026-33322 | MinIO | JWT algorithm confusion in OIDC authentication → forged identity tokens → S3 credentials | Same | [S40] |
| CVE-2026-33419 | MinIO | STS LDAP login: user enumeration and no rate limit | Rate-limit STS `Action=` requests per source and per username | [S40] |
| CVE-2025-62506, CVE-2024-24747, CVE-2022-24842, CVE-2021-43858, CVE-2021-41137 | MinIO | Privilege escalation through service-account / STS / admin APIs by an authenticated low-privilege key | Signature validity ≠ authorisation; restrict admin API reachability by path and by access key | [S40] |
| CVE-2023-28432 | MinIO cluster | Unauthenticated `POST /minio/bootstrap/v1/verify` returns env incl. root secret | Path allow-list; internal endpoints must never be reachable | [S40][S41] |
| CVE-2026-88018 (GHSA-xwwr-4h3p-r22c) | rclone `serve s3` 1.68.0 … < 1.75.1 | With `--auth-proxy` and no `--auth-key`, signatures are verified against an **empty secret**; "An empty string is a valid HMAC key" → full SigV4 bypass | If the firewall ever verifies: an unknown access key must be a hard reject, never a verify-against-default | [S44] |
| CVE-2026-79787 | Alluxio S3 REST proxy ≤ 2.9.5 | Parses the SigV4 header for the user name but does not verify the signature in the default configuration | Structural parsing must never be presented or logged as authentication; never derive a trusted identity header from an unverified AKID | [S45] |
| CVE-2025-65073 (OSSA-2025-002) | OpenStack Keystone ec2tokens/s3tokens (Swift s3api, RGW-Keystone) | A valid AWS signature — "such as one from a presigned S3 URL" — submitted to the token endpoint yields Keystone authorisation | A leaked signature is a transferable credential across services sharing the secret; restrict scope `service`, keep token endpoints unreachable | [S46] |
| CVE-2020-12692 (OSSA-2020-003) | Keystone EC2 auth | No signature TTL check for SigV4 → captured Authorization header replayable indefinitely | Enforce the skew window at the firewall independently of the backend | [S47] |

Recurring classes: (1) unsigned-but-honoured `x-amz-*` headers; (2) auth-type confusion driven by `x-amz-content-sha256` or by partial query auth; (3) POST-policy bucket confusion; (4) missing freshness check; (5) identity taken from an unverified access key; (6) STS/OIDC token endpoints on the data port.

---

## 8. Anonymous / public access

- **Definition on the wire**: no `Authorization` header; no `X-Amz-Algorithm`/`X-Amz-Credential`/`X-Amz-Signature` and no `AWSAccessKeyId`/`Signature` in the query; and, for `POST multipart/form-data`, no `policy` field ("Requests without a security policy are considered anonymous and will succeed only on a publicly writable bucket") [S7]. Ceph: "Unauthenticated requests are treated as coming from an anonymous user" [S20]. MinIO: anonymous iff no `Authorization` header after all other carriers were excluded; an unrecognised `Authorization` scheme is `authTypeUnknown`, not anonymous [S12].
- Anonymous POST uploads can only be identified by parsing the multipart body — the headers are identical to an authenticated POST.
- `GetObject` returns public objects "without using an authorization header" when READ is granted to the anonymous user [S38]; `response-*` overrides are refused for anonymous requests [S38].
- An `Authorization` header with a non-AWS scheme (`Basic`, `Bearer`) is neither anonymous nor SigV4; behaviour differs per backend (MinIO treats `Bearer` as JWT for internal APIs [S12]) → reject at the firewall unless explicitly needed.
- **CORS preflight**: `OPTIONS` with `Origin` and `Access-Control-Request-Method` is sent by browsers without credentials and without the request's custom headers (Fetch standard, CORS-preflight fetch) [S48]; S3 answers it from the bucket CORS configuration without authentication (S3 `OPTIONS object` API; page not retrievable this session → server-side detail **UNVERIFIED**, client-side behaviour per [S48]). A firewall that requires authentication must exempt, or answer itself, `OPTIONS` requests carrying `Origin` + `Access-Control-Request-Method`; these must still be validated (method, header sizes, bucket/path policy) because they are an unauthenticated probe channel.
- Signed requests to public resources are still signed requests; "public" is a backend authorisation outcome that the firewall cannot see. A firewall-side policy "bucket X accepts anonymous GET/HEAD only" must be configured explicitly.
- Other legitimately unsigned traffic to expect: STS web-identity calls (1.9), health checks (`/minio/health/*`, RGW `/swift/healthcheck`), static-website endpoints.

---

## 9. Firewall requirements derived

### 9.1 Possible without secret keys

1. Classify every request into exactly one carrier {SigV4-header, SigV4-query, SigV4A-header, SigV4A-query, SigV2-header, SigV2-query, POST-form-V4, POST-form-V2, STS-API, CORS-preflight, anonymous, unknown}; reject `unknown`.
2. Reject requests that present more than one carrier (Authorization header together with any of `X-Amz-Algorithm`, `X-Amz-Credential`, `X-Amz-Signature`, `AWSAccessKeyId`, `Signature`; V2 and V4 parameters together).
3. Reject duplicate `Authorization` headers and duplicate occurrences of any auth query parameter or auth form field.
4. Validate the SigV4 `Authorization` header against the grammar in 1.2: exact algorithm token, three elements, credential with exactly five `/`-separated parts, 64-character lowercase-hex signature, SignedHeaders lowercase/sorted/unique/non-empty; reject otherwise (400).
5. Validate SigV4 query auth: all six parameters present exactly once (seven with token); `X-Amz-Expires` integer in [1, 604800]; `X-Amz-Date` format; reject partial sets.
6. Per-carrier enable/disable switches, global and per bucket/key prefix: SigV2 (default off), SigV4A (default off for on-prem), presigned URLs, POST form uploads, anonymous, STS API, S3 Express tokens.
7. Extract the access key ID from each carrier (including POST form field) and expose it for policy, rate limiting and logging; enforce access-key allow-list / deny-list and an access-key syntax rule (length, charset).
8. Enforce credential scope: `service` ∈ configured set (default `{s3}`; `sts` only for STS paths), `region` ∈ configured set, terminator `aws4_request`, scope date == date of `x-amz-date`/`X-Amz-Date`.
9. Enforce header-auth freshness: |now − `x-amz-date` (else `Date`)| ≤ configurable maximum, default 15 min; require one of the two to be present.
10. Enforce presigned lifetime: `X-Amz-Expires` ≤ configurable maximum (per key/bucket); reject expired (`X-Amz-Date + X-Amz-Expires < now`) and future-dated (`X-Amz-Date > now + skew`) URLs; for SigV2, `Expires − now` ≤ configurable maximum.
11. Require `host` ∈ SignedHeaders.
12. Reject any request in which an `x-amz-*` request header is not listed in SignedHeaders, for header auth and query auth; configurable exception list, default `{x-amz-content-sha256}`.
13. Reject any request in which a name listed in SignedHeaders is absent from the request (headers; optionally query, to match MinIO behaviour).
14. Configurable additional required signed headers (e.g. `content-type`, `content-md5`, `x-amz-content-sha256`, `range`), per method/bucket; default off for `content-type`.
15. Allow-list `x-amz-content-sha256` values per carrier/method/scheme; defaults: header auth requires the header; streaming values only on PUT; streaming values never on query auth; `STREAMING-UNSIGNED-PAYLOAD-TRAILER` switchable off (default off for MinIO backends until patched level is confirmed); `UNSIGNED-PAYLOAD` and unsigned-trailer rejected when the client connection is not TLS.
16. Optional "require signed payload" policy per key/bucket (reject `UNSIGNED-PAYLOAD`, unsigned trailer mode, and therefore all presigned uploads).
17. When the mode is a hex hash and body inspection is enabled: compute SHA-256 of the body and reject on mismatch with `x-amz-content-sha256`; configurable maximum size for this check.
18. Validate aws-chunked framing: `Content-Encoding` contains `aws-chunked`; `x-amz-decoded-content-length` present and numeric; chunk header syntax per mode; every non-final data chunk ≥ 8192 bytes; sum of chunk sizes == decoded length; zero-length final chunk present; `chunk-signature` present with 64 hex for signed modes and absent for unsigned mode; trailer name ∈ `x-amz-trailer`; `x-amz-trailer-signature` present for signed-trailer mode.
19. Presigned-request restrictions: allow-list of methods (default GET/HEAD/PUT), block `x-amz-copy-source*` and configurable other `x-amz-*` headers, optional maximum `Content-Length` for presigned PUT, optional requirement that `content-type`/`content-length` be signed, optional single-use enforcement keyed on the signature.
20. `response-*` query parameters: reject on anonymous requests; reject values containing bytes `0x00–0x1F`; optional allow-list of resulting content types/dispositions.
21. POST form uploads: parse the multipart preamble up to the `file` part with a hard cap (20 KB); reject if `file` is not last or more than one file; decode the policy; reject if `expiration` is past or further ahead than a configured maximum; require the policy `bucket` condition, the form `bucket` field (if any) and the addressed bucket to be identical; require a `key` condition and (configurable) a `content-length-range` with max ≤ configured limit; require every form field (except `file`, `policy`, `x-amz-signature`, `x-ignore-*`) to be covered by a condition; enforce `content-length-range` against the actual file part size; restrict `success_action_redirect` targets.
22. STS API requests (`Action=` in query or form body on `/`): separate policy class; allow-list of `Action` values; `Version=2011-06-15`; cap `DurationSeconds`; per-source and per-identity rate limits; optional JWT pre-checks without secrets (`alg` allow-list excluding `none`, `exp`, `iss`, `aud`); response not logged.
23. CORS preflight (`OPTIONS` + `Origin` + `Access-Control-Request-Method`): exempt from authentication requirements, subject to its own rate limit and origin/method allow-list.
24. Anonymous requests: allowed only for configured buckets/prefixes and methods; anonymous POST uploads (no `policy` field) default-deny.
25. Reject non-AWS `Authorization` schemes (`Basic`, `Bearer`, …) on the S3 virtual server unless explicitly enabled per path.
26. Pass-through integrity: the firewall must not alter `Host`, the request-target bytes (path and query, including percent-encoding and case), any header named in SignedHeaders, `Content-Length`/framing of aws-chunked bodies, or the body when a signed-payload mode is used; it must not add `x-amz-*` headers; added headers must be outside `x-amz-*` and configurable (Ceph 19.2.6/20.2.4 caveat for `Content-Type`).
27. The firewall must evaluate bucket/key policy on the same bytes the backend will canonicalise: no path normalisation, no `%2F` decoding, no `+`→space conversion before matching; requests whose path contains encodings that the firewall and backend could interpret differently (double encoding, overlong/invalid UTF-8, `%00`) are rejected.
28. Logging: record carrier, access key ID, scope, signed-headers list, payload mode, expiry data and decision; never log `Signature`, `X-Amz-Signature`, `x-amz-security-token`, `x-amz-s3session-token`, POST `policy`/`x-amz-signature`, STS request/response bodies, or full presigned URLs.
29. Error behaviour: S3-style XML errors with documented codes (`AccessDenied` 403, `AuthorizationHeaderMalformed` 400, `AuthorizationQueryParametersError` 400, `RequestTimeTooSkewed` 403, `InvalidRequest` 400) so SDKs do not retry indefinitely; no information about which check failed beyond the code.
30. Every structural rule individually switchable to log-only, because backend and client behaviour varies (sections 2.2, 5d).
31. Conformance tests: the AWS published vectors (GET object, PUT object, GET lifecycle, list objects, presigned GET, streaming PUT, streaming PUT with trailer) must pass through unmodified and still verify at the backend; each rule above has a positive and a negative test.

### 9.2 Requires secret keys (or derived signing keys / an external verification service)

32. Verify the SigV4 header signature (seed signature) using the canonicalisation of section 2 exactly, including all 26 edge cases; constant-time comparison.
33. Verify SigV4 presigned signatures (canonical query without `X-Amz-Signature`, payload `UNSIGNED-PAYLOAD`).
34. Verify POST-policy signatures (HMAC over the base64 policy string as received, byte-exact).
35. Verify aws-chunked chunk-signature chains and trailer signatures.
36. Verify SigV2 (HMAC-SHA1) if SigV2 is permitted; verify SigV4A (ECDSA P-256) if permitted.
37. Unknown access key ⇒ hard reject; an empty or default secret must never be used for verification (CVE-2026-88018).
38. Credential store requirements: source of truth and sync mechanism per backend; support for derived per-day signing keys instead of long-term secrets; handling of STS-issued temporary credentials (capture from STS responses or delegate verification); rotation and revocation latency bound; protection of the store on the BIG-IP.
39. Re-signing mode: after successful verification, construct a new request to the backend signed with firewall-held backend credentials; define handling for each client payload mode (hex → recompute or `UNSIGNED-PAYLOAD` over TLS; streaming → de-frame and re-sign), for presigned URLs (firewall-issued), POST policy (validate then translate), and identity mapping client key → backend key for authorisation and audit.
40. Bind identity-derived decisions (per-key rate limits that grant more, trusted identity headers to the backend, audit attribution) to a *verified* signature only; with 9.1 alone the access key ID is an unauthenticated claim (CVE-2026-79787).

### Open questions

- AWS live behaviour not confirmed: SigV2 acceptance on old-Region buckets today; error code for mixed carriers; handling of `+` in raw queries; rejection of unsigned-payload modes over HTTP; future-dated `X-Amz-Date`; case-insensitivity of `X-Amz-*` parameter names; field order tolerance in `Authorization`.
- Dell ECS and StorageGRID: exact SigV4 strictness (unsigned `x-amz-*` headers, presign extras, SigV2 switch) not documented in retrieved sources — needs lab tests per backend.
- Which backend versions are actually deployed (Ceph < 19.2.6/20.2.4 and all community MinIO builds are exposed to the unsigned-`x-amz-*` class; MinIO upstream was archived in April 2026 [S36][S33]).
- Is full verification in scope at all for AWS-backed deployments, given that AWS secrets cannot be obtained?
- BIG-IP feasibility and cost of SHA-256/HMAC over bodies and of multipart/aws-chunked stream parsing (platform topic).

---

## 10. Sources

- [S1] AWS, Authenticating Requests: Using the Authorization Header (SigV4) — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-auth-using-authorization-header.html
- [S2] AWS, Authenticating Requests: Using Query Parameters (SigV4) — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-query-string-auth.html
- [S3] AWS IAM, Create a signed AWS API request (SigV4/SigV4a derivation) — https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-create-signed-request.html
- [S4] AWS, Multi-Region Access Point requests — https://docs.aws.amazon.com/AmazonS3/latest/userguide/MultiRegionAccessPointRequests.html
- [S5] AWS, Signing and authenticating REST requests (SigV2) — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/RESTAuthentication.html
- [S6] AWS, POST Policy — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-HTTPPOSTConstructPolicy.html
- [S7] AWS, Creating an HTML Form (SigV4) — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-HTTPPOSTForms.html
- [S7b] AWS, Authenticating Requests: Browser-Based Uploads Using POST — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-authentication-HTTPPOST.html
- [S8] AWS, CreateSession API — https://docs.aws.amazon.com/AmazonS3/latest/API/API_CreateSession.html
- [S9] AWS, Authorizing Zonal endpoint API operations with CreateSession — https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-express-create-session.html
- [S10] MinIO, STS AssumeRoleWithWebIdentity — https://github.com/minio/minio/blob/master/docs/sts/web-identity.md
- [S11] Ceph, RGW STS — https://docs.ceph.com/en/latest/radosgw/STS/
- [S12] MinIO source: `cmd/auth-handler.go`, `cmd/signature-v4.go`, `cmd/signature-v4-parser.go`, `cmd/signature-v4-utils.go`, `cmd/streaming-signature-v4.go` — https://github.com/minio/minio/tree/master/cmd
- [S13] AWS IAM, SigV4 authentication methods / request elements — https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-authentication-methods.html ; https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-signing-elements.html ; and [S3]
- [S14] AWS, Signature Calculations for the Authorization Header: Single Chunk — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sig-v4-header-based-auth.html
- [S15] AWS, Checking object integrity for uploads (trailing checksums, chunk formats) — https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html
- [S16] botocore `auth.py` (SigV4Auth, S3SigV4Auth, S3SigV4QueryAuth, S3ExpressAuth, HmacV1Auth) — https://github.com/boto/botocore/blob/develop/botocore/auth.py
- [S17] NetApp KB, Pre-signed URL not expiring as expected in StorageGRID S3 for Signature V2 or V4 — https://kb.netapp.com/hybrid/StorageGRID/Maintenance/Pre-signed_URL_Not_Expiring_as_Expected_in_StorageGRID_S3_for_Signature_V2_or_V4
- [S18] AWS, Authenticating Requests (AWS Signature Version 4), overview — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sig-v4-authenticating-requests.html
- [S19] AWS IAM, Troubleshoot SigV4 — https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-troubleshooting.html
- [S20] Ceph, RGW S3 authentication — https://docs.ceph.com/en/latest/radosgw/s3/authentication/
- [S21] NetApp StorageGRID, Authenticate requests — https://docs.netapp.com/us-en/storagegrid/s3/authenticating-requests.html
- [S22] AWS IAM identifiers (unique ID prefixes) — https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_identifiers.html
- [S23] AWS IAM, Request temporary security credentials — https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp_request.html
- [S24] AWS, Download and upload objects with presigned URLs — https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html
- [S25] AWS, Signature Calculations: Multiple Chunks (aws-chunked) — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-streaming.html
- [S26] AWS, Signature calculations for trailing headers — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-streaming-trailers.html
- [S27] Ceph advisory CVE-2026-54330 — https://docs.ceph.com/en/latest/security/CVE-2026-54330/ ; https://github.com/ceph/ceph/security/advisories/GHSA-rmjq-ffrm-j6vj
- [S28] GitLab Runner issue 39701 (cache upload 403 on servers enforcing SigV4 signed-header rules) — https://gitlab.com/gitlab-org/gitlab-runner/-/work_items/39701
- [S29] Red Hat, CVE-2020-1760 — https://access.redhat.com/security/cve/CVE-2020-1760
- [S30] NVD CVE-2021-21390 / CVE-2021-21362 — https://nvd.nist.gov/vuln/detail/CVE-2021-21390 ; https://nvd.nist.gov/vuln/detail/CVE-2021-21362 ; https://advisories.gitlab.com/golang/github.com/minio/minio/CVE-2021-21390/
- [S31] AWS, S3 Signature Version 4 Authentication Specific Policy Keys — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/bucket-policy-s3-sigv4-conditions.html
- [S32] CVE-2026-41145 analysis — https://www.wiz.io/vulnerability-database/cve/cve-2026-41145 (secondary; GHSA-hv4r-mvr4-25vw not directly retrievable)
- [S33] CVE-2026-40344 analysis — https://www.wiz.io/vulnerability-database/cve/cve-2026-40344 (secondary; GHSA-9c4q-hq6p-c237)
- [S34] AWS, S3 error responses — https://docs.aws.amazon.com/AmazonS3/latest/developerguide/ErrorResponses.html
- [S35] AWS IAM, AWS Signature Version 4 for API requests — https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv.html
- [S36] CVE-2026-97731 — https://app.opencve.io/cve/CVE-2026-97731 ; https://silo.pgsty.com/about/security-advisories/#sn-2026-011 (secondary)
- [S37] CVE-2026-122267 — https://app.opencve.io/cve/CVE-2026-122267 ; https://github.com/chainguard-forks/minio/security/advisories/GHSA-48rv-pgqh-mhjg
- [S38] AWS, GetObject API — https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html
- [S39] Red Hat, CVE-2025-31489 — https://access.redhat.com/security/cve/CVE-2025-31489
- [S40] GitLab Advisory Database, minio/minio — https://advisories.gitlab.com/pkg/golang/github.com/minio/minio/
- [S41] MinIO blog, attack vector for CVE-2023-28432 and CVE-2023-28434 — https://blog.min.io/security-advisory-stackedcves
- [S42] CVE-2023-43040 — https://bugzilla.redhat.com/show_bug.cgi?id=2216855 ; https://openwall.com/lists/oss-security/2023/09/26/10
- [S43] Red Hat, CVE-2024-48916 — https://access.redhat.com/security/cve/CVE-2024-48916
- [S44] rclone advisory GHSA-xwwr-4h3p-r22c (CVE-2026-88018) — https://github.com/rclone/rclone/security/advisories/GHSA-xwwr-4h3p-r22c
- [S45] CVE-2026-79787 (Alluxio) — https://nvd.nist.gov/vuln/detail/CVE-2026-79787 ; https://www.vulncheck.com/advisories/alluxio-through-2.9.5-s3-rest-proxy-authentication-bypass-via-unverified-request-signature (read via search summaries only)
- [S46] OpenStack OSSA-2025-002 (CVE-2025-65073) — https://security.openstack.org/ossa/OSSA-2025-002.html
- [S47] OpenStack OSSA-2020-003 (CVE-2020-12692) — https://security.openstack.org/ossa/OSSA-2020-003.html
- [S48] WHATWG Fetch, CORS-preflight fetch — https://fetch.spec.whatwg.org/#cors-preflight-fetch (not re-fetched this session)

Source-quality notes: [S32][S33][S36][S45] are secondary summaries of advisories whose primary pages could not be fetched; version ranges in those rows should be re-checked against the primary GHSA before being used in a design. CVE descriptions in section 7 for the "privilege escalation" group and CVE-2020-11012/CVE-2024-36107/CVE-2023-28432 come from the advisory index [S40] only.
