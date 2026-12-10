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
