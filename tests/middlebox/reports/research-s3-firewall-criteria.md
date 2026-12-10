# S3 firewall policy: which request criteria make good rule conditions

Research report, 2026-12-10. Independent of the earlier research in this repository: built only from
primary sources (AWS documentation, vendor documentation, security advisories) through a deep-research
run. Scope: an inline HTTP proxy between S3 clients and S3-compatible storage. It sees every request,
and its body if it reads it, but **does not hold the clients' secret keys**.

## 1. Summary

The strongest criteria are the ones AWS itself treats as authorization inputs. They fall into five
groups:

1. **authentication form**: header-signed, presigned query, browser POST or anonymous, plus signature
   version, presigned signature age, payload-signing mode and TLS version
2. **operation**: method plus sub-resource, with bucket and key scope
3. **request-parameter and header conditions**: list prefix and max-keys, copy source, ACL and grant
   headers, server-side encryption, metadata directive, tags
4. **source**, taken from the network path the proxy terminates
5. **identity**: access key ID, anonymous, session token

Because the proxy cannot verify signatures, it can trust a request field only as far as the backend
binds it cryptographically to the request. Three issues follow from that, and they are core design
requirements, not edge cases:

- **Unsigned headers.** Headers outside `X-Amz-SignedHeaders` can be added by anyone. In Ceph RGW
  CVE-2026-54330, a holder of a presigned URL added unsigned `x-amz-*` headers and the backend
  honoured them.
- **Body semantics.** Some meaning lives only in the body: DeleteObjects keys, POST-policy form
  fields.
- **Parser differentials.** The proxy and the backend can read the URL differently. In s3-proxy
  GHSA-rfgq-wgg8-662p, one component used the encoded path and the other the decoded path.

Recommended rule model: entry-point rules (per listener/VIP), ANDed with per-bucket rules. Use
deny-unless rules for the network perimeter and the auth form. Give every criterion explicit
semantics for an absent attribute. Use spoofable attributes only to deny, never to grant.

## 2. Method and limits

- **Sources and claims.** The run used 6 search angles and fetched 25 sources. It extracted 91
  claims, of which 25 went to adversarial verification by 3 independent votes; 23 were confirmed and
  2 refuted. After merging duplicates, 12 findings remain.
- **Confidence.** Each finding below states its verification vote. "Inference" marks a design
  conclusion drawn from documented behaviour, not a vendor statement.
- **Gap: AWS protocol pages.** These did not render for verification: SigV4 header auth, query auth,
  POST policy, streaming, and the SigV4 condition-key page. As a result, no verified claim covers:
  - SigV4a and SigV2 wire details, aws-chunked streaming and trailing checksums;
  - query-parameter case variants and duplicates, vhost-versus-path conflicts, method-override
    headers;
  - conditional, storage-class and checksum headers;
  - how NGINX, F5 and Cloudflare express S3 rules.

  On these points the report gives inference only, and says so.

## 3. Trust model for a proxy without keys

| attribute source | trustworthy? | why |
|---|---|---|
| TCP peer, listener/VIP, TLS session (version, SNI) | yes | the proxy terminates them itself |
| PROXY protocol / `X-Forwarded-For` / `Forwarded` / `X-Real-IP` | only from configured trusted hops | MinIO/AIStor: the default "trusts all proxies, which allows callers to spoof their source IP through forged forwarded headers"; it recommends `aws:Referer`, `aws:SourceIp` and `aws:UserAgent` "only to deny access as a secondary security measure ... Never use these three keys to grant access by themselves" (3-0) [MinIO, AIStor] |
| request line (method, path, query) and headers listed in `SignedHeaders` | yes, **if the backend verifies the signature** | the signature binds them; the proxy cannot check that itself |
| headers not in `SignedHeaders` | no, attacker-controlled | Ceph RGW before 20.2.4/19.2.6 honoured unsigned `x-amz-*` headers on presigned requests (CVE-2026-54330, CVSS 8.2); AWS rejects them (3-0) [USN-8867-1, oss-security] |
| body (DeleteObjects XML, POST form fields) | bound only by the payload hash or the POST policy signature, which the backend checks | the proxy must parse the body to know what the request does (3-0 / 2-1) |
| `User-Agent`, `Referer` | no | deny-only (MinIO guidance above) |

Consequence (inference). Each identity or header criterion holds only if two things are true: the
backend enforces signature validity, and the attribute is covered by the signature. A firewall can add
one guarantee of its own: reject requests that carry `x-amz-*` headers missing from `SignedHeaders`.
That protects backends that skip this check (finding F2).

## 4. Criteria catalogue

Priority P1 (must have), P2 (should), P3 (advanced), D (deny-only). "AWS" names the equivalent IAM or
bucket-policy construct.

| criterion | extraction from the wire | spoofable without the key? | bypass / ambiguity risks | AWS equivalent | security use | prio |
|---|---|---|---|---|---|---|
| **listener / VIP** (entry point) | proxy-local | no | backend reachable around the proxy | access point (`s3:DataAccessPointArn`, `s3:AccessPointNetworkOrigin` = Internet/VPC) | perimeter, per-tenant entry | P1 |
| **source address** (TCP peer, or trusted PROXY/XFF hop) | proxy-local | no (peer); yes (headers from untrusted hops) | forwarded headers from any peer | `aws:SourceIp`; via VPC endpoint `aws:VpcSourceIp`, `aws:SourceVpce`, `aws:SourceVpc`, `aws:VpceOrgID` | exfiltration: data only from expected networks | P1 |
| **auth form**: header / presigned query / POST / anonymous | Authorization header vs `X-Amz-Algorithm`+`X-Amz-Signature` query vs multipart POST form vs none | form is visible; validity needs the backend | presigned requests can carry extra unsigned headers | `s3:authType` = REST-HEADER / REST-QUERY-STRING / POST | presigned-URL abuse, shared-link exfiltration | P1 |
| **operation class**: object read/write/delete/list, bucket config, admin sub-resources | method + sub-resource query parameters + addressing | covered by the signature | case-variant and duplicate parameters; DeleteObjects has no IAM action of its own (per-key DeleteObject) | IAM actions (`s3:GetObject`, `s3:PutBucketPolicy`, ...) | ransomware (deletes, lifecycle, object lock), public exposure (policy, ACL) | P1 |
| **bucket + key prefix** (canonical) | Host (virtual-hosted) or first path segment; key = rest of the path, decoded **once** | covered by the signature | `%2F` encoded vs decoded mismatch (GHSA-rfgq-wgg8-662p, CVSS 9.4); `*` matching across `/`; vhost vs path conflict (inference) | resource ARN `bucket/prefix*` | tenant isolation | P1 |
| **identity** (access key ID) | `Credential=` in Authorization, `X-Amz-Credential`, SigV2 `AWS AKID:` / `AWSAccessKeyId` | key ID is public; misuse needs the secret, which the backend checks | none if the backend verifies | principal | tenant isolation, per-user rules | P2 |
| **temporary vs long-term credential** | presence of `x-amz-security-token` / `X-Amz-Security-Token` | visible | | `sts:authentication` (RGW); credential type | bounding presigned lifetime (temporary credentials: 15 min–36 h; long-term: unbounded) | P2 |
| **presigned expiry** (`X-Amz-Expires`, `X-Amz-Date` age, future skew) | query | signed | signer chooses `X-Amz-Date` and can future-date it | `s3:signatureAge` (reduces validity only, presigned only) | presigned-URL abuse | P2 |
| **signed-header coverage** (all `x-amz-*` in `SignedHeaders`) | Authorization / `X-Amz-SignedHeaders` vs headers present | n/a: this is the check | backends that skip it (RGW CVE-2026-54330) | AWS rejects such requests | privilege escalation via presigned URLs | P2 |
| **copy source** (`x-amz-copy-source`, also UploadPartCopy) | header; normalize URL-encoding, leading `/`, `?versionId` | covered when signed | encoding/slash variants; AWS docs themselves show both spellings | `s3:x-amz-copy-source` (CopyObject authorized as PutObject + read on the source) | cross-tenant data laundering | P2 |
| **ACL / grant headers** (`x-amz-acl`, `x-amz-grant-*`) | headers on PutObject, CreateBucket, PutBucketAcl | covered when signed (see coverage check) | unsigned additions on presigned requests | `s3:x-amz-acl`, `s3:x-amz-grant-*` | public exposure | P2 |
| **list parameters** (`prefix`, `delimiter`, `max-keys`) | query | signed | `max-keys` limits page size only (continuation tokens enumerate everything); `prefix` scopes listing, not Get/Put; an absent prefix needs explicit handling | `s3:prefix`, `s3:delimiter`, `s3:max-keys` | listing isolation; not an exfiltration cap | P3 |
| **multi-object delete body** (keys, version IDs, count) | XML body of `POST ?delete` | bound by payload hash / Content-MD5 | URL-only firewalls cannot see the keys | per key `s3:DeleteObject`, `s3:DeleteObjectVersion`, `s3:BypassGovernanceRetention` | ransomware (mass and versioned deletes) | P3 |
| **POST-policy form fields** (`key`, `bucket`, policy conditions) | multipart body | bound by the policy signature | backend bugs that take the bucket from the form (RGW CVE-2023-43040, 2-1) | POST policy conditions; `s3:authType` = POST | upload scoping | P3 |
| **server-side encryption headers** (SSE-S3/KMS/C, KMS key ID) | headers | covered when signed | | `s3:x-amz-server-side-encryption`, `...-aws-kms-key-id` | enforce encryption; ransomware via attacker-chosen SSE-C or KMS keys (AWS blog, fetched but not in the verified set) | P3 |
| **metadata directive, request tags** | headers | covered when signed | | `s3:x-amz-metadata-directive`, `s3:RequestObjectTag/*` | data classification rules | P3 |
| **payload signing mode** (`x-amz-content-sha256`: hex / UNSIGNED-PAYLOAD / STREAMING-*) | header | signed | the proxy cannot verify per-chunk signatures (inference) | `s3:x-amz-content-sha256` | require signed payloads | P3 |
| **signature version** (SigV4, SigV4a, SigV2) | algorithm string (`AWS4-HMAC-SHA256`, `AWS4-ECDSA-P256-SHA256`, `AWS `) | visible | | `s3:signatureversion` | retire SigV2 | P3 |
| **TLS version** | proxy-local | no | | `s3:TlsVersion`, `aws:SecureTransport` | transport policy | P3 |
| **User-Agent, Referer** | headers | yes | trivially forged | `aws:UserAgent`, `aws:Referer` | secondary deny only | D |

Sources for the table: AWS Service Authorization Reference for S3, S3 User Guide condition keys,
presigned-URL guardrails, access point policies, VPC endpoint documentation, Ceph RGW bucket policy
documentation, MinIO/AIStor access documentation, USN-8867-1, GHSA-rfgq-wgg8-662p, Red Hat 2216855.
Verification votes are in §9.

## 5. Bypass classes a rulebase has to design for

1. **Parser differential between firewall and backend** (3-0). In s3-proxy the auth middleware
   matched rules on the encoded `RequestURI` while the bucket handler used the decoded path.
   `PUT /upload/foo%2Frestricted/drafts/` matched an open rule and wrote into a protected prefix
   without credentials (CVE-2026-42882). The same advisory reports glob `*` matching across `/`.
   Rule: decode bucket and key exactly once, the way the backend does. Reject or normalize `%2F`,
   dot segments and duplicate or case-variant parameters. Anchor patterns so `*` does not cross `/`.
   (The parameter-case, duplicate and vhost-vs-path parts are inference.)
2. **Unsigned headers on signed requests** (3-0). Check that every `x-amz-*` header is covered by the
   signature (CVE-2026-54330).
3. **Semantics in the body** (3-0 for DeleteObjects; 2-1 for POST policy). DeleteObjects keys and
   version IDs are only in the XML body. A POST upload's key and bucket come from form fields.
   Prefix rules, versioned-delete rules and delete-count limits need body parsing.
4. **Absent attributes** (3-0). VPC-endpoint keys, the list prefix, the copy source,
   `X-Amz-Expires` and the session token each exist only in some requests. AWS handles this with
   `...IfExists` operators and pairs an Allow with a Deny on `s3:prefix` so a list without a prefix is
   covered. Every criterion needs defined behaviour when the attribute is missing, and a perimeter
   deny should fail closed.
5. **Paths around the proxy** (3-0, by analogy). An access-point policy restricts only traffic through
   that access point; direct bucket access bypasses it unless the bucket layer restates the rule. A
   firewall is likewise bypassed if the backend is reachable another way.

## 6. How others express S3 access rules

- **AWS IAM / bucket policies.** Actions plus resource ARNs plus condition keys. Examples:
  `s3:authType`, `s3:signatureversion`, `s3:signatureAge`, `s3:x-amz-content-sha256`,
  `s3:TlsVersion`, `aws:SecureTransport`, `aws:SourceIp`, `aws:SourceVpce`, `s3:prefix`,
  `s3:max-keys`, `s3:x-amz-copy-source`, `s3:x-amz-acl`, the SSE keys and object tags. Explicit
  deny wins.
  - AWS's presigned guardrail `DenyNonHeaderAuth` denies `s3:authType != REST-HEADER`, with
    exceptions for tagged principals. AWS calls it optional: it breaks console uploads and, in
    bucket-policy form, cross-Region copy unless `aws:ViaAWSService` is exempted.
  - AWS's data-perimeter policy denies `s3:*` unless the source is the corporate CIDR or an
    organization VPC endpoint, using `...IfExists` operators.
- **S3 Access Points.** Access point policy AND bucket policy. Network origin is `Internet` or `VPC`
  (`s3:AccessPointNetworkOrigin`); a bucket can delegate with `s3:DataAccessPointAccount`.
- **VPC endpoints.** Bucket policies keyed on `aws:SourceVpce`. Through an endpoint `aws:SourceIp` is
  unavailable and `aws:VpcSourceIp` applies.
- **Ceph RGW.** Supports only eight global condition keys for every request: `aws:CurrentTime`,
  `aws:EpochTime`, `aws:PrincipalType`, `aws:Referer`, `aws:SecureTransport`, `aws:SourceIp`,
  `aws:UserAgent`, `aws:username`.
  - It **never populates** `s3:authType`, `s3:signatureAge` or `s3:signatureversion`. Policies that use
    them parse but never match.
  - It supports the per-action keys (prefix, copy source, SSE, ACL/grant, tags) and sets
    `sts:authentication` for session tokens.
  - It can take `aws:SourceIp` from the first `X-Forwarded-For` entry (3-0, checked against
    `rgw_op.cc`).
- **MinIO / AIStor.** AWS-style policies. Header-derived keys are documented as spoofable and
  deny-only. Trusted upstream proxies must be configured explicitly (`trusted_upstream_proxies`, an
  AIStor setting). Community MinIO and RustFS had the same forwarded-header trust issue.
- **NGINX, F5, Cloudflare, Envoy-based gateways.** No verified source on how they model S3
  operations or parse SigV4 natively (open question).

The backend gaps (RGW cannot match on auth form or signature age) are a concrete argument for
enforcing these criteria in a proxy.

## 7. Recommended rule model

Inference, built on the verified behaviour above.

1. **Canonicalize first.**
   - Derive operation, bucket, key, sub-resources and auth form once, with the backend's decoding
     rules.
   - Reject what cannot be canonicalized unambiguously: encoded `/` in a bucket, dot segments,
     duplicate or case-variant sub-resources, conflicting Host and path buckets.
   - Every rule matches on this canonical form only.
2. **Layered evaluation.** Entry-point rule set (listener/VIP) AND bucket rule set, as with access
   points. Within a set, explicit deny overrides allow (AWS) or first match (firewall style). Pick one
   and state it; deny-overrides is safer when rules are composed from several owners.
3. **Perimeter as deny-unless.** Deny unless the source and listener are expected. Missing
   attributes fail closed (the `IfExists` pattern made explicit per criterion).
4. **Typed attributes with explicit absent semantics.** Each condition says what happens when the
   attribute is not in the request: match, no match, or deny.
5. **Spoofable attributes are deny-only.** This covers User-Agent, Referer and forwarded headers from
   untrusted hops.
6. **Signed-coverage gate.** Before any header criterion is used, require every `x-amz-*` header to
   be in `SignedHeaders`.
7. **Body-aware operations.**
   - DeleteObjects: evaluate every key and version ID as a DeleteObject or DeleteObjectVersion;
     optionally cap the number of keys.
   - POST policy: take the key from the form and ignore any bucket field that conflicts with the
     URL.
   - CopyObject / UploadPartCopy: evaluate the copy source as a read.
8. **Presigned controls.**
   - Cap `X-Amz-Expires`.
   - Check `X-Amz-Date` age and future skew against the proxy clock.
   - Optionally deny presigned requests made with long-term credentials (no session token), since
     their future-dated validity is unbounded.

## 8. Prioritized criteria

- **P1**
  - source by listener/VIP and TCP peer (or a trusted PROXY/XFF hop), as the perimeter;
  - auth form (header / presigned / POST / anonymous) with per-identity exceptions;
  - operation class from method + sub-resource (object read/write/delete/list, bucket configuration,
    admin sub-resources: policy, ACL, lifecycle, CORS, encryption, replication, object lock,
    tagging);
  - canonical bucket and key prefix.
- **P2**
  - access key ID and temporary vs long-term credentials;
  - presigned expiry, age and skew;
  - signed-header coverage;
  - copy-source scope;
  - ACL/grant headers (public exposure).
- **P3**
  - DeleteObjects body (keys, versions, count) and POST-policy fields;
  - SSE requirements;
  - payload-signing mode;
  - TLS version;
  - signature version;
  - list `max-keys`.
- **Deny-only**: User-Agent, Referer, untrusted forwarded headers.

Threat mapping:

| threat | criteria |
|---|---|
| exfiltration | source/listener, auth form (presigned), copy source, list scope |
| ransomware | delete operations incl. DeleteObjects body and versioned deletes, `BypassGovernanceRetention`, lifecycle and object-lock configuration, attacker-supplied SSE-C/KMS keys (unverified) |
| presigned abuse | auth form, expiry/age/skew, signed-header coverage, credential type |
| public exposure | ACL/grant headers, bucket policy / ACL / public-access sub-resources |
| tenant isolation | identity, canonical bucket/prefix, copy source |

## 9. Verification record

| finding | vote | sources |
|---|---|---|
| auth-form keys (`s3:authType` values, `signatureversion`, `signatureAge`, `x-amz-content-sha256`, `TlsVersion`) and the `DenyNonHeaderAuth` guardrail | 3-0 | AWS Service Authorization Reference; presigned-URL guardrails |
| `s3:signatureAge` only reduces validity, presigned only; signer can future-date; temporary credentials 15 min–36 h, long-term unbounded | 3-0 | presigned-URL guardrails |
| only `SignedHeaders` are bound; RGW CVE-2026-54330 | 3-0 | USN-8867-1; oss-security 2026/08/19; Ceph CVE page |
| request-parameter and header condition keys and their limits | 3-0 | Service Authorization Reference; S3 condition keys; Ceph bucket policy |
| DeleteObjects per-key authorization and body semantics | 3-0 | Service Authorization Reference; DeleteObjects API |
| RGW POST-policy bucket-field bypass (CVE-2023-43040) | 2-1 (alternative wording 0-3) | Red Hat 2216855 |
| encoded/decoded path differential (GHSA-rfgq-wgg8-662p) | 3-0 | GHSA; OSV |
| source by network path; VPC-endpoint keys; data-perimeter policy | 3-0 | S3 VPC endpoint examples; AWS Security Blog; PrivateLink docs; IAM condition keys |
| forwarded headers spoofable; deny-only use | 3-0 | MinIO/AIStor docs; SILO source-address write-up |
| absent vs non-matching attributes (`IfExists`) | 3-0 | AWS Security Blog; IAM condition keys; S3 condition keys |
| access point AND bucket layering; network origin | 3-0 | access point policies |
| Ceph RGW supports 8 global keys; never sets auth-form keys | 3-0 | Ceph bucket policy docs; `rgw_op.cc` |

**Refuted:**

- "Dot segments bypass a `**` prefix rule in s3-proxy" (1-2). Only the `%2F` differential is
  verified.
- "RGW took the target bucket from the POST form field" as worded (0-3). The 2-1 wording above is the
  verified one.

## 10. Open questions

- How do AWS S3, Ceph RGW and MinIO handle ambiguous requests: duplicate or case-variant
  sub-resources (`?acl&ACL`), a bucket in both Host and path, double-encoded keys, method-override
  headers? A firewall cannot match every backend's canonicalization without this.
- Which signature versions and payload modes does each target backend still accept, and which should
  a firewall deny by default, given that it cannot verify per-chunk signatures?
- Can a proxy apply a signature-age limit more reliably than AWS by checking `X-Amz-Date` against its
  own clock and capping `X-Amz-Expires`? How should it treat long-term keys?
- How do commercial WAFs and API gateways (F5 BIG-IP/ASM, NGINX, Cloudflare, Envoy) model S3
  operations, presigned URLs and body-dependent operations, and does any of them parse SigV4 fields
  natively?

## 11. Sources

Primary:

- AWS Service Authorization Reference, Amazon S3: https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazons3.html
- Amazon S3 User Guide, condition keys: https://docs.aws.amazon.com/AmazonS3/latest/userguide/amazon-s3-policy-keys.html
- Amazon S3 User Guide, policy actions: https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-with-s3-policy-actions.html
- Amazon S3 User Guide, VPC endpoint bucket policies: https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-bucket-policies-vpc-endpoint.html
- Amazon S3 User Guide, access point policies: https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-policies.html
- AWS Prescriptive Guidance, presigned URL guardrails: https://docs.aws.amazon.com/prescriptive-guidance/latest/presigned-url-best-practices/additional-guardrails.html
- AWS PrivateLink, gateway endpoints for S3: https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html
- AWS IAM, global condition keys: https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_condition-keys.html
- AWS Security Blog, data perimeter (expected networks): https://aws.amazon.com/blogs/security/establishing-a-data-perimeter-on-aws-allow-access-to-company-data-only-from-expected-networks
- Amazon S3 API, REST authentication: https://docs.aws.amazon.com/AmazonS3/latest/API/RESTAuthentication.html
- Amazon S3 API, DeleteObjects: https://docs.aws.amazon.com/AmazonS3/latest/API/API_DeleteObjects.html
- Ceph RGW bucket policies: https://docs.ceph.com/en/reef/radosgw/bucketpolicy/ and `src/rgw/rgw_op.cc` (https://github.com/ceph/ceph/blob/main/src/rgw/rgw_op.cc)
- Ceph CVE-2026-54330: https://docs.ceph.com/en/latest/security/CVE-2026-54330 ; Ubuntu USN-8867-1: https://ubuntu.com/security/notices/USN-8867-1 ; oss-security: https://www.openwall.com/lists/oss-security/2026/08/19/4
- Red Hat Bugzilla 2216855 (CVE-2023-43040): https://bugzilla.redhat.com/show_bug.cgi?id=2216855
- GHSA-rfgq-wgg8-662p (s3-proxy, CVE-2026-42882): https://github.blesdmm.dns-dynamic.net/advisories/GHSA-rfgq-wgg8-662p ; OSV: https://osv.dev/vulnerability/GHSA-rfgq-wgg8-662p
- MinIO policy-based access control: https://min.io/docs/minio/linux/administration/identity-access-management/policy-based-access-control.html ; AIStor IAM access: https://docs.min.io/enterprise/aistor-object-store/administration/iam/access/

Secondary:

- AWS Security Blog, preventing unintended encryption of S3 objects (fetched; its claims were not among those verified): https://aws.amazon.com/blogs/security/preventing-unintended-encryption-of-amazon-s3-objects

- Tenable CVE-2026-41145: https://www.tenable.com/cve/CVE-2026-41145
- WithSecure, "Pre-signed at your service" (fetched; its claims were not among those verified): https://www.withsecure.com/fi/resurssit/w-labs/pre-signed-at-your-service/
- SILO source-address trust write-up: https://silo.pigsty.io/blog/security/source-address-trust/

Did not render during verification (no claims taken from them): AWS SigV4 condition keys, SigV4
query and header authentication, POST policy construction, POST authentication, streaming upload pages.
