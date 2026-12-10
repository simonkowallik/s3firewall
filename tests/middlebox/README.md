# Functional test suite for a transport-only S3 middlebox

The middlebox sits between S3 clients and S3 servers and optimizes transport: connection pooling,
keep-alive, TLS offload, TCP tuning and Expect/100-continue handling. By default requests and bodies
pass through unchanged and it holds no secret keys (`MB_WIRE_MODE=passthrough`); a middlebox that
authenticates and re-signs requests is tested with `MB_WIRE_MODE=resign` (decisions in QUESTIONS.md). It is tested as a black box: each backend gets its own
middlebox listener (VIP, `<IP>:<PORT>`), and every scenario runs twice, **directly** against the
backend and **through** the middlebox. The oracles attribute any difference to the middlebox.

The suite is standalone and imports nothing from `tests/lab`.

## Oracles

| oracle | what it checks | where |
|---|---|---|
| wire transparency | the request the backend received equals the bytes the client sent, and the response the client got equals what the backend sent. Only hop-by-hop matters may change (hop headers, header-name case, order of distinct names, HTTP re-chunking, allow-listed `Via`/`X-Forwarded-*`) | `harness/wirediff.py`, tap records from `harness/tap.py` |
| differential | status, S3 error code, headers and XML body (volatile fields masked) direct vs via | `harness/oracle.py` |
| post-state | object bytes read back over the direct path; a bucket state snapshot (keys, sizes, ETags, HEAD metadata, checksums, versions, open uploads) compared between the direct and via bucket after every mutating case | `harness/state.py`, `harness/cases.py` |
| parse differential | a strict parse-reporting origin behind the middlebox: valid messages must arrive with the same parse, and a hidden smuggled request must never arrive | `harness/echo.py`, `harness/probes.py` |
| optimization evidence | backend-side connections per client request (reported, asserted with `MB_EXPECT_POOLING=1`); warp throughput direct vs via | `tests/test_concurrency.py`, `tests/test_http_framing.py`, `tests/test_warp.py` |
| firewall policy (`-m policy`) | a non-ASCII request target is rejected (4xx) and never reaches the backend; an ambiguous message the strict origin rejects is rejected or normalized by the middlebox, never forwarded verbatim or smuggled. Pure forwarders (null, mutant control) do not meet this by design and run `-m "not policy"` | `tests/test_policy.py` |
| firewall rules (`-m policy`, `tests/test_rules.py`) | per rule scenario, operation and addressing style: a request the rules deny gets 403 `AccessDenied` and never reaches the backend; an allowed one reaches it and the client gets the backend's answer. The expected decision comes from the rule spec (`rules/`) through `harness/s3ops.py`. Bypass spellings are judged by their effect on the backend state | `tests/test_rules.py`, `harness/rulecat.py` |
| split routing (`-m split`) | reads routed to another node: the backend-side taps prove the routing; stale reads and the staleness window are measured (fail only with `MB_EXPECT_CONSISTENCY=strong`) | `tests/test_split_routing.py` |
| fault behaviour | under upstream latency, throttling, cut connections, resets, stale pooled connections and an unreachable backend: complete bodies, never a success the client cannot tell from a good one, no partial objects, recovery | `tests/test_faults.py`, `harness/faults.py` |

Verdict per cell: `PASS`; `BACKEND-DEFECT` (fails direct too: a backend finding, xfail); `MB-DEFECT`
(direct ok, via not, or wire changed: test fails); `DIVERGENT` (both "work" but differ: test fails).

`MB_WIRE_MODE=resign` is for a middlebox that authenticates the client and re-signs requests with its
own identity. In that mode the wire oracle is informational, the outcome and state oracles decide,
errors compare by status (the middlebox answers authentication failures itself), and a backend that
fails a scenario's own check while the middlebox gets it right is a backend finding. Ambiguous
messages (P13 CL+TE) are judged on the via outcome alone in both modes (normalizing is allowed).

## Firewall rules (decisions 18-22)

s3firewall's rules decide per request. The suite holds a neutral spec of them and checks any firewall
against it:

- `rules/taxonomy.json`: every S3 operation → **level** (`object`, `bucket`, `admin`) and **action**
  (`read`, `write`, `delete`); admin covers every configuration sub-resource (policy, ACL, lifecycle,
  CORS, tagging, ...). Disputed entries are flagged (QUESTIONS.md).
- `rules/scenarios/*.json`: first-match rules over `listeners`, `identities`, `source_cidrs`,
  `buckets` / `key_prefixes` (globs), `levels`, `actions`, `ops`, `auth`, with a default, and the
  options `anonymous: allow|deny`, `presigned: allow|deny`, `enforce_expiry: on|off` (reject-only:
  expired or out-of-range presigned URLs, SigV2 `Expires`, POST policy expiration, header-signed
  skew over 15 min). Copy sources, every multi-object-delete key and the POST-policy form key are
  checked as their own object operations.
- `harness/s3ops.py`: `classify(request bytes)` (operation, level, action, auth form
  `header-v4|header-v2|presigned-v4|presigned-v2|post-policy|sigv4a|anonymous`, identity, bucket,
  key, expiry fields) and `evaluate(scenario, info)`: the oracle.

Scenarios: allow-all, read-only, write-no-delete, delete-only, no-admin, admin-only, no-bucket-mgmt,
no-presigned, presigned-get-only, no-anonymous, bucket-scoped, prefix-scoped, identity-scoped,
network-scoped (requests from 127.0.0.2, `Endpoint.source`), expiry-enforced.

`tests/test_rules.py` runs scenario × scope variant × 37 operations (incl. presigned v4/v2, POST
policy, SigV2, SigV4a, anonymous, expired/7d+/skewed) × path/vhost, a bypass catalog
(`?delete` spellings, method override, vhost key that looks like a bucket, dot segments, copy from an
unreadable bucket, multi-delete keys and POST-policy key outside the allowed prefix), and the deny
connection handling (pipelined deny + allow, Expect on a denied PUT).

The reference firewall is `MUTANT=firewall` (`MB_RULES=<scenario>`); its control API on 23999
(`POST /scenario?name=`) lets the suite switch scenarios. For a product: configure it with one
scenario translated from `rules/scenarios/<name>.json` and run with `MB_RULES=<name>`; the other
scenarios skip. A pure forwarder fails exactly the deny cells.

Read/write split routing: `MUTANT=split` sends reads to a second node (`ceph-rados-b`, a second
radosgw on the same RADOS cluster) and the rest to the first; `tests/test_split_routing.py` measures
staleness (`reports/split-routing.md`). Client retries under throttling (503 SlowDown with and
without `x-amz-retry-after`, 429 + Retry-After): `MUTANT=throttle`, `tests/test_throttle.py`
(`reports/throttle-retries.md`).

## Layout

```
harness/        signer (SigV4/V2, aws-chunked, POST policy), raw HTTP, tap, oracles, corpora, clients, echo, probes
tests/          test_00_topology, test_dialects, test_payload_modes, test_http_framing, test_concurrency,
                test_client_matrix, test_parse_differential, test_faults, test_tls, test_warp, test_large,
                test_policy, test_rules, test_split_routing, test_throttle
rules/          taxonomy.json (operation -> level/action), scenarios/*.json (firewall rule sets)
tools/          report.py (matrix), compare.py (middlebox swap diff), mutation.py (mutation score),
                s3tests.py (ceph/s3-tests direct vs via), mint.py (storj gateway-mint direct vs via),
                baseline.py (per-backend expected failures)
clients/        install.sh (pinned by versions.lock), adapters/{python,go,js,java}
lab/            docker-compose.yml (backends, taps, echo, null/haproxy/haproxy-default/mutant middleboxes,
                toxiproxy), launch.py, seed.sh, tls/gen.sh (lab CA + middlebox certificate),
                backends/ceph-rados/start.sh (single-container RADOS RGW)
reports/        example matrices, swap comparison, mutation, s3-tests and Mint reports
baselines/      per-backend expected-failure lists (tools/baseline.py)
```

## Ports (lab defaults, host network, 127.0.0.1)

| | formula | example silo (k=1) |
|---|---|---|
| backend native | per backend | 9010 |
| tapB (recording, in front of the backend) | 20000+k | 20001 |
| middlebox `direct` (= tapB, no middlebox) | 20000+k | 20001 |
| `null` / `haproxy` / `mutant` middlebox | 21000+k / 22000+k / 23000+k | 21001 / 22001 / 23001 |
| haproxy TLS offload (`MB_IMPL=haproxy-tls`) | 22100+k | 22101 |
| haproxy with default limits (`MB_IMPL=haproxy-default`) | 22200+k | 22201 |
| middlebox faults listener (null / haproxy / mutant) | 26000+k / 27000+k / 28000+k | 26001 |
| toxiproxy (faults) | 24000+k | 24001 |
| client-side tap | dynamic per run (`POST /listen` on the tap control API) | |
| reference firewall scenario API (`MUTANT=firewall`) | 23999 | |
| tap control API | 29999 | |

Backends: minio 0, silo 1, ceph-rgw 2 (dbstore), garage 3, seaweedfs 4, rustfs 5, versitygw 6,
cloudserver 7, s3proxy 8 (virtual-host domain), `echo` 9 (not S3, port 9900, tests marked `echo`),
ceph-rados 10 (RADOS RGW, port 7490), s3proxy-path 11 (no virtual-host domain, port 8081),
ceph-rados-b 12 (second radosgw of the ceph-rados cluster, port 7491, split routing).

Reference middleboxes: `null` (byte forwarder, the self-test), `haproxy` (transport optimizer, tuned:
`tune.http.maxhdr 1024`), `haproxy-tls` (the same with TLS offload), `haproxy-default` (haproxy's
default limits, kept as the example of what an untuned proxy breaks), `mutant` (injected defects;
`MUTANT=resign` is the re-signing reference: it authenticates the client with the lab keys and
re-signs with its own identity, `RESIGN_AS=client` to use the client's key; `MUTANT=firewall` is
the reference firewall, `MUTANT=split` the reference read/write split router, `MUTANT=throttle` the
throttling limiter).

To test a real middlebox, give each backend's VIP in `mbtest.config.yaml` (see
`mbtest.config.example.yaml`) or `MB_VIA_<BACKEND>=host:port`, and point the VIP at the
backend's tapB port. Set `MB_IMPL=direct` to run the identical suite with no middlebox.

## Running

```bash
cd tests/middlebox
docker compose -f lab/docker-compose.yml --profile smoke up -d   # silo, ceph-rgw, taps, echo, null MB
lab/seed.sh
lab/tls/gen.sh && python lab/middlebox/haproxy/gen.py   # haproxy.cfg (tuned, TLS) + haproxy-default.cfg
clients/install.sh                                               # pinned clients, legacy SDKs, s3-tests
pip install -r requirements.txt
MB_IMPL=null MB_BACKENDS=silo,ceph-rgw,echo pytest
MB_IMPL=haproxy MB_BACKENDS=silo,ceph-rgw,echo pytest
MB_IMPL=null pytest -m "not policy"                                      # pure forwarder: transparency only
MB_IMPL=haproxy-tls MB_BACKENDS=silo,ceph-rgw pytest                     # TLS client leg incl. the client matrix
MUTANT=resign docker compose -f lab/docker-compose.yml --profile mutant up -d --force-recreate mb-mutant
MB_IMPL=mutant MB_WIRE_MODE=resign pytest -m "not policy and not clients"  # re-signing reference
MUTANT=firewall docker compose -f lab/docker-compose.yml --profile mutant up -d --force-recreate mb-mutant
MB_IMPL=mutant MB_BACKENDS=silo pytest tests/test_rules.py              # every scenario (control API)
MB_IMPL=<product> MB_RULES=read-only pytest tests/test_rules.py          # a product configured with one scenario
MB_IMPL=mutant MB_SPLIT_NODES=lab MB_BACKENDS=ceph-rados,ceph-rados-b pytest -m split   # with MUTANT=split
MB_IMPL=mutant MB_THROTTLE=slowdown pytest -m throttle                   # with MUTANT=throttle THROTTLE_STYLE=slowdown
python tools/mutation.py --policy --docker                               # policy mutation score (fw-* variants)
pytest -m faults        # toxiproxy; one run at a time (shared toxics)
pytest -m load          # warp, MB_WARP_DURATION=8s per run
pytest -m slow          # large objects, MB_LARGE_MIB / MB_LARGE_PARTS
python tools/report.py results/<file>.jsonl --html report.html
python tools/compare.py results/null-*.jsonl results/haproxy-*.jsonl     # what changed with the swap
python tools/mutation.py --backends silo,echo                            # suite self-test
python tools/s3tests.py --backend silo --impl haproxy                    # ceph/s3-tests, direct vs via
python tools/mint.py --backend silo --impl haproxy                       # storj gateway-mint, direct vs via
python tools/baseline.py results/direct-A.jsonl,results/direct-B.jsonl  # refresh expected failures
```

Useful selectors: `MB_STYLES=all` (every addressing style), `MB_CASES=prefix1,prefix2`, `MB_CLIENTS=boto3,s3cmd`,
`-m "not clients"`.

## Coverage against the conformance research report (branch `claude/vigilant-maxwell-ohpejh`)

The report is `docs/research/s3-proxy-conformance-testing.md` on that branch.

| report | what | covered by |
|---|---|---|
| F1 combine several tools | raw corpus + SDK/CLI matrix + ceph/s3-tests + echo probes | all suites |
| F2, C11 ceph/s3-tests direct vs proxied | pinned commit, two configs, junit diff ("proxied failures ⊆ direct failures") | `tools/s3tests.py` |
| F3 Mint-style multi-SDK matrix | own adapters (boto3, aws-sdk-go-v2, minio-go, js v3, java v2/v1, awscli v1/v2, s3cmd, rclone, s5cmd, mc, warp; over HTTP and TLS; checksum defaults, legacy and payload-signing-disabled configurations) plus storj gateway-mint for PHP, Ruby, minio-js/py/java | `tests/test_client_matrix.py`, `harness/clients.py`, `tools/mint.py` |
| F4 raw-REST SDK-free client | `harness/rawhttp.py` + `harness/sigv4.py`; every dialect case is byte-exact | `tests/test_dialects.py`, `tests/test_payload_modes.py` |
| F5, C12 differential + state before/after | direct vs via per cell; bucket state snapshot after every mutating case; client matrix post-state | `harness/cases.py`, `harness/state.py` |
| F6 AWS S3 as reference | supported by configuration (TLS endpoint + region), not run (decision: not now) | `mbtest.config.example.yaml` |
| F7 complementary backends | 11 S3 backends in the lab (MinIO, SILO, Ceph RGW on dbstore and on RADOS, Garage, SeaweedFS, RustFS, versitygw, CloudServer, s3proxy with and without virtual hosting); smoke tier runs silo + ceph-rgw | `lab/docker-compose.yml` |
| F8, C10 error pass-through, expected-failure lists | `op-*` cases for operations backends often lack (lifecycle, website, select, torrent, ...) compared byte for byte; `baselines/<backend>.json` | `harness/corpus.py`, `tools/baseline.py` |
| F9, C13 echo / parse-reporting origin | strict RFC 9112 echo; valid probes must keep their parse, ambiguous probes must never smuggle | `harness/echo.py`, `tests/test_parse_differential.py` |
| F10, C1–C5 SigV4 integrity | Host unchanged (topology + wire), 9 addressing styles, key/path encodings, query edge cases, presigned with signed Content-Type / meta, allow-listed added headers (benign mutants) | `tests/test_00_topology.py`, dialect corpus, `tools/mutation.py` |
| F11, C6–C8 aws-chunked + trailers | signed/unsigned/trailer modes, chunk-size ladder (8 KiB, odd, 1 chunk, 17 B), decoded-length lies, CL vs TE, HTTP-level trailers | `harness/corpus_payload.py` |
| F12, C9 SDK checksum defaults | `WHEN_SUPPORTED` (default) and `WHEN_REQUIRED` configs, plus legacy SDKs from before the change (boto3 1.35.99, awscli 1.36.40 / 2.22.35, js 3.726.1, java 2.29.52, go s3 v1.72.3) | `harness/clients.py`, `versions.lock` |
| open question 4 (TLS, reuse, smuggling) | keep-alive, pipelining, Expect early reject, half-close, cross-wiring, desync probes, stale pooled connections; TLS 1.2/1.3 client leg with SNI forms and close_notify half-close (the whole suite, client matrix included, runs over it with `MB_IMPL=haproxy-tls`); HTTP/2 not planned for now | `tests/test_http_framing.py`, `tests/test_concurrency.py`, `tests/test_faults.py`, `tests/test_tls.py`, probes |

## Self-validation

`tools/mutation.py` runs the suite against `lab/middlebox/mutant/mutant.py` once per injected
defect (path normalization, header merging, Host rewrite, added x-amz header, dropped checksum
headers, Expect stripping, 100 swallowing, re-framing, dropped trailers, gzip, truncation,
cross-wiring, status rewrite, CL.TE leniency). Every defect must be killed. Three benign
transformations the wire rules allow (`X-Forwarded-For`, lower-case header names, HTTP re-chunking)
must **not** be flagged, which guards against false positives. The re-signing reference
(`MUTANT=resign`) validates resign mode: green in `MB_WIRE_MODE=resign`, and flagged by the wire oracle
in passthrough mode.

Firewall rules: `tools/mutation.py --policy` runs `tests/test_rules.py` against the reference
firewall and 9 faulty variants (presigned PUT leak, anonymous = no Authorization header, multi-delete
as write, ignored copy source, first query parameter only, vhost bucket ignored, path normalization,
expiry extension, method override): **9/9 killed** (8 on silo; path normalization on ceph-rgw, since
silo rejects dot-segment keys), control green (`reports/mutation-policy.md`).

Last run (2026-12-10, silo + echo, smoke test set incl. faults; `reports/mutation.md`): control passes, **16/16 defects killed**,
3/3 benign transformations accepted; see `reports/mutation-defects.md` and
`reports/mutation-benign.md`. The benign `rechunk` control first exposed a lenient chunk-size
parser in the mutant itself (`0x10`, `-5` accepted and re-encoded, smuggling a request to the
strict origin); the reference mutant now parses `1*HEXDIG` only.

## CI

`.github/workflows/middlebox.yml`: on pull requests touching `tests/middlebox`, the smoke tier
(transport, payload, smoke dialect subset, parse probes) on silo + ceph-rgw + echo, against null
(gating: the harness self-test, without `policy`) and haproxy (reported, with `tests/test_policy.py`).
Nightly or manual: all backends and clients, direct + null (without `policy`) + haproxy, a resign-mode
run against the re-signing reference, the swap comparison, baseline check, mutation score (gating) and
ceph/s3-tests direct vs via.
