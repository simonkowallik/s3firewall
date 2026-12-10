# Questions and decisions

## Decisions (maintainer, 2026-12-10)

| # | question | decision |
|---|---|---|
| 1 | pass-through or re-signing | **both**: the suite runs in `MB_WIRE_MODE=passthrough` and `resign`; a re-signing reference middlebox validates resign mode |
| 2 | AWS S3 reference tier | not now |
| 3 | raw UTF-8 in the request target | **must be rejected** (invalid HTTP, no SDK sends it): firewall policy check, `tests/test_policy.py` |
| 3/9 | header count / size | **101+ headers must be accepted**; limit = whatever the backend accepts. Reference `haproxy` is tuned; `haproxy-default` stays as the untuned example |
| 4 | ambiguous framing | **normalizing is allowed**; forwarding the ambiguity verbatim or smuggling fails |
| 5 | Ceph RGW flavour | add a RADOS-backed RGW (`ceph-rados`), keep dbstore |
| 6 | registry access in CI | pull as today |
| 7 | Mint | add storj gateway-mint, direct vs via |
| 8 | TLS / HTTP/2 | client matrix over TLS; no backend TLS leg, no HTTP/2 for now |
| 10 | s3proxy virtual-host mode | add a path-only instance (`s3proxy-path`) |
| 11 | s3-tests cleanup plugin | keep |
| 12 | warp SigV2 | no second warp; the client matrix covers SigV2 |
| 13 | payload signing disabled | add `-unsigned` client configurations |
| 14 | TLS half-close | add the TLS variant |
| 18 | blocking anonymous requests | **optional** firewall feature (rule option `anonymous: allow|deny`) |
| 19 | blocking presigned URLs | **optional**, a separate dimension of a rule (`auth: presigned-*`), not wanted in every case |
| 20 | presigned expiry | follows S3's setting; the firewall may enforce it when the value is request metadata that can be trusted; **configurable** (`enforce_expiry: on|off`) |
| 21 | read/write/delete | **firewall configuration**, one of its goals. A rule mixes properties (listener, identity, bucket/prefix, source network, operation); operations are **object, bucket and admin level** |
| 22 | read/write split | the firewall may route reads and writes to different backends or nodes of one cluster; consistency expectations are **unknown**: measure and report |

## Where the decisions are implemented

| # | implementation |
|---|---|
| 1 | `MUTANT=resign` (lab/middlebox/mutant/mutant.py): authenticates, re-signs with `MB_IDENTITY`; resign-mode rules in `harness/cases.py`; nightly CI step |
| 3 | `tests/test_policy.py::test_invalid_request_target_rejected`; raw UTF-8 cases moved out of the transparency corpus (`corpus.policy_cases()`) |
| 3/9 | `lab/middlebox/haproxy/gen.py`: `haproxy` (tuned), `haproxy-default` (22200+k) |
| 4 | `tests/test_policy.py::test_ambiguous_framing_rejected_or_normalized`; P13 judged on the via outcome |
| 5 | backend `ceph-rados` (k=10, 7490), `lab/backends/ceph-rados/start.sh` |
| 7 | `tools/mint.py`, `MINT_IMAGE` in versions.lock |
| 8 | TLS client-side tap (`/listen?tls=1`), per-client CA wiring (`harness/clients.py tls_env`) |
| 10 | backend `s3proxy-path` (k=11, 8081) |
| 13 | `boto3-unsigned`, `awscli1-unsigned`, `awscli2-unsigned` |
| 14 | `test_tls_close_notify_after_request`, `rawhttp.tls_close_notify_request` |
| 18, 19 | scenario options `anonymous`, `presigned` (`rules/scenarios/no-anonymous.json`, `no-presigned.json`, `presigned-get-only.json`); every auth form in `harness/rulecat.py` OPS, so `no-anonymous` also proves there are no false positives |
| 20 | option `enforce_expiry` (reject-only, `s3ops.expiry_problem`); scenario `expiry-enforced`; ops `presigned-expired`, `presigned-7d-plus`, `header-skewed`; faulty variant `fw-expiry-extend` |
| 21 | `rules/taxonomy.json`, `harness/s3ops.py`, 15 scenarios, `tests/test_rules.py`; reference `MUTANT=firewall`; policy mutation score `tools/mutation.py --policy` (`reports/mutation-policy.md`) |
| 22 | backend `ceph-rados-b` (second radosgw, 7491), `MUTANT=split`, `tests/test_split_routing.py`, `reports/split-routing.md` |

## New open questions

15. **Re-signing identity.** The re-signing reference signs with its own lab identity (a key on the
    same account). Should s3firewall in re-signing mode use one identity per backend, per tenant, or
    hold the clients' keys? The suite supports both (`RESIGN_AS=own|client`); multi-tenant access
    rules (alt identity) are skipped in resign mode today.

16. **Error documents in resign mode.** An authenticating middlebox answers bad signatures itself.
    The suite compares only the status in that case. Must s3firewall return S3-compatible error
    XML with the same `<Code>` as the backend would, or is the status enough?

17. **HTTP/1.0 + Transfer-Encoding.** haproxy forwards it after removing Content-Length (policy
    failure `a-te-http10`). Is rejecting HTTP/1.0 requests with Transfer-Encoding the expected
    s3firewall behaviour (RFC 9112 6.1 says treat as faulty framing)?

18. **Taxonomy: disputed classes.** The defaults in `rules/taxonomy.json` (entries with `disputed`):
    - `AbortMultipartUpload` is **object delete** (it discards uploaded data). Could be write.
    - `RestoreObject` (`POST ?restore`) is **object write** (it creates a temporary copy). Could be read.
    - object tagging (`?tagging` on a key) is **admin**, like every other sub-resource. Some
      deployments treat tags as object data (write). `PutObject` with `x-amz-tagging` stays object write.
    - `ListMultipartUploads` is **bucket read**, `ListParts` **object read**; `CreateMultipartUpload`,
      `UploadPart`, `CompleteMultipartUpload` are object write.
    - `HeadBucket` / `GetBucketLocation` are **bucket read**, `ListBuckets` is its own service-level
      operation (rules allow it with `ops: ["ListBuckets"]`).
    Which of these should s3firewall use? The suite follows whatever the JSON says.

19. **Copy source scope.** `CopyObject` / `UploadPartCopy` need object read on the source (checked as
    `GetObject` against the rules) and write on the target. Should a firewall also require read on
    the source *version* (`?versionId=` in `x-amz-copy-source`), or is the key enough?

20. **Deny response.** The suite requires S3 XML `403 AccessDenied` (HEAD: 403 without a body).
    The reference firewall closes the connection when it denies a request whose body was held back
    by `Expect: 100-continue`, and otherwise drains the body and keeps the connection. Is closing
    always acceptable for s3firewall, or must it keep the connection when it can?

21. **Network-scoped rules behind NAT.** `source_cidrs` matches the TCP peer address. Should
    s3firewall trust `X-Forwarded-For` / PROXY protocol from a configured upstream instead?

22. **Throttling response.** `reports/throttle-retries.md` measures which clients retry 503 SlowDown
    (with and without `x-amz-retry-after`) and 429 + Retry-After. Which form should s3firewall's own
    limiter use?

23. **Split routing consistency.** Over two gateways of one RADOS cluster the suite measured 0 stale
    reads (`reports/split-routing.md`). Should s3firewall's split routing guarantee read-after-write
    (then `MB_EXPECT_CONSISTENCY=strong` gates), or route reads only to nodes known to be consistent?

## Original questions

1. **Pass-through or re-signing?** You said the middlebox is transport-only, so the default is
   `MB_WIRE_MODE=passthrough` (byte-exact wire oracle). The research report (scope section) asks
   whether s3firewall will ever re-sign requests. If it can, run that mode with `MB_WIRE_MODE=resign`
   as well.

2. **AWS S3 as the reference backend (report F6).** The harness supports a TLS endpoint with a region,
   but no AWS account or credentials are configured. Should a real-S3 tier exist, with a dedicated
   bucket prefix and a cost limit? If yes, it needs credentials stored as a CI secret.

3. **haproxy as a reference middlebox rejects raw UTF-8 in the request target** (HTTP 400 before the
   backend sees it; the `*-unicode-raw-utf8` cases). That is a real transparency finding for a
   default haproxy, and the suite reports it as MB-DEFECT. Should the reference haproxy config relax
   it (`option accept-unsafe-violations-in-http-request`) so the reference stays green, or should it
   stay strict as an example of a finding? Current choice: strict, documented as a finding.

4. **Desync policy for ambiguous framing.** `tests/test_parse_differential.py` fails a middlebox only
   when a hidden smuggled request reaches the origin. A middlebox that forwards an ambiguous message
   verbatim (CL+TE, obfuscated TE) to a strict origin passes. Should forwarding ambiguous messages at
   all count as a finding for s3firewall (it is a firewall)? Current choice: recorded in the via note,
   not failed.

5. **Ceph RGW backend flavour.** The lab RGW uses the dbstore backend, which has its own data-path
   bugs: ranged GET returns wrong bytes, CopyObject writes nothing, completed multipart uploads are
   corrupted. They show up as BACKEND-DEFECT and hide middlebox defects in those operations. Is a
   RADOS-backed RGW (a single-node cluster) acceptable in the lab or in CI? It costs more resources.

6. **Registry access in CI.** Locally all backend images were already present, and the full stack (9
   backends + toxiproxy) ran in this session. Only `mc` (minio/mc) hit Docker Hub 429. Should CI use a
   registry mirror or a pre-built clients image?

7. **Mint / storj gateway-mint (report F3).** I wrote our own SDK adapters instead of running the
   archived Mint or the storj fork. Should a gateway-mint run be added as well? It would bring
   PHP/Ruby/.NET SDKs, which the suite does not cover yet.

8. **TLS and HTTP/2 front (report open question 4).** TLS on the client leg is now covered with
   haproxy as the TLS-offload reference (`MB_IMPL=haproxy-tls`, lab CA from `lab/tls/gen.sh`):
   TLS 1.2/1.3, SNI forms, and the whole suite over TLS. Not covered: TLS on the middlebox→backend
   leg, HTTP/2 on the client leg, and the client matrix over TLS (that needs a TLS-terminating
   client-side tap). Which of these will s3firewall offer?

9. **haproxy header-count limit.** Default haproxy (`tune.http.maxhdr 101`) answers 400 to a valid S3
   PUT with 120 small `x-amz-meta-*` headers (`put-meta-120-headers`, probe `v-many-headers`). S3
   limits user metadata by bytes (2 KiB), not by count. What header-count and header-size limits
   should s3firewall guarantee? The suite currently treats anything a backend accepts as required.

10. **s3proxy virtual-host mode.** With `S3PROXY_VIRTUALHOST` set, s3proxy treats any Host that is
    not under the configured domain (an IP, `localhost`) as a bucket name, so path-style requests to
    an IP fail. The lab sends `Host: s3.mb.test:<port>` to s3proxy. This is a backend dialect, not a
    middlebox issue; should the matrix also keep a path-style-only s3proxy instance?

11. **s3-tests cleanup.** ceph/s3-tests re-raises bucket-cleanup errors in its autouse fixture, so
    one bucket a backend refuses to delete made 237 later tests error on SILO. `tools/s3tests.py`
    now loads a plugin (`tools/s3tests_pytest/`) that makes cleanup best-effort, the same way for
    the direct and the via run. OK to keep, or should the suite run unmodified?

12. **warp SigV2.** warp 1.3.1 (pinned) has no SigV2 option, so the planned `--signature S3V2`
    variant is not run. SigV2 traffic comes from boto3-sigv2, minio-go-sigv2 and s3cmd-sigv2 in the
    client matrix. Pin an older warp as well, or is that enough?

13. **Runner AWS config.** This environment's `~/.aws/config` sets `s3.payload_signing_enabled =
    false`, which silently switched every AWS SDK/CLI to `UNSIGNED-PAYLOAD`. Clients and the
    s3-tests runner now get `AWS_CONFIG_FILE=/dev/null` unless a client configuration brings its
    own file. Should payload signing disabled be its own client configuration in the matrix?

14. **Half-close under TLS.** `test_half_close_after_request` runs on plain listeners only; a TLS
    close_notify-but-keep-reading variant would need a custom TLS client. Worth adding?
