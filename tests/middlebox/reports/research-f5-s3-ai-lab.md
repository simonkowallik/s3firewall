# Research: F5 "S3 Protocol Security Class" lab, and what it means for s3firewall

Subject: [f5devcentral/S3--EMEA-AI-Trainings--101-Hands-on-Lab](https://github.com/f5devcentral/S3--EMEA-AI-Trainings--101-Hands-on-Lab),
commit `59e661c` (read from a local clone, 2026-12-10).
Method: the repository was read in full (15 Markdown guides, no code or config files besides the
iRules in the guides). Then a deep-research run (5 search angles, 22 sources fetched, 100 claims
extracted, 25 verified by 3-vote adversarial checks: 22 confirmed, 3 refuted) checked the lab's
statements against AWS, F5, MinIO and security research sources.
Confidence labels: **high** = primary source or repo text confirmed by verification; **medium** =
split vote or inference; *observation* = read in the repo code, not run on a BIG-IP.

## 1. Summary

The lab is a 2-hour F5 sales-engineering course. It puts BIG-IP TMOS v21.0 in front of five MinIO
containers and teaches S3 basics plus BIG-IP features:
- S3-tuned TCP and TLS profiles, OneConnect, CARP persistence and health monitors;
- security iRules: anonymous reject, method-based role separation, presigned-URL block, per-key rate limiting;
- a stored-XSS-via-metadata demo.

Nearly every topic maps onto a part of s3firewall. Checking the lab against primary sources gives
four corrections, each a defect class an S3 middlebox must not have:

1. **x-amz-meta-* headers are signed under SigV4** (the lab says they are "not signed").
2. **The anonymous-reject iRule rejects valid authenticated requests:** presigned, POST-policy, SigV4a and SigV2.
3. **The presigned-block iRule misses presigned PUT and DELETE.**
4. **AWS throttles with 503 SlowDown, not 429.** botocore reads `x-amz-retry-after`, not `Retry-After`.

Two transport findings agree with this suite's own results:
- `Expect: 100-continue` handling and upstream connection reuse (what OneConnect does) are where reverse proxies desync;
- the suite already found exactly that desync on haproxy ([FINDINGS.md](../FINDINGS.md)).

## 2. What the lab builds (high, from the repo)

| area | lab content | where |
|---|---|---|
| topology | Ubuntu client; BIG-IP TMOS v21.0 with VIPs `read/write/delete/mixed.s3.f5demo.com`; 5 MinIO containers on one VM; Prometheus, Grafana, OTLP/Loki | `architecture/README.md` |
| transport | built-in `s3-tcp` TCP profile and `s3-default-clientssl` client SSL profile (new in v21.0); OneConnect with max reuse 20, source mask /32 | `bigip/README.md` 5.1, 5.2, 5.4 |
| affinity | CARP hash persistence; the iRule key is `bucket/object` from `HTTP::path` with `^/([^/]+)/(.+)` | `bigip/README.md:60`, `multipart/README.md:62` |
| health | `GET /minio/health/ready`; an object in an anonymous `monitor` bucket (restricted by `aws:SourceIp` to the BIG-IP self IP); EAV on Prometheus metrics (not done in the lab) | `bigip/README.md` 5.4, `users/README.md` 6.5 |
| security | anonymous reject; method-separated VIPs; presigned-URL block per bucket data group; per-access-key token bucket with 429 + Retry-After; stored XSS via object metadata | `users/`, `presigned/`, `ratelimit/`, `poisoning/` |
| performance | use the vendor tool (warp for MinIO, mongoose for Dell); progressive thread × object-size matrix; TLS offload because "S3 vendors cannot handle high TLS throughput"; PQC in transit | `performances/README.md` |
| client wire | `mc --debug` (minio-go v7.0.90): `?location`, `?object-lock`, HEAD and list probes before a PUT; `STREAMING-AWS4-HMAC-SHA256-PAYLOAD`; `Accept-Encoding: zstd,gzip` | `basics/README.md` |
| status | metadata poisoning and traffic steering are work in progress; the lab notes MinIO OSS went into maintenance mode (Dec 2025) | `poisoning/metadata_poisoning.md`, `architecture/README.md:28` |

## 3. Verified insights and corrections

### 3.1 SigV4 and presigned URLs

- **x-amz-meta-* headers are signed (high; correction).** Under SigV4 every `x-amz-*` header sent,
  user metadata included, must be in SignedHeaders (and in `X-Amz-SignedHeaders` for presigned
  requests). AWS rejects an added unsigned `x-amz-*` header (`HeadersNotSigned`). The lab's "By
  default they are not signed" (`README.md:57`) is wrong for SigV4. Under SigV2, too, `x-amz-*`
  headers are signed via CanonicalizedAmzHeaders.
  - Sources: [AWS: create a signed request](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-create-signed-request.html), [AWS: authentication methods](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-authentication-methods.html).
- **Hop-by-hop headers (medium, 2-1 vote).** AWS tells signers not to sign hop-by-hop or volatile
  headers (connection, keep-alive, transfer-encoding, TE, trailer, upgrade, user-agent). This is
  advice, not a guarantee: a proxy must read SignedHeaders per request and treat every signed header,
  the method, the path and its encoding, and the query as immutable.
  - Source: [AWS: create a signed request](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-create-signed-request.html).
- **Anonymous detection by the Authorization header alone is wrong (high; correction).** Signatures
  travel in the Authorization header, in the query string (presigned), or in POST-policy form fields
  (no Authorization header). The lab's iRule (`users/README.md:251`, authenticated only if
  Authorization starts with `AWS4-HMAC-SHA256`) returns 403 for valid presigned GET/PUT, POST-policy
  uploads, SigV4a (`AWS4-ECDSA-P256-SHA256`) and SigV2 (`AWS `). That contradicts the lab's own
  definition of anonymous as "no authentication information".
  - Sources: [AWS presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html), [AWS authentication methods](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-authentication-methods.html).
- **The presigned-block iRule misses PUT and DELETE (high; correction).** Presigned URLs exist for
  every method. The iRule checks the `X-Amz-*` query parameters only for GET/POST/HEAD
  (`presigned/README.md:207`), so a presigned PUT upload or DELETE passes, although section 8.3.2
  says it blocks "pre-signed PUT/POST or GET". `mc share upload` (a POST policy) is caught.
  - Source: [AWS presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).
- **Presigned lifetime (high).** The 7-day maximum is right: `X-Amz-Expires` is 1..604800. A URL also
  dies with the temporary credentials that signed it. SigV2 uses an absolute `Expires` epoch, so a
  range check must not be applied to it.
  - Source: [AWS authentication methods](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-authentication-methods.html).

### 3.2 Throttling and client retries

- **AWS throttles with 503 SlowDown, not 429 (high; correction).** The lab's rate limiter answers
  `429 Too Many Requests` as text with `Retry-After` (`ratelimit/README.md:122`). AWS documents 503
  SlowDown, and the SDKs retry 503 automatically.
  - Sources: [S3 performance guidelines](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance-guidelines.html), [S3 error best practices](https://docs.aws.amazon.com/AmazonS3/latest/API/ErrorBestPractices.html).
- **botocore retry behaviour (high).**
  - Standard mode treats `SlowDown` and `TooManyRequestsException` as throttling.
  - Its transient statuses are 500/502/503/504.
  - It honours only `x-amz-retry-after` (milliseconds, at most 5 s above backoff), never `Retry-After`.
  - Bare 429 handling depends on the version: legacy mode retries it; standard mode before botocore 1.44.0 retries only on a throttling error code; 1.44.0+ adds a status-based 429 checker.
  - Non-Python SDKs were not verified.
  - Source: [boto3 retries](https://docs.aws.amazon.com/boto3/latest/guide/retries.html), botocore `retries/standard.py`.
  - Refuted claim (0-3): "standard mode never retries a bare 429".

### 3.3 Transport: Expect, connection reuse, desync

- **Expect: 100-continue is a proven desync vector at reverse proxies (high).**
  - Plain and obfuscated `Expect` headers (`Expect: y 100-continue`, obs-fold) led to 0.CL and CL.0 desyncs at GitLab, Netlify and Akamai (CVE-2025-32094).
  - SDKs send `Expect: 100-continue` on PUT, so s3firewall's 100-continue path and its early-reject path carry the risk.
  - Source: [PortSwigger, "HTTP/1.1 must die"](https://portswigger.net/research/http1-must-die).
- **Upstream connection reuse turns a parsing difference into a cross-user attack (high).**
  - This is what OneConnect and s3firewall's pool do. Disabling upstream reuse is the stop-gap; upstream HTTP/2 is the long-term fix.
  - Same-connection smuggling can also get past front-end controls such as role separation or the presigned block.
  - Sources: [PortSwigger](https://portswigger.net/research/http1-must-die), [F5 community: HTTP/1.1's limitations](https://community.f5.com/kb/security-insights/http1-1%E2%80%99s-limitations---and-how-f5-has-you-covered/342997) (a community post, not an F5 K-article).
- **TMOS v21.0 ships `s3-tcp` and `s3-default-clientssl` (high).** This confirms the lab. Their
  tuning values are not documented publicly.
  - Sources: [F5 bug tracker ID2044565](https://cdn.f5.com/product/bugtracker/ID2044565.html), BIG-IP 21.0 SSL administration guide.
- **Health checks (high).**
  - F5's MinIO AIStor deployment guide uses a custom write-quorum HTTP monitor and keeps reads going while read quorum holds.
  - MinIO offers `/minio/health/cluster` (write quorum) and `/minio/health/cluster/read`. The lab's per-node `/minio/health/ready` only shows that one node is up, and it can return 429 under load.
  - Refuted claim (0-3): "F5's reference design uses round robin without CARP"; its persistence approach is unknown.
  - Source: [F5 deployment guide: BIG-IP LTM with MinIO AIStor](https://f5.com/resources/deployment-guides/f5-big-ip-ltm-minio-aistor-s3-storage).

### 3.4 Backends

- **MinIO OSS (high).** Maintenance mode from early December 2025, now source-only, and the
  repository was archived (sources disagree: February or April 2026). AIStor Free replaces it. A MinIO
  OSS backend is a frozen reference now. This suite already uses the frozen MinIO CE tag plus SILO
  (a maintained fork, `pgsty/silo`).
  - Sources: [InfoQ](https://www.infoq.com/news/2025/12/minio-s3-api-alternatives), [Linuxiac](https://linuxiac.com/minio-ends-active-development/), [LWN](https://lwn.net/Articles/1077739/), [SILO](https://blog.vonng.com/en/db/long-live-silo/), the archived MinIO README.
- **Garage (high).** SigV4 only, no versioning. This matches the suite's Garage baseline (no `sigv2`
  or `versioning` feature; `baselines/garage.json`).
  - Sources: [LWN](https://lwn.net/Articles/1077739/), [Garage S3 compatibility](https://garagehq.deuxfleurs.fr/documentation/reference-manual/s3-compatibility/).

### 3.5 Further observations in the lab code (*observation*; not run on a BIG-IP)

- **CARP and multipart.** The CARP regexp works on path-style requests only. For virtual-hosted
  requests (bucket in Host) the key is just the object path, so equal keys in different buckets
  collide. The multipart guide says the iRule takes the uploadId into account
  (`multipart/README.md:55`), but the code (line 62) does not.
- **Health monitor.**
  - The object monitor sends `GET /monitor/monitor.txt HTTP/1.1\r\n` without a Host header or the final CRLF (`bigip/README.md:184`).
  - The object is uploaded as key `monitor`, not `monitor.txt` (`bigip/README.md:162`).
- **Role separation.**
  - The "write" policy matches `hostname read.s3.f5demo.com` (`users/README.md:296`).
  - A pure method split (GET / PUT+POST / DELETE) does not cover multi-object delete (`POST ?delete`), `HEAD` or `CompleteMultipartUpload` (POST), so a write role can delete through `POST ?delete`. This is an inference from S3 API semantics.
- **Throughput gate.** The rate limiter's gate uses `[STATS::bytes in]` (`ratelimit/README.md:75`). That depends on a Statistics profile; not verified.

## 4. What this means for the s3firewall suite

Status legend: **covered** (an existing test), **finding** (the suite already reports it),
**gap** (proposed), **policy** (needs a maintainer decision first).

| # | insight | status in `tests/middlebox` | action |
|---|---|---|---|
| 1 | Expect: 100-continue early reject + reuse desyncs | **covered + finding**: `test_expect_early_reject_then_reuse_without_body` (haproxy fails; ceph/s3-tests `test_100_continue_error_retry`) | add **obfuscated Expect** probes (`Expect: y 100-continue`, `Expect:100-continue` without space, obs-folded Expect, `Expect: 100-Continue`) to `harness/probes.py`, judged by `test_parse_differential` / `test_policy` |
| 2 | CL.TE, TE obfuscation, obs-fold, duplicate CL desync | **covered**: 22 ambiguous probes, `test_policy.py` (verbatim or smuggled fails) | add the PortSwigger **0.CL / CL.0** shapes (GET with a body and a CL the origin ignores, early-response then body) explicitly |
| 3 | upstream reuse amplifies desync | **covered**: `test_concurrency` (cross-wiring), pooling metrics | add the same desync probes with **pooling on vs off** (haproxy `http-reuse never` variant) so `tools/compare.py` shows what reuse changes |
| 4 | x-amz-meta-* signed, must pass byte-exact | **covered**: wire oracle; `put-unicode-meta`, `put-big-meta`, `put-meta-120-headers`; mutant `add-amz-header` killed | add an **XSS-payload metadata** case (`<script>`, quotes, RFC 2047 encoded word): transparency must hold; a WAF that alters it must be visible as a wire diff |
| 5 | presigned PUT/DELETE/HEAD/POST all exist | **covered**: `presign-v4-get/head/put/delete/list`, `post-object` | if s3firewall gets a presigned-block policy: a **policy** test that blocks every method, incl. PUT and DELETE (the lab's bug) |
| 6 | X-Amz-Expires 1..604800; SigV2 Expires is absolute | **covered**: `presign-v4-expired`, `presign-v4-7days-plus` (differential) | add `X-Amz-Expires=0`, negative and non-integer cases; **policy**: should s3firewall enforce the range itself? |
| 7 | anonymous detection must accept presigned, POST-policy, SigV4a, SigV2 | **gap** (no anonymous-reject policy in s3firewall yet) | if one is added: policy tests proving **no false positives** for those four forms, while a truly anonymous request gets S3 XML 403 |
| 8 | SigV4a (`AWS4-ECDSA-P256-SHA256`) | **gap**: no SigV4a client or corpus case | add a SigV4a signer to `harness/sigv4.py` (ECDSA P-256) and a pass-through case; backends will mostly reject it (baseline), the middlebox must not alter it |
| 9 | 503 SlowDown vs 429; `x-amz-retry-after` | **gap** | add a mutant mode `throttle` (or toxiproxy-like hook) that returns 503 SlowDown (S3 XML, optional `x-amz-retry-after`) or 429 + Retry-After on every Nth request; measure retries per client in the client matrix (boto3 legacy/standard, pre/post 1.44, CLI, Go, JS, Java, rclone, mc, s3cmd, warp). This gives evidence for the error format s3firewall's own limiter must use |
| 10 | health endpoints and monitors | **gap** | add `/minio/health/live|ready|cluster|cluster/read` to the dialect corpus (MinIO/SILO only, feature `minio-ext`), and an anonymous monitor-object GET; when a policy layer exists, monitor traffic must not be caught by anonymous reject |
| 11 | method-based role separation leaks via `POST ?delete`, HEAD, CompleteMultipartUpload | **policy** | if s3firewall offers role-scoped listeners, test `POST ?delete`, HEAD, `POST ?uploads` / `?uploadId` against each role |
| 12 | hash affinity must work for virtual-hosted requests and multipart | **policy** | only if s3firewall does backend affinity: assert one backend per (bucket, key) for path and vhost styles and one per uploadId (the tap records show which backend served each request) |
| 13 | `s3-tcp` / `s3-default-clientssl` as vendor baselines | **gap** | run the suite against a BIG-IP v21 VIP per backend (external middlebox via `mbtest.config.yaml`, pool member = tapB port) with OneConnect max-reuse 20; compare with haproxy using `tools/compare.py`, including warp throughput (`test_warp.py`) |
| 14 | performance method (progressive thread × size matrix, vendor tools) | **covered in part**: `test_warp.py` fixed sizes | add a `MB_WARP_MATRIX` option (1/10/100 threads × 1 MiB/10 MiB/100 MiB/1 GiB) and report direct vs via per step |
| 15 | mc probes and `Accept-Encoding: zstd,gzip` | **covered**: mc in the client matrix (HTTP and TLS); the `gzip-response` mutant is killed | none |
| 16 | MinIO OSS frozen, AIStor Free | **covered**: frozen MinIO CE tag + SILO | optional: an AIStor Free backend (license terms to check) |

## 5. Risks and open questions

- **Measurement gaps.** Which self-hosted backends enforce `HeadersNotSigned` and the
  `X-Amz-Expires` range is unmeasured. It decides whether a stricter s3firewall shows up as a
  differential difference; the corpus cases in rows 4/6 would measure it.
- **Non-Python SDK retries.** The 429 and Retry-After handling of Go v2, JS v3, Java v2, rclone, mc,
  s3cmd and warp is unverified (row 9 would measure it).
- **TMOS profile tuning.** The values in `s3-tcp` and `s3-default-clientssl` are undocumented; a BIG-IP run (row 13)
  would show their effect but not their settings.
- **OneConnect under early reject.** Whether OneConnect with the lab's settings handles Expect
  early rejects and aws-chunked bodies on reused server-side connections is unknown. The suite can
  answer it with a BIG-IP VIP and `test_expect_early_reject_then_reuse_without_body`.
- **Vendor-claim checks.** The lab's PQC and "vendors cannot handle high TLS throughput" claims, and the K11362 CARP article,
  were not verified in this run.
- **Source stability.** MinIO facts change quickly (archive date disputed); one AWS URL now redirects (an
  archived copy was used).

## 6. Sources

Primary:
- AWS: [create a signed request](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-create-signed-request.html), [authentication methods](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-authentication-methods.html), [presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html), [error best practices](https://docs.aws.amazon.com/AmazonS3/latest/API/ErrorBestPractices.html), [boto3 retries](https://docs.aws.amazon.com/boto3/latest/guide/retries.html).
- F5: [bug tracker ID2044565](https://cdn.f5.com/product/bugtracker/ID2044565.html), [deployment guide: BIG-IP LTM with MinIO AIStor](https://f5.com/resources/deployment-guides/f5-big-ip-ltm-minio-aistor-s3-storage).
- PortSwigger: [HTTP/1.1 must die](https://portswigger.net/research/http1-must-die).

Secondary, blogs and forums:
- MinIO status: [InfoQ](https://www.infoq.com/news/2025/12/minio-s3-api-alternatives), [Linuxiac](https://linuxiac.com/minio-ends-active-development/), [LWN](https://lwn.net/Articles/1077739/), [SILO](https://blog.vonng.com/en/db/long-live-silo/).
- F5 community: [TCP/TLS profiles for S3 with MinIO](https://community.f5.com/kb/technicalarticles/explore-tcp-and-tls-profiles-for-optimal-s3-with-minio-clusters/345599), [high-performance S3 load balancing](https://community.f5.com/kb/technicalarticles/how-i-did-it-again-high-performance-s3-load-balancing-with-f5-big-ip/344756), [hash load balancing and persistence](https://community.f5.com/kb/technicalarticles/revisiting-hash-load-balancing-and-persistence-on-big-ip-ltm/285472), [CARP hash persistence](https://community.f5.com/t/carp-hash-persistence/54506), [HTTP/1.1's limitations](https://community.f5.com/kb/security-insights/http1-1%E2%80%99s-limitations---and-how-f5-has-you-covered/342997).
- [IETF HTTP WG thread](https://lists.w3.org/Archives/Public/ietf-http-wg/2025JulSep/0091.html).

The lab repository files are cited by path and line at commit `59e661c`.
