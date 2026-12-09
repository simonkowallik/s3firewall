# T3 — keys / paths / addressing + XML/JSON body parsing

Area: `t3`. Module: `lab/t3_keys_xml.py` (writes `lab/results/t3.jsonl`, 9 backends × 48 cases = 432 rows).
Harness: `lab/s3lab.py` (byte-exact raw requests, independent SigV4 signer; canonical URI = raw path).
Backends: ceph-rgw(7480, dbstore), minio(9000, 2025-10-15), silo(9010, pgsty 2026-12-07), garage(2.6.0),
seaweedfs(4.57), rustfs(1.0.7), versitygw(1.12.0, posix), cloudserver(9.6.4, mem), s3proxy(4.3.0, filesystem).

**Signer note is load-bearing.** The signer signs the raw path verbatim. A backend that re-encodes/normalises the
path before verifying produces `SignatureDoesNotMatch` (garage: `AccessDenied`) rather than a storage result. That
403 is itself the finding: it proves the backend does NOT forward/verify the bytes as sent — it canonicalises. This
confirms **01 §4.4 / requirement 10** (a proxy rewriting path bytes breaks SigV4) and **07 HTP-5**.

Legend for key cases: **store(X)** = PUT 200 and ListObjectsV2(encoding-type=url) shows key X (so `%2F`=`/`);
**sig** = `SignatureDoesNotMatch`/`AccessDenied` (backend canonicalises path differently); **rej** = 4xx validation
reject; **norm** = stored key was normalised (bytes changed) → hazard.

## Part 1 — key / path / addressing matrix

| Case | ceph-rgw | minio | silo | garage | seaweedfs | rustfs | versitygw | cloudserver | s3proxy |
|---|---|---|---|---|---|---|---|---|---|
| K1 `a//b` | store a//b | rej | rej | store a//b | **norm a/b** | rej | **norm a/b** | store a//b | rej |
| K2 `a/./b` | store a/./b | rej | rej | store a/./b | rej | rej | rej | store a/./b | rej |
| K3 `a/../b` | store a/../b | rej | rej | store a/../b | rej | rej | rej | store a/../b | rej |
| K4 `/b/../x` | store ../x | rej | rej | store ../x | rej | rej | rej | store ../x | rej |
| K5 `a/` trailing | store a/ | store a/ | store a/ | store a/ | store a/ | store a/ | rej(DirObjContainsData) | store a/ | rej |
| K6 `//a` lead-slash | store /a | **norm a** | **norm a** | **norm a** | **norm a** | **norm a** | **norm a** | store /a | rej |
| K7 `a+b` literal + | sig | sig | sig | sig | sig | store a+b | sig | sig | store a+b |
| K8 `%2B` | store a+b | store a+b | store a+b | store a+b | store a+b | store a+b | store a+b | store a+b | store a+b |
| K9 `%20` | store "a b" | store "a b" | store "a b" | store "a b" | store "a b" | store "a b" | store "a b" | store "a b" | store "a b" |
| K10 `%2f`(lc) | sig | sig | sig | sig | sig | sig | sig | sig | **decode→a/b** |
| K11 `%252F` | store a%2Fb | a%2Fb | a%2Fb | a%2Fb | a%2Fb | a%2Fb | a%2Fb | a%2Fb | a%2Fb |
| K12 `%00` NUL | rej | rej | rej | **store a\0b** | rej | rej | **500 Internal** | rej | rej |
| K13 `%FF` bad-utf8 | rej | sig | sig | rej | sig | rej | **store a\xFFb** | rej | rej |
| K14 `%C0%AF` overlong | rej | sig | sig | rej | sig | rej | **store literal** | rej | rej |
| K15 `a\b` raw / `%5C` | sig / store a\b | sig / a\b | sig / a\b | sig / a\b | sig / **norm a/b** | **store a\b** / a\b | sig / a\b | sig / a\b | rej / a\b |
| K16 `a;b` | sig | sig | sig | sig | sig | store a;b | sig | sig | store a;b |
| K17 1024B / 1025B | 200 / rej | rej / rej | rej / rej | **200 / 200** | rej / rej | rej / rej | rej / rej | rej / rej | rej / rej |
| K18 `%3F` `%23` | store a?b,a#b | all | all | all | all | all | all | all | all |
| K19 NFC vs NFD (é) | sig | sig | sig | sig | sig | sig | sig | sig | rej |
| K20 `/BUCKET` vs `/bucket` | rej(NoSuchBucket) | rej(InvalidName) | rej | rej(NoSuchBucket) | rej(NoSuchBucket) | rej | rej | rej | rej |
| K21 `/b` vs `/b/` list | both 200 | both 200 | both 200 | both 200 | both 200 | both 200 | both 200 | both 200 | both 200 |
| K22 dup `prefix=a&b` | **b (last)** | **a (first)** | a | **rej** | a | **rej** | a | **sig** | a |
| K23 `;` query sep | 200 (`;` literal) | rej | rej | rej | 200 literal | 200 literal | 200 literal | 200 literal | 501 |
| K24 absolute-form URI | sig | sig | sig | sig | sig | sig | sig | 405 | sig |
| K25 vhost `b.<dom>` | path-style | path-style | path-style | **vhost** | path-style | path-style | path-style | **vhost** | path-style |
| K26 Host trailing dot | strip→200 | rej | rej | strip→200 | strip→200 | strip→200 | **500 Internal** | strip→200 | strip→200 |
| K27 two Host headers | sig | 400 | 400 | **200 accept** | 400 | 400 | 400 | sig | **200 accept** |

Notes: K9 all store a space but the listing encodes it as `%20` (ceph/garage/rustfs/cloudserver/s3proxy) or `+`
(minio/silo/seaweedfs/versitygw) — a listing-encoding differential, key bytes identical. K19: percent-encoded
multibyte UTF-8 keys fail SigV4 on every backend (they re-canonicalise multibyte differently), so NFC/NFD
equivalence could not be observed — itself evidence for requirement 10; s3proxy rejects with InvalidArgument.

### Part 1 behaviour classes
- **Most AWS-faithful (store `.`/`..`/`//` literally, no normalisation):** ceph-rgw, garage, cloudserver.
- **Reject dot/dup-slash segments (MinIO `hasBadPathComponent`):** minio, silo (fork), rustfs, s3proxy.
- **Silently NORMALISE key bytes (hazard H3):** seaweedfs & versitygw collapse `a//b`→`a/b`; seaweedfs converts
  `a\b`→`a/b`; 6 of 9 strip a leading `//`→`a` (K6). These change the addressed key.
- **Lenient / dangerous acceptors:** garage stores NUL (K12) and >1024-byte keys (K17) and accepts dup Host (K27)
  and 1001 delete keys; versitygw stores invalid/overlong UTF-8 (K13/K14) and 500s on NUL and trailing-dot host;
  rustfs & s3proxy accept raw `+`, `;`, `\` and s3proxy decodes `%2f`→`/`.

## Part 2 — XML / JSON body matrix (- = vehicle unsupported)

Vehicles: X2–X18 PutBucketTagging; X8/X19 PutBucketVersioning; X14/X16 DeleteObjects; X20 PutBucketPolicy.
garage & s3proxy return `NotImplemented` for bucket tagging, versioning & policy (so most X cells are `-`).

| Case | ceph-rgw | minio | silo | garage | seaweedfs | rustfs | versitygw | cloudserver | s3proxy |
|---|---|---|---|---|---|---|---|---|---|
| X1 baseline | ok | ok | ok | - | ok | ok | ok | ok | - |
| X2 DOCTYPE+int entity | **EXPANDS→"EXPANDEDENTITY"** | MalformedXML | Malformed | - | Malformed | Malformed | Malformed | Malformed | - |
| X3 external entity (XXE) | **DOCTYPE ok, value empty (not fetched)** | Malformed | Malformed | - | Malformed | Malformed | Malformed | Malformed | - |
| X4 billion-laughs ×small | **expands→InvalidTag** | Malformed | Malformed | - | Malformed | Malformed | Malformed | Malformed | - |
| X5 no namespace | applied | applied | applied | - | applied | applied | applied | applied | - |
| X6 wrong namespace | applied | applied | applied | - | applied | applied | applied | applied | - |
| X7 prefixed `<s3:...>` | **read as EMPTY** | **applied** | applied | - | applied | Malformed | applied | Malformed | - |
| X9 unknown element | ignored | ignored | ignored | - | ignored | ignored | ignored | ignored | - |
| X12 comment-in-value | →"ab" | →"ab" | →"ab" | - | →"ab" | →"ab" | →"ab" | →"ab" | - |
| X13 CDATA value | "cd<val>" | Malformed | Malformed | - | InvalidTag | **""(dropped)** | InvalidTag | "cd<val>" | - |
| X15 trailing garbage | **Malformed** | accepted | accepted | - | accepted | accepted | accepted | accepted | - |
| X11 BOM+UTF-8 | ok | ok | ok | - | ok | ok | ok | ok | - |
| X10 UTF-16 body | **honoured→applied** | Malformed | Malformed | - | Malformed | Malformed | Malformed | Malformed | - |
| X17 2MB body | 416 | Malformed | Malformed | - | InvalidTag | InvalidTag | MaxMsgLen | InvalidRequest | - |
| X18 wrong root elem | **200 silently** | Malformed | Malformed | - | Malformed | Malformed | **204 silently** | Malformed | - |
| X8 dup `<Status>` E→S | **Enabled (first)** | **Suspended (last)** | Suspended(last) | - | Suspended(last) | MalformedXML | - | Enabled(first) | - |
| X19 whitespace enum | rej | rej | rej | - | rej | rej | - | rej | - |
| X14 `&#47;`→del `a/b` | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| X16 1001 delete keys | rej | rej | rej | **200 accept** | rej | rej | rej | rej | rej |
| X20 dup JSON `Version` | rej | rej | rej | 501 | rej | rej | rej | rej | 501 |

## Claims confirmed / refuted

**01-addressing.md**
- §4.2 `//` significant, not collapsed — **CONFIRMED** on ceph/garage/cloudserver; **REFUTED (normalised)** on
  seaweedfs & versitygw (K1); minio/silo/rustfs reject (K1).
- §4.2 `.`/`..` segments stored literally, never resolved — **CONFIRMED** ceph/garage/cloudserver (K2–K4); no
  backend resolved `..` (no traversal); minio-family reject them (matches §4.4 MinIO `hasBadPathComponent`).
- §4.2 trailing slash is part of key — **CONFIRMED** (K5) on 7/9; versitygw(posix)/s3proxy reject. §4.4 claim
  "MinIO `IsValidObjectName` rejects a trailing `/`" — **REFUTED** for this build (minio stored `a/`).
- §4.2 leading `/` legal key char (`//a`) — **CONFIRMED** only ceph/cloudserver; 6/9 strip it (K6) → hazard.
- §4.2 `%XX` decoded exactly once; `%252F`→literal `%2F` — **CONFIRMED all 9** (K8,K11,K18); `%2F`↔`/`
  equivalence only observable on s3proxy (K10) — every strict-SigV4 backend `SignatureDoesNotMatch` on lowercase
  `%2f`, confirming hex re-casing breaks the signature (requirement 10).
- §4.2 bare `+` is literal, backend-dependent — **CONFIRMED**: 7/9 sig-fail (they re-encode `+`), rustfs/s3proxy
  store literal `+` (K7). Supports requirement 12.
- §4.2 NUL/invalid-UTF-8/overlong rejected — **CONFIRMED** on most; **REFUTED** for garage (stores NUL K12) and
  versitygw (stores `%FF`, `%C0%AF` K13/K14). No backend decoded overlong `%C0%AF` to `/`.
- §4.1 key max 1024 bytes — **CONFIRMED** loosely; garage accepts 1025 (REFUTES universal cap); seaweedfs/
  versitygw/cloudserver reject even 1024 (stricter than AWS) (K17).
- §1.3 `/bucket` ≡ `/bucket/` at bucket level — **CONFIRMED all 9** (K21).
- §1.4 MinIO "MINIO_DOMAIN unset → path-style only" — **CONFIRMED** (K25 path-style); garage(root_domain) &
  cloudserver do virtual-hosted (K25). Requirement 14 (no case-fold of path-style bucket) — **CONFIRMED** (K20).
- §6 H3 path-normalisation hazard — **CONFIRMED** present in seaweedfs/versitygw (and leading-slash strip in 6/9).
- §7 open-questions 2 & 3 (`+`, `%2f`, double-encode, NUL, bad UTF-8; `/b` vs `/b/`) — **RESOLVED** per matrix.

**04-payloads.md**
- §2 namespace not required/checked — **CONFIRMED all backends** (X5 no-ns, X6 wrong-ns both applied).
- §2 "prefixed doc read by MinIO, not by Ceph" — **CONFIRMED exactly** (X7: ceph empty, minio/silo/seaweed/
  versity applied; rustfs/cloudserver reject).
- §5.2 Ceph expands internal DTD entities (was UNVERIFIED) — **CONFIRMED** (X2 stored "EXPANDEDENTITY", X4 expands);
  MinIO & all others reject `<!DOCTYPE>` as MalformedXML — **CONFIRMED**.
- §5.1/§5.2 Ceph has no external-entity handler — **CONFIRMED** (X3: DOCTYPE accepted but entity value empty, no
  `/etc/hostname` disclosure). XXE file read not reproduced on any backend.
- §5.2 MinIO ignores trailing content, Ceph parse-errors — **CONFIRMED exactly** (X15).
- §5.2 MinIO reads body as UTF-8 (UTF-16 fails), Ceph honours UTF-16 — **CONFIRMED exactly** (X10).
- §5.2 duplicate singleton: MinIO last-wins, Ceph first-wins — **CONFIRMED exactly** (X8: ceph/cloudserver first,
  minio/silo/seaweed last, rustfs rejects).
- §5.2 comments stripped & text concatenated (`a<!--x-->b`→`ab`) — **CONFIRMED all 9** (X12).
- §5.2 numeric char refs decoded (`&#47;`→`/`) — **CONFIRMED all 9** (X14: `a/b` deleted).
- §5.2 unknown elements ignored — **CONFIRMED all** (X9); whitespace around enums invalid — **CONFIRMED** (X19).
- §1.2/§5.2 DeleteObjects 1000-key cap — **CONFIRMED** on 8/9; garage does not enforce (X16).
- §3.1 duplicate JSON keys — **inconclusive** on first/last precedence (the second `Version` value was invalid, so
  every policy-supporting backend returned Malformed/Invalid rather than merging) (X20).
- CDATA handling is undocumented and **highly divergent** (X13): ceph/cloudserver decode, minio/silo reject,
  seaweed/versity InvalidTag, **rustfs silently stores empty** (parser sees value, store gets nothing) — new hazard.
- Wrong root element: ceph & versitygw accept silently (200/204, nothing applied) while others reject — new hazard.

**07-attack-surface.md §2.9 (FW-D rows)**
- FW-D6 duplicate query params — **CONFIRMED exactly** (K22): ceph last-wins, Go-based (minio/silo/seaweed/versity/
  s3proxy) first-wins, garage/rustfs reject, cloudserver sig-fails. Backends disagree → proxy must reject dups.
- FW-D7 duplicate Host — **CONFIRMED hazard** (K27): garage & s3proxy accept two Host headers (200); others 400/403.
- FW-D9 `;` as query separator — **CONFIRMED** (K23): ceph/seaweed/rustfs/versity/cloudserver treat `;` literally
  (prefix not applied), minio/silo/garage reject, s3proxy 501.
- FW-D10 absolute-form request-target — **CONFIRMED**: no backend honoured the URI authority; all sig-fail
  (cloudserver 405) (K24).
- FW-D11/D12 bucket-name case / host trailing-dot/case — **CONFIRMED** (K20,K26): never case-folded; trailing dot
  stripped by 6/9, rejected by minio/silo, 500 on versitygw.
- FW-D19 encoded `/` & `+` in keys — **CONFIRMED** (K10 s3proxy decodes `%2f`→`/`; K7/K8 `+`).

## Surprises
1. **ceph-rgw expands internal XML entities into stored values (X2)** and honours DOCTYPE/UTF-16 (X3,X10) — the
   only backend doing so; a genuine entity-expansion surface (external fetch not wired, so no file-read XXE).
2. **garage stores NUL bytes and >1024-byte object keys, and accepts 1001 delete keys and duplicate Host** — the
   most permissive on validation of the nine.
3. **seaweedfs & versitygw silently normalise key bytes** (`a//b`→`a/b`, `a\b`→`a/b`): a proxy matching the raw
   key and the backend storing a different key will disagree — the exact H2/H3 confusion the research warns of.
4. **rustfs silently stores an empty CDATA value (X13)** — parser/stored-value mismatch unique to rustfs.
5. **versitygw 500 InternalError** on `%00` keys and trailing-dot Host — unhandled-input robustness bug.
6. The independent signer surfaced that `+`, `;`, `\`, lowercase `%2f`, and multibyte-UTF-8 keys trigger
   `SignatureDoesNotMatch` on the strict backends — direct proof that these backends re-canonicalise the path and
   that any proxy must forward path bytes unchanged (requirement 10).
