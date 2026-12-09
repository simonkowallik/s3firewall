# 12 — ICAP content scanning of S3 object data through BIG-IP: feasibility and limits

Date: 2026-12-09. Research only, no lab test. Builds on `05-data-transfer.md` (wire formats, §5 obstacles) and
`08-bigip-platform.md` (§4.4 ASM buffers, §5 request-adapt). Neither is repeated here.
**UNVERIFIED** marks claims with no primary source or that need a lab test. "Inference" marks conclusions drawn from
cited facts that no source states.

Source codes: [RFC] IETF; [F5-P] F5 clouddocs/techdocs/tmsh reference; [F5-C] DevCentral (F5 staff unless noted);
[V] vendor documentation or source code; [3P] third party.

---

## 0. Summary

1. **BIG-IP LTM request-adapt streams the body. It does not buffer it, and it never accepts "204 outside preview".**
   BIG-IP keeps a copy only of the first `preview-size` bytes (default 1024). If the scanner answers 204 to the
   preview, BIG-IP replays that copy. If the scanner asks for more (100 Continue), BIG-IP drops the copy and forwards
   **whatever body the ICAP server sends back**. F5 says BIG-IP neither supports nor announces `Allow: 204`. An
   injected `Allow: 204` causes a reset and data loss
   ([F5-C ICAP 204 FAQ](https://community.f5.com/kb/technicalarticles/icap-204-response-frequently-asked-questions/290391)).
2. **So BIG-IP cannot enforce "unmodified only" for any body larger than the preview.** The backend receives the
   scanner's echo. Only three things make a modified body harmless: scanner configuration (no CDR, disinfection or
   redaction), header comparison in an iRule, and the backend's own integrity checks (signed payload hash,
   `Content-MD5`, `x-amz-checksum-*`, chunk signatures).
3. **Store-and-forward happens on the ICAP server, not on BIG-IP.** A scanner must receive the whole object before
   it gives a verdict. When it does not trickle data, the backend receives nothing until the verdict, so a block
   never leaves a partial object. The costs are disk on the scanner, and a client that waits silently for scan time
   plus re-transmission time.
4. **Scanner size limits decide the real coverage, and several fail open by default.** c-icap `virus_scan` has
   `MaxObjectSize` 5 MB by default and lets larger objects through unscanned ("Allow it"). ClamAV cannot scan more
   than 2 GB. clamd `StreamMaxLength` is 100 MB. Symantec CAS defaults to 100 MB. Multipart parts are 5–50 MiB, so
   with c-icap defaults **every multipart part passes unscanned**.
5. **aws-chunked bodies (the 2025+ SDK default for streamed uploads) reach the scanner still framed.** No ICAP
   product was found that de-frames aws-chunked. BIG-IP cannot de-frame for the scanner alone, because the scanner's
   output is what goes to the backend. Workable options: forbid `STREAMING-*` on scanned buckets, or write a custom
   ICAP service that de-frames for the engine and echoes the original bytes.
6. **Advanced WAF (ASM) antivirus is structurally safer but not applicable to S3 PUT.** ASM releases the original
   content and ignores what the scanner returns. But it buffers at most 10/30 MB, and it scans only file uploads in
   multipart payloads (and SOAP attachments). That covers POST Object only, not PutObject or UploadPart.
7. **Inline ICAP can reliably cover only one case:** single-request uploads (PutObject, POST Object) with a raw
   body (hex hash or `UNSIGNED-PAYLOAD`, not aws-chunked) and a size below the scanner limit. Whole-object
   assurance for multipart, copy and large objects requires **out-of-band scanning plus a read gate** (§5). The
   firewall can enforce that gate statelessly with an ingest/clean bucket split.

---

## 1. ICAP protocol facts (RFC 3507)

| Topic | Fact | Source |
|---|---|---|
| Methods | REQMOD: the client sends an HTTP request and gets back a modified request, an HTTP response, or an error. RESPMOD: the client sends an HTTP response (usually with the request headers) and gets back a modified response. RESPMOD cannot carry a request body | [RFC 3507 §3.1, §3.2, §4.4.1](https://www.rfc-editor.org/rfc/rfc3507.txt) |
| REQMOD → HTTP response | The server may answer REQMOD with an encapsulated HTTP response. §4.8.2 limits this to errors, e.g. 403. This is how a scanner "blocks" an upload | RFC 3507 §3.1, §4.8.2 |
| Encapsulation | `Encapsulated:` header with byte offsets is mandatory. At most one body per message. Bodies **MUST** use chunked transfer-coding, and non-chunked HTTP bodies must be converted by the ICAP client | RFC 3507 §4.4, §4.4.1, §6.3 |
| Preview | Client sends `Preview: n` and the first n body bytes, then waits. Server answers 204, a final modified message, or `100 Continue`. `ieof` chunk extension = the whole body fitted in the preview, and the server must then reply with 204 or a final message, not 100. Clients SHOULD support ≥ 4096-byte previews and SHOULD NOT exceed the server's advertised `Preview` | RFC 3507 §4.5 |
| 204 | "No modification": the client treats it as an identical message. A 204 **to a preview** is always allowed. A 204 **outside a preview** is allowed only if the client sent `Allow: 204`, which is optional because it "imposes a burden on the client of buffering the entire message". Without `Allow: 204` the server must return the full message, even if unchanged | RFC 3507 §4.5, §4.6 |
| "204 outside preview" | This is RFC 3507 **§4.6** (title: "204 No Content Responses outside of Previews"). It is not an erratum or a separate extension. Errata: 258 (pointer to an external errata site), 5893 (reported: allow 100 even if the body fit the preview), 8852 (reported, 2026: end-of-preview marker is `0\r\n\r\n`). No standards-track extension for 204 was found. Related expired drafts: `draft-rousskov-icap-trailers-00` (ICAP trailers) and `draft-stecher-icap-subid-00` (X-Client-IP, X-Infection-Found, etc.) | [errata](https://errata.rfc-editor.org/rfc3507), [trailers draft](https://potaroo.net/ietf/all-ids/draft-rousskov-icap-trailers-00.html), [subid draft](https://datatracker.ietf.org/doc/html/draft-stecher-icap-subid-00) |
| OPTIONS | Server advertises `Methods`, `ISTag` (mandatory), `Preview`, `Allow: 204`, `Max-Connections`, `Options-TTL`, `Transfer-Preview/-Ignore/-Complete` | RFC 3507 §4.10.2 |
| Connections | One outstanding request per connection; parallel connections allowed; 503 = over connection limit; default port 1344 | RFC 3507 §4.1, §4.3.3 |
| Size | RFC sets **no body-size limit** | RFC 3507 |
| Verdict signalling | Not standardised. Common headers: `X-Infection-Found`, `X-Virus-ID` (Stecher draft); MetaDefender `X-Response-Info: Allowed/Blocked`, `X-Blocked-Reason`. MetaDefender: "200 OK does not mean the file is clean" | subid draft; [OPSWAT responses](https://www.opswat.com/docs/mdicap/knowledge-base/what-are-icap-s-server-responses-for-various-post-analysis-file-) |

### 1.1 Scanner behaviour and limits

| Product | Streaming vs store-and-forward | Size limit (default) | Above the limit | Source |
|---|---|---|---|---|
| c-icap + `virus_scan` (ClamAV via clamd) | Spools to memory (`MaxMemObject` 131072 B), then to a file in `TmpDir`; scans at EOF. Optional early-send "trickling": `SendPercentData` (default 0 = off) after `StartSendPercentDataAfter`. `mode=simple` forbids early responses | `MaxObjectSize` **5M** (source default; docs example 15M) | **Fail open**: "Bigger than max scannable file size… Allow it" (`NO_SCAN`); the data is unlocked and streamed unscanned. In `mode=simple` it returns an error instead (then BIG-IP `service-down-action` applies). `PassOnError` default off | [c-icap-modules conf](http://c-icap.sourceforge.net/c-icap-modules.conf-0.5.x.html), [c-icap.conf](http://c-icap.sourceforge.net/c-icap.conf-0.5.x.html), [virus_scan.c](https://github.com/c-icap/c-icap-modules/blob/master/services/virus_scan/virus_scan.c) (lines 54–58, 493–506, 1072–1080) |
| c-icap 204 handling | Returns 204 outside preview only if the client allowed it (`ci_req_allow204`); `Allow204Responces` default on. `FakeAllow204`, `Allow204As200okZeroEncaps` exist for clients without 204 | — | — | virus_scan.c l.309–326, 644; c-icap.conf |
| c-icap content decoding | Decompresses `deflate` and `brotli` bodies before scanning, because "antiviruses can not handle deflate encoding". gzip is left to the engine (inference) | Decoded size capped by `MaxObjectSize` | Decoded size above the cap → `NO_SCAN` | virus_scan.c l.655–700 |
| squidclamav | Uses clamd stream scanning | `maxsize` default 0 = no limit; points to clamd `StreamMaxLength` | Not stated | [squidclamav README](https://github.com/darold/squidclamav/blob/master/README) |
| ClamAV (clamd) | Stream (INSTREAM) | `StreamMaxLength` **100M** (connection closed above it); `MaxFileSize` 100M; `MaxScanSize` 400M; **hard limit 2 GB per file** | `MaxFileSize`/`MaxScanSize` exceeded → not scanned unless `AlertExceedsMax` (default no) flags `Heuristics.Limits.Exceeded` | [clamd.conf.sample](https://github.com/Cisco-Talos/clamav/blob/main/etc/clamd.conf.sample) |
| OPSWAT MetaDefender ICAP | Passes the whole file to MetaDefender Core, then returns 204 (clean, only if the client allows 204), 200 with original or sanitized body, or 200 with block headers. OPSWAT's BIG-IP LTM guide recommends **Preview 0 and request-adapt preview-size 0** (full round trip) and a drop service-down-action | No ICAP-level per-file size rule documented (UNVERIFIED); `internal/max_size_upload` (1 MB, later 2 MB) applies to its REST/webhook endpoints, not to ICAP | Size-exceeded is listed as an error class; allow or block is per policy (UNVERIFIED which default) | [OPSWAT LTM guide](https://www.opswat.com/docs/mdicap/integrations/f5-big-ip-ltm), responses page, [413 KB](https://www.opswat.com/docs/mdicap/v5.16.1/knowledge-base/why-do-metadefender-core-webhook-callbacks-fail-with-http-413-re) |
| Kaspersky Scan Engine (ICAP mode) | UNVERIFIED | `ScanMaxFileSize` default 0 = unlimited; recommended 17,590 KB; must not exceed `RAMUsageLimit` | Larger files skipped ("Skip large objects") | [Kaspersky ICAP settings](https://support.kaspersky.com/ScanEngine/2.1/en-US/225528.htm) |
| Symantec/Broadcom Content Analysis (CAS) | Store and scan | Max scan file size 1–5120 MB, **default 100 MB**; total uncompressed size up to 8 GB from CAS 3.1.5 | CAS reports "Maximum file size exceeded"; ProxySG may still serve the file unless ICAP policy is fail-closed; the first 100 MB is transferred before the error | Broadcom KBs [165802](https://knowledge.broadcom.com/external/article/165802), [167551](https://knowledge.broadcom.com/external/article/167551/max-file-size-limit-was-exceeded.html), [368563](https://knowledge.broadcom.com/external/article/368563/content-analysiscas-error-maximum-total.html) (search snippets; pages not rendered → treat as UNVERIFIED wording) |
| Symantec Protection Engine (SPE) | Store and scan | Container/extract limits (`MaxExtractSize`); a 2 GB file limit "by design" in some versions | Container violation = scan error | [Broadcom 177574](https://knowledge.broadcom.com/external/article/177574/protection-engine-message-container-file.html), [169563](https://knowledge.broadcom.com/external/article/169563/suppressing-a-scan-error-in-symantec-pro.html) (snippets, UNVERIFIED) |
| Trend Micro IWSVA | Options: skip files above a size, deferred scan, or **trickling** ("moderate risk") | Configurable | Per option | [IWSVA large file handling](https://docs.trendmicro.com/all/ent/iwsva/v6.5_sp2/en-us/iwsva_6.5_sp2_online_help/large_file_handling.htm) (snippet) |
| Trend Vision One File Security (ICAP scanner) | 204 = clean, pass original; error "File is too large to extract" (-76) | UNVERIFIED | UNVERIFIED | [Trend ICAP responses](https://docs.trendmicro.com/en-us/documentation/article/trend-vision-one-fs-ca-icap-scanner-responses) (page did not render) |
| ESET Server Security for Linux (ICAP) | UNVERIFIED | Size limit in "Additional parameters" (name UNVERIFIED) | UNVERIFIED | [ESET ICAP](https://help.eset.com/essl/11.1/en-US/remote_scanning.html) |
| Sophos (SAVDI), McAfee/Trellix | UNVERIFIED (CAS says its embedded Kaspersky, McAfee, Sophos and Symantec engines support 8 GB total uncompressed) | UNVERIFIED | UNVERIFIED | CAS KB above |
| Fortinet (FortiGate/FortiProxy are ICAP **clients**, shown for contrast) | Buffers for "204 outside preview" only up to `204-size-limit` (1–10 MB, default 1); `scan-size-limit` 0–4096 MB; `streaming-content-bypass` | — | — | [FortiProxy ICAP CLI](https://docs.fortinet.com/document/fortiproxy/7.4.8/cli-reference/306917704), [FortiProxy ICAP profile](https://docs.fortinet.com/document/fortiproxy/7.0.0/administration-guide/859418) |

Consequence (inference): every documented scanner either stores the full object before giving a verdict, or
trickles part of it early, which defeats blocking. Defaults range from 5 MB to unlimited. At least c-icap, CAS
(with a fail-open client) and Kaspersky "skip" **fail open** above the limit. The firewall must not assume that
"sent to ICAP" means "scanned".

---

## 2. BIG-IP implementation (TMOS 17.x–21.1)

### 2.1 Objects and options

Flow: HTTP virtual → `request-adapt` / `response-adapt` profile → internal virtual server (IVS) → `icap` profile →
ICAP pool ([F5-P content adaptation 17.0–21.0](https://techdocs.f5.com/en-us/bigip-17-0-0/big-ip-local-traffic-manager-implementations/configuring-content-adaptation-for-http-requests.html),
[requests+responses](https://techdocs.f5.com/en-us/bigip-17-0-0/big-ip-local-traffic-manager-implementations/configuring-content-adaptation-for-http-requests-and-responses.html)).

| Profile | Option | Default | Meaning (quoted or close paraphrase) | Source |
|---|---|---|---|---|
| request-adapt | `enabled` | yes | Forward requests to the IVS | [tmsh request-adapt](https://docs.f5.com/cli/tmsh-reference/17.0.0/modules/ltm/ltm_profile_request-adapt/) |
| | `internal-virtual` | — | IVS name | same |
| | `preview-size` | **1024** | "maximum size of the preview buffer"; the buffer "holds a copy of the HTTP request header and the data sent to the internal virtual server" for use if no adaptation is needed. `0` "disables buffering… should only be done if the adaptation server always returns a modified HTTP request or the original HTTP request". Maximum value: UNVERIFIED | same; techdocs |
| | `service-down-action` | **ignore** | ignore = send the unmodified request on; drop; reset | same |
| | `timeout` | **0** (disabled), ms | "If preview-size is 0, the countdown will start after the entire content has been sent for adaptation" | same |
| | `allow-http-10` | no | Only HTTP/1.1 requests are adapted by default | same |
| response-adapt | same options | 1024 / ignore / 0 / no | Same semantics for responses | [tmsh response-adapt](https://docs.f5.com/cli/tmsh-reference/17.0.0/modules/ltm/ltm_profile_response-adapt/) |
| icap | `preview-length` | 0 (techdocs) | Amount of the HTTP message offered as ICAP preview; "should not exceed the length of the preview that the ICAP server has indicated it will accept". Whether BIG-IP reads the server's OPTIONS `Preview`: UNVERIFIED (docs imply a manual setting) | [tmsh icap](https://docs.f5.com/cli/tmsh-reference/17.0.0/modules/ltm/ltm_profile_icap/), techdocs |
| | `uri` | — | ICAP URI; macros `${SERVER_IP}`, `${SERVER_PORT}` | tmsh icap |
| | `header-from`, `host`, `referer`, `user-agent` | — | Values of the corresponding ICAP request headers (RFC 3507 §4.3.2) | tmsh icap |
| icap | `Allow: 204` | **not sent, not configurable** | — | F5-C 204 FAQ |

No tmsh option was found for a maximum body size, an `Allow: 204` toggle, `ieof` behaviour, or ICAP connection
reuse/`Max-Connections`. Debug logging: db key `log.icap.level` (default error)
([ID640399](https://cdn.f5.com/product/bugtracker/ID640399.html)).

### 2.2 Body handling (how data reaches the scanner and the backend)

| Question | Answer | Source |
|---|---|---|
| Does BIG-IP buffer the whole body? | **No.** It copies only up to `preview-size`. After `200` or `100 Continue` "BIG-IP drops the preview and streams the server's response as it arrives". F5 states that BIG-IP is "not a storage device" and that "even a single ICAP message can be gigabytes long" | F5-C 204 FAQ (2016; current-version behaviour UNVERIFIED) |
| 204 to the preview | Supported: BIG-IP replays its preview copy. Requires body ≤ preview buffer, or a verdict that the scanner can reach from the preview alone | F5-C 204 FAQ |
| 204 after the preview | **Not supported.** With an iRule-injected `ICAP::header add Allow 204`, a late 204 "is treated as an error", the ICAP connection is reset, ADAPT applies `service-down-action`, and the preview copy is already gone. F5 notes that ICAP in ASM *does* send `Allow: 204` (comment on the same article) | F5-C 204 FAQ |
| What reaches the backend | Either the replayed original (204 within preview) or **the body returned by the ICAP server** | F5-C 204 FAQ; techdocs |
| Body limit | None documented for LTM adapt. The practical limit is scanner disk and timeouts. Broadcom advises raising the request-adapt timeout for large DLP uploads ([KB 163689](https://knowledge.broadcom.com/external/article/163689/using-the-f5-proxy-with-symantec-data-lo.html), snippet) | — |
| Chunked request bodies | ICAP requires chunked encapsulation (RFC §4.4), so BIG-IP must re-chunk a `Content-Length` body towards ICAP. How BIG-IP frames the *returned* request towards the backend (keeps `Content-Length`, or switches to `Transfer-Encoding: chunked`) is **UNVERIFIED**. F5's `ADAPT_REQUEST_HEADERS` example removes `Transfer-Encoding` from the returned headers, which shows the issue exists. S3 needs `Content-Length` or aws-chunked; a plain-chunked PUT gets 411 (05 §2.1) | [ADAPT_REQUEST_HEADERS](https://clouddocs.f5.com/api/irules/ADAPT_REQUEST_HEADERS.html) |
| `Expect: 100-continue` | No ADAPT-specific documentation. Related: BIG-IP holds a POST with `Expect` until the full body arrives in some configurations ([K94382824](https://support.f5.com/csp/article/K94382824), snippet); Bug 1325649 (`Expect` + `HTTP::collect`/`release` not forwarded; 16.1.0–21.0.0.3, **fixed 21.1.0**, 17.5.1.4, 17.1.3). Who answers `100` when request-adapt is active (BIG-IP, scanner, or backend), and whether the backend's early 403 still prevents the body from being sent: **UNVERIFIED, lab test** | [ID1325649](https://cdn.f5.com/product/bugtracker/ID1325649.html) |
| Backend early rejection | With request-adapt, the backend sees the request only after adaptation, so an early backend 403/307 cannot save the upload bandwidth. The whole body has already gone to the scanner (inference) | — |
| Throughput | OPSWAT: "your throughput is limited by F5 license" (`show sys license detail \| grep perf`) | OPSWAT LTM guide |
| Known defects | ID839389 (TMM crash connecting to an IVS under extreme memory overload; fixed 15.1.10/16.0.0). No ADAPT/ICAP large-body bug found. 21.1.0 fixes list: no ICAP/ADAPT entries except SSLO (persistence "supported for all services except ICAP", ID1953357). ID578989 (25 MB request-body limit, fixed 21.1.0/17.5.1.4) is **APM**, relevant only if APM is on the same virtual | [ID839389](https://cdn.f5.com/product/bugtracker/ID839389.html), [21.1.0 fixes](https://techdocs.f5.com/kb/en-us/products/big-ip_ltm/releasenotes/related/relnote-supplement-bigip-21-1-0.html) |
| TMOS 21.x changes | None found for request-adapt/response-adapt/ICAP in 21.0/21.1 docs or the 21.1.0 fixes supplement. Techdocs lists the content-adaptation page as valid for 21.0.0, 17.5.x, 17.1.x, 17.0.0 | techdocs |

### 2.3 iRule control

| Item | Facts | Source |
|---|---|---|
| `ADAPT::enable [ctx] request\|response <bool>` | Per-request on/off; valid in `HTTP_REQUEST`, `HTTP_RESPONSE`, `HTTP_PROXY_REQUEST`; 11.3+, contexts v12+. Selective scanning is possible: disable by default, enable for PutObject/UploadPart/POST Object (request) and GetObject (response) after classification. F5 KB K000159822 describes the same pattern for multipart uploads | [ADAPT::enable](https://clouddocs.f5.com/api/irules/ADAPT__enable.html), [ADAPT](https://clouddocs.f5.com/api/irules/ADAPT.html), [K000159822](https://my.f5.com/manage/s/article/K000159822) (not rendered) |
| `ADAPT::select`, `::preview_size`, `::timeout`, `::service_down_action`, `::allow http_v1.0` | Per-request overrides of profile attributes (`ADAPT::allow` handles only `http_v1.0`, not ICAP 204) | ADAPT page, [ADAPT::allow](https://clouddocs.f5.com/api/irules/ADAPT__allow.html) |
| `ADAPT::result` | Values: `unknown`, `bypass` (no modification needed), `modify`, `respond` (request-adapt only: the IVS returned an HTTP response), `close`, `reset`, `timeout`. Only `bypass` and `close` can be set; setting `close` forces `service-down-action`. Valid in `ADAPT_REQUEST_RESULT` / `ADAPT_RESPONSE_RESULT` | [ADAPT::result](https://clouddocs.f5.com/api/irules/ADAPT__result.html) |
| `ADAPT_REQUEST_HEADERS` / `ADAPT_RESPONSE_HEADERS` | Fire when returned HTTP headers arrive from the IVS, only for `modify`/`respond` results (11.6 HF5+). `HTTP::header` works here (F5 example) | ADAPT_REQUEST_HEADERS |
| `ICAP_REQUEST` / `ICAP_RESPONSE` (on the IVS) | `ICAP::header values\|add\|replace\|remove\|replace-all`, `ICAP::method`, `ICAP::uri`, `ICAP::status` (response). Whether `ICAP::header values X-Infection-Found` reads arbitrary scanner headers: plausible, UNVERIFIED | [ICAP](https://clouddocs.f5.com/api/irules/ICAP.html), [ICAP::header](https://clouddocs.f5.com/api/irules/ICAP__header.html), [ICAP_RESPONSE](https://clouddocs.f5.com/api/irules/ICAP_RESPONSE.html) |
| Body access | None in ADAPT/ICAP events beyond `HTTP::collect` (≤ 32 MB, 08 §1). No streaming hash. A byte-for-byte "unmodified" check is therefore impossible for large bodies |  |

### 2.4 Enforcing "never modify" (must hold: a modified body breaks SigV4/checksums, or is silently stored)

| Mechanism | Effect | Coverage |
|---|---|---|
| 204-within-preview only (`preview-length` = request-adapt `preview-size` ≥ body) | BIG-IP replays its own copy, so the backend gets exactly the original bytes | Only bodies ≤ preview buffer (max size UNVERIFIED; memory per connection) |
| Scanner configured scan-only (no CDR, disinfection or DLP redaction; MetaDefender sanitization off; c-icap without disinfect) | The echo equals the original | Trust in scanner configuration; not verifiable by BIG-IP |
| iRule in `ADAPT_REQUEST_HEADERS`: compare returned `Content-Length`, `Content-MD5`, `x-amz-content-sha256`, `x-amz-decoded-content-length`, `x-amz-checksum-*`, `Authorization`, `Content-Encoding`, `Content-Type` with the values saved in `HTTP_REQUEST`; reject on any difference | Catches header rewrites, truncation and replacement by a block page | Not same-length byte changes |
| `ADAPT_REQUEST_RESULT`: `respond` = block; `modify` is normal for echoed bodies above the preview | `modify` cannot be told apart from a faithful echo (inference) | — |
| Backend integrity (decisive): body bound by a signed hex `x-amz-content-sha256`, `Content-MD5`, an `x-amz-checksum-*` header/trailer, or aws-chunk signatures | Backend rejects a changed body (`XAmzContentSHA256Mismatch`, `BadDigest`) | Not `UNSIGNED-PAYLOAD` without a checksum. Not StorageGRID aws-chunked: it verifies neither chunk signatures nor trailers (05 §2.2) |

### 2.5 Advanced WAF / ASM antivirus (ICAP) — differences

| Aspect | ASM AV | LTM adapt |
|---|---|---|
| Buffering | Whole request in `long_request_buffer_size` (10 MB default, 30 MB max); larger requests raise "Request length exceeds defined buffer size" and "BIG-IP ASM does not send requests to ICAP servers that exceed the maximum request size" ([K01235989](https://support.f5.com/csp/article/K01235989) via search snippet; 08 §4.4) | Streams; no BIG-IP limit |
| What is sent | "file uploads within HTTP requests" and SOAP attachments ([F5-P 21.1 ASM options](https://techdocs.f5.com/en-us/bigip-21-1-0/big-ip-asm-implementations/configuring-general-asm-system-options.html)). ASM "extract[s] every file uploaded in a multipart payload" ([F5-C 2010](https://community.f5.com/kb/technicalarticles/f5-friday-it-is-now-safe-to-enable-file-upload/282544)); "only sends multipart content with binary data" ([3P nokron](https://docs.nokron.net/waf-f5/big-ip-application-security-manager/anti-virus-protection-through-an-icap-server-in-f5-asm-awaf?fallback=true)); binary data only (K70941653, snippet). **Raw PUT bodies (PutObject/UploadPart) are not scanned: UNVERIFIED but strongly indicated** | Any request/response the iRule selects |
| Modification | Sanitized files "are ignored by ASM"; "the original content is released" ([OPSWAT ASM guide](https://www.opswat.com/docs/mdicap/integrations/f5-big-ip-asm--waf-)). **Structurally unmodified** | Scanner echo is forwarded |
| 204 | ASM sends `Allow: 204` (F5-C FAQ comment) | Never |
| Verdict | "Virus Detected" violation (Alarm/Block); header names `X-Virus-Name`, `X-Infection-Found`; "Guarantee Enforcement" = scan even if slow (fail closed when unchecked: UNVERIFIED) | `ADAPT::result`, scanner response |
| ICAP response buffer | max 250 KB (Bug 785529, 08 §4.4) | — |
| S3 fit | POST Object ≤ 30 MB only | All raw-body single requests |

---

## 3. Mapping to S3 transfer modes

| # | Mode (05 ref) | Scanner sees | Verdict | Reason / constraints |
|---|---|---|---|---|
| 1 | PutObject, `Content-Length`, signed hex payload (§2.1) | Exact object bytes | **Feasible ≤ scanner limit** | The echo must be byte-identical; any change gives `XAmzContentSHA256Mismatch` (good). Client waits silently for upload + scan + re-send; scanner disk = concurrent bodies. Above the limit: fail open/closed per scanner (§1.1) |
| 2 | PutObject, `UNSIGNED-PAYLOAD` raw | Exact object bytes | **Feasible ≤ limit, with a modification risk** | Nothing binds the body unless `Content-MD5`/`x-amz-checksum-*` is present. A scanner that sanitizes is stored silently → require a checksum header or forbid sanitizing |
| 3 | aws-chunked signed (`STREAMING-AWS4-HMAC-SHA256-PAYLOAD[-TRAILER]`), CL or TE chunked | Object interleaved with `<hex>;chunk-signature=<64hex>\r\n` every chunk (≥ 8 KB, typically 64 KiB–1 MiB) plus trailer | **Not feasible (as scanning)** | No ICAP product found that parses aws-chunked (searched; none). File-type detection at offset 0 fails and archive/Office/PDF structure is broken by the framing; byte patterns crossing chunk boundaries are split (inference; UNVERIFIED by test). De-framing on BIG-IP is impossible for the scanner alone, because LTM forwards the scanner's output. A `stream` profile de-framer would change what the backend receives, breaking signatures. Only fix: a custom ICAP service that de-frames internally and echoes the original bytes (no product found) |
| 4 | aws-chunked `STREAMING-UNSIGNED-PAYLOAD-TRAILER` + `Transfer-Encoding: chunked` (2025+ SDK default for streams) | Same, plus double chunking: BIG-IP removes the HTTP layer and the aws layer remains | **Not feasible** | As 3. Alternative: reject `STREAMING-*` on scanned buckets and require clients configured to send raw bodies (`request_checksum_calculation=when_required`, or checksum in a header) |
| 5 | UploadPart (§2.4) | One part (5 MiB–5 GiB) | **Partially** | Each part is scanned alone. Parts after the first lack file headers. Signatures and archives split across parts evade. Parts can be uploaded out of order or replaced. With c-icap defaults (5 MB) every part passes unscanned. Same aws-chunked limits as 3/4. No whole-object verdict |
| 6 | CompleteMultipartUpload | XML part list | **Not applicable** | Assembles unscanned/partially scanned data server-side |
| 7 | UploadPartCopy / CopyObject (§2.6) | No body | **Not feasible** | Data never transits. Only control: allow `x-amz-copy-source` only from scanned/clean buckets (policy, 01/02) |
| 8 | POST Object multipart/form-data (§2.5) | Whole form (fields + file part) | **Partially to feasible** | MetaDefender ICAP parses multipart parts (`skip_multipart_without_filename` option, [conf](https://www.opswat.com/docs/mdicap/v5.16.1/configuration/configuration-file)); ASM AV extracts multipart files (≤ 30 MB). ClamAV on a raw form body: MIME detection without top-level headers UNVERIFIED. Fields after `file` are ignored by S3 but seen by the scanner (05). Body is not signed (policy-signed only) → modification undetected unless `x-amz-checksum-*`/`Content-MD5` is in the form |
| 9 | GetObject full (RESPMOD) | Exact object bytes | **Feasible ≤ limit, high latency** | Store-and-forward scanner: client receives no bytes until the scan ends (CRT 30 s idle, botocore 60 s read timeout → retries). Trickling scanners stream before the verdict. SDK response checksum validation (`x-amz-checksum-mode`) catches modification. Objects > 2 GB (ClamAV) are unscannable |
| 10 | GetObject `Range` / `partNumber` (206) | Fragment | **Not feasible (reliable)** | Same fragment problem as 5. Parallel ranged GETs are the SDK default above 8–64 MiB. Scanner handling of 206: UNVERIFIED |
| 11 | HEAD, 304, Select (event-stream), Object Lambda | No body or framed body | Not applicable / not feasible | Select needs a de-framer → block or exempt |
| 12 | SSE-C upload/download | **Plaintext** body over TLS. AWS: S3 encrypts "as it writes to disks"; SSE-C requires HTTPS ([AWS SSE-C](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ServerSideEncryptionCustomerKeys.html)) | Same as 1/2/9 | Inline is the **only** place SSE-C data can be scanned: out-of-band scanners have no key. AWS blocks SSE-C by default for new buckets since April 2026 (same page) |
| 13 | Client-side encryption | Ciphertext | **Not feasible** | Opaque; allow or deny only |
| 14 | `Content-Encoding: gzip` (raw body) | gzip stream | **Partially** | c-icap decodes deflate/brotli itself; gzip has a magic header that engines usually unpack (UNVERIFIED per engine). Compression-bomb limits (ClamAV `MaxScanSize` 400M, CAS 8 GB) |
| 15 | `aws-chunked,gzip` | Framed gzip | Not feasible | Framing first (3/4) |
| 16 | GetPart (2026, in-progress parts) | One part | Partially | As 5; also bypasses any post-Complete scan (05 §5) |

---

## 4. Blocking semantics

| Case | What happens | Source / status |
|---|---|---|
| REQMOD, store-and-forward scanner, block | The scanner returns an HTTP error response (`ADAPT::result respond`). BIG-IP sends it to the client and **opens no backend request**, so no partial object. The response is the scanner's template (usually HTML 403), not S3 XML. To return S3 `<Error><Code>AccessDenied</Code>…` you can configure the scanner template, or rewrite the response in an iRule (event and command combination UNVERIFIED) | RFC §4.8.2; ADAPT::result |
| REQMOD, trickling scanner (c-icap `SendPercentData`, IWSVA trickle) or object above `MaxObjectSize` in c-icap (unlock) | Headers and part of the body reach the backend before the verdict. A late detection aborts the ICAP stream → BIG-IP sees close/reset → `service-down-action`. `ignore` cannot replay (preview gone, F5 FAQ) | Inference from F5 FAQ + c-icap source |
| Backend after a mid-body abort | `Content-Length` short or aws-chunk zero-chunk missing → `IncompleteBody`/connection drop; S3 "never adds partial objects" (05 §2.1). On-prem atomicity: UNVERIFIED per backend | 05 |
| Memory | BIG-IP: ≤ preview buffer per connection. Scanner: full object per concurrent upload (c-icap spills to `TmpDir` above 128 KiB) | c-icap.conf |
| Client timing | Client finishes sending, then waits for: scan time + scanner → BIG-IP → backend re-transmission + backend processing. No interim bytes are possible on a request (HTTP has no keep-alive for request processing besides `100`). Clients with ~30–60 s idle limits fail on large objects | 05 §4; inference |
| `request-adapt timeout` | 0 = none; with a value, the countdown starts when the preview is sent, or after the entire content when preview-size is 0 | tmsh |
| Multipart: block one part | That UploadPart fails; the SDK retries the same bytes and then fails the transfer; whether the SDK sends AbortMultipartUpload is SDK-specific (UNVERIFIED). Already-uploaded parts stay as hidden storage until Abort/lifecycle. Blocking the whole upload means blocking Complete for that `uploadId`, which requires per-upload state (05 req 20) | inference |
| RESPMOD block before the first byte | The scanner replaces the response with an error; the client gets 403 (template). The SDK treats non-XML 403 as AccessDenied/Unknown | inference |
| RESPMOD block mid-stream (trickling) | Status 200 and part of the body already sent → BIG-IP resets → client sees a truncated body (short `Content-Length`, failed checksum) and **retries**, often as ranged GETs. A correct S3 error is impossible after headers are sent | inference |
| Fail mode | `service-down-action` default **ignore = fail open**. OPSWAT recommends drop. Scanner-side fail-open above the size limit is independent of this and invisible to BIG-IP unless the scanner signals it in a header | tmsh; OPSWAT |

---

## 5. Alternatives used in industry (out-of-band) and how they combine with the firewall

| Pattern | Mechanism | Limits | Source |
|---|---|---|---|
| AWS GuardDuty Malware Protection for S3 | EventBridge on Object Created (PutObject, POST Object, CopyObject, CompleteMultipartUpload) → download → scan → optional tag `GuardDutyMalwareScanStatus` = `NO_THREATS_FOUND`/`THREATS_FOUND`/`UNSUPPORTED`/`ACCESS_DENIED`/`FAILED`; bucket policy denies `s3:GetObject` unless the tag = `NO_THREATS_FOUND`; only the scanner role may set that tag. At-least-once delivery | Max object 100 GB; 100,000 extracted files; depth 100; 25 buckets/Region; no tag if the object already has 10 tags | [how it works](https://docs.aws.amazon.com/guardduty/latest/ug/how-malware-protection-for-s3-gdu-works.html), [TBAC](https://docs.aws.amazon.com/guardduty/latest/ug/tag-based-access-s3-malware-protection.html), [quotas](https://docs.aws.amazon.com/guardduty/latest/ug/malware-protection-s3-quotas-guardduty.html) |
| MinIO bucket notifications | Webhook, Kafka, AMQP, etc.; `s3:ObjectCreated:Put/Post/Copy/CompleteMultipartUpload` | Tag-gated reads: MinIO supports `s3:ExistingObjectTag/<key>` for a documented set of actions (GetObject coverage: UNVERIFIED by test) | [MinIO notifications](https://docs.min.io/community/minio-object-store/administration/monitoring/bucket-notifications.html), [MinIO PBAC](https://min.io/docs/minio/linux/administration/identity-access-management/policy-based-access-control.html) |
| Ceph RGW bucket notifications | HTTP, AMQP 0.9.1, Kafka; persistent (async, retried; 503 when the queue is full) or synchronous | `s3:ExistingObjectTag` in RGW bucket policy: unclear (tracker #24011) → UNVERIFIED | [Ceph notifications](https://docs.ceph.com/en/latest/radosgw/notifications/), [tracker 24011](https://tracker.ceph.com/issues/24011) |
| NetApp StorageGRID | Platform services: SNS, Kafka (webhook in newer docs); `ObjectCreated:*`, CompleteMultipartUpload from 12.0 | Platform services must be enabled per tenant | [StorageGRID notifications](https://docs.netapp.com/us-en/storagegrid/tenant/configuring-event-notifications.html) |
| Dell ECS/ObjectScale | ObjectScale admin guide has "Setting up bucket event notifications"; a feature flag exists (`S3_NOTIFICATION_FEATURE_DISABLED`) | Details UNVERIFIED | [Dell KB 000321733](https://www.dell.com/support/kbdoc/000321733/ecs-obs-s3-notification-feature-disabled-symptom-id-1805) |
| OPSWAT MetaDefender Storage Security | Real-time (event) and scheduled scans of S3 and "S3 compatible" storage; Cloudian and MinIO listed; webhooks for "file scanned" | Event source for non-AWS stores: UNVERIFIED | [OPSWAT MDSS](https://opswat.com/products/metadefender/storage-security), [brochure](https://static.opswat.com/uploads/files/opswat-metadefender-storage-security-brochure.pdf) |
| Trend Vision One File Security | Storage integration (AWS), SDK/CLI, on-prem virtual appliance scanner | S3-compatible support: UNVERIFIED | [Trend FAQ](https://docs.trendmicro.com/en-us/documentation/article/trend-vision-one-file-security-faqs) |

Properties (inference from the sources above): out-of-band scanning sees the **assembled object** after Complete,
Copy or POST. It therefore closes multipart splitting, server-side copy and aws-chunked framing (the backend has
already de-framed). It cannot read SSE-C objects (no key) or client-side-encrypted content. It leaves a window
between commit and verdict, which needs a read gate.

Ways the inline firewall can enforce the read gate:

| Option | Firewall role | Stateless? | Caveat |
|---|---|---|---|
| A. Ingest/clean split (separate bucket or prefix) | Uploads allowed only to `ingest`; reads (GetObject, GetPart, CopyObject/UploadPartCopy source, presigned GET) allowed only from `clean`; only the scanner identity may read `ingest` and write `clean` | Yes (method + bucket/key + copy-source rules) | Identity is an unauthenticated claim without secrets (REPORT §2.2). The backend must also restrict the scanner credentials |
| B. Tag-gated reads in the backend | Firewall blocks `x-amz-tagging` and PutObjectTagging setting the scan-status key except by the scanner identity; the backend policy denies GetObject without a clean tag | Yes | Depends on the backend supporting `ExistingObjectTag` (MinIO partial, Ceph unclear, StorageGRID/ECS UNVERIFIED) |
| C. Firewall looks up the tag per GET (sideband HEAD/GetObjectTagging with its own credentials) | Firewall decides | No (latency, credentials on BIG-IP, cache) | Feasibility of a sideband in iRules UNVERIFIED (08 §8) |
| D. Inline ICAP for small single-PUT objects plus out-of-band for the rest | Hybrid | Partly | Two verdict sources must be reconciled |

---

## 6. Conclusion

| Transfer mode | Inline ICAP (LTM adapt) | Constraints |
|---|---|---|
| PutObject raw, signed hex | Feasible | ≤ scanner limit; scan-only scanner; client timeout budget; scanner disk |
| PutObject raw, UNSIGNED-PAYLOAD | Feasible with integrity header | Require `Content-MD5`/`x-amz-checksum-*`, or no modification is detectable |
| PutObject/UploadPart aws-chunked (any `STREAMING-*`) | Not feasible | Framed bytes; no de-framing path; reject on scanned buckets or use a custom ICAP service |
| UploadPart (raw) | Partial | Per-part only; evasion by splitting; c-icap default skips parts > 5 MB |
| CompleteMultipartUpload, CopyObject, UploadPartCopy | Not feasible | No data inline; copy-source policy and out-of-band scanning |
| POST Object | Partial/feasible | Scanner must parse multipart; ASM AV ≤ 30 MB |
| GetObject full | Feasible, slow | Store-and-forward stall; mid-stream block = truncation |
| GetObject Range/partNumber, GetPart | Not reliable | Fragments |
| SSE-C | Feasible (plaintext on the wire) | Only inline can scan it |
| Client-side encryption | Not feasible | Opaque |
| gzip | Partial | Engine-dependent; bombs |
| Advanced WAF AV | POST Object ≤ 30 MB only | Raw PUT bodies not scanned (strongly indicated) |

### Firewall requirements derived

1. Content scanning is enabled per bucket/prefix and per operation via `ADAPT::enable`: PutObject, UploadPart and POST Object (request); GetObject (response) optional. All other operations are never sent to ICAP. Test: with the profile attached, a ListObjectsV2 or HeadObject produces no ICAP transaction (ICAP server log).
2. On scanned buckets, reject requests whose `x-amz-content-sha256` starts with `STREAMING-` or whose `Content-Encoding` contains `aws-chunked` (400, S3 XML), unless a validated aws-chunked-aware ICAP service is configured. Test: a boto3 ≥ 1.36 streamed upload gets 400; the same upload with `request_checksum_calculation=when_required` and a seekable body succeeds and is scanned.
3. On scanned buckets, require a body-binding integrity value: signed hex `x-amz-content-sha256`, `Content-MD5`, or an `x-amz-checksum-*` header. Otherwise reject. Test: an `UNSIGNED-PAYLOAD` PUT without a checksum header gets 400; a scanner forced to alter one byte causes a backend `BadDigest`/`XAmzContentSHA256Mismatch`, and the object is not stored.
4. The ICAP service must be scan-only (no CDR, disinfection or redaction). The firewall must compare returned headers (`Content-Length`, `Content-MD5`, `x-amz-*`, `Authorization`, `Content-Encoding`, `Content-Type`) against the originals in `ADAPT_REQUEST_HEADERS` and reset on any difference. Test: a scanner rule that changes `Content-Length` or any `x-amz-*` header leads to a reset and no backend request.
5. Set `service-down-action` to `reset` (fail closed) for scanned buckets. `ignore` is not permitted. Test: with the ICAP pool down, the scanned PUT gets a reset or 503 and the backend log shows no request.
6. Configure a maximum scannable body size per bucket, ≤ the scanner's effective limit (c-icap `MaxObjectSize`, clamd `StreamMaxLength`, ClamAV 2 GB hard limit, CAS 100 MB default). Larger bodies are rejected or routed to out-of-band scanning per policy, never silently passed. Test: a body one byte over the limit is rejected (or tagged for out-of-band); a body at the limit is scanned (ICAP log shows a verdict, not "Allow it").
7. Scanner fail-open above its own limit must be disabled or detected. Use c-icap `mode=simple` or `sizelimit` handling with an error, or a scanner header checked in `ICAP_RESPONSE`. Test: a 6 MB object against c-icap defaults must not pass as "clean".
8. The adaptation timeout (`ADAPT::timeout`) must be set from size: (body / slowest scanner ingest rate) + scan time, and below the client idle budget (≥ 30 s CRT, 60 s botocore). Objects whose expected total exceeds the budget are rejected or sent out-of-band. Test: 1 MB, 100 MB and limit-size uploads complete without client timeouts at the target concurrency.
9. A scanner verdict of "infected" or "blocked" must produce an S3-conformant error (403 `AccessDenied`, or a dedicated code, with XML body and RequestId), not the scanner's HTML page. Test: an EICAR upload returns XML parseable by boto3 as `ClientError`.
10. Trickling or early-send scanner modes (c-icap `SendPercentData` > 0, IWSVA trickle) are forbidden for REQMOD. Test: during a scan of a 50 MB EICAR-tailed file, the backend receives zero body bytes (backend packet capture).
11. A REQMOD block of an UploadPart must be logged with `uploadId` and part number. The firewall must either (stateful) block CompleteMultipartUpload for that `uploadId`, or (stateless) rely on out-of-band scanning after Complete. The chosen mode must be documented. Test: an infected part followed by Complete never yields a readable object.
12. Multipart uploads, CopyObject and UploadPartCopy into scanned buckets are allowed only if an out-of-band scanner with a read gate (§5 A or B) covers the bucket. Otherwise they are denied. Test: CopyObject from an unscanned bucket into a scanned bucket is rejected.
13. Read gate: when out-of-band scanning is used, GetObject, GetPart, presigned GET, and copy-source reads from ingest buckets/prefixes are denied to everyone except the scanner identity. Writes to the clean bucket and the scan-status tag (`x-amz-tagging`, PutObjectTagging, POST form `tagging`) are denied to everyone except the scanner identity. Test: an uploader cannot GET its own object from ingest, and cannot set the scan tag.
14. RESPMOD (download scanning), if enabled, applies only to full-object 200 responses within the size limit. 206/partNumber responses are passed through or denied per policy, never reported as "scanned". Test: a ranged GET produces no ICAP transaction (or is denied); full GET of EICAR returns an S3 error before the first body byte.
15. SSE-C uploads to scanned buckets are either scanned inline (≤ limit) or rejected, because out-of-band scanners cannot read them. Test: an SSE-C PUT above the inline limit is rejected.
16. Advanced WAF antivirus may be used only for POST Object form uploads ≤ `long_request_buffer_size`. "Request length exceeds defined buffer size" must be set to Block. Test: a 31 MB form upload is blocked, not passed unscanned.
17. ICAP transactions are logged per request with bucket, key, operation, size, verdict, scanner ISTag/engine version and duration, correlated with the S3 request ID. Test: every scanned PUT has exactly one log record with a verdict.
18. Expect/100-continue with request-adapt must be lab-verified. A backend early 403 must still prevent body upload or, if not, be documented as a bandwidth cost. Test: boto3 PUT with an invalid key through the scanned path; measure bytes sent and check for the 1 s stall.

---

## 7. Open questions (lab or F5 support)

- How request-adapt frames the returned request towards the backend: `Content-Length` kept, or re-chunked (would cause S3 411)? Interaction with HTTP profile `request-chunking`.
- Maximum `preview-size` / `preview-length` values. Does BIG-IP send `Preview:` when `preview-length` is 0, and does it ever read the server's OPTIONS?
- `Expect: 100-continue` with request-adapt on 21.1. Who sends `100`?
- Can `ICAP::header values` read scanner verdict headers (`X-Infection-Found`, `X-Response-Info`) in `ICAP_RESPONSE`? Can an iRule replace a `respond` result with `HTTP::respond`?
- Throughput and memory of ADAPT with multi-GB bodies and hundreds of parallel uploads; license perf caps.
- Whether ASM AV ever scans raw `PUT` bodies (non-multipart `application/octet-stream`). K70941653 and K01235989 were not readable.
- Scanner limits and over-limit actions for MetaDefender ICAP (per-rule size), ESET, Sophos, Trellix and Trend Vision One. Whether any ICAP vendor supports aws-chunked (none found).
- Backend atomicity on a mid-body reset for MinIO, RGW, StorageGRID and ECS (05 open question).
- `s3:ExistingObjectTag` on GetObject in MinIO, Ceph, StorageGRID and ECS (read-gate option B).
