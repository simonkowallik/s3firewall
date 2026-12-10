# Findings from the lab runs (2026-12-09)

What the suite found while being brought up. Each item gives the cell (case id, backend, style)
so it can be re-run with `MB_CASES=<case> MB_BACKENDS=<backend>`. Verdicts are from the
differential oracle: MB-DEFECT = direct works, through the middlebox it does not; BACKEND-DEFECT =
fails direct too; DIVERGENT = both answer, differently.

## Middlebox findings (reference haproxy 3.2, default settings)

| finding | cells | effect |
|---|---|---|
| raw (unencoded) UTF-8 in the request target is rejected with 400 before the backend sees it | `put/get-key-unicode-raw-utf8`, every backend, path and vhost | MB-DEFECT where the backend accepts it (silo, ceph-rgw, garage, seaweedfs, rustfs, versitygw); DIVERGENT where the backend rejects it with its own error (cloudserver, s3proxy: S3 XML error replaced by an HTML 400) |
| more than 101 header fields are rejected with 400 (`tune.http.maxhdr`) | `put-meta-120-headers` (120 small `x-amz-meta-*`), probe `v-many-headers` | MB-DEFECT on silo, ceph-rgw, seaweedfs, versitygw, cloudserver (they store the object); DIVERGENT on rustfs and garage (431) and s3proxy (500) |
| Content-Length is removed from a request that has both CL and Transfer-Encoding (RFC 9112 6.3 requires it) | `P13-cl-and-te` | allowed by the wire rules; changes the outcome where backends treat the ambiguous message differently: s3proxy stores it via haproxy but rejects it direct (400), cloudserver answers 411 via haproxy but resets direct |
| **Expect: 100-continue early reject + connection reuse desyncs**: when the backend answers a PUT with `Expect: 100-continue` early (404 NoSuchBucket, 412 PreconditionFailed) and the client does not send the body (botocore's default for PutObject), haproxy keeps waiting for the announced body, drops the backend's `Connection: close`, and parses the client's next request on that connection as body: the next request gets 400 | ceph/s3-tests `test_100_continue_error_retry`, `test_put_object_ifmatch_failed`, `test_put_object_ifnonmatch_failed`, `test_put_object_ifmatch_nonexisted_failed`, `test_put_object_ifnonmatch_overwrite_existed_failed` (pass direct, fail via, silo; `test_100_continue_error_retry` also on ceph-rgw); suite test `test_expect_early_reject_then_reuse_without_body` (silo and ceph-rgw) | MB-DEFECT: a real client sees a spurious error on the request after any early-rejected PUT |
| trailer field names are lower-cased | `P12c-plain-te-http-trailer`, probe `v-http-trailer` | allowed (field names are case-insensitive) |
| pooling: 50 short client connections → 9 (silo) / 24 (ceph-rgw) backend connections; null forwarder 50/50 | `test_pooling_evidence_short_client_connections` | optimization evidence |

TLS offload (haproxy-tls), upstream faults (latency, throttling, cut connections, stale pooled
connections, resets, unreachable backend) and the client matrix (35 client configurations on silo)
showed no middlebox defects.

## Backend findings (direct path; xfail, recorded in `baselines/`)

| backend | finding | cell |
|---|---|---|
| Garage v2.6.0 | **panics and exits** on a signed PUT with an HTTP-chunked body and HTTP trailer fields (`signature/body.rs:96`, `Option::unwrap()` on `None`): one request takes the server down | `P12c-plain-te-http-trailer` |
| Garage v2.6.0 | no ListObjectVersions, no non-`/` delimiter (501) | `list-versions*`, `list-v2-delim-nonslash*` |
| SILO | SigV2 ListObjectsV2 and DeleteObjects fail with SignatureDoesNotMatch (boto3 SigV2) | client matrix `boto3-sigv2` list, delete-many |
| SILO | rejects `a//b`, `.`/`..` segments; DeleteObjects without Content-MD5 | `get-key-double-slash`, `put-key-dot-segment`, `delobjs-none` |
| SILO | answers 499 when the client half-closes after the request | `test_half_close_after_request` |
| Ceph RGW (dbstore) | completed multipart uploads read back different bytes; ranged GETs beyond the first 8 MiB return wrong bytes | `test_large_multipart`, `test_parallel_ranged_reads` |
| CloudServer 9.6.4 | accepts an aws-chunked upload whose `x-amz-decoded-content-length` is larger than the data and stores 70100 bytes | `P9a-decoded-len-plus` |
| CloudServer 9.6.4 | resets the connection on CL+TE | `P13-cl-and-te` |
| s3proxy | with a virtual-host domain set, any Host outside it (an IP) is taken as a bucket name | lab uses `Host: s3.mb.test:<port>` |

## Suite self-validation

Mutation score against the reference mutant proxy: control passes, 16/16 injected defects killed
(path normalization, %2F decoding, duplicate-header merge, Host rewrite, added x-amz header,
dropped checksum header, Expect stripping, swallowed 100, re-framing, dropped trailers, gzip,
truncation, cross-wiring, status rewrite, CL.TE leniency), 3/3 benign transformations accepted
(X-Forwarded-For, lower-case header names, HTTP re-chunking). `reports/mutation-*.md`.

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
- the reference mutant parsed chunk sizes leniently, so its "benign" re-chunking smuggled requests.
