---
title: S3 protocol conformance testing for an HTTP reverse proxy between S3 clients and S3 servers
type: research-report
audience: AI agents and engineers planning or building conformance tests for s3firewall
date: 2026-12-09
method: >
  Multi-agent deep research. 5 search angles, 22 sources fetched, 102 claims extracted, top 25 claims
  adversarially verified (3 independent votes each; 2 of 3 refuting votes kill a claim). 21 confirmed, 4 refuted.
  Confirmed claims were merged into 12 findings.
status: research input, not yet validated against s3firewall itself
---

# S3 protocol conformance testing for an HTTP reverse proxy

## How to use this document (for agents)

- Each finding has an ID (`F1`…`F12`), a confidence level, the verification vote and its sources.
  Cite the IDs when you derive tests or design decisions from them.
- Treat **high** confidence as safe to act on. Treat **medium** as a hypothesis to confirm in the lab first.
- Do **not** rely on anything in [Refuted claims](#refuted-claims-do-not-use).
- Several proxy-specific conclusions are inferences from sources that are not about proxies. These are
  marked *inference*. Validate them against s3firewall before treating them as requirements.
- The checklist in [Proxy-specific test checklist](#proxy-specific-test-checklist) is the actionable part.
  [Mapping to this repository](#mapping-to-this-repository) shows which existing assets to reuse.

## Question

What test clients, test servers and approach best show whether an HTTP reverse proxy placed between
S3 clients and S3 servers conforms to the S3 protocol?

## Answer in brief

1. **Approach: differential testing (F5).** Run the same S3 workload against each backend twice,
   directly and through the proxy. Compare status, error code and message, response headers, and object state
   before and after each call. Only the differences are attributed to the proxy.
2. **Clients: combine three kinds, because no single suite is enough (F1).**
   - `ceph/s3-tests` for the broadest API coverage (F2).
   - A multi-SDK/CLI matrix in the style of MinIO Mint (F3), including current and older SDK
     checksum defaults (F12).
   - A raw-REST, SDK-free client, because SDKs normalise inputs and can hide edge cases (F4).
3. **Servers: several real backends with complementary features, plus instrumented servers.**
   - Real AWS S3 as the reference where possible. Emulators are a poor reference (F6).
   - Garage for SigV4, addressing styles and multipart (F7), and Ceph RGW for what Garage lacks.
   - HTTP-Garden-style echo and parse-reporting servers, to see exactly what the proxy forwarded (F9).
4. **Make the proxy-specific failure modes explicit tests:** SigV4 integrity and the Host header (F10),
   aws-chunked streaming and trailers (F11), and backend error pass-through (F8).

## Scope assumption: pass-through or re-signing proxy

The byte-for-byte and "do not touch signed material" expectations (F9, F10, F11) apply to a
**transparent pass-through proxy** that forwards the client's own signature.

A proxy that **terminates and re-signs** requests with its own credentials may legitimately rewrite Host,
re-chunk bodies and change headers. It needs different expected results: compare semantic outcomes
(status, object state, error codes) rather than wire bytes. Decide which mode s3firewall runs in, or which
modes it supports, before deriving pass/fail criteria.

## Findings

### F1. No single open-source conformance tool is enough; combine several
- Confidence: **high** (3-0)
- Claim: The SNIA COS Test Tools TWG reviewed four tools: ceph/s3-tests, MinIO Mint, the Versity S3 Gateway
  test suite and Snowflake S3Compat. Its conclusion: "no one available COS test tool is ready to fully satisfy
  general interoperability needs".
  - ceph/s3-tests has the widest S3 API coverage (including STS, lifecycle and storage class, ACL/IAM) but
    drives only Boto3.
  - Mint has the broadest SDK and CLI coverage but was archived upstream in March 2025.
- Source: SNIA white paper (2026) [S1].

### F2. ceph/s3-tests can be pointed at the proxy by configuration alone
- Confidence: **high** (3-0)
- Claim: A single config file, named by the `S3TEST_CONF` environment variable, holds the endpoint and
  credentials. Set the endpoint to the proxy.
  - Run it with `S3TEST_CONF=your.conf tox -- <path or node id>`, for example `test_s3.py::test_bucket_list_empty`.
  - The baseline needs two sets of credentials. IAM and STS tests need extra config sections.
  - Current upstream uses Boto3 only. The claim that it also uses Boto2 was refuted.
- Inference: pointing the endpoint at a proxy follows directly from the configuration model.
- Source: [S2].

### F3. Mint-style multi-SDK testing is still usable through maintained forks
- Confidence: **high** (3-0)
- Claim: Storj's S3 gateway runs a Mint fork (`gateway-mint`) on every commit.
  - It is started with `make integration-env-start integration-mint-tests`.
  - A `TEST` variable selects a single suite, for example `TEST=aws-sdk-php make integration-mint-tests`.
  - Suites include aws-sdk-go, aws-sdk-java, awscli, minio-go, s3cmd, s3select, aws-sdk-php and aws-sdk-ruby.
- Use: a template for running a matrix of real SDK clients against the proxy.
- Sources: [S3], [S1].

### F4. Include raw-REST, SDK-free clients
- Confidence: **high** (3-0)
- Claim: SDKs "commonly normalize or correct inputs for user convenience", so an SDK-based test can silently
  fail to send the edge case it was written for.
  - The Versity S3 Gateway suite models a component that both serves S3 and acts as an S3 client to a backend,
    which is the proxy's position. It treats AWS behaviour as the source of truth and uses an SDK-free Go client
    to generate signed cURL requests. Its REST tests log the exact cURL sequence sent.
  - HTTP wire traces also help, at the cost of large logs.
  - No existing tool compares several SDKs call by call.
- Caveats: Versity's IAM and ACL tests run only against Versity unless their setup is modified. Raw-REST suites
  are hard to extend to complex APIs.
- Source: [S1].

### F5. Use differential testing as the core method
- Confidence: **high** (3-0)
- Claim: Issue the same REST calls along two paths and compare:
  - return values
  - error codes and messages
  - the state of key objects before and after each call, which catches discrepancies with no immediate symptom
- Inference: the method comes from comparing emulators with real cloud services (Mazhar et al., ASE).
  Applying it to a proxy is an inference: the proxied path takes the emulator's place.
- Source: [S4].

### F6. Do not use S3 emulators as the reference server
- Confidence: **high** (3-0)
- Claim: A grammar-aware, RESTler-style fuzzer found that LocalStack differed from real AWS on 33 of 97 S3 APIs
  (34%), and on 94 of 255 APIs (37%) across five services. Many of those APIs were advertised as supported.
- Use real AWS S3 as ground truth where possible.
- Caveats: the fuzzing went through SDK calls, not raw HTTP. Some discrepancies were bugs in AWS itself.
  The data is a 2023–2024 snapshot.
- Source: [S4].

### F7. Run several backends with complementary feature sets
- Confidence: **high** (3-0)
- Claim: Garage implements:
  - SigV4, including presigned URLs
  - path-style and virtual-host addressing
  - SSE-C
  - PostObject
  - all multipart endpoints, including UploadPartCopy

  It is missing SigV2, bucket versioning, object lock, PutBucketAcl/PutObjectAcl and PutBucketPolicy.
  A FOSDEM 2026 talk still lists versioning as absent.
- Use: Garage for SigV4, Host-header, virtual-host and multipart cases. Pair it with a fuller backend such as
  Ceph RGW for the missing features. Ceph RGW's coverage was not verified separately in this research.
- Source: [S5].

### F8. Use backend "not implemented" responses to test error pass-through
- Confidence: **medium** (2-1)
- Claim: Garage documents that "all endpoints that are missing on Garage will return a 501 Not Implemented",
  and that some `x-amz-` headers are not implemented. These 501s can check that the proxy passes backend
  errors through unchanged.
- Caveats:
  - A 501 can be mistaken for a proxy fault.
  - Some unsupported features are stubbed or partial and return success-shaped responses, not 501
    (GetBucketVersioning, GetBucketAcl, lifecycle).
  - **Keep an expected-failure list for each backend.**
- Source: [S5].

### F9. Put instrumented servers behind the proxy (HTTP Garden style)
- Confidence: **high** (3-0, three underlying claims)
- Claim: The HTTP Garden (Kallus et al., 2024) uses three classes of server:
  - origin servers that respond with how they parsed the request (body, URI, headers, version as JSON)
  - transducers
  - echo servers that return the raw bytes they received, in a way that preserves relative timing

  The paper argues that "not all parsing discrepancy-related vulnerabilities are detectable by examining a
  gateway server's output alone".
- Use:
  - An echo backend shows whether the proxy rewrote, normalised or un-pipelined requests.
  - Parse-reporting backends show how each real backend interpreted what the proxy forwarded.
- Inference: applying this to S3 is an inference. An echo backend does not speak S3, so it tests only how
  faithfully the proxy forwards. Use it alongside real backends.
- Source: [S6].

### F10. SigV4 integrity is the central proxy-specific test area
- Confidence: **high** (3-0, four underlying claims)
- Claim: S3 recomputes the signature from the request it actually receives and returns
  `403 SignatureDoesNotMatch` on any mismatch. A transparent proxy must not change:
  - the Host header
  - the canonical URI or path encoding
  - the query string
  - any signed header, including headers signed into a presigned URL (for example Content-Type)

  The classic failure is Host rewriting, which breaks SigV4 while SigV2 still works. Apache, for example,
  needs `ProxyPreserveHost On`.
- Qualifications:
  - Changes that leave the canonical form unchanged do not break signatures: header-name case, whitespace
    folding, query parameter order.
  - Adding unsigned headers such as `X-Forwarded-For` does not break signatures.
  - SigV2 can break under virtual-host addressing.
- Sources: [S7], [S8].

### F11. Streaming uploads (aws-chunked) are where proxies break most
- Confidence: **high** (3-0, three underlying claims)
- Claim: In SigV4 streaming, the signature of chunk *n* = F(chunk *n*, signature of chunk *n−1*), seeded by a
  signature over the headers. Re-chunking, reordering or changing any byte breaks validation at the backend.
  - `Content-Length` (encoded size) and `x-amz-decoded-content-length` (raw size) are both in SignedHeaders.
    They must not be recomputed or stripped.
  - Trailer uploads require `x-amz-content-sha256: STREAMING-…-TRAILER` and an `x-amz-trailer` header to
    reach the backend intact.
- Caveats:
  - `STREAMING-UNSIGNED-PAYLOAD-TRAILER` has no per-chunk signatures.
  - `Content-Length` is omitted when `Transfer-Encoding` is used.
  - A re-signing proxy may legitimately re-chunk.
- Sources: [S9], [S10].

### F12. The client matrix must include current and older SDK checksum defaults
- Confidence: **high** (3-0)
- Claim: Since about December 2024, AWS SDKs and the CLI calculate a request checksum by default:
  `request_checksum_calculation=WHEN_SUPPORTED`, with CRC32 or CRC64NVME. The opt-out is `WHEN_REQUIRED`.
  In practice this sends aws-chunked bodies with `STREAMING-UNSIGNED-PAYLOAD-TRAILER` and `x-amz-trailer`,
  which changes the upload wire format the proxy sees.
- Verifiers found reports of this default breaking third-party S3 servers: Ceph RGW Red Hat Bugzilla
  2367319 and 2370002, and a GitLab Runner merge request (6691).
- Test with `WHEN_SUPPORTED`, with `WHEN_REQUIRED`, and with pre-2025 SDK versions.
- Sources: [S11], [S12].

## Recommended test stack

| Layer | Component | Purpose | Findings |
|---|---|---|---|
| Method | Differential runner: same request directly and through the proxy, then diff | Attribute differences to the proxy | F5 |
| Client | ceph/s3-tests (`S3TEST_CONF` endpoint set to the proxy) | Broad API coverage | F1, F2 |
| Client | Mint-style SDK/CLI matrix (for example storj `gateway-mint`) | Wire-format diversity across SDKs | F1, F3 |
| Client | SDK checksum settings `WHEN_SUPPORTED` / `WHEN_REQUIRED`, plus old SDK versions | Trailer and aws-chunked variants | F12 |
| Client | Raw-REST signed client (Versity-style, or this repo's `s3lab.py`) | Edge cases SDKs would normalise | F4 |
| Server | Real AWS S3 | Ground truth | F6 |
| Server | Garage | SigV4, addressing, multipart; 501 pass-through | F7, F8 |
| Server | Ceph RGW (and other backends) | Versioning, object lock, ACL, policy | F7 |
| Server | Echo server and parse-reporting backends | Byte-exact forwarding; parser differentials | F9 |
| Data | Expected-failure list for each backend | Separate backend gaps from proxy faults | F8 |

## Proxy-specific test checklist

Expected results below are for **pass-through** mode. In **re-signing** mode, compare outcomes, not bytes.

| ID | Test | Expected (pass-through) | Findings |
|---|---|---|---|
| C1 | Path-style and virtual-host requests; inspect the Host header at the echo backend | Host unchanged; backend returns 2xx | F10, F9 |
| C2 | Path with reserved and percent-encoded characters (`%2F`, `+`, space, unicode, `..`) | Path bytes forwarded unchanged; no `SignatureDoesNotMatch` | F10 |
| C3 | Query strings: empty values, repeated keys, unusual encodings, presigned `X-Amz-*` parameters | Query bytes unchanged | F10 |
| C4 | Presigned GET/PUT with signed Content-Type and other signed headers | Signed headers forwarded unchanged | F10 |
| C5 | Unsigned headers added by the proxy (for example `X-Forwarded-For`) | No signature failure | F10 |
| C6 | aws-chunked signed streaming (`STREAMING-AWS4-HMAC-SHA256-PAYLOAD`) at several chunk sizes | Body forwarded byte for byte; no re-chunking | F11 |
| C7 | aws-chunked with trailers, signed and unsigned (`STREAMING-…-TRAILER`, `x-amz-trailer`) | Trailer and headers reach the backend intact | F11, F12 |
| C8 | `Content-Length` vs `Transfer-Encoding: chunked` combined with `x-amz-decoded-content-length` | Neither header recomputed or stripped | F11 |
| C9 | SDK matrix uploads with `WHEN_SUPPORTED`, `WHEN_REQUIRED` and an old SDK | Same outcome as the direct path | F12, F3 |
| C10 | Operations the backend does not support (Garage 501s, stubbed endpoints) | Backend status, error code and body passed through unchanged | F8 |
| C11 | Full ceph/s3-tests run, direct and proxied, then diffed | Proxied failures ⊆ direct failures | F2, F5 |
| C12 | Object state checks after each mutating call (metadata, ETag, versions, ACL) | Same state on both paths | F5 |
| C13 | Parse-reporting backends behind the proxy for ambiguous framing and headers | Backend sees what the client sent | F9 |

## Mapping to this repository

Existing assets, as of commit `96b44af`:

- `tests/lab/s3lab.py`: an independent SigV4 signer and raw-socket request builder (`req`, `raw`,
  `presign_query`, `sign_headers`, `aws_chunked_unsigned`). It is already a raw-REST, SDK-free client (F4).
  Retarget it at a proxy with `S3LAB_TARGET` / `S3LAB_ADMIN` or `s3lab.config.json`, then run
  the same tests directly and through the proxy (F5).
- `tests/lab/t5_proxy.py`: a passive, byte-forwarding logging proxy that records request lines, verbatim
  headers, framing and body prefixes. Use it as a reference "ideal pass-through" and as a tap to compare what
  enters and leaves s3firewall (F9).
- `tests/lab/setup/` defines backends: ceph-rgw, garage, seaweedfs, rustfs, cloudserver and s3proxy in
  `docker-compose.yml`; minio and versitygw as binaries; plus `silo` in the backend table. This already
  gives the multi-backend set of F7. AWS S3 is not included (F6).
- `tests/lab/results/` (t1, t3, t5, t6, t8): results from running directly against the backends.
  These can serve as the "direct" side of a differential run, and as the source for each backend's
  expected-failure list (F8).
- `research.tgz` contains `research/firewall-tests/` (the security-focused verification suite) and
  `research/catalog/` (S3 operation, header and query catalogs, and backend support data). The catalog can
  generate C2, C3 and C10 cases.

Gaps relative to this report: no ceph/s3-tests integration, no multi-SDK matrix, no SDK checksum-mode
variants, no echo or parse-reporting backend, no AWS S3 reference, and no automated differential diff.

## Refuted claims (do not use)

| Claim | Vote | Source |
|---|---|---|
| ceph/s3-tests uses Boto2 and Boto3 (current upstream uses Boto3 only) | 1-2 | [S2] |
| Storj's gateway runs Splunk's s3-tests fork and prefers it over upstream | 1-2 | [S3] |
| `diffmirror` is a differential-testing proxy suitable for comparing S3 paths | 0-3 | pkg.go.dev/github.com/dt/diffmirror |
| SDKs validate response checksums by default, so a body-changing proxy causes client-side errors | 0-3 | [S11] |

## Caveats and time sensitivity

- Proxy-specific conclusions in F5, F9, F10 and F11 are partly inferred from sources about emulators, generic
  HTTP parsing, and AWS signing docs. None of the sources directly studies S3 proxies.
- Mint upstream was archived in March 2025.
- The SNIA paper is from 2026, and its tool assessments may age.
- The change log on Garage's compatibility page ends in 2022, though a 2026 talk still lists versioning as absent.
- The LocalStack figures are a 2023–2024 snapshot.
- SDK checksum defaults changed around December 2024, so SDK versions differ on the wire.
- MinIO, AWS S3, SeaweedFS and Ceph RGW were not separately verified as test backends in this research.

## Open questions

1. Is any actively maintained multi-SDK suite replacing MinIO Mint (for example storj `gateway-mint` or a
   SNIA successor)? How well does it cover trailer checksums?
2. How should expected results and test configuration differ between a re-signing proxy and a pass-through
   proxy?
3. What is the baseline ceph/s3-tests pass/fail profile for each backend (Ceph RGW, Garage, MinIO, AWS S3)?
   It is needed to separate proxy faults from backend gaps.
4. How do HTTP/2 ↔ HTTP/1.1 translation, TLS termination, connection reuse and smuggling-style parsing
   differences in the proxy interact with SigV4 and aws-chunked uploads? Does any tool target these
   combinations?

## Sources

| ID | Source | Quality |
|---|---|---|
| S1 | SNIA, *Open-Source S3 Multi-Vendor Interoperability Tools: Ecosystem and Improvements* (white paper, 2026). https://www.snia.org/sites/default/files/White%20Papers/SNIA-Open-Source-S3-Multi-Vendor-Interoperability-Tools-Ecosystem-and-Improvements-White-Paper.pdf | primary |
| S2 | ceph/s3-tests README. https://github.com/ceph/s3-tests | primary |
| S3 | storj/gateway-st README and Jenkinsfile. https://www.github.com/storj/gateway-st | primary |
| S4 | Mazhar et al., cloud-emulator differential testing (ASE). https://tianyin.github.io/pub/cloudtest.pdf | primary |
| S5 | Garage S3 compatibility reference. https://garagehq.deuxfleurs.fr/documentation/reference-manual/s3-compatibility/ | primary |
| S6 | Kallus et al., *The HTTP Garden* (2024). https://arxiv.org/pdf/2405.17737 | primary |
| S7 | AWS re:Post, presigned URL signature mismatch. https://repost.aws/knowledge-center/s3-presigned-url-signature-mismatch | primary |
| S8 | Dell KB 000034122, ECS S3 fails with SigV4 but works with V2. https://www.dell.com/support/kbdoc/en-id/000034122/ecs-s3-not-working-with-signature-v4-but-does-with-v2 | primary |
| S9 | AWS, SigV4 streaming (aws-chunked). https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-streaming.html | primary |
| S10 | AWS, SigV4 streaming with trailers. https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-streaming-trailers.html | primary |
| S11 | AWS SDKs and Tools reference, data integrity protections. https://docs.aws.amazon.com/sdkref/latest/guide/feature-dataintegrity.html | primary |
| S12 | Red Hat Bugzilla 2367319 (Ceph RGW and the new SDK checksum default). https://bugzilla.redhat.com/show_bug.cgi?id=2367319 | primary |

Sources fetched but not cited for any confirmed finding:
- Apache Ozone S3 compatibility blog (2026)
- SNIA SDC23 Touretsky slides
- minio/mint issue 370
- Vitastor S3 comparison
- LocalStack S3-mocking comparison
- Cyberduck ticket 10170
- rclone forum thread on reverse proxies
- Camunda forum thread on chunked transfer
- Twitter Diffy blog
