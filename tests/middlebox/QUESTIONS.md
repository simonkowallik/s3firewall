# Open questions for the maintainer

Collected while working unattended. None of them blocked the work; the default chosen is stated for each.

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

8. **TLS and HTTP/2 front (report open question 4).** Not implemented yet: TLS on the client leg needs
   the middlebox's certificate and CA, and HTTP/2 needs a middlebox that offers it. Which will
   s3firewall offer?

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
