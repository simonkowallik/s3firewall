# T5 — upload/download wire formats and real client behaviour (lab verification)

Date: 2026-12-09. Raw data: `results/t5.jsonl` (part 1 = per client/backend/mode/operation wire facts, part 2 = payload-mode tests, X* = extra findings).
Code: `t5_proxy.py` (logging reverse proxy), `t5_part1.py` + `t5clients/` (client drivers), `t5_analyze1.py`, `t5_part2.py` (raw tests, CRC64-NVME, SigV4 chunk/trailer signing).
Proxy logs (request line, all headers verbatim, first 300 raw body bytes, interim 1xx, final status): `t5logs/<client>-<backend>-<mode>.jsonl`, client output `*.out`.
All traffic is plain HTTP to 127.0.0.1; clients used endpoint `http://localhost:<proxy-port>`; AWS config files were isolated
(note: the host's `~/.aws/config` sets `payload_signing_enabled=false`, which makes boto3 send `UNSIGNED-PAYLOAD`; not used in the runs).

## Client versions

| Client | Version (from User-Agent / package) |
|---|---|
| boto3 | 1.44.21 / botocore 1.44.21 |
| AWS CLI v1 | 1.46.3 (botocore 1.43.62) |
| AWS CLI v2 | 2.43.5, awscrt 0.38.1; `s3 cp` used CRTS3NativeClient/1.5.1 |
| s3cmd | 2.4.0 (sends **no User-Agent** header) |
| rclone | v1.76.0 (aws-sdk-go-v2), providers Minio / Ceph |
| s5cmd | v2.3.0 (aws-sdk-go v1.44.298) |
| minio-go | v7.4.1 (own Go program; `mc` download returned 410 Gone) |
| aws-sdk-go-v2 | service/s3 v1.117.2, feature/s3/manager v1.23.36 |
| AWS JS SDK v3 | @aws-sdk/client-s3 3.1187.0 (UA reports 3.1186.0), lib-storage `Upload` |
| AWS Java SDK v2 | 2.40.10 (sync Apache client; async multipart client for the 20 MiB upload) |

## Part 1 — what real clients send (plain HTTP, MinIO and Ceph RGW; wire behaviour was identical on both backends)

Modes: `def` = default config, `req` = `WHEN_REQUIRED` (request + response). For minio-go the second mode is `TrailingHeaders:true`; for rclone it is `use_data_integrity_protections=true`.
Columns are for PutObject (1 KiB file) / UploadPart (20 MiB file). "sha" = `x-amz-content-sha256`. Content-Length was present on all requests except the ones marked TE.

| Client, mode | Addressing default | PutObject 1 KiB | UploadPart | Checksum headers | Expect 100 | x-id | Part size | DeleteObjects integrity | GET `x-amz-checksum-mode` |
|---|---|---|---|---|---|---|---|---|---|
| boto3 def | path | hex SHA-256, CL | hex, CL | `x-amz-checksum-crc32` + `x-amz-sdk-checksum-algorithm: CRC32` header (no trailer, no aws-chunked) | Put+Part | – | 8 MiB | CRC32 header | ENABLED |
| boto3 req | path | hex | hex | none | Put+Part | – | 8 MiB | CRC32 header (still) | – |
| CLI v1 def/req | path | same as boto3 def/req | | | Put+Part | – | 8 MiB | CRC32 | ENABLED / – |
| CLI v2 def (`s3 cp` = CRT) | path | `STREAMING-UNSIGNED-PAYLOAD-TRAILER`, `Content-Encoding: aws-chunked`, decoded-len, CL (no TE), trailer `x-amz-checksum-crc64nvme`, no `x-amz-sdk-checksum-algorithm` | same | CRC64NVME trailer | none (CRT); `s3api put-object` yes | – | 8 MiB | CRC64NVME header | `enabled` (lower-case, CRT ranged 8 MiB GETs) |
| CLI v2 req | path | `UNSIGNED-PAYLOAD` (cp) / hex (s3api) | `UNSIGNED-PAYLOAD` | none | as above | – | 8 MiB | CRC64NVME | – |
| aws-sdk-go-v2 def | **vhost** | hex + `x-amz-checksum-crc32` (no sdk-alg header) | hex + crc32 + sdk-alg | CRC32 header | Part only (size-based) | PutObject, UploadPart, GetObject | 5 MiB | CRC32 | ENABLED |
| aws-sdk-go-v2 req | vhost | hex, none | hex + **CRC32 still** (manager) | – | Part only | yes | 5 MiB | CRC32 | – |
| JS v3 def | **vhost** | stream body: `STREAMING-UNSIGNED-PAYLOAD-TRAILER` + `Transfer-Encoding: chunked`, no CL (double chunking even with ContentLength given); string body: hex + crc32 header | hex + crc32 header (lib-storage) | CRC32 | Part only (size-based) | yes | 5 MiB | CRC32 | ENABLED |
| JS v3 req | vhost | `UNSIGNED-PAYLOAD`, CL | hex | – | Part only | yes | 5 MiB | CRC32 | – |
| Java v2 def | **vhost** | **`STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER`** (signed chunks + signed crc32 trailer), CL | async multipart: `STREAMING-UNSIGNED-PAYLOAD-TRAILER` crc32 | CRC32 trailer | Put+Part | – | 8 MiB | CRC32 | not sent; GET carries `x-amz-te: append-md5`, `x-amz-checksum-crc32: AAAAAA==` |
| Java v2 req | vhost | `STREAMING-AWS4-HMAC-SHA256-PAYLOAD`, CL | `UNSIGNED-PAYLOAD` | – | Put+Part | – | 8 MiB | CRC32 | – |
| minio-go def | path + `GET /b/?location=` probe | `STREAMING-AWS4-HMAC-SHA256-PAYLOAD`, CL | same | none | never | – | 16 MiB | Content-MD5 | – |
| minio-go TrailingHeaders | path | signed streaming + `X-Amz-Checksum-Algorithm: CRC32C` header | **`STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER`** crc32c | CRC32C | never | – | 16 MiB | Content-MD5 | – |
| s3cmd | (path, configured) | hex | hex | none | never | – | 15 MiB | Content-MD5 | – (ListObjects **V1**) |
| s5cmd | path | hex + Content-MD5 | 20 MB = single PutObject (50 MiB parts) | none | size-based (20 MB yes, 1 KiB no) | – | n/a | Content-MD5 | – |
| rclone def/integrity | path (Minio/Ceph providers) | `UNSIGNED-PAYLOAD` + Content-MD5; 20 MB = single PUT (200 MiB cutoff) | hex SHA-256 + Content-MD5 (with `--s3-upload-cutoff 5M`) | none in both modes | size-based | yes | 5 MiB | n/a: deletes one by one | – |

Success: every client completed every operation on both backends (create, 1 KiB PUT, 20 MiB upload, GET, ranged GET, list, delete, multi-delete, delete bucket),
except (a) minio-go `TrailingHeaders:true` multipart on RGW: both UploadPart requests `403 SignatureDoesNotMatch` (same client OK on MinIO);
(b) Java ranged GET "failed" only in my driver (UTF-8 decode of random bytes), and (c) **all clients' ranged GETs on RGW returned wrong bytes silently** (see X1).
Other operation patterns seen: rclone sent 4 CreateBucket (incl. 409s) and 11 HeadObject for 10 commands; s3cmd uses ListObjects V1; CLI v2 downloads with 8 MiB ranged GETs; s5cmd downloads with one ranged GET.

## Part 2 — backend acceptance of payload modes (70,000-byte object, chunks 65,536 + 4,464; every stored object read back and compared)

`OK` = 2xx and read-back identical; `rej <code>` = rejected and nothing stored. B = RGW, Mi = MinIO, Si = silo, Ga = Garage, Sw = SeaweedFS, Ru = RustFS, Ve = versitygw, Cs = CloudServer, Sp = s3proxy.

| Test | B | Mi | Si | Ga | Sw | Ru | Ve | Cs | Sp |
|---|---|---|---|---|---|---|---|---|---|
| P1 UNSIGNED-PAYLOAD | OK | OK | OK | OK | OK | OK | OK | OK | OK |
| P2 hex SHA-256 | OK | OK | OK | OK | OK | OK | OK | OK | OK |
| P3 unsigned trailer CRC32 (CL) / P3b same with TE chunked, no CL | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK |
| P4 unsigned trailer CRC64NVME | OK | OK | OK | OK | OK | OK | OK | OK | OK |
| P5 wrong CRC32 trailer | rej BadDigest | rej XAmzContentChecksumMismatch | rej same | rej InvalidDigest | rej InvalidDigest | rej BadDigest | rej BadDigest | rej BadDigest | rej BadDigest |
| P6 signed chunks (CL) / P6b with TE chunked | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK |
| P7 bad signature on chunk 0 | rej 403 | rej 403 | rej 403 | rej 400 InvalidRequest | rej **500** | rej 403 | rej 403 | rej 403 | rej 403 |
| P7b bad signature on final 0-byte chunk | **OK (accepted, stored)** | rej 403 | rej 403 | rej 400 | rej 500 | rej 403 | rej 403 | rej 403 | rej 403 |
| P8 signed chunks + signed CRC32 trailer | OK | OK | OK | **rej 400 "Invalid payload signature"** | OK | OK | OK | **rej 400 "not supported"** | OK |
| P8b same, wrong CRC32 | rej | rej | rej | rej | rej | rej | rej | rej | rej |
| P9a decoded-length = real+100 | rej 400 | rej IncompleteBody | rej | **OK, stores 70,000** | **OK, stores 70,000** | rej | rej | **200, stores 70,100 (100 zero bytes appended)** | rej |
| P9b decoded-length = real−100 (unsigned) / P9c (signed) | rej/rej | rej ExcessData | rej | **OK/OK, stores 70,000** | rej | rej | rej | rej 500 / 500 | rej |
| P10 wrong Content-MD5 | rej BadDigest (all 9) | | | | | | | | |
| P11 wrong `x-amz-checksum-crc32` header | rej | rej | rej | rej | rej | rej | rej | rej | rej |
| P12 plain `TE: chunked`, no aws-chunked, no decoded length (UNSIGNED / hex) | **OK** | 411 | 411 | **OK** | **OK** | 411 | 411 | 411 | **OK** |
| P13 CL (=decoded size) + TE chunked | 400 | 411 | 411 | **OK (TE used)** | **OK (TE used)** | 411 | 411 | connection reset | 400 |
| P14 Expect, valid request | 100→200 (all 9) | | | | | | | | |
| P14 Expect, bad signature / missing bucket | early 403/404, conn kept, **then the unread body is parsed as 119 pipelined requests** | early 403/404, body discarded | same as Mi | early 403/404 + close | **100 Continue**, then 403 / **200 (bucket auto-created)** | early, discarded | **100 Continue**, then 403/404 | early + close | **100 Continue**, then 403/404 |
| P15 non-final chunks of 1,000 B (unsigned trailer / signed) | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK | OK/OK | **rej InvalidChunkSizeError** | OK/OK | OK/OK |
| P16 `Range: bytes=0-1,4-5` | 206 first range only | 200 full | 200 full | 200 full | 200 full | **400 InvalidArgument** | 200 full | 200 full | 200 full |
| P17 `GET ?partNumber=1` / `=2` (5 MiB + 1 KiB MPU) | **200 full object (ignored)** | 206 + parts-count 2 | 206 | 206 | 206 | 206 | 206 | 200 (correct part bytes) + parts-count | **501** |
| P17b `partNumber=1` on single-part object | 200 | 206 | 206 | 206 (pc 1) | 206 (pc 1) | 206 | 206 | 200 | 200 |
| P18 Complete with wrong ETag | 400 InvalidPart, no whitespace, no 200-with-Error (all 9) | | | | | | | | |
| P18b valid Complete | 200, body starts with `<?xml` (no leading whitespace) on all 9; CloudServer uses `TE: chunked` | | | | | | | | |

Content-Encoding after an aws-chunked upload: no backend returned `Content-Encoding` on GET (aws-chunked stripped everywhere).
Checksums returned with `x-amz-checksum-mode: ENABLED`: all 9 return the CRC32/CRC64NVME sent in a trailer or header; Garage omits `x-amz-checksum-type` for trailers; RustFS and SeaweedFS omit it always. No backend returned a default CRC64NVME for P1/P2/P6 objects uploaded without a checksum (MinIO included).

### Extra findings (X records in t5.jsonl)
- **X1 RGW 20.2.5 (dbstore) ranged GET is broken**: 206 with correct `Content-Range` and `Content-Length: 10` for `bytes=10-19`, but the body starts at object offset 0 or 1024 (1 KiB-aligned) and runs to the object end (up to 5,241,856 bytes for a 5 MiB object). Clients read `Content-Length` bytes and get **wrong data silently** (boto3 received bytes 0–9 for `bytes=10-19`; all ten clients "succeeded"). The surplus bytes break keep-alive response parsing (the proxy logged a parse error after Java's ranged GET). For **multipart** objects it is worse: CLI v1 and v2 `s3 cp` downloads of the 20 MiB 3-part object (8 MiB ranged GETs) exited 0 but every 8 MiB window contained the bytes from offset 16 MiB (X1b). Full non-ranged GETs are correct. This may be specific to the experimental dbstore backend; it is not header-dependent.
- **X2 CloudServer** stores the declared `x-amz-decoded-content-length` and pads with zero bytes, while keeping the CRC32 of the real 70,000 bytes as the object checksum.
- **X3 SeaweedFS** (admin identity) auto-created a missing bucket on PutObject (the bucket was removed afterwards).
- MinIO without `MINIO_DOMAIN` treats vhost requests as bucket-less: `GET /?list-type=2` with Host `bucket.localhost` returned 200 (ListBuckets), and `PUT /key` was treated as a bucket-level operation (400).

## Claims confirmed / refuted

| Claim (file § ) | Verdict | Evidence |
|---|---|---|
| botocore/CLI v1: path-style on a custom endpoint (06 §3.1; 11 §1.4) | Confirmed | probe + all runs |
| Java v2, JS v3, Go v2 default to virtual-hosted (06 §3.1 / §3.6, marked UNVERIFIED) | **Confirmed** | addressing probe: Host `t5-probe.localhost` |
| minio-go: path on non-AWS endpoints + GetBucketLocation probe (06 §3.2; 11 §1.4) | Confirmed | `GET /t5-probe/?location=` first |
| s5cmd path on custom endpoint; rclone path for Minio/Ceph (06 §3.2; 11 §1.4) | Confirmed | logs |
| botocore: plain HTTP → signed SHA-256 body; `WHEN_REQUIRED` → signed SHA-256 with no checksum header (11 §1.4; 06 §1.3 row 1) | Confirmed | boto3, CLI v1 |
| botocore (≥1.36) streaming upload = aws-chunked + TE chunked + CRC32 trailer (05 §2.2 "What current SDKs actually emit") | Not seen over HTTP: boto3 1.44.21 sends hex SHA-256 + `x-amz-checksum-crc32` header (Content-Length present) for both a file and bytes. The trailer path is TLS-only, as 06 §1.3 says | boto3 logs |
| `STREAMING-UNSIGNED-PAYLOAD-TRAILER` is used only over TLS (06 §1.3, botocore) | **Refuted for other SDKs**: CLI v2 (CRT), JS v3 (stream bodies) and Java v2 async UploadPart use it over plain HTTP | logs |
| `STREAMING-AWS4-HMAC-SHA256-PAYLOAD` = Java default (06 §1.3, §3.1, UNVERIFIED) and minio-go over HTTP | minio-go confirmed. Java v2 2.40.10 default is **…-PAYLOAD-TRAILER** (signed trailer); the non-trailer form appears only with WHEN_REQUIRED | logs |
| `…-PAYLOAD-TRAILER`: "UNVERIFIED which SDKs" (06 §1.3) | Resolved: Java v2 sync PutObject (HTTP, default), minio-go `TrailingHeaders` UploadPart | logs |
| Default algorithm CRC32 for most SDKs and CRC64NVME for CLI v2 (05 §2.3; 06 §1.4) | Confirmed | CLI v2 trailer and DeleteObjects header are CRC64NVME |
| Every PutObject/UploadPart carries `x-amz-sdk-checksum-algorithm` plus a header or trailer (05 §2.3; 06 §1.4) | Mostly. Exceptions: Go v2 PutObject (header only, no sdk-alg) and CLI v2 CRT (trailer, no sdk-alg) | logs |
| DeleteObjects sends a CRC instead of Content-MD5 (05 §2.3; 06 §1.4) | Confirmed for all AWS SDKs/CLIs, **even with WHEN_REQUIRED**. minio-go, s3cmd and s5cmd still send Content-MD5 | logs |
| GetObject gets `x-amz-checksum-mode: ENABLED` by default (05 §2.3; 06 §1.4, "header name UNVERIFIED per SDK") | Confirmed for boto3, CLI v1, Go v2 and JS v3; CLI v2 CRT sends it lower-case `enabled`. **Java v2 does not send it** | logs |
| WHEN_REQUIRED removes the checksums and does not restore Content-MD5 (05 §2.3) | Confirmed, except the Go v2 upload manager, which still sends CRC32 on UploadPart | logs |
| rclone: UNSIGNED-PAYLOAD for non-AWS; checksums off (06 §3.2; 11 §1.4) | PutObject confirmed. UploadPart is signed hex SHA-256; Content-MD5 is always sent; `use_data_integrity_protections=true` made no wire difference with Minio/Ceph providers | logs |
| s3cmd: signed payload, `use_http_expect=False`, 15 MiB parts, ListObjects V1 (05 §2.1, §2.7; 06 §3.2) | Confirmed (V1 was UNVERIFIED) | logs |
| s5cmd: signed SHA-256 (11 §1.4, UNVERIFIED); 50 MiB parts (05 §2.7) | Confirmed; also sends Content-MD5 | logs |
| Expect: botocore on PutObject/UploadPart (05 §2.1); Java Y?, JS/Go size-based?, mc N? (06 §3.6) | Confirmed: boto3/CLI v1 Y, Java v2 Y, Go v2 / JS v3 / rclone / s5cmd size-based, minio-go never, s3cmd never. CLI v2 `s3 cp` (CRT) never | logs |
| Part sizes (05 §2.7): CLI/boto3 8 MiB, Go v2 5 MiB, JS 5 MiB, Java v2 8 MiB (UNVERIFIED), minio-go 16 MiB, s3cmd 15 MiB, rclone 5 MiB / 200 MiB cutoff, s5cmd 50 MiB | All confirmed | part_sizes in t5.jsonl |
| CLI v2 picks the CRT transfer client only on CRT-optimised EC2 types (05 §2.7) | **Refuted** for 2.43.5: `s3 cp` used CRTS3NativeClient on this generic Linux host with no configuration | UA |
| JS v3 adds `?x-id=` (06 §1.5, UNVERIFIED) | Confirmed (Go v2 and rclone too; Java does not) | logs |
| aws-chunked unsigned/signed framing and trailer layout (05 §2.2) | Confirmed: the implementation built from the documented layout is accepted by all 9 backends | P3, P4, P6 |
| Signed-trailer support (05 §2.2) | Garage 2.6 and CloudServer reject it. So Java v2's default PutObject over HTTP would fail there (inferred from P8, not run with Java) | P8 |
| Non-final chunk ≥ 8 KiB (05 §2.2) | Only versitygw enforces it | P15 |
| Chunk-signature / decoded-length verification "MinIO/Ceph UNVERIFIED" (05 §2.2) | MinIO verifies both. RGW verifies the data-chunk signatures and the decoded length but **not the final-chunk signature**. Garage and SeaweedFS ignore a mismatched decoded length; CloudServer zero-pads | P7, P9 |
| Trailer checksum verified by backends (05 §2.2; 06 §1.4 "should not fix") | All 9 verify the CRC32 trailer, the CRC32 header and Content-MD5 | P5, P10, P11 |
| S3 strips `aws-chunked` before storing (05 §2.2) | Confirmed on all 9 | GET Content-Encoding |
| Ceph RGW historically breaks on trailer modes (05 §2.3; 06 §1.4) | Not reproduced: RGW 20.2.5 accepts P3, P4 and P8 and all default SDK uploads. Exception: minio-go's signed-trailer CRC32C UploadPart gets 403 | P3–P8, part 1 |
| MinIO computes CRC64NVME by default (05 §2.3 table) | Not observed: no checksum returned for objects uploaded without one | P1/P2 readback |
| Plain TE chunked without aws-chunked → 411 (05 §2.1; MinIO/Ceph UNVERIFIED) | MinIO, silo, RustFS, versitygw and CloudServer: 411. **RGW, Garage, SeaweedFS and s3proxy accept it** | P12 |
| CL+TE handling differs by backend (05 §4) | Confirmed: 400 / 411 / connection reset / Garage and SeaweedFS accept and use TE | P13 |
| Multi-range GET behaviour UNVERIFIED (05 §3) | Resolved: no multipart/byteranges anywhere; 7 return 200 with the full object, RGW returns 206 for the first range, RustFS returns 400 | P16 |
| `?partNumber` → 206 + `x-amz-mp-parts-count` (05 §3) | Confirmed on 6. CloudServer returns 200 with the right bytes; RGW (dbstore) ignores it; s3proxy returns 501 | P17 |
| Complete: whitespace keep-alive / 200 with `<Error>` (05 §2.4, §4) | Not reproduced on any of the 9 (fast completes). A wrong ETag gives a plain 400 InvalidPart. This remains an AWS-only behaviour as far as this lab shows | P18 |
| "Expect early final + forwarded body → leftover parsed as a new request" (05 §4 smuggling table) | **Confirmed on RGW**: after the early 403/404 the connection stays open and every request line embedded in the body is executed (119 responses). MinIO, silo and RustFS discard the body; Garage and CloudServer close the connection | P14 |
| Backend answers a request it will deny with a final status before the body (05 §2.1, AWS) | Holds for 6 of 9. **SeaweedFS, versitygw and s3proxy send `100 Continue` before authenticating**, so the client uploads the whole body before getting the 403 | P14 |
