# 08 — BIG-IP TMOS platform: capabilities and hard limits for an S3 firewall

Research date: 2026-12-09. Scope: factual inventory only (no architecture, no iRule code).
Target versions: TMOS 15.1 / 16.1 / 17.1 / 17.5, with notes on 21.x and BIG-IP Next.

## Evidence grading used in this document

| Tag | Meaning |
|---|---|
| **[P]** | Primary F5 source (clouddocs / docs.f5.com / techdocs / f5.com / cdn.f5.com bug tracker) opened and read in this session |
| **[C]** | DevCentral / community.f5.com article or forum post opened and read (not normative; author may or may not be F5 staff) |
| **[S]** | Seen only as a search-result snippet or as a citation inside another page; the source itself was NOT opened (my.f5.com K-articles do not render for automated fetch). Treat as a lead to confirm |
| **UNVERIFIED** | F5 docs silent, or not checked in this session. Do not rely on it; needs lab test or K-article read |

Caveat on the iRules reference: clouddocs.f5.com/api/irules pages are the migrated DevCentral wiki. They are the canonical command reference, but many pages are old, carry "community-contributed" disclaimers, and omit version-specific behaviour for 15.x+. Silence there is recorded as UNVERIFIED, not as "unsupported".

---

## 0. Version / product-line status

| Fact | Source |
|---|---|
| BIG-IP Next (the TMOS replacement) is **discontinued**; F5 announced "Modernizing BIG-IP TMOS and discontinuing BIG-IP Next" (posted by DevCentral admin 2025-08-13, pointing to K000152956). Not impacted: BIG-IP Next for Kubernetes and BIG-IP Next Cloud-Native Network Functions. Exact end-of-support dates: UNVERIFIED (K000152956 not readable). | [C] https://community.f5.com/discussions/technicalforum/strategic-update-from-myf5-modernizing-big-ip-tmos-and-discontinuing-big-ip-next/342998 |
| TMOS continues as the product line: BIG-IP **21.0** (blog dated 2025-11-18) and **21.1** exist; 21.0.0.x and 21.1.0.x point releases exist. | [P] https://techdocs.f5.com/en-us/bigip-21-0-0/big-ip-release-notes/big-ip-new-features.html , https://techdocs.f5.com/en-us/bigip-21-1-0/big-ip-release-notes/big-ip-new-features.html |
| 21.0 added "default S3 profiles for TCP and Client SSL" (named `s3-tcp` and `s3-default-clientssl` in a DevCentral article; derived from the `tcp` and `clientssl` parents). These are transport tuning only — no S3 parsing. | [P] release notes above; [C] https://community.f5.com/t/how-i-did-it-again-high-performance-s3-load-balancing-with-f5-big-ip/76754 |
| **S3-native iRules are announced but not GA as far as could be verified.** F5 blog (2026-06-18): "native support for S3 in iRules coming later this year … native S3 commands and events"; f5.com/s3 names `S3::bucket`, `S3::object`, `S3::action`, pre-signed-URL expiry enforcement, per-bucket rules, clock-skew/replay protections, and an early-access sign-up. No target TMOS version is stated. No `S3` namespace was found in the clouddocs iRules reference on 2026-12-09, and the 21.0/21.1 new-features pages list no S3 iRule commands. Whether it verifies SigV4 signatures (vs. only parsing fields): UNVERIFIED. | [P] https://www.f5.com/company/blog/building-big-ip-to-speak-s3-native-commands-and-events , https://www.f5.com/s3 |
| New native JSON iRule commands/events (`JSON::*`, `JSON_REQUEST` …) and SSE are **21.0.0**, not 17.x. MCP support (LTM) is 21.0; MCP persistence and WAF MCP protection are 21.1. | [P] https://clouddocs.f5.com/api/irules/BIGIP_LTM_v21_0_0.html , release notes above |
| Nothing S3/JSON-specific was found for 15.1/16.1/17.1/17.5. Whether any of the above is back-ported to 17.5.x: UNVERIFIED. | — |

---

## 1. iRules HTTP handling

### 1.1 Events

| Event | Documented trigger | Source |
|---|---|---|
| `HTTP_REQUEST` | "Triggered when the system fully parses the complete client HTTP request headers." (headers only; body not yet available) | [P] https://clouddocs.f5.com/api/irules/HTTP.html |
| `HTTP_REQUEST_DATA` | When `HTTP::collect` has collected the specified amount of request data; "Also triggered if the client closes the connection before the HTTP::collect command finishes processing." | [P] https://clouddocs.f5.com/api/irules/HTTP_REQUEST_DATA.html |
| `HTTP_REQUEST_SEND` | "immediately before an HTTP request is sent to the server-side TCP stack" (server-side context). **Does not fire in HTTP/2 full-proxy (HTTP MRF Router) setups; no replacement; F5 support reportedly will not fix.** | [P] HTTP.html; [C] https://community.f5.com/kb/communityarticles/the-state-of-http2-with-f5-ltm/344157 |
| `HTTP_REQUEST_RELEASE` | "when the system is about to release HTTP data on the serverside of the connection" | [P] HTTP.html |
| `HTTP_RESPONSE` | When all response status and header lines from the server are parsed | [P] HTTP.html |
| `HTTP_RESPONSE_DATA` | `HTTP::collect` finished on response side | [P] HTTP.html |
| `HTTP_RESPONSE_RELEASE` | About to release HTTP data on the client side | [P] HTTP.html |
| `HTTP_RESPONSE_CONTINUE` | "whenever the system receives a 100 Continue response from the server" (since 9.0.0) | [P] https://clouddocs.f5.com/api/irules/HTTP_RESPONSE_CONTINUE.html |
| `HTTP_REJECT` | "triggered when HTTP aborts the connection"; `HTTP::reject_reason` (12.0.0+) returns reason string or numeric code; reason list not documented | [P] HTTP.html , https://clouddocs.f5.com/api/irules/HTTP__reject_reason.html |
| `HTTP_DISABLED` | "triggered when HTTP is disabled" (filter goes to pass-through) | [P] HTTP.html |
| `CLIENT_ACCEPTED`, `CLIENTSSL_*` | Exist (connection/TLS-level). Exact semantics not re-read in this session: UNVERIFIED here. Variable scope note: with HTTP/2 + MRF each stream gets a *copy* of the connection scope. | [C] state-of-http2 article above |

There is **no HTTP event or command for request trailers** in the HTTP namespace list (no `HTTP::trailer`, no trailer event). [P] https://clouddocs.f5.com/api/irules/HTTP.html

### 1.2 URI / path / query

| Command | Documented behaviour | Source |
|---|---|---|
| `HTTP::uri` | Returns the URI "given in the request" (path + query). Docs do not explicitly use the word "raw", but all transformations are documented only under `-normalized`. Byte-exactness of the non-normalized form (e.g. no implicit decoding, handling of NUL/high bytes): UNVERIFIED — lab-test. | [P] https://clouddocs.f5.com/api/irules/HTTP__uri.html |
| `HTTP::uri -normalized` (12.1.0+) | "removes unnecessary directory traversals; converts from microsoft style %uxxxx form to the standard %xx hex form; normalizes bytes not allowed in a uri to their percent-encoded representation; changes unnecessary percent-encoded bytes to their normal representation". | [P] same |
| `HTTP::path` | Path part; "does not include the query string"; only `?` is the separator (`;params` stay in the path). `-normalized` (12.1.0+) same four transformations. SOL9952 covers a parsing defect when the request-line carries an absolute URI. | [P] https://clouddocs.f5.com/api/irules/HTTP__path.html |
| `HTTP::query` | "the part of the request past a ? character, if any" — without the `?`. `-normalized` (12.1.0+) additionally **lower-cases the query**. | [P] https://clouddocs.f5.com/api/irules/HTTP__query.html |

Implication (fact-derived): the `-normalized` forms are lossy relative to the bytes the client signed (decoding of "unnecessary" escapes, traversal removal, lower-casing of query); only the non-normalized forms can be a basis for SigV4 canonicalisation.

`URI::` helpers:

| Command | Documented behaviour | Gaps | Source |
|---|---|---|---|
| `URI::decode <uri>` | "Returns a URI decoded version"; example shows `%20`→space and `%26 %40 %23 %5b %5d` decoded. | `+` handling, invalid `%` sequences, `%00`, UTF-8 validation: **not documented → UNVERIFIED** | [P] https://clouddocs.f5.com/api/irules/URI__decode.html |
| `URI::encode <uri>` | Example: space→`%20`; `& @ # [ ]` encoded; `( ) *` left as-is; hex digits shown **lower-case** (`%5b`). No normative character table. | AWS SigV4 requires upper-case hex and encodes everything except `A-Za-z0-9-_.~` → `URI::encode` output does **not** match SigV4 `UriEncode()` per the doc's own example. Full unreserved set: UNVERIFIED | [P] https://clouddocs.f5.com/api/irules/URI__encode.html |
| `URI::query <uri> [<param>]` | Needs leading `?`; returns "" if name absent; pre-11.0 suffix-match bug. | Value-less params (`?acl`), duplicate names, case sensitivity, decoding: **not documented → UNVERIFIED** (a present-but-valueless parameter is indistinguishable from an absent one by the documented return value) | [P] https://clouddocs.f5.com/api/irules/URI__query.html |
| `URI::path`, `URI::basename` | `URI::path` returns path excluding basename, supports depth/range args; decoding behaviour not stated. `URI::basename` not read: UNVERIFIED. | | [P] https://clouddocs.f5.com/api/irules/URI__path.html |

### 1.3 Headers, host, method, version

| Item | Documented behaviour | Source |
|---|---|---|
| Header name case | "The header name is not case sensitive." | [P] https://clouddocs.f5.com/api/irules/HTTP__header.html |
| `HTTP::header [value] <name>` | With duplicates: "will operate on the value of the **last** header". | [P] same |
| `HTTP::header values <name>` | Tcl list of all values of that name (9.4.0+). | [P] same |
| `HTTP::header names` | All header names; duplicates listed multiple times (9.4.0+). Whether original case and wire order are preserved: not stated → UNVERIFIED. | [P] same |
| `HTTP::header count [<name>]` | Number of headers; duplicates counted. | [P] same |
| `HTTP::header at <index>` | Header **name** at zero-based index. | [P] same |
| `HTTP::header exists <name>` | True only if present **and not empty**. | [P] same |
| `HTTP::header replace` | Replaces only the last occurrence; inserts if absent. `remove` removes all occurrences. | [P] same |
| `HTTP::header lws` | 1 if a header with linear white space (folding) was seen. | [P] same |
| `HTTP::request` | "Returns the raw HTTP request headers" (whole header block as one string). Byte-exactness: UNVERIFIED. | [P] HTTP.html |
| `HTTP::host` | Value of Host header incl. port when non-standard; returns only the **last** Host header if several; does **not** return the host of an absolute-URI request line; settable since 11.5. HTTP/2 `:authority` mapping: not documented on this page → UNVERIFIED. | [P] https://clouddocs.f5.com/api/irules/HTTP__host.html |
| `HTTP::method` | "Returns the type of HTTP request method." Return value for unknown/custom methods not documented → UNVERIFIED (profile `unknown-method` default `allow` suggests they reach the iRule). | [P] https://clouddocs.f5.com/api/irules/HTTP__method.html |
| `HTTP::version` | Returns or sets the HTTP version. Bug: reported "1.1" for HTTP/2 traffic, fixed in 16.0.0 (bug id not captured). | [P] HTTP.html; [S] search snippet |
| `HTTP2::header` | "queries or modifies HTTP/2 pseudo-headers"; `HTTP2::active` tells whether the request came via HTTP/2. | [P] https://clouddocs.f5.com/api/irules/HTTP2.html |

### 1.4 Payload collection

| Fact | Source |
|---|---|
| `HTTP::collect [<length>]` "Collects an amount of HTTP body data"; fires `HTTP_REQUEST_DATA`/`HTTP_RESPONSE_DATA`. Without a length, something must call `HTTP::release` or data is discarded at connection timeout. If length > Content-Length, only the smaller amount is collected. | [P] https://docs.f5.com/cli/tmsh-reference/16.0.0/modules/ltm/ltm_rule_command_http_collect/ |
| **Size limit:** "the maximum size of a Tcl variable in v9 and v10 is 4MB" (≈1 MB functional after charset expansion); "In v11, the maximum variable size was increased to **32MB**." Collecting up to 32 MB per connection "can exhaust TMM memory quickly". No db key such as `tmm.maxhttpcollect` was found in any F5 source → name/existence UNVERIFIED. | [P] same |
| Community figure: functional max ≈ 8 MB when payload is manipulated (charset conversion/regex can quadruple memory), citing SOL6578 (not opened). | [S] https://community.f5.com/kb/codeshare/http-payload-collection/277166 |
| Multiple outstanding collects: "the last collect wins"; many `HTTP::collect` across iRules "is not a supported operation". Cannot be called after a command that sends a response (run-time error). | [P] https://clouddocs.f5.com/api/irules/HTTP__collect.html |
| `HTTP::payload <len>` / `<offset> <len>` / `length` / `replace <off> <len> <str>` / `rechunk` / `unchunk`. Content excludes headers. `replace` adjusts Content-Length and treats the argument as a byte array (UTF-8 strings must be converted first, e.g. via `binary scan c*`). | [P] https://clouddocs.f5.com/api/irules/HTTP__payload.html |
| **Expect: 100-continue:** collecting "can stall the connection" because "some clients expect a response such as a '100 Continue' … before they will send data"; the iRule must send it itself (docs suggest `TCP::respond`). Community reports `HTTP_REQUEST_DATA` not firing while the Expect header is pending. Precise per-version behaviour: UNVERIFIED. | [P] tmsh ref above; [S] forum threads https://community.f5.com/discussions/technicalforum/collect-payload-after-100-continue/153590 |
| **Chunked request bodies:** no Content-Length, so a fixed large length is used in practice ([C]). Profile docs say chunked content is unchunked for processing and chunk extensions are lost (see 1.6) — so `HTTP::payload` is expected to show de-chunked data, and `aws-chunked` framing (which is a *content* encoding inside the body, not Transfer-Encoding) is expected to remain visible: **inference, UNVERIFIED**. | [C] https://community.f5.com/discussions/technicalforum/reading-chunked-data-in-irule/325270 |
| Incremental collect/release loops over a large body (sliding window): a clouddocs codeshare "Log large HTTP payloads in chunks" exists, indicating the pattern is used; not opened; behaviour and throughput cost UNVERIFIED. | [S] https://clouddocs.f5.com/api/irules/Log-large-HTTP-payloads-in-chunks-locally-and-remotely.html |
| Bug 1135261: `HTTP::collect` + `HTTP::payload` + `HTTP::respond` on chunked requests with multiple requests per connection misbehaves; "does not affect versions 15.0.0 and later". | [S] https://cdn.f5.com/product/bugtracker/ID1135261.html |
| **Request trailers:** profile docs for `rechunk` say the system "re-adds the chunk trailer headers"; no iRule access to trailers is documented. Whether client trailers (e.g. `x-amz-trailer` checksums / trailing signature) are forwarded intact under `sustain`, and whether an iRule can read them: **UNVERIFIED**. | [P] https://docs.f5.com/cli/tmsh-reference/17.0.0/modules/ltm/ltm_profile_http/ |

### 1.5 Respond / retry / disable

| Command | Facts | Source |
|---|---|---|
| `HTTP::respond <status> [-version 1.0\|1.1\|auto] [content <body>] [noserver] [<hdr> <val>]+` | Arbitrary status, body and headers (so an S3-style XML error body with `Content-Type: application/xml`, `x-amz-request-id` etc. is expressible). BIG-IP inserts its own Content-Length; `noserver` suppresses `Server: BigIP`; default response version is HTTP/1.0 unless `-version` given (11.2.0+, `auto` 11.4.0+); `-reset` (11.5+). One response per request; sent when the current event completes. Valid in HTTP_REQUEST, HTTP_REQUEST_DATA, HTTP_REQUEST_SEND, HTTP_RESPONSE, HTTP_RESPONSE_DATA, etc. No size limit documented (bounded by Tcl variable size: inference). | [P] https://clouddocs.f5.com/api/irules/HTTP__respond.html |
| HTTP/3 | Bug 2130729: `HTTP::respond` with content on an HTTP/3 virtual server does not send the content (affected versions not captured). | [S] https://cdn.f5.com/product/bugtracker/ID2130729.html |
| `HTTP::retry [-reset] <request>` | Valid in HTTP_RESPONSE / HTTP_RESPONSE_DATA; request string must be complete; a body must have been collected with `HTTP::collect` first (→ impractical for large objects). | [P] https://clouddocs.f5.com/api/irules/HTTP__retry.html |
| `HTTP::disable [discard]` | Switches HTTP filter to pass-through for the life of the TCP connection (or until `HTTP::enable`); further HTTP commands error. | [P] https://clouddocs.f5.com/api/irules/HTTP__disable.html |
| `HTTP::passthrough_reason` (11.5.0+) | Reasons: Unknown, iRule, Connect, Web Sockets, Oversize Client Headers, Excess Client Headers, Oversize Server Headers, Excess Server Headers, Unknown Method, Pipelined Data. | [P] https://clouddocs.f5.com/api/irules/HTTP__passthrough_reason.html |

### 1.6 HTTP profile enforcement and chunking (tmsh reference 17.0.0; same option set listed for 15/16)

| Setting | Default | Behaviour | Source |
|---|---|---|---|
| `max-header-size` | 32768 | Max total header size | [P] https://docs.f5.com/cli/tmsh-reference/17.0.0/modules/ltm/ltm_profile_http/ |
| `max-header-count` | 64 | Exceeding → connection dropped | [P] same |
| `oversize-client-headers` / `excess-client-headers` | disabled | disabled = **reject connection**; enabled = **pass-through** (HTTP filter stops parsing → iRule/ASM inspection is bypassed for that connection) | [P] same |
| `unknown-method` | allow | allow / reject / pass-through; `known-methods` list is configurable | [P] same |
| `pipeline` | allow | allow / reject / pass-through | [P] same |
| `rfc-compliance` (enforcement) | disabled | "ignores rfc non-compliance" when disabled | [P] same |
| `truncated-redirects` | disabled | silently drops invalid HTTP | [P] same |
| `max-requests` | 0 (unlimited) | per-connection request cap | [P] same |
| `request-chunking` | **sustain** | options: `rechunk \| sustain` | [P] same |
| `response-chunking` | **sustain** | options: `rechunk \| sustain \| unchunk` | [P] same |
| Chunking semantics | — | sustain: "Preserve request or response chunking unless there is a command to modify the body. If … chunked: unchunk the HTTP content, process the data, re-add chunking headers on egress. **Chunk extensions will be lost.**" rechunk: always chunked on egress; chunk extensions lost. | [P] same |
| v15 change | — | 15.0 replaced the older `preserve` / `selective` options with `sustain` (keeping unchunk/rechunk). | [S] https://cdn.f5.com/product/bugtracker/ID899097.html , [P] https://techdocs.f5.com/en-us/bigip-15-1-0/big-ip-local-traffic-management-profiles-reference/services-profiles.html (listed, not re-read) |
| Bug 2298069 | — | TMM may crash on too-large `max-header-size` settings | [S] https://cdn.f5.com/product/bugtracker/ID2298069.html |

Fact-derived note: S3 clients that use Transfer-Encoding chunk extensions are not standard (aws-chunked puts `;chunk-signature=` inside the *body*), so "chunk extensions lost" concerns HTTP TE framing only.

### 1.7 HTTP/2 and HTTP/3

| Fact | Source |
|---|---|
| HTTP/2 full proxy (h2 on both sides) requires the virtual server's **HTTP MRF Router** option. | [C] https://community.f5.com/kb/communityarticles/the-state-of-http2-with-f5-ltm/344157 |
| With HTTP/2 + MRF: `HTTP_REQUEST_SEND` does not fire; OneConnect, hash/SSL-session persistence and connection mirroring unsupported; APM profile cannot be attached (K03243344); WebSocket and HTML profiles cannot be attached; "TLS 1.3 only" fails (Bug 1341093); Bug 1196505 = RST "mrhttp_proxy bad transition" when ASM is used (listed as known issue in 17.5.1.3); `ASM::unblock` errors. Author (community, Nov 2025–Mar 2026) does not recommend the full-proxy setup. | [C] same |
| Pre-14.1 with an HTTP/2 profile, Tcl variables set before `HTTP_REQUEST` were not carried to later events. | [P] https://clouddocs.f5.com/api/irules/HTTP2.html |
| `HTTP_REQUEST` semantics per h2 stream, and how `:authority`/Host are exposed to `HTTP::host`/`HTTP::header Host`: **UNVERIFIED** (only `HTTP2::header` "queries or modifies HTTP/2 pseudo-headers" is documented). | [P] HTTP2.html |
| K34767034 "slow upload/POST performance with the HTTP/2 profile" exists (not opened). | [S] cited in state-of-http2 article |
| HTTP/3: client-side only; experimental from 15.1.0.1, supported from 16.1.0; needs HTTP/3 + QUIC profiles and HTTP MRF Router; no server-side HTTP/3 (K60235402, not opened). WAF/Bot/L7 DoS for HTTP/3 client-side arrive in 21.1. | [S] forum quoting K60235402; [P] 21.1 new-features page |

---

## 2. Crypto and general iRule facilities

### 2.1 Hash / HMAC / signature commands

| Command | Exact syntax / algorithms | Version | Source |
|---|---|---|---|
| `CRYPTO::sign` | `CRYPTO::sign [-alg <>] [-ctx <> [-final]] [-key[hex] <>] [<data>]`; `-alg` ∈ hmac-md5, hmac-ripemd160, hmac-sha1, hmac-sha224, **hmac-sha256**, hmac-sha384, hmac-sha512 (lower-case; "the iRule will fail for anything not in the list"). `-key` = binary key, `-keyhex` = hex key. Result is **binary**. | LTM 11.1.0 | [P] https://clouddocs.f5.com/api/irules/CRYPTO__sign.html |
| `CRYPTO::verify` | `CRYPTO::verify [-alg <>] [-ctx <> [-final]] [-key[hex] <>] [-signature <>] [<data>]`; **same HMAC-only list**. No RSA, DSA or **ECDSA** → SigV4A (ECDSA P-256) verification is **not available** in native iRule crypto per the docs. | 11.1.0 | [P] https://clouddocs.f5.com/api/irules/CRYPTO__verify.html |
| `CRYPTO::hash` | `CRYPTO::hash [-alg <>] [-ctx <> [-final]] [<data>]`; md5, ripemd160, sha1, sha224, **sha256**, sha384, sha512. Output format not stated (example base64-encodes it → binary). `-ctx/-final` incremental semantics not explained → streaming-hash usability UNVERIFIED. | 11.1.0 | [P] https://clouddocs.f5.com/api/irules/CRYPTO__hash.html |
| `sha256 <string>` | SHA-256 digest; empty string on error; output format (binary) implied by `binary scan` example. | 9.4.0 | [P] https://clouddocs.f5.com/api/irules/sha256.html |
| `CRYPTO::keygen` | `-alg random \| pbkdf2-md5 \| rsa`, `-len`, `-passphrase`, `-salt/-salthex`, `-rounds`. No HKDF/ECDSA. | 11.1.0 | [P] https://clouddocs.f5.com/api/irules/CRYPTO__keygen.html |
| `AES::key`, `AES::encrypt/decrypt` | `AES::key <128\|192\|256>`; key generated in RULE_INIT differs per TMM and after failover unless a fixed formatted key string is used. | 9.0.0 | [P] https://clouddocs.f5.com/api/irules/AES__key.html |
| `b64encode`/`b64decode`, `binary scan/format` (hex via `H*`) | Standard, used in F5's own examples (e.g. `binary scan` in sha256 page, `b64encode` in CRYPTO::hash page). Individual pages not re-read. | — | [P] pages above |

SigV4 needs per request: 1 SHA-256 (canonical request) + 4 chained HMAC-SHA256 (signing-key derivation) + 1 HMAC-SHA256 (signature) (+ payload hash if not `UNSIGNED-PAYLOAD`). All primitives exist natively since 11.1.0. **Documented CPU cost / benchmark for CRYPTO::sign in iRules: none found → UNVERIFIED.** No F5-published SigV4-verifying iRule was found; F5's own EAV monitor script for S3 signs with SigV4 in **bash**, not iRules ([C] https://community.f5.com/t/how-i-did-it-again-high-performance-s3-load-balancing-with-f5-big-ip/76754). Community thread notes the common pitfall that `CRYPTO::sign` returns a binary blob that must be encoded before comparison ([S] https://community.f5.com/t/hmac-authentication-using-f5/34630).

### 2.2 Secret and configuration storage

| Mechanism | Facts | Source |
|---|---|---|
| Data groups (`class`) | `class match/search/lookup/element/names/get/size/exists/type/startsearch/nextelement…`; operators equals / starts_with / ends_with / contains; work for internal (bigip.conf) and external (file) groups; name/value pairs since 10.1; "class search and class match are far more efficient" than `class get`. Hashing/complexity not documented. | [P] https://clouddocs.f5.com/api/irules/class.html |
| Data-group size | No fixed cap; "limited by system resources"; forum figures range from ~100k (≤11.3) to >10M entries for external groups with ≥8 GB RAM. | [S] forum posts e.g. https://community.f5.com/discussions/technicalforum/maximum-entries-in-data-group/93373 |
| Encrypted data groups | No such feature found in F5 docs → **UNVERIFIED / assume plaintext in config and UCS**. (AS3 `Data_Group` schema has no encryption option.) | [P] https://clouddocs.f5.com/products/extensions/f5-appsvcs-extension/latest/refguide/schemaref/Data_Group.schema.json.html |
| AS3 `Data_Group` | `storageType` internal (default) / external; `keyDataType` integer / ip / string. iRule and iFile AS3 classes: not checked on that page → UNVERIFIED here. | [P] same |
| `table` (session DB) | See 2.4. Values are in TMM memory, mirrored to peer by default. | [P] table page |
| iRules LX | `ILX::init`, `ILX::call`, `ILX::notify`. `ILX::call <handle> [-timeout ms] <method> [args]` — **default timeout 3000 ms**; returns Tcl list/string; valid in any event; introduced 12.0 (generally licensed 12.1). | [P] https://clouddocs.f5.com/api/irules/ILX.html , https://clouddocs.f5.com/api/irules/ILX__call.html |
| iRules LX Node.js runtime | **21.1 removes Node.js v0.12; workspaces must move to Node.js v6** ("interim step until the platform adopts Rocky Linux"); node-inspector debugger no longer supported. Node 6 is the newest runtime mentioned by F5 for iRules LX → modern npm crypto/XML libraries may not run; exact Node versions per TMOS release: UNVERIFIED. | [P] https://techdocs.f5.com/en-us/bigip-21-0-0/big-ip-release-notes/big-ip-new-features.html , 21.1 page |
| iRules LX performance | No F5-published throughput/latency numbers found; one community micro-test only. Bug 927589 "ILX::call command response get truncated" exists (details not read). ILX streaming-plugin limits: UNVERIFIED. | [S] https://cdn.f5.com/product/bugtracker/ID927589.html |
| iFiles, sideband (`connect`/`send`/`recv`), `PROCS`/`call`, `after`, iStats | Exist in the iRules reference; **not re-read this session → details UNVERIFIED**. | https://clouddocs.f5.com/api/irules/Commands.html |
| `static::` variables | CMP-compatible shared static values (10.0+), set in RULE_INIT; global variables demote the virtual server from CMP (validator catches `global` since v10). | [P] https://clouddocs.f5.com/api/irules/CMPCompatibility.html |

### 2.3 Tcl runtime

| Fact | Source |
|---|---|
| iRules use an F5-customised Tcl based on **8.4.6** (K6091, cited). Consequence: Tcl 8.5+ features (`dict`, `{*}`, `lassign`, `in` operator …) cannot be assumed — availability of each in iRules: UNVERIFIED individually. | [S]/[C] https://community.f5.com/t/irules-concepts-tcl-the-how-and-why/63836 |
| "A subset of Tcl commands are disabled"; lists in K36322151 (12.x–14.x), K15909 (11.x), K6319 (9–10) — not opened. Forum: I/O commands, `exec`, `open`, `package`, `namespace` disabled. | [P] https://clouddocs.f5.com/api/irules/DisabledTclCommands.html ; [S] forums |
| iRule size limit 65,520 characters (K9204, cited by forum; one reply says "11.6 and older") → current limit UNVERIFIED. | [S] https://community.f5.com/discussions/technicalforum/irule-size-limitation/242281 |
| Max Tcl variable 32 MB (v11+). | [P] tmsh HTTP::collect ref |
| Binary vs UTF-8: `HTTP::payload replace` treats the argument as a byte array; UTF-8 strings need explicit conversion. General byte-vs-char pitfalls of `string length` etc. on payloads: UNVERIFIED (not found in a primary source). | [P] HTTP__payload.html |
| `clock seconds` gives Unix time in seconds (sufficient for SigV4 ±15 min skew and presigned expiry); `clock clicks -milliseconds` is a relative counter, not epoch. The clouddocs `clock` page did not render. | [S] forum threads https://community.f5.com/discussions/technicalforum/is-microsecond-precision-available-in-an-irule/141666 |
| Performance guidance (regex, logging, loops are costly) — community only. | [S] |

### 2.4 `table` (rate limiting, per-key counters)

| Fact | Source |
|---|---|
| Subcommands: set / add / replace / lookup / incr / append / delete / timeout / lifetime / `keys -subtable <n> [-count]`; per-entry timeout and lifetime; usable in all events except RULE_INIT; introduced 10.1.0, "Enhanced 16.0.0" (`-georedundancy`). | [P] https://clouddocs.f5.com/api/irules/table.html |
| key+data per entry "limited to roughly 64KB". | [P] same |
| "All of the entries in a given subtable are on the same processor"; subtable ops have higher overhead; `keys -count` may over-count above ~350 entries. | [P] same |
| Entries and subtables "are synced to the peer unit by default" (db key `StateMirror.MirrorSessions`); on standby the command is a no-op. | [P] same |
| Counter values stored as strings, arithmetic as 64-bit. Atomicity across commands is not discussed in the doc (`table incr` is a single command; multi-command read-modify-write races are a known pattern issue): UNVERIFIED in primary docs. | [P] same |
| F5 lab/community S3 examples use exactly this for per-source-IP S3 rate limiting (10 requests then rolling 6 s window). Per-access-key limiting is not shown by F5. | [P] https://clouddocs.f5.com/training/community/adc/html/class13/labs/lab2.html |

### 2.5 Logging from iRules

| Fact | Source |
|---|---|
| `HSL::send <handle> <data>` — unformatted; returns 1/0; pool member not selectable; TCP connection count not controllable; ordering not guaranteed; does not work with formatted publishers (splunk/arcsight destinations). No size limit stated. Since 10.1.0. | [P] https://clouddocs.f5.com/api/irules/HSL__send.html |
| Local `log` is rate/size-limited by syslog (≈1 K per message by default per forum). Exact limits: UNVERIFIED. | [S] forum |
| Telemetry Streaming, request-logging profile: not researched in depth. Request-log profile does not log HTTP version with h2 (Bug 1111377). | [C] state-of-http2 article |

---

## 3. XML / JSON parsing outside ASM

| Mechanism | Facts | Source |
|---|---|---|
| Native XML parser in iRule Tcl | **None found** in the iRules reference (no XML namespace with a DOM/SAX API; Tcl `package require` is disabled so tDOM etc. cannot be loaded). XML profile / `XML_CONTENT_BASED_ROUTING` with XPath: exists historically but **not verified this session** (limits, availability in 17.x) → UNVERIFIED. | [P] https://clouddocs.f5.com/api/irules/DisabledTclCommands.html (disabled-commands statement); otherwise absence of evidence |
| Native JSON | **21.0.0 only:** `JSON::array, create, get, object, parse, render, root, set, type`; events `JSON_REQUEST, JSON_REQUEST_ERROR, JSON_REQUEST_MISSING, JSON_RESPONSE, JSON_RESPONSE_ERROR, JSON_RESPONSE_MISSING`. Requires a JSON profile for automatic body parsing ("JSON cache"); lazy parsing — errors may surface as Tcl errors on access rather than `JSON_REQUEST_ERROR`. Bug 2222141: parser accepts some RFC 8259-invalid JSON (21.0.0.1). Size limits not documented. (AS3 `JSON_Profile` shows `maximumBytes` 65536 / `maximumEntries` 2048 defaults — seen in snippet only.) | [P] https://clouddocs.f5.com/api/irules/BIGIP_LTM_v21_0_0.html , https://clouddocs.f5.com/api/irules/JSON.html ; [S] https://cdn.f5.com/product/bugtracker/ID2222141.html |
| iRules LX | Node.js can run XML/JSON parsers, but the body must first be collected in Tcl (≤32 MB variable) and passed over `ILX::call` (3 s default timeout); runtime is Node 6 on 21.1. | [P] ILX pages, release notes |
| Stream profile | Not researched → UNVERIFIED. | — |
| ASM | See section 4 (XML/JSON content profiles). | — |

Relevance: S3 request bodies that need parsing are XML (CompleteMultipartUpload, DeleteObjects, PutBucket* configs), so the 21.0 JSON commands do not help; XML validation on TMOS ≤17.5 realistically means ASM XML profiles or iRules LX.

---

## 4. Advanced WAF / ASM

### 4.1 XML content profile — defense configuration (identical values reported for 11.5 … 21.1 manuals; table read from 17.5)

| Setting | High (default level) | Medium | Low |
|---|---|---|---|
| Allow DTDs | Disabled | Enabled | Enabled |
| Allow External References | Disabled | Disabled | Enabled |
| Tolerate Leading White Space | Disabled | Disabled | Enabled |
| Tolerate Close Tag Shorthand | Disabled | Disabled | Enabled |
| Tolerate Numeric Names | Disabled | Disabled | Enabled |
| Allow Processing Instructions | Enabled | Enabled | Enabled |
| Allow CDATA | Disabled | Enabled | Enabled |
| Maximum Document Size (bytes) | 1,024,000 | 10,240,000 | Any |
| Maximum Elements | 65,536 | 512,000 | Any |
| Maximum Name Length | 256 | 1024 | Any |
| Maximum Attribute Value Length | 1024 | 4096 | Any |
| Maximum Document Depth | 32 | 128 | Any |
| Maximum Children Per Element | 1024 | 4096 | Any |
| Maximum Attributes Per Element | 16 | 64 | Any |
| Maximum NS Declarations | 64 | 256 | Any |
| Maximum Namespace Length | 256 | 1024 | Any |

Source: [P] https://techdocs.f5.com/en-us/bigip-17-5-0/big-ip-asm-implementations/fine-tuning-advanced-xml-security-policy-settings.html . The manual refers to "the default defense level of High". XSD/WSDL validation files are supported by XML profiles (WSDL statements on the same page; declarative schema has `xml-validation-files`) — detailed XSD feature coverage (e.g. XSD 1.0 only, size limits): UNVERIFIED. Note: a DeleteObjects body with 1000 keys ≈ >1024 children of `<Delete>` → exceeds High default "Maximum Children Per Element" (arithmetical observation).

XML memory: internal parameter `total_xml_memory` (0 = auto, max 1 GiB; RAM-dependent 300 MiB/450 MiB/1 GiB), `additional_xml_memory_in_mb`; K10803 (not opened). [S] https://cdn.f5.com/product/bugtracker/ID928997.html

### 4.2 JSON content profile

Fields: Maximum Total Length Of JSON Data, Maximum Value Length, Maximum Structure Depth, Maximum Array Length, Tolerate JSON Parsing Warnings, Parse Parameters; JSON-schema files can be uploaded (multiple files with `$ref`); profile is bound to a URL via *Header-Based Content Profiles* (header name case-insensitive, value glob case-sensitive) or to a parameter. Numeric defaults are **not given** in the 17.5 manual → UNVERIFIED (third-party script defaults seen: 10485760 / 262144 / 25 / 1000). Declarative ranges: 0–2147483647 or "any".
[P] https://techdocs.f5.com/en-us/bigip-17-5-0/big-ip-asm-implementations/adding-json-support-to-an-existing-security-policy.html , https://clouddocs.f5.com/products/waf-declarative-policy/declarative_policy_v17_1.html

### 4.3 Positive-security modelling primitives (declarative policy schema v17.1)

| Primitive | Facts | S3 relevance |
|---|---|---|
| `urls` | per-URL `method` (or `*`), `wildcardOrder`, `mandatoryBody`, `operationId`, `positionalParameters`, `methodOverrides`, `urlContentProfiles` (`headerName`, `headerValue` glob, `type` ∈ apply-content-signatures, apply-value-and-content-signatures, disallow, do-nothing, form-data, graphql, gwt, json, xml) | Content profile is selected by **header**, not by query sub-resource. Dispatch on `?acl`/`?uploads`/`?delete` must be modelled with parameters, not URLs. |
| `parameters` | `parameterLocation` ∈ any, query, form-data, cookie, path, header; `level` ∈ global, url, flow; `mandatory`; `allowEmptyValue`; `valueType` incl. `ignore`, `json`, `xml`, user-input, static-content…; `checkMaxValueLength`/`maximumLength` | A value-less `?acl` can be expressed as a query parameter with `allowEmptyValue`. Whether ASM distinguishes `?acl` from `?acl=` and whether "exactly one of N sub-resource params" can be enforced: UNVERIFIED (no cross-parameter logic in schema). |
| `methods` | `name`, `actAsMethod` ∈ GET, POST. Custom method names allowed. | S3 uses only standard methods. |
| `filetypes` | `urlLength`, `queryStringLength`, `postDataLength`, `requestLength` with `check*` flags (defaults not shown) | S3 keys have no meaningful "file type". |
| `header-settings.maximumHttpHeaderLength` | 1–65536 or "any" | — |
| `response-pages` | `responsePageType` includes `default`, `xml`, `ajax`…; `responseActionType` ∈ custom, default, erase-cookies, redirect, **soap-fault**; `responseContent` (string) and `responseHeader` (string) are free-form for `custom`. | A custom body and custom headers can be configured (S3-style `<Error>` XML is expressible as static text + support-ID placeholder). **Per-violation dynamic error codes (`AccessDenied` vs `SignatureDoesNotMatch`) and a configurable status code per case: not available in the schema as read → would need `ASM_REQUEST_BLOCKING` iRule.** Status-code configurability: UNVERIFIED. |
| `open-api-files` | `link` only | see 4.6 |

Source: [P] https://clouddocs.f5.com/products/waf-declarative-policy/declarative_policy_v17_1.html

### 4.4 Buffers and large bodies

| Fact | Source |
|---|---|
| Internal parameter `long_request_buffer_size`: default **10,000,000 bytes**; community/vendor docs state maximum **30 MB** (11.x+); change requires ASM restart; applies globally to all policies. | [S] Ansible module doc https://clouddocs.f5.com/products/orchestration/ansible/devel/modules/bigip_asm_advanced_settings_module.html ; forum posts citing K7935/K8292 |
| `request_buffer_size` ≈ 10 KB default: threshold above which a request counts as a "long request" (concurrency of long requests is separately limited; K01235989). Bug 685743: raising it to ≳50 KB can block long requests without reporting a violation. | [S] https://community.f5.com/t/asm-too-many-concurrent-long-requests/72855 , https://cdn.f5.com/product/bugtracker/ID685743.html |
| Requests larger than the buffer raise **"Request length exceeds defined buffer size"**; if that violation is not set to block, the request passes and the part beyond the buffer is **not inspected** (and antivirus/ICAP can be bypassed). | [S] forum https://community.f5.com/t/asm-restrict-upload-larger-than-long-request-buffer-size/26931 ; OPSWAT KB (third party) |
| `max_filtered_html_length`, `max_raw_request_len`, `max_json_policy_size`: names/defaults **not found → UNVERIFIED**. Advanced settings are readable via REST `/mgmt/tm/asm/advanced-settings`. | [S] forum |
| ASM antivirus (ICAP): configured under Security > Options > Application Security > Integrated Services > Anti-Virus Protection; "Guarantee Enforcement" option; "Virus Detected" violation; applies to HTTP file uploads and SOAP attachments; declarative `antivirus.inspectHttpUploads`. Effective size ceiling = the request buffer (10 MB default, 30 MB max) — older forum posts say 20 MB. ICAP *response* buffer max 250 KB (Bug 785529). F5 techdocs page for AV not opened. | [S] OPSWAT docs (third party), forum, https://cdn.f5.com/product/bugtracker/ID785529.html ; [P] declarative schema |

Hard consequence: ASM is a buffer-then-inspect engine with a ≤30 MB ceiling; it cannot inspect or AV-scan multi-GB S3 object bodies. Whether body buffering can be disabled per URL while headers/params are still enforced ("Request Body Handling: Do Nothing" on a URL) is described in forums only → UNVERIFIED.

### 4.5 ASM iRule integration

| Item | Facts | Source |
|---|---|---|
| Events | `ASM_REQUEST_DONE` (after ASM finished and found all violations), `ASM_REQUEST_VIOLATION`, `ASM_REQUEST_BLOCKING` (lets the iRule modify the reject response before it is sent; 10.1.0), `ASM_RESPONSE_VIOLATION`, `ASM_RESPONSE_LOGIN` | [P] https://clouddocs.f5.com/api/irules/ASM.html , https://clouddocs.f5.com/api/irules/ASM_REQUEST_BLOCKING.html |
| `ASM::raise <violation-name> [<details>]` | "Issues a user-defined violation on the present request"; must be a user-defined (custom) violation created in the policy; action follows that violation's blocking setting; valid in ASM_REQUEST_DONE / ASM_REQUEST_VIOLATION; 11.5.0+. | [P] https://clouddocs.f5.com/api/irules/ASM__raise.html |
| `ASM::payload [[off] len] \| length \| replace` | Read/replace the payload collected by ASM (valid in ASM_REQUEST_BLOCKING, ASM_REQUEST_VIOLATION, ASM_RESPONSE_VIOLATION); Content-Length is **not** auto-updated. In ASM_REQUEST_BLOCKING the reject body can be replaced; header changes need a second event (`HTTP_RESPONSE_RELEASE`) and the doc's own example comments that the direct header approach "really does not work like this". | [P] https://clouddocs.f5.com/api/irules/ASM__payload.html , ASM_REQUEST_BLOCKING page |
| Others | `ASM::violation`, `ASM::violation_data`, `ASM::support_id`, `ASM::severity`, `ASM::status`, `ASM::unblock`, `ASM::disable/enable`, `ASM::policy`, `ASM::client_ip`, `ASM::signature` | [P] ASM.html |
| "Trigger ASM iRule Events" policy setting / Normal vs Compatibility mode | Required to fire ASM events — not confirmed in a primary source this session → UNVERIFIED. | — |
| User-defined violations in declarative JSON | Not present in the v17.1 schema excerpt read (fixed `VIOL_*` list) → UNVERIFIED how they are deployed declaratively. | [P] declarative schema |

### 4.6 API protection, OpenAPI, other modules

| Item | Facts | Source |
|---|---|---|
| OpenAPI import | Advanced WAF builds an API Security policy from OpenAPI 2.0/3.0; **3.1 support added in 21.1**. Import creates allowed URLs/methods/parameters/JSON profiles. Bug 1622005: extremely large OpenAPI files cannot be applied. Community reports: `$ref`'d query parameters not created; JSON-profile defense defaults not inherited on import. | [P] 21.1 new features; [S] https://cdn.f5.com/product/bugtracker/ID1622005.html ; forums |
| Can S3 be described via OpenAPI for import? | OpenAPI identifies an operation by **path + method** only; S3 discriminates operations by query sub-resource (`?acl`, `?uploads`, `?uploadId=`) and headers (`x-amz-copy-source`) on the same path+method, and uses wildcard paths `/{bucket}/{key+}` where key contains `/`. F5 has published no S3 OpenAPI/WAF template (none found). Net: only a coarse model is importable — **inference; UNVERIFIED by test**. | — |
| F5 S3-specific WAF content | None found (no S3 attack signatures set, no S3 policy template). F5 marketing claims BIG-IP v21 can "detect and block S3 protocol attacks such as injections, privilege escalation, bucket takeover … credential or pre-signed URL reuse" without naming a feature. | [P] https://www.f5.com/company/blog/secure-s3-ai-data-ingestion-and-delivery-with-big-ip-version-21 |
| Data Guard on responses | Used by F5 in the StorageGRID article (alert-only demo) to scan S3 response content; article notes Data Guard is more efficient than iRules for payload scanning. Subject to ASM response buffering limits (values UNVERIFIED). | [C] https://community.f5.com/kb/technicalarticles/s3-traffic-optimization-with-f5-big-ip--netapp-storagegrid/343396 |
| Bot defense | With HTTP/2 full proxy, lower-case h2 headers trigger "Invalid HTTP Headers Presence or Order" (K58581034). Browser-oriented JS challenges are not answerable by SDK clients (general property; S3-specific F5 statement not found). | [C] state-of-http2 article |
| Behavioural DoS, brute force | Exist in Advanced WAF; S3-specific applicability (e.g. brute-force keyed on access-key ID) not documented → UNVERIFIED. | [S] datasheet snippets |
| Logging | 21.1 adds "extended" Splunk key-value format (existing renamed "Basic"). Remote logging field list not re-read → UNVERIFIED. | [P] 21.1 new features |
| Licensing | ASM reached end-of-sale (partner doc: 2021-04-01); Advanced WAF is the successor and includes API Protection, L7 behavioural DoS, proactive bot defense (community/partner sources). Exact SKU-to-feature matrix: UNVERIFIED. | [S] https://www.f5.com/company/blog/web-app-security-migrating-to-f5-advanced-waf |
| ASM + HTTP/2 full proxy | Bug 1196505 (RSTs), gRPC cannot be secured, WebSocket profile conflict. | [C] state-of-http2 article |
| Policy size / performance impact | No F5 numbers found → UNVERIFIED. | — |

---

## 5. Other TMOS features

| Feature | Facts | Source |
|---|---|---|
| LTM policies | Data-driven rules engine in TMM, evaluated **before** iRules for the same event; can match HTTP method/URI/path/query/headers and forward/redirect/modify; limited Tcl expressions (no side-effect or delaying calls). No crypto, no state, no body access (community description; primary operand list not read). F5's S3 lab uses an LTM policy "HTTP URI path starts with /bucket" for bucket-based pool selection. | [S] https://community.f5.com/t/ltm-policy/64123 ; [P] https://clouddocs.f5.com/training/community/adc/html/class13/labs/lab2.html |
| request-adapt / response-adapt + ICAP | Standard VS forwards to an **internal virtual server** with an ICAP profile and ICAP pool. Request Adapt `preview-size` default **1024** bytes (0 = no buffering); ICAP profile Preview Length default 0; `timeout`; `service-down-action` ∈ ignore (send unmodified), drop, reset. Whether the full body is streamed to ICAP without size limit, and throughput for multi-GB objects: **not stated → UNVERIFIED** (unlike ASM AV, no buffer ceiling is documented). `ADAPT::` iRule commands exist. | [P] https://techdocs.f5.com/en-us/bigip-15-0-0/big-ip-local-traffic-manager-implementations/configuring-content-adaptation-for-http-requests.html ; [S] https://clouddocs.f5.com/api/icontrol-rest/APIRef_tm_ltm_profile_request-adapt.html |
| OneConnect | Used in F5's StorageGRID article to reduce server-side TCP sessions; not supported with HTTP/2 full proxy. Interaction with signed requests: none documented (SigV4 is per-request, not per-connection — general property). | [C] StorageGRID article; state-of-http2 article |
| S3 transport profiles (21.x) | `s3-tcp`, `s3-default-clientssl`. | [C] https://community.f5.com/t/how-i-did-it-again-high-performance-s3-load-balancing-with-f5-big-ip/76754 |
| TLS / mTLS / C3D / PQC | mTLS and C3D exist; 21.1 enhances C3D (`SSL::c3d cert_start_date`, forged-cert caching) and adds X25519 QAT offload and hybrid ML-KEM key exchange. | [P] 21.1 new features |
| Bandwidth control / rate shaping | Static and dynamic BWC (`BWC::policy attach` in CLIENT_ACCEPTED); dynamic BWC "user" = source IP:port unless APM identifies users. Connection limits and connection-rate limits per virtual server. | [C] StorageGRID article |
| Health monitoring for S3 | HTTP HEAD monitors; EAV external monitor doing SigV4-signed PUT/GET/DELETE (bash); MinIO write-quorum HTTP monitor. | [C] articles; [P] https://f5.com/resources/deployment-guides/f5-big-ip-ltm-minio-aistor-s3-storage |
| HA / config-sync | `table` data mirrored to peer by default (StateMirror.MirrorSessions); standby `table` is no-op; `AES::key` generated in RULE_INIT differs after failover; connection mirroring unsupported with HTTP/2 MRF. Data groups/iRules are config objects (config-sync). | [P] table.html, AES__key.html; [C] |
| CMP | Global variables demote a VS to a single TMM; `static::` and `table` are CMP-safe; a subtable lives on one TMM. | [P] CMPCompatibility.html, table.html |
| Large-object throughput with iRules touching payload | No F5 figures found. Documented risk only: 32 MB/connection collect "can exhaust TMM memory quickly". → UNVERIFIED, needs benchmarking. | [P] tmsh HTTP::collect ref |
| AFM, MRF generic message LB, per-VS stats, Telemetry Streaming | Not researched → UNVERIFIED. | — |

### 5.1 F5-published S3 material (2025–2026)

| Item | Date | What it does | S3 security depth | URL |
|---|---|---|---|---|
| Blog "BIG-IP v21.0 … S3 workflows" | 2025-11-18 | S3 TCP/TLS profiles, health monitors on canary keys, method allow-lists, optional mTLS, rate limits "by bucket, object type, size, tagging" (no mechanism named) | Claims only | https://www.f5.com/company/blog/secure-s3-ai-data-ingestion-and-delivery-with-big-ip-version-21 |
| DevCentral "High-Performance S3 Load Balancing" | 2025-12-29 | s3-tcp / s3-default-clientssl, EAV monitor with SigV4 in bash; requires v21.x; no iRules | None | https://community.f5.com/t/how-i-did-it-again-high-performance-s3-load-balancing-with-f5-big-ip/76754 |
| DevCentral "S3 Traffic Optimization … NetApp StorageGRID" | 2025-09-15 | Recognises S3 by headers (`x-amz-content-sha256`, `x-amz-date`, User-Agent); pool steering on custom `x-amz-meta-…-qos` header; OneConnect; BWC; AWAF Data Guard on responses. No Authorization parsing | None (no signature validation) | https://community.f5.com/kb/technicalarticles/s3-traffic-optimization-with-f5-big-ip--netapp-storagegrid/343396 |
| F5 deployment guide: BIG-IP LTM + NetApp StorageGRID | n/a | LB + custom HTTP/HTTPS monitors (not opened) | — | https://www.f5.com/resources/deployment-guides/f5-big-ip-ltm-netapp-storagegrid-s3-storage |
| F5 deployment guide: BIG-IP LTM + MinIO AIStor | validated on 21.1 | One VS, round-robin pool, write-quorum HTTP monitor, SNAT automap, WARP validation; no iRules | None | https://f5.com/resources/deployment-guides/f5-big-ip-ltm-minio-aistor-s3-storage |
| DevCentral "Scality RING and F5 BIG-IP" | 2026-02-18 | LB methods, HEAD + EAV monitors, per-client-IP rate-limit iRule (image only), BWC, TLS 1.3/PQC, DNS GSLB, h2 client-side → HTTP/1.1 to RING | Rate limit by source IP only | https://community.f5.com/kb/technicalarticles/scality-ring-and-f5-big-ip-high-performance-s3-object-storage/345321 |
| F5 UDF lab class13 lab2 (MinIO) | n/a ("BIG-IP 21") | `iRule-RateLimit-Cluster1` (per source IP, 10 tx / 6 s); LTM policy routing by `/bucket` path prefix for bucket migration | None | https://clouddocs.f5.com/training/community/adc/html/class13/labs/lab2.html |
| DevCentral "MinIO AIStor and BIG-IP DNS" | n/a | GSLB steering (not opened) | — | https://community.f5.com/t/minio-aistor-and-f5-big-ip-dns-globally-steer-and-replicate-your-s3-object-storage/77112 |
| Blog "Building BIG-IP to speak S3-compatible storage" + f5.com/s3 | 2026-06-18 | Announces S3-native iRule commands/events (early access); vendors named: Dell, MinIO, Scality, NetApp | Pre-signed URL expiry, per-bucket rules, clock-skew/replay protection claimed; not GA-verified | https://www.f5.com/company/blog/building-big-ip-to-speak-s3-native-commands-and-events , https://www.f5.com/s3 |
| Dell ObjectScale-specific guide | — | None found | — | — |

Observation: every published F5 S3 example treats path-style bucket = first path segment and does routing/rate-limiting only; **none verifies SigV4** or parses the Authorization header.

---

## 6. Capability × mechanism × verdict

| # | Capability needed | Mechanism | Verdict | Basis / source |
|---|---|---|---|---|
| 1 | Read request URI as sent (un-normalized) | iRule `HTTP::uri` / `HTTP::path` / `HTTP::query` | Supported (byte-exactness for odd bytes UNVERIFIED) | HTTP__uri.html |
| 2 | Normalized URI for policy matching | iRule `-normalized` (12.1+) | Supported; lossy (decodes, collapses `..`, lower-cases query) | HTTP__uri.html, HTTP__query.html |
| 3 | SigV4-exact URI encoding/decoding | iRule `URI::encode/decode` | Not suitable as-is (lower-case hex, `( ) *` unencoded per doc example; `+`/invalid-% behaviour undocumented) → custom Tcl needed | URI__encode.html, URI__decode.html |
| 4 | Detect value-less sub-resource (`?acl`) | iRule `URI::query` | UNVERIFIED (documented return can't distinguish absent vs empty) → manual split of `HTTP::query` | URI__query.html |
| 5 | Inspect all duplicate headers | iRule `HTTP::header values/names/count/at` | Supported | HTTP__header.html |
| 6 | Header names in original case/order | iRule `HTTP::header names`, `HTTP::request` | UNVERIFIED | HTTP__header.html |
| 7 | Reject oversized/too many headers | HTTP profile (32768 B / 64 default) | Supported; never enable pass-through options | ltm_profile_http |
| 8 | Method allow-list | HTTP profile `known-methods` + `unknown-method reject`; iRule; ASM methods | Supported | ltm_profile_http, declarative schema |
| 9 | HMAC-SHA256 / SHA-256 | iRule `CRYPTO::sign`, `CRYPTO::hash`, `sha256` (11.1+) | Supported | CRYPTO__sign.html |
| 10 | Verify SigV4 header-auth signature (headers only, UNSIGNED-PAYLOAD or trusting `x-amz-content-sha256`) | iRule | Supported with limits: all primitives exist; ~6 hash ops/request; CPU cost UNVERIFIED; no F5 reference implementation | section 2.1 |
| 11 | Verify SigV4 presigned URL (query auth, expiry) | iRule + `clock seconds` | Supported with limits (same as 10) | section 2.1/2.3 |
| 12 | Verify payload hash = `x-amz-content-sha256` | iRule `HTTP::collect` + `sha256` | Supported only up to 32 MB Tcl limit (practically less; TMM memory); incremental hashing via `CRYPTO::hash -ctx` UNVERIFIED | tmsh HTTP::collect ref, CRYPTO__hash.html |
| 13 | Verify SigV4A (ECDSA) | iRule `CRYPTO::verify` | **Not supported** natively (HMAC only). iRules LX (Node 6 crypto): UNVERIFIED | CRYPTO__verify.html |
| 14 | Parse `aws-chunked` framing / verify per-chunk signatures on streaming body | iRule incremental collect | UNVERIFIED — no documented streaming-inspection API; bounded by collect semantics and performance; lab test required | section 1.4 |
| 15 | See HTTP request trailers (`x-amz-trailer`, trailing checksum/signature) | iRule | **No documented command/event** → treat as not supported until proven; pass-through of trailers UNVERIFIED | HTTP.html |
| 16 | Stream 5 TB upload without buffering | LTM HTTP profile without collect | Supported as plain proxying (F5 S3 guides); any body inspection breaks this | section 5.1 |
| 17 | Validate small XML body against limits/schema | ASM XML profile (defense attrs, XSD/WSDL) | Supported with limits (doc ≤ ~1 MB at High / 10 MB Medium; request buffer 10 MB default, 30 MB max) | techdocs XML page, section 4.4 |
| 18 | Parse XML in iRule | iRule Tcl | Not supported natively (string/regex only) | section 3 |
| 19 | Parse XML in iRules LX | Node.js | Supported with limits (collect ≤32 MB, RPC 3 s default, Node 6) ; performance UNVERIFIED | ILX pages |
| 20 | Parse JSON natively | iRule `JSON::*` | Only 21.0+; not 15.1–17.5 | BIGIP_LTM_v21_0_0.html |
| 21 | Model S3 operation dispatch (query sub-resources) in positive security | ASM URLs + parameters | Supported with limits: params with `allowEmptyValue`, per-URL method; no cross-parameter logic; content profile keyed on header not query | declarative schema |
| 22 | Import S3 API from OpenAPI | Advanced WAF | Coarse only (path+method granularity); UNVERIFIED by test; no F5 S3 spec | section 4.6 |
| 23 | Respond with S3-style XML error + headers | iRule `HTTP::respond` | Supported (default HTTP/1.0 unless `-version`; HTTP/3 bug 2130729) | HTTP__respond.html |
| 24 | S3-style XML error from ASM block | ASM custom response page / `ASM_REQUEST_BLOCKING` + `ASM::payload replace` | Supported with limits (static body per page type; dynamic body via iRule; headers awkward; Content-Length manual) | declarative schema, ASM pages |
| 25 | Raise custom violation from iRule into ASM logging/blocking | `ASM::raise` (11.5+) | Supported | ASM__raise.html |
| 26 | Per-source-IP rate limit | iRule `table` | Supported (F5 examples) | lab2 |
| 27 | Per-access-key / per-bucket rate limit | iRule `table` keyed on parsed credential | Supported with limits (key+value ≤ ~64 KB; subtable on one TMM; mirrored state; approximate `keys -count`) | table.html |
| 28 | Lookup of access-key → secret | Data group (`class match`) | Supported; **secrets stored in clear config** (no encrypted data group found) | class.html |
| 29 | External secret-store lookup | Sideband / iRules LX | UNVERIFIED this session | — |
| 30 | AV/ICAP scan of object data (small) | ASM antivirus | Supported up to request buffer (10 MB default / 30 MB max); larger = blocked or unscanned | section 4.4 |
| 31 | AV/ICAP scan of large objects | LTM request-adapt + ICAP | UNVERIFIED size/streaming behaviour (preview 1024 B default; no ceiling documented) | techdocs content adaptation |
| 32 | Response inspection (Data Guard) | ASM | Supported with buffer limits (values UNVERIFIED) | StorageGRID article |
| 33 | Per-request structured logging to SIEM | iRule `HSL::send`; ASM logging profile | Supported (unordered, unformatted publishers only for HSL::send) | HSL__send.html |
| 34 | HTTP/2 to clients with full inspection | http2 profile (+MRF for full proxy) | Supported with significant limits (no HTTP_REQUEST_SEND, no OneConnect, ASM bugs) | state-of-http2 article |
| 35 | HTTP/3 | client-side only (16.1+) | Supported with limits; WAF on h3 only 21.1 | section 1.7 |
| 36 | Native S3 parsing (`S3::bucket/object/action`) | iRule S3 namespace | Announced / early access; not verified GA in any TMOS release as of 2026-12-09 | f5.com/s3 |
| 37 | Bucket-based routing | LTM policy / iRule on path prefix or Host | Supported (path-style shown by F5; virtual-host style via Host) | lab2 |
| 38 | Time-skew check | `clock seconds` | Supported (1 s resolution) | section 2.3 [S] |

---

## 7. Platform constraints that shape requirements

1. **Body inspection is bounded, not streaming.** iRule payload access is via `HTTP::collect` into a Tcl variable (hard max 32 MB on v11+, F5 warns about TMM memory); ASM buffers at most 10 MB by default / 30 MB max. Any requirement implying full-body validation (payload SHA-256, AV, content inspection) of multi-GB/TB objects is infeasible inline with these mechanisms; LTM ICAP request-adapt is the only candidate and its large-body behaviour is UNVERIFIED.
2. **Streaming SigV4 (`STREAMING-AWS4-HMAC-SHA256-PAYLOAD`, per-chunk signatures, trailing checksums) has no documented platform support.** No trailer API; incremental-hash semantics undocumented. Requirements must distinguish "verify seed/header signature" (feasible) from "verify chunk signatures / trailers" (UNVERIFIED → assume infeasible until lab-proven).
3. **SigV4 (HMAC) is computable; SigV4A (ECDSA) is not** with native iRule crypto (`CRYPTO::verify` is HMAC-only).
4. **Canonicalisation must be hand-built in Tcl 8.4.** `-normalized` and `URI::encode/decode` do not match AWS canonical rules; value-less query params, duplicate params, `+` and invalid escapes are undocumented in F5 helpers.
5. **Secrets at rest:** verifying signatures requires the plaintext secret key on the BIG-IP (data group / table / external lookup). No encrypted data-group facility was found; AS3 Data_Group has no encryption option.
6. **Never rely on HTTP-profile pass-through modes.** `oversize-client-headers`, `excess-client-headers`, `unknown-method pass-through`, `pipeline pass-through`, `HTTP::disable` all turn the connection into an uninspected tunnel. Defaults (reject) are the safe ones; defaults 32768 B / 64 headers bound S3 metadata-heavy requests (`x-amz-meta-*`).
7. **Chunked transfer handling rewrites framing** (default `sustain`; chunk extensions lost; framing may be re-generated). Only `rechunk | sustain` exist for requests in 15+.
8. **Expect: 100-continue interacts badly with collection** — S3 SDKs send it on PUT; an iRule that collects must emit the 100 itself or stall. Exact behaviour per version needs a lab test.
9. **HTTP/2 full proxy is constrained** (MRF required, `HTTP_REQUEST_SEND` absent, OneConnect unsupported, ASM bug 1196505, per-stream variable copies). HTTP/3 is client-side only. A requirement for h2/h3 on the S3 endpoint carries platform risk; HTTP/1.1 is the well-trodden path.
10. **No XML parser in iRule Tcl; native JSON only in 21.0+.** XML body validation on 15.1–17.5 means ASM XML profiles (size/element limits; default High caps 1,024 children per element and ~1 MB documents) or iRules LX (Node 6, RPC with 3 s default timeout, body must be collected first).
11. **ASM positive security can only coarsely model S3:** URL+method+parameter allow-lists exist, but there is no cross-parameter/operation logic and content profiles are selected by header, not query sub-resource. Fine-grained S3 operation classification will need iRule logic (optionally feeding ASM via `ASM::raise`).
12. **ASM block responses are static by default;** S3-conformant per-error XML (`<Code>`, `<RequestId>`) needs `HTTP::respond` or `ASM_REQUEST_BLOCKING` iRule work; header manipulation there is awkward and Content-Length is manual.
13. **State is per-device/per-TMM with caveats:** `table` entries ≤ ~64 KB, subtables pinned to one TMM, mirrored to peer (standby no-op), approximate counts; global variables demote CMP. Rate limits are per BIG-IP HA pair, not global across sites.
14. **iRule engineering limits:** Tcl 8.4.6 dialect, disabled commands (no packages/IO), reported 65,520-character iRule size limit (current-version status UNVERIFIED), no published CPU cost model for crypto → performance requirements need benchmarking on the target platform.
15. **Roadmap volatility:** BIG-IP Next is discontinued; TMOS 21.x is the forward line and F5 has announced S3-native iRules (`S3::bucket/object/action`, presigned-URL expiry, replay/clock-skew protections) in early access with no stated version. Requirements targeting 15.1–17.5 cannot assume any of it; a requirement set that could later map onto the native S3 commands would reduce custom-parser risk.
16. **F5 has published no S3 signature-validating or S3-WAF reference;** all F5 S3 material is load-balancing, health monitoring, routing by bucket path prefix, and per-source-IP rate limiting. An "S3 firewall" on TMOS ≤17.5 is custom work without vendor-validated patterns.

## 8. Open questions (need K-article read on my.f5.com or lab test)

- K6578 / current docs: exact `HTTP::collect` limits on 15.1–17.5 and any db key governing them.
- Request trailers and `aws-chunked` bodies through the HTTP profile (`sustain`): forwarded intact? visible to iRules?
- `Expect: 100-continue` + `HTTP::collect` behaviour on 15.1–17.5.
- `HTTP::uri` byte-exactness; `HTTP::header names` case/order; `HTTP::method` for unknown methods; `:authority` vs `HTTP::host` on h2.
- `CRYPTO::hash -ctx` incremental semantics; CPU cost of 6 SHA-256/HMAC ops per request at target RPS.
- iRules LX: Node.js version per TMOS release, payload size limits, throughput.
- LTM request-adapt/ICAP behaviour for multi-GB bodies.
- ASM: K8292/K7935/K10803/K01235989 exact parameter names and defaults; per-URL disabling of body buffering; JSON profile defaults; custom response status code; user-defined violations in declarative policies; "Trigger ASM iRule Events" modes.
- K9204 (iRule size limit) and K36322151 (disabled Tcl commands) for 15.x–17.x.
- K000152956 details; release vehicle and semantics of S3-native iRules (does it verify signatures or only parse?).
- Not researched: iFiles, sideband, `after`, procs/`call`, iStats, stream profile, XML_CONTENT_BASED_ROUTING, AFM, Telemetry Streaming, AS3 iRule/iFile classes.
