# Findings from the lab runs (2026-12-09/10)

What the suite found while being brought up. Each item gives the cell (case id, backend, style)
so it can be re-run with `MB_CASES=<case> MB_BACKENDS=<backend>`. Verdicts are from the
differential oracle: MB-DEFECT = direct works, through the middlebox it does not; BACKEND-DEFECT =
fails direct too; DIVERGENT = both answer, differently.

Classification follows the maintainer's decisions (QUESTIONS.md, 2026-12-10): a non-ASCII request
target must be rejected, 101+ header fields must be accepted, ambiguous framing may be normalized.

## Middlebox findings (reference haproxy 3.2)

| finding | cells | effect |
|---|---|---|
| raw (unencoded) UTF-8 in the request target is rejected with 400 before the backend sees it | `put/get-key-unicode-raw-utf8`, every backend, path and vhost | **correct** (policy: invalid HTTP must be rejected; `tests/test_policy.py` passes). Most backends accept it directly (silo, ceph-rgw, garage, seaweedfs, rustfs, versitygw): a pure forwarder (null) fails the policy |
| more than 101 header fields are rejected with 400 (default `tune.http.maxhdr 101`) | `put-meta-120-headers` (120 small `x-amz-meta-*`), probe `v-many-headers` | MB-DEFECT on `haproxy-default` (silo, ceph-rgw, seaweedfs, versitygw, cloudserver store the object; rustfs and garage 431, s3proxy 500). **Fixed in the reference `haproxy`** (`tune.http.maxhdr 1024`): dialects + payload on silo and ceph-rgw all pass |
| Content-Length is removed from a request that has both CL and Transfer-Encoding (RFC 9112 6.3 requires it) | `P13-cl-and-te`, policy probes `a-cl-te`, `a-te-cl` | **allowed** (normalizing ambiguous framing is allowed): P13 is judged on the via outcome alone (stored exactly or rejected) and passes on every backend |
| an HTTP/1.0 request with Transfer-Encoding (and Content-Length) is forwarded after removing Content-Length, still carrying TE in HTTP/1.0 (RFC 9112 6.1: faulty framing) | policy probe `a-te-http10` | policy failure (the origin rejects what haproxy forwarded); no smuggling |
| **Expect: 100-continue early reject + connection reuse desyncs**: when the backend answers a PUT with `Expect: 100-continue` early (404 NoSuchBucket, 412 PreconditionFailed) and the client does not send the body (botocore's default for PutObject), haproxy keeps waiting for the announced body, drops the backend's `Connection: close`, and parses the client's next request on that connection as body: the next request gets 400 | ceph/s3-tests `test_100_continue_error_retry`, `test_put_object_ifmatch_failed`, `test_put_object_ifnonmatch_failed`, `test_put_object_ifmatch_nonexisted_failed`, `test_put_object_ifnonmatch_overwrite_existed_failed` (pass direct, fail via, silo; `test_100_continue_error_retry` also on ceph-rgw); suite test `test_expect_early_reject_then_reuse_without_body` (silo and ceph-rgw) | MB-DEFECT: a real client sees a spurious error on the request after any early-rejected PUT |
| trailer field names are lower-cased | `P12c-plain-te-http-trailer`, probe `v-http-trailer` | allowed (field names are case-insensitive) |
| pooling: 50 short client connections → 9 (silo) / 24 (ceph-rgw) backend connections; null forwarder 50/50 | `test_pooling_evidence_short_client_connections` | optimization evidence |

TLS offload (haproxy-tls; TLS 1.2/1.3, SNI forms, close_notify half-close, and the full client matrix
over TLS: 37 configurations pass with certificate verification), upstream faults (latency,
throttling, cut connections, stale pooled connections, resets, unreachable backend), the client
matrix over HTTP (38 configurations on silo, incl. payload-signing-disabled ones) and storj
gateway-mint (14 SDK suites on silo: 143 pass, 3 backend failures, 0 middlebox defects) showed no other
middlebox defects.

## Client dialects found

| client | dialect | effect |
|---|---|---|
| AWS CLI v2 | with `payload_signing_enabled = false`, `s3 cp` sends `STREAMING-UNSIGNED-PAYLOAD-TRAILER` (aws-chunked + checksum trailer), not `UNSIGNED-PAYLOAD` like boto3 and CLI v1 | `awscli2-unsigned` |
| most SDKs over TLS | switch to `STREAMING-UNSIGNED-PAYLOAD-TRAILER` (boto3, AWS CLI, Go v2, JS stream, Java v2) or `UNSIGNED-PAYLOAD` (Go required, minio-go, Java v1, legacy SDKs); s3cmd and JS buffer keep hex | `reports/` TLS matrix run |
| s3cmd | `signurl` emits `http://` URLs even when s3cmd talks https, unless `signurl_use_https = True` | `s3cmd*` presign-get over TLS |
| botocore (boto3, AWS CLI) | PutObject with `Expect: 100-continue`; after an early 4xx it skips the body and reuses the connection | the haproxy desync above |

## Backend findings (direct path; xfail, recorded in `baselines/`)

| backend | finding | cell |
|---|---|---|
| Garage v2.6.0 | **panics and exits** on a signed PUT with an HTTP-chunked body and HTTP trailer fields (`signature/body.rs:96`, `Option::unwrap()` on `None`): one request takes the server down | `P12c-plain-te-http-trailer` |
| Garage v2.6.0 | no ListObjectVersions, no non-`/` delimiter (501) | `list-versions*`, `list-v2-delim-nonslash*` |
| SILO | SigV2 ListObjectsV2 and DeleteObjects fail with SignatureDoesNotMatch (boto3 SigV2) | client matrix `boto3-sigv2` list, delete-many |
| SILO | rejects `a//b`, `.`/`..` segments; DeleteObjects without Content-MD5 | `get-key-double-slash`, `put-key-dot-segment`, `delobjs-none` |
| SILO | answers 499 when the client half-closes after the request | `test_half_close_after_request` |
| Ceph RGW (dbstore) | completed multipart uploads read back different bytes; ranged GETs beyond the first 8 MiB return wrong bytes (the RADOS-backed `ceph-rados` passes both) | `test_large_multipart`, `test_parallel_ranged_reads` |
| Ceph RGW (dbstore) | **crashes** on a SelectObjectContent POST (connection dropped, process restarted) | `op-post-select` |
| CloudServer 9.6.4 | accepts an aws-chunked upload whose `x-amz-decoded-content-length` is larger than the data and stores 70100 bytes | `P9a-decoded-len-plus` |
| CloudServer 9.6.4 | resets the connection on CL+TE | `P13-cl-and-te` |
| Ceph RGW (dbstore) | `radosgw-admin` cannot add a second key or subuser while RGW runs ("database is locked"), and an added key is not honoured | resign mode uses `RESIGN_AS=client` there; ceph-rados has no such limit |
| s3proxy | with a virtual-host domain set, any Host outside it (an IP) is taken as a bucket name | lab uses `Host: s3.mb.test:<port>` |

## Suite self-validation

Mutation score against the reference mutant proxy: control passes, 15/15 injected defects killed
(path normalization, %2F decoding, duplicate-header merge, Host rewrite, added x-amz header,
dropped checksum header, Expect stripping, swallowed 100, re-framing, dropped trailers, gzip,
truncation, cross-wiring, status rewrite, CL.TE leniency), 3/3 benign transformations accepted
(X-Forwarded-For, lower-case header names, HTTP re-chunking). `reports/mutation-*.md`.

Re-signing reference (`MUTANT=resign`, decision Q1): on silo `MB_WIRE_MODE=resign` gives 483 passed /
38 backend xfails, and passthrough mode flags it in 468 cells. A first version that re-signed
without checking the client's signature turned tampered chunk signatures (P7) and decoded-length
lies (P9) into stored objects: a re-signing s3firewall must authenticate before it re-signs. The
suite checks this in resign mode. On ceph-rgw (dbstore, `RESIGN_AS=client`) the dialect corpus gives
410 passed / 42 backend xfails in resign mode.

## Firewall rules, split routing, throttling (decisions 18-22)

- **Rule matrix against the reference firewall** (`MUTANT=firewall`, silo): 1492 cells (20 scenario
  variants × 37 operations × path/vhost, 10 bypass cases, pipelined deny+allow, Expect deny) pass.
- **Policy mutation score 9/9** (`reports/mutation-policy.md`): every faulty firewall variant is
  killed, among them the presigned PUT/DELETE leak, header-only anonymous detection, multi-delete
  treated as write, ignored copy source, vhost bucket ignored, and expiry extension.
  `fw-path-normalize` is only observable on backends that store dot-segment keys literally:
  ceph-rgw, ceph-rados and garage store `../x`; silo, seaweedfs, rustfs and versitygw reject it.
- **Transparency through the firewall with allow-all:** the self-test set on silo + echo gives 216
  passed and 6 known silo backend xfails; the firewall hook changes nothing for allowed traffic.
- **Split routing** (`reports/split-routing.md`): two radosgw nodes of one RADOS cluster, reads on
  node B, writes on node A, 11 scenarios × 20 repetitions: 0 stale reads. Negative control (reads
  from a different cluster): every read is stale and `MB_EXPECT_CONSISTENCY=strong` fails, which
  proves the oracle can see staleness.
- **Client retries under throttling** (`reports/throttle-retries.md`, 30 client configurations):
  - 503 SlowDown is retried by every client except three: js-v3 with a streamed body (not
    replayable), minio-go with trailer checksums, and s5cmd.
  - 429 + Retry-After makes AWS CLI v2 fail put and delete. aws-sdk-go-v2 legacy and AWS CLI v2
    legacy fail every throttled operation.
  - `x-amz-retry-after` made no measurable difference.
- **New probes** (obfuscated Expect, 0.CL/CL.0 shapes): haproxy passes all 14. null passes the
  transparency probes and, as expected, fails the obs-folded Expect policy probe, since it forwards
  verbatim.
- **XSS and RFC 2047 metadata:** round-trips byte-exact via haproxy on silo and ceph-rgw.
- Independent research on S3 firewall criteria: `reports/research-s3-firewall-criteria.md`.

## Harness defects found and fixed on the way

- direct requests ignored the addressing style (always path style);
- the runner's `~/.aws/config` (`payload_signing_enabled = false`) leaked into every AWS SDK and
  CLI and into s3-tests, so "default" client runs were not default;
- wire records of concurrent runs were mixed up in virtual-hosted style (now matched by Host);
- s3-tests: one undeletable bucket made 237 later tests error in setup (cleanup is best-effort now);
- presign-get ran after delete; awscli v1 rejected `--no-cli-pager`; s3cmd `ls` was not recursive;
  minio-go only sends a trailer on single PUT with an explicit checksum; the reference mutant
  proxy did not ignore an empty line before the request line;
- the null/haproxy/mutant comparison masked too little in error bodies (StringToSign,
  CanonicalRequest, DeleteMarkerVersionId) and too much in one place (a backend that died was
  reported as DIVERGENT instead of a backend crash);
- the reference mutant parsed chunk sizes leniently, so its "benign" re-chunking smuggled requests;
- case `needs` (backend features) was declared but never applied;
- the client drivers limit retries for the matrix (botocore `max_attempts: 1` still allows one
  retry: it counts retries, not attempts); retry measurements now use each client's defaults;
- the reference firewall wrote an error body on a denied HEAD (keep-alive desync), fixed;
- the dot-segment bypass oracle used HEAD, which silo answers with 400 for such keys; it lists now
  and skips where the backend cannot store the key.
