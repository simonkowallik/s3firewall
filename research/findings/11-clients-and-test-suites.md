# 11 — S3 client implementations and reusable test suites

Date: 2026-12-09. Scope: which client code bases to drive through the firewall, which existing suites to
reuse, and how to structure the firewall test suite. Wire behaviour per client is in `../firewall-tests/findings/06-dialects.md` §3 and
is not repeated; this file adds verification, popularity evidence, harness recipes and test design.

Method and limits:
- Star counts: GitHub API was not reachable from this session; counts come from the ecosyste.ms mirror
  of GitHub (`https://repos.ecosyste.ms/api/v1/hosts/GitHub/repositories/<owner>/<repo>`), fetched
  2026-12-09. The mirror can lag GitHub by days.
- Downloads: pypistats.org `last_month`, api.npmjs.org `last-month`, crates.io `recent_downloads`
  (90 days), NuGet total. All fetched 2026-12-09. Maven Central and the Go proxy publish no download counts.
- Source facts marked "(src)" were read from the current default branch on 2026-12-09.
  Facts not read from source or vendor documentation are marked UNVERIFIED.
- Nothing was executed against a backend.

---

## 1. Client implementations

### 1.1 Selection rule

A row is a distinct **request-building and signing code base**. Wrappers that use the same code base are
grouped together, for example:

- boto3, AWS CLI v1/v2, aiobotocore, fsspec `s3fs` and ceph `s3-tests` all use botocore;
- rclone, Terraform and Velero all use aws-sdk-go-v2.

Rank considers three things, in order:

1. how much S3-compatible (non-AWS) traffic the code base generates through the applications that embed it;
2. whether its wire behaviour is distinct (payload mode, chunking, addressing, SigV2);
3. raw popularity.

### 1.2 Ranked top 10

| # | Implementation | Lang | Signer / HTTP stack | Main embedders in the S3-compatible world | Popularity evidence (2026-12-09) |
|---|---|---|---|---|---|
| 1 | **botocore** | Python | Own signer: `botocore/auth.py` (SigV4, SigV2 `s3`, presign, POST policy). HTTP: urllib3. CLI v2 can optionally use the CRT transfer client. | boto3, AWS CLI v1/v2, aiobotocore → fsspec s3fs/pandas/Dask, Ansible `amazon.aws`, Airflow, DVC, MLflow; ceph s3-tests; Mint `awscli` | boto3 2,414 M/month and botocore 937 M/month ([pypistats](https://pypistats.org/packages/boto3)). awscli 86 M/month. aws-cli repo 17,396★, boto3 9,946★. |
| 2 | **AWS SDK for Java 2.x** | Java | Own signer (`software.amazon.awssdk.auth.signer` / `http-auth-aws`). HTTP: Apache HttpClient 4 (sync default), URLConnection, Netty (async), or the CRT-based S3 client. | Hadoop S3A ≥ 3.4 → Spark/Hive; Trino; Iceberg `S3FileIO`; newer Elasticsearch `repository-s3`; Kafka tiered storage; Snowflake compat suite; Mint `aws-sdk-java-v2` | 2,636★ ([aws-sdk-java-v2](https://github.com/aws/aws-sdk-java-v2)). Maven Central gives no counts. S3A ≥ 3.4 is on SDK v2 ([hadoop third-party stores](https://hadoop.apache.org/docs/current/hadoop-aws/tools/hadoop-aws/third_party_stores.html)). |
| 3 | **aws-sdk-go-v2** | Go | Own signer: `aws/signer/v4`. HTTP: net/http. | rclone (src: `go.mod` has `aws-sdk-go-v2/service/s3 v1.114.3`), Terraform/OpenTofu `s3` backend, Velero AWS plugin, GitLab Runner, versitygw, warp (partly), Mint `aws-sdk-go-v2` | 3,695★. 6,207 dependent repos ([ecosyste.ms packages](https://packages.ecosyste.ms/api/v1/registries/proxy.golang.org/packages/github.com%2Faws%2Faws-sdk-go-v2%2Fservice%2Fs3)). rclone 61,637★. |
| 4 | **minio-go v7** | Go | Own signer: `pkg/signer` (V2, V4, streaming V4, trailer variants). HTTP: net/http. | `mc` (archived), restic (src: `go.mod` minio-go v7.4.1), Thanos/Mimir/Loki `objstore`, warp, Mint `minio-go`/`mc` | 3,024★. restic 37,729★. `mc` 3,501★ (**archived**, last push 2025-11-20). |
| 5 | **AWS SDK for Java 1.x** | Java | Own signer (`AWSS3V4Signer`, `S3Signer` for V2). HTTP: Apache HttpClient 4. | Hadoop S3A < 3.4, Elasticsearch < 8.x (UNVERIFIED), Presto, many backup/ISV products (UNVERIFIED) | 4,200★. End of support per AWS (UNVERIFIED date in `06`). AWS lists it as "No" for the 2025 checksum defaults ([sdkref](https://docs.aws.amazon.com/sdkref/latest/guide/feature-dataintegrity.html)). Still worth testing because it is the only common client whose **default** is signed aws-chunked (UNVERIFIED). |
| 6 | **AWS SDK for JavaScript v3** | TS/JS | Own signer: `@smithy/signature-v4`. HTTP: `node:https` on Node, `fetch` in browsers. | Node backends; browser uploads (presigned PUT, POST policy, CORS); Mint uses minio-js instead | `@aws-sdk/client-s3` 326.9 M/month ([npm](https://api.npmjs.org/downloads/point/last-month/@aws-sdk/client-s3)). 3,687★. |
| 7 | **s3fs-fuse** | C++ | **Own SigV4/SigV2 signer** (src: `src/curl.cpp` `insertV4Headers`). HTTP: libcurl. | FUSE mounts on Linux, legacy apps, HPC | 10,043★ ([s3fs-fuse](https://github.com/s3fs-fuse/s3fs-fuse)). Packaged in all major distributions (UNVERIFIED). |
| 8 | **s3cmd** | Python | **Own signer** (`S3/Crypto.py`, UNVERIFIED file name). HTTP: http.client. | Admin scripts. Pre-installed on every StorageGRID node as a troubleshooting tool ([NetApp](https://docs.netapp.com/us-en/storagegrid-enable/tools-apps-guides/use-S3cmd-test-demonstrate-S3-access.html)). Mint, versitygw and Garage suites all use it. | 4,915★. 1.21 M/month on PyPI. Last push 2025-10-22. |
| 9 | **AWS SDK for .NET (3.x/4.x)** | C# | Own signer (`AWS4Signer`). HTTP: HttpClient. | Windows ISV and backup tools (UNVERIFIED which ones), AWS Tools for PowerShell | AWSSDK.S3 736 M total NuGet downloads ([NuGet](https://www.nuget.org/packages/AWSSDK.S3)). |
| 10 | **aws-sdk-go v1** (archived) | Go | Own signer: `aws/signer/v4`. HTTP: net/http. | s5cmd (src: `go.mod` v1.44.298), goofys (v1.44.37), geesefs (v1.55.8), older Docker registry/Loki/Terraform | 8,657★; **archived 2025-07-31**. 69,623 dependent repos ([ecosyste.ms](https://packages.ecosyste.ms/api/v1/registries/proxy.golang.org/packages/github.com%2Faws%2Faws-sdk-go)). s5cmd 4,247★. |

### 1.3 Runners-up (distinct code bases)

| Implementation | Lang | Why it matters / evidence |
|---|---|---|
| AWS CRT (`aws-c-auth` + `aws-c-s3`) | C | Signer for mountpoint-s3 (5,807★), the CLI v2 CRT transfer client, the Java CRT S3 client and `boto3[crt]`. Splits transfers into parallel ranged GETs and multipart. mountpoint uploads CRC32C by default (src: `mountpoint-s3/src/cli.rs` `upload_checksums`). AWS documents mountpoint as targeting AWS S3, so use with third-party stores is best-effort. |
| arrow-rs `object_store` | Rust | **Own SigV4 signer** (src: `src/aws/credential.rs`, supports `UNSIGNED-PAYLOAD` and `STREAMING-AWS4-HMAC-SHA256-PAYLOAD`). Used by DataFusion, delta-rs and others. 122 M crate downloads (37 M in 90 days, [crates.io](https://crates.io/crates/object_store)). |
| AWS SDK for C++ | C++ | Used by Arrow C++ / pyarrow `S3FileSystem`, ClickHouse, elbencho (all UNVERIFIED). Default checksum CRC64NVME; AWS documents an MD5 fallback for third-party stores (see `06`). 2,214★. |
| DuckDB `httpfs` | C++ | **Own minimal SigV4 signer**. It signs only `host;x-amz-content-sha256;x-amz-date` over a SHA-256 payload hash (src: `duckdb-httpfs/src/s3fs.cpp`, branch v1.4-andium). duckdb 109 M/month on PyPI, 43,891★. Default `s3_url_style` is `vhost` (UNVERIFIED). |
| AWS SDK for Rust | Rust | `aws-sdk-s3` 123 M crate downloads. Garage's integration tests use it. CRC32 default ([sdkref](https://docs.aws.amazon.com/sdkref/latest/guide/feature-dataintegrity.html)). |
| minio-java / minio-py / minio-js / minio-dotnet | various | Each has its own signer with the same design as minio-go. Stars: 1,309 / 1,079 / 1,148 / 685. minio (PyPI) 11.4 M/month. Mint covers all of them except dotnet. |
| OpenDAL (`reqsign`) | Rust | Own signer. 5,533★. opendal 22.6 M crate downloads. |
| Cyberduck / Mountain Duck (`duck` CLI) | Java | Own S3 stack, derived from JetS3t (UNVERIFIED). 4,942★. Garage's smoke test drives `duck`. |
| fog-aws (Ruby) | Ruby | GitLab Rails object storage. Own signer (UNVERIFIED). |
| AWS SDK PHP / Ruby | PHP / Ruby | 6,207★ / 3,651★. Both in Mint. CRC32 default. |
| Veeam, Commvault, NetBackup, Rubrik | proprietary | The largest on-prem S3 consumers, but black boxes. They can only be tested by running the product (see `06` §3.3). Plan a separate product-level qualification for them. |

### 1.4 Wire defaults verified in this pass (current versions)

These complement `06` §3.6. "Payload" means the `x-amz-content-sha256` value on PutObject/UploadPart.

| Implementation | Addressing default with a custom endpoint | Payload / checksum default | Source |
|---|---|---|---|
| botocore | **Path** unless `addressing_style=virtual`: `force_path_style = addressing_style != 'virtual'` when `endpoint_url` is set. | Plain HTTP: always signs the SHA-256 body. HTTPS: signs the body unless (a) a checksum header is present, or (b) the input is streaming. Default `WHEN_SUPPORTED` puts a CRC32 trailer on streaming uploads. With `WHEN_REQUIRED` there is no checksum header, so the payload is **signed SHA-256**. `payload_signing_enabled` overrides all of this. | src: `botocore/args.py` L829-838, `botocore/auth.py` `S3SigV4Auth._should_sha256_sign_payload` |
| rclone (Go v2) | **Path** (`force_path_style` default true). Provider files for AWS/Aliyun/Tencent etc. set false. | `use_unsigned_payload` defaults to true (provider quirk may override). `use_data_integrity_protections` defaults to false, which sets `RequestChecksumCalculationWhenRequired` and `ResponseChecksumValidationWhenRequired`. So rclone behaves like Go v2 in `WHEN_REQUIRED` mode with UNSIGNED PutObject. | src: `backend/s3/s3.go` L394-410, 608-640, 1611-1615, 1826 |
| minio-go | Auto: path for non-AWS/GCS/Aliyun endpoints. | Checksums (CRC32C, trailer) only when the client is created with `TrailingHeaders: true`. That requires V4. Otherwise none. | src: `api-put-object.go` L365-368, `api.go` L345 |
| s3fs-fuse | **Virtual-hosted** unless `-o use_path_request_style`. Region defaults to `us-east-1`; on failure it retries with the region from the error. | **Signed SHA-256** for PUT and UploadPart. `-o enable_unsigned_payload` switches to `UNSIGNED-PAYLOAD`. Content-MD5 only with `enable_content_md5`. SigV4 only by default; `-o sigv2` forces V2. | src: `doc/man/s3fs.1.in`, `src/curl.cpp` L2411-2471 |
| s5cmd (Go v1) | **Path** on any custom endpoint. Virtual only for the AWS sentinel URL, accelerate and GCS; there is no switch. | Go v1 has no 2025 checksums. Payload is signed SHA-256 (UNVERIFIED). | src: `storage/s3.go` `isVirtualHostStyle` |
| mountpoint-s3 (CRT) | **Virtual-hosted** with `--endpoint-url`. `--force-path-style` switches it. | CRC32C upload checksums when the endpoint "personality" supports them. `--upload-checksums off` disables them. | src: `cli.rs`; [CONFIGURATION.md](https://github.com/awslabs/mountpoint-s3/blob/main/doc/CONFIGURATION.md) |
| AWS SDKs (2025+) | See `06` §3.1. | Default `WHEN_SUPPORTED`. Default algorithm CRC32, except CLI v2 and C++ which use CRC64NVME. Java v1, Go v1 and JS v2 are not affected. Setting: config `request_checksum_calculation` / env `AWS_REQUEST_CHECKSUM_CALCULATION` / JVM `aws.requestChecksumCalculation`; the `response_*` equivalents control response validation. | [sdkref data integrity](https://docs.aws.amazon.com/sdkref/latest/guide/feature-dataintegrity.html) |
| DuckDB httpfs | Not established (UNVERIFIED). | Signed SHA-256 body; signs only 3 headers. | src: `s3fs.cpp` L42-125 |

### 1.5 Driving each client non-interactively

Common to all clients:

- Credentials go in env where possible.
- TLS: give the CA of the BIG-IP client-SSL profile; never disable verification in the main matrix.
- `--debug` (botocore), `-d`/`curldbg` (s3fs), `--dump headers` (rclone) and `--debug` (mc) log the wire
  request. Use them to confirm which matrix cell was actually exercised.

| Impl | Harness form | Endpoint | Path / virtual | Region | Sig version | Checksum WHEN_REQUIRED | TLS |
|---|---|---|---|---|---|---|---|
| botocore (CLI) | `aws s3api put-object --bucket b --key k --body f` / `aws s3 cp` | `--endpoint-url https://vip` or `AWS_ENDPOINT_URL` | `aws configure set default.s3.addressing_style path\|virtual` | `AWS_DEFAULT_REGION` | V4 default. V2: CLI v1 `s3.signature_version s3`; CLI v2 removed V2 (UNVERIFIED). | env `AWS_REQUEST_CHECKSUM_CALCULATION=WHEN_REQUIRED`, `AWS_RESPONSE_CHECKSUM_VALIDATION=WHEN_REQUIRED` | `--ca-bundle ca.pem` / `AWS_CA_BUNDLE`; `--no-verify-ssl` |
| botocore (boto3 program) | `boto3.client('s3', endpoint_url=..., config=Config(...), verify='ca.pem')` | `endpoint_url` | `Config(s3={'addressing_style':'path','payload_signing_enabled':True})` | `region_name` | `Config(signature_version='s3v4'\|'s3')` | `Config(request_checksum_calculation='when_required', response_checksum_validation='when_required')` | `verify=` |
| Java v2 | small JBang/Maven CLI: `S3Client.builder()` | `.endpointOverride(URI)` | `.forcePathStyle(true)` | `.region(Region.of(..))` | V4 only | `.requestChecksumCalculation(RequestChecksumCalculation.WHEN_REQUIRED)` / `.responseChecksumValidation(..)`. Chunked: `S3Configuration.builder().chunkedEncodingEnabled(false)` | JVM trust store (`-Djavax.net.ssl.trustStore`) |
| Go v2 | small Go CLI, or rclone | `o.BaseEndpoint` | `o.UsePathStyle=true` | `config.WithRegion` | V4 (V4A optional) | `o.RequestChecksumCalculation=aws.RequestChecksumCalculationWhenRequired` | `AWS_CA_BUNDLE` or a custom `http.Client` |
| Go v2 via rclone | `rclone copyto f :s3:b/k --s3-provider Other --s3-endpoint https://vip --s3-env-auth` | `--s3-endpoint` | `--s3-force-path-style=true\|false` | `--s3-region` | `--s3-v2-auth` | default is already WHEN_REQUIRED; `--s3-use-data-integrity-protections=true` turns it off; `--s3-use-unsigned-payload=false` | `--ca-cert ca.pem`; `--no-check-certificate` |
| minio-go | small Go CLI: `minio.New(host, &minio.Options{Creds: credentials.NewStaticV4(..), Secure: true, Region: "us-east-1", BucketLookup: minio.BucketLookupPath, TrailingHeaders: false, Transport: tr})` | host arg | `BucketLookupPath\|DNS\|Auto` | `Region` (otherwise a GetBucketLocation probe) | `NewStaticV4`/`NewStaticV2` | `TrailingHeaders:false` gives no checksums | `Transport.TLSClientConfig` |
| minio-go via mc (archived) | `MC_HOST_fw=https://AK:SK@vip mc cp f fw/b/k` | alias URL | `mc alias set fw URL AK SK --path on\|off\|auto` | `--region` on alias (UNVERIFIED) | `--api S3v4\|S3v2` | n/a | `~/.mc/certs/CAs/`; `--insecure` |
| Java v1 | small CLI: `AmazonS3ClientBuilder.standard()` | `.withEndpointConfiguration(new EndpointConfiguration(url, region))` | `.withPathStyleAccessEnabled(true)` | in EndpointConfiguration | `ClientConfiguration.setSignerOverride("S3SignerType")` for V2 (UNVERIFIED) | n/a. `.withChunkedEncodingDisabled(true)` / `.withPayloadSigningEnabled(true)` | JVM trust store |
| JS v3 | node script: `new S3Client({...})` | `endpoint` | `forcePathStyle: true` | `region` | V4 | `requestChecksumCalculation: "WHEN_REQUIRED"`, `responseChecksumValidation: "WHEN_REQUIRED"` | `NODE_EXTRA_CA_CERTS=ca.pem` |
| s3fs-fuse | `s3fs b /mnt -o url=https://vip,use_path_request_style,region=us-east-1,passwd_file=p,dbglevel=info -f`, then POSIX ops (`cp`, `mv`, `rm`, `touch`) | `-o url=` | `use_path_request_style` | `-o region=` | `-o sigv4` / `-o sigv2` | default sends no checksum; `enable_unsigned_payload` / `enable_content_md5` | system CA; `no_check_certificate`, `ssl_verify_hostname=0` |
| s3cmd | `s3cmd -c cfg put f s3://b/k` | `--host=vip:443` | `--host-bucket=vip:443` for path; `--host-bucket=%(bucket)s.vip` for virtual | `--region` / `bucket_location` | default V4; `--signature-v2` | n/a | `--ca-certs=ca.pem`; `--no-check-certificate`, `--no-check-hostname` |
| .NET | `pwsh` with AWS.Tools.S3 (`Write-S3Object -EndpointUrl ...`), or a small C# CLI | `AmazonS3Config.ServiceURL` | `ForcePathStyle=true` | `AuthenticationRegion` | V4 (V2 UNVERIFIED) | `RequestChecksumCalculation=WHEN_REQUIRED` (UNVERIFIED property name); `UseChunkEncoding=false` on PutObjectRequest | OS trust store |
| Go v1 via s5cmd | `s5cmd --endpoint-url https://vip cp f s3://b/k` | `--endpoint-url` / `S3_ENDPOINT_URL` | always path | `AWS_REGION` | V4 only | n/a | system CA; `--no-verify-ssl` |

Recommendation: build one **adapter per implementation**. Each adapter is a tiny CLI with the same contract,
for example:

```
s3op --impl X --op PutObject --bucket --key --file --endpoint --addr path|virtual --checksum default|required --sig v4|v2
```

It prints JSON `{status, error_code, request_ids}`. This keeps the matrix runner implementation-agnostic.
Use the upstream CLIs (aws, rclone, s3cmd, s3fs) only for "real tool" smoke tests, because their
operation sequences differ from the SDK defaults: rclone runs HeadBucket/CreateBucket probes, and mc
runs GetBucketLocation.

---

## 2. Existing conformance / compatibility suites

### 2.1 Summary

| Suite | Licence | Lang / client | Status (2026-12-09) | Size / coverage | Multiple identities | Point at firewall VIP |
|---|---|---|---|---|---|---|
| **ceph s3-tests** | MIT | Python, pytest, **boto3 only**; raw `requests` for POST Object and header tests | **Moved into ceph/ceph** under `src/test/rgw/s3-tests/`. `ceph/s3-tests` is archived; its README says "moved … will no longer be maintained here". Teuthology still clones it. | `test_s3.py` 849 tests (23,339 lines). `test_headers.py` 65. `test_iam.py` 92. `test_sts.py` 41. `test_s3select.py` 38. ≈ 1,085 tests in all. Areas by test-name count: multipart 68, copy 62, delete 65, policy 54, ACL 62, POST Object 37, presign 25. Markers include versioning 71, object_lock 63, lifecycle 55, list_objects_v2 52, bucket_policy 36, conditional_write 30, checksum 17, auth_aws2 21, auth_aws4 14. | **Yes.** Config sections `[s3 main]`, `[s3 alt]`, `[s3 tenant]`, `[iam]`, `[iam root]`, `[iam alt root]`; helpers `get_client`, `get_alt_client`, `get_tenant_client`, `get_unauthenticated_client`, `get_bad_auth_client`, `get_v2_client`. | `[DEFAULT] host`, `port`, `is_secure`, `ssl_verify` → `endpoint_url`. Path-style by default (botocore rule); `fails_with_subdomain` marker. |
| **minio/mint** | Apache-2.0 | Docker image; shell + per-SDK programs | **Archived** (last push 2026-01-08); upstream `minio/minio` is also archived. Fork it to keep using it. | Correctness tests for awscli, aws-sdk-go-v2, aws-sdk-java-v2, aws-sdk-php, aws-sdk-ruby, healthcheck, mc, minio-go, minio-java, minio-js, minio-py, s3cmd, s3select, versioning. `MINT_MODE=core\|full`. Output is `log.json` with PASS/FAIL/NA per function. | **No**: one `ACCESS_KEY`/`SECRET_KEY`. | `SERVER_ENDPOINT=host:port`, `ENABLE_HTTPS=1`, `ENABLE_VIRTUAL_STYLE=1` + `DOMAIN`, `SERVER_REGION`. `healthcheck` and parts of mc target MinIO admin/health paths, which the firewall should block. |
| **versitygw tests** | Apache-2.0 | (a) Go `versitygw test …` (aws-sdk-go-v2). (b) BATS suites driving aws CLI, s3cmd, mc and **REST scripts** (bash/curl hand-built SigV4 requests). | Active (push 2026-12-02); 3,193★ | (a) subcommands `full-flow`, `posix`, `iam`, `access-control`, `s3-iam`, `noacl`, `website-hosting`, `list-buckets-accessible`, … (b) suites per client and per REST operation, tagged by client/feature/header. Has a "direct mode" that compares gateway results with direct-to-S3 results. | (a) `access-control` and IAM tests create users through versitygw admin APIs, so they are gateway-specific (UNVERIFIED). (b) `AWS_ACCESS_KEY_ID[_TWO]`. | `--endpoint`, `--host-style`, `--allow-insecure` ([test.go](https://github.com/versity/versitygw/blob/main/cmd/versitygw/test.go)). BATS: `AWS_ENDPOINT_URL`, `RUN_VERSITYGW=false` ([tests/README.md](https://github.com/versity/versitygw/blob/main/tests/README.md)). Many assertions expect versitygw error text (UNVERIFIED). |
| **Garage** | AGPL-3.0 | Rust integration tests (aws-sdk-s3) + `script/test-smoke.sh` | Active (GitHub mirror `deuxfleurs-org/garage`, branch `main-v2`; primary on git.deuxfleurs.fr) | Rust modules: cors, list, multipart, objects, permissions, postobject, presigned, signature_encoding, simple, ssec, streaming_signature, website. The smoke script (216 lines) drives aws cli, s3cmd, mc, rclone, **duck (Cyberduck)**, **WinSCP**. | Rust tests create keys through the Garage admin API (UNVERIFIED). | The Rust tests spawn their own Garage (tightly coupled). The smoke script is a good template for real-tool smoke tests. |
| **SeaweedFS CI** | Apache-2.0 | GitHub workflow running ceph s3-tests via tox + Go tests in `test/s3/` | Active | `.github/workflows/s3tests.yml` runs an **explicit allow-list** of s3-tests for a non-RGW backend. `s3-go-tests.yml` covers Go cases. | Inherits s3-tests identities. | Reuse the allow-list idea: keep one known-passing test list per backend. |
| s3-tests forks | MIT | Python | gaul/s3-tests (S3Proxy) push 2026-11-29; splunk/s3-tests 2026-07-16; nspcc-dev/s3-tests (NeoFS) 2026-10-01; ceph/java_s3tests 2026-06-10; ceph/go_s3tests stale (2022-11) | Vendor-specific `fails_on_*` markers and fixes | as s3-tests | as s3-tests |
| **Snowflake S3Compat API Test Suite** | Apache-2.0 | Java, AWS SDK Java v2, Maven | Active (push 2026-12-01) | The API set Snowflake needs from an S3-compatible stage: get region (HEAD bucket), Get (range), Put (up to 5 GB single PUT), list with paging > 1,000 objects, copy, delete(s), …, plus perf stats. **Turns SDK default checksums off (WHEN_REQUIRED)**; DeleteObjects carries Content-MD5. | One key plus `NOT_ACCESSIBLE_BUCKET`, which gives built-in negative checks. | `END_POINT`, `REGION_1/2`. Snowflake requires virtual-hosted, HTTPS, no port ([Readme](https://github.com/snowflakedb/snowflake-s3compat-api-test-suite/blob/main/Readme.md); `06` §3.4). |
| Hadoop S3A ITests / ES repository analysis | Apache-2.0 / ES licence | Java | Active | Application-level semantics: rename via copy, directory markers, MPU committers, conditional writes, compare-and-exchange registers. | single (UNVERIFIED) | S3A: `fs.s3a.endpoint`, `fs.s3a.path.style.access` in `auth-keys.xml` (UNVERIFIED). ES: `POST _snapshot/<repo>/_analyze`. |
| **SigV4 test vectors** | Apache-2.0 | data files | Maintained in `awslabs/aws-c-auth/tests/aws-signing-test-suite/{v4,v4a}/<case>/`, `boto/botocore/tests/unit/auth/aws4_testsuite/`, `smithy-rs/aws/rust-runtime/aws-sigv4/aws-signing-test-suite/` (all three reachable 2026-12-09) | Generic-service vectors (`service`), not S3. S3 differs: no double URI-encoding, no path normalization. S3-specific worked examples, including the aws-chunked seed/chunk signatures, are in the S3 API reference "Signature Calculations" pages (UNVERIFIED URL). Case count UNVERIFIED. | n/a | Use them to validate the **crafted-request signer** (§3c), not the firewall. |

### 2.2 Load tools (functional value: concurrency, multipart, keep-alive, 100-continue through TMOS)

| Tool | Licence | Lang / S3 stack | Status | Functional coverage | Identities / proxy |
|---|---|---|---|---|---|
| **warp** | AGPL-3.0 | Go; minio-go (+ aws-sdk-go-v2 credentials) | Active (push 2026-11-02), 827★ | get, put, delete, list, stat, retention, multipart, multipart-put, versioned, zip, snowball, fanout, append, **atomic** (read-after-write consistency checker), mixed. Flags `--checksum`, `--md5`, `--signature=S3V2`, `--range`. Can target several hosts (`--host=a,b`, `--host-select`). ([README](https://github.com/minio/warp/blob/master/README.md)) | One key per run; run several instances for several identities. `--host vip --tls --insecure --region`. |
| elbencho | GPL-3.0 | C++; AWS SDK C++ (UNVERIFIED) | Active (push 2026-11-09), 300★ | PUT/GET/multipart/list/delete, ranged reads | one key; `--s3endpoints` (UNVERIFIED) |
| COSBench | "other" (Intel) | Java; AWS SDK Java v1 adaptor (UNVERIFIED) | **Dead** (last push 2022-08-22) | workload XML | multiple accounts per workstage (UNVERIFIED) |
| s3-benchmark (wasabi) | GPL-3.0 | Go; aws-sdk-go v1 | Stale (2020) | PUT/GET/DELETE | one key |
| dvassallo/s3-benchmark | MIT | Go | Stale (2024), AWS-focused | GET throughput | — |

### 2.3 Reuse verdict

| Need | Reuse | Gap |
|---|---|---|
| Pass-through conformance, botocore | **ceph s3-tests** (in-tree copy in ceph/ceph). Keep a known-passing list per backend, as SeaweedFS does. Run it once direct and once through the VIP, then diff. | botocore only. Its `fails_on_*` markers describe RGW/AWS, not other backends. |
| Pass-through, multiple SDKs | **Mint fork** (minio-go/java/js/py, Go v2, Java v2, PHP, Ruby, awscli, s3cmd, mc) | Single identity. MinIO-specific bits. Archived upstream. |
| Real-tool smoke | Garage `test-smoke.sh` pattern; versitygw BATS | Must be re-targeted at our backends. |
| Policy (RO / bucket / prefix) | Nothing off-the-shelf. s3-tests' `alt` client and bucket-policy tests are the closest model. | **Write it** (§3b). |
| Crafted / malformed requests | versitygw REST scripts (bash SigV4); s3-tests `test_headers.py` (botocore event hooks inject bad headers) | Needs a byte-exact sender (§3c). |
| Load / concurrency | warp | — |

---

## 3. Proposed firewall test-suite structure

### 3.0 Lab topology and invariants

- Three paths:
  - **Direct**: client → backend.
  - **Firewall**: client → BIG-IP VIP → backend.
  - Optional **bypass-mode VIP**: the same virtual server without the policy, which isolates TMOS/HTTP-profile effects.
- **Host is signed.** The VIP name the client uses must reach the backend unchanged, and the backend must
  accept it:
  - MinIO accepts any Host for path-style; for virtual-hosted it needs `MINIO_DOMAIN`.
  - RGW: `rgw_dns_name` / zonegroup hostnames.
  - Garage: `root_domain`.
  - Alternatively, give the VIP and the backend the same FQDN through split DNS.
  - Forward-proxy settings (`HTTPS_PROXY`) are the wrong model; use them only to record traffic with mitmproxy.
- **Identity model.** The firewall holds no secrets (REPORT §2.2), so test identities are the backend's
  real access keys:
  - `rw` (full rights on the backend);
  - `ro`, `bkt`, `pfx`: also backend-RW where possible, so that **only the firewall** restricts them;
  - `ro-backend`: read-only at the backend too, as a differential control;
  - `anon` (no auth).
- Every test records: the firewall decision (log/iRule variable), the HTTP status and S3 error code seen
  by the client, and the backend's **post-state** (object present / ETag / version list, checked through
  the direct path with `rw`). A deny is a pass only if the post-state is unchanged.

### 3.a Protocol conformance pass-through

| Item | Content |
|---|---|
| Goal | The firewall must not break valid traffic, for each client × backend. |
| Method | Run s3-tests (known-passing list), the Mint fork and the adapter "core-op" script: (1) direct and (2) through the VIP with the identity whose policy allows everything. **Expected: identical PASS sets.** Any test that passes direct and fails via the VIP is a firewall defect. |
| Core-op script (per adapter) | ListBuckets, Create/HeadBucket, Put (0 B, 1 B, 5 MiB, 64 MiB), Get (full, range, conditional), Head, ListObjectsV2 (prefix, delimiter, paging, `encoding-type=url`), ListObjects V1, Copy (same/other bucket, metadata REPLACE), MPU (create/part/copy-part/list-parts/complete/abort), DeleteObject, DeleteObjects (quiet / non-quiet), tagging get/put, presigned GET/PUT (botocore/JS), POST Object (botocore `generate_presigned_post` + `requests`), versioning on → ListObjectVersions → versioned GET/DELETE, object-lock put/get retention (backends that support it). |
| Key corpus | ASCII; space; `+`; `%`; `#`; `?`; `//`; leading `/`; `.`, `..` segments; UTF-8 NFC vs NFD; 1024-byte key; `~`; control characters where the backend allows them. Every client × every key, for both Put and List round-trip. |
| Wire-mode assertion | From the firewall log, assert that each run actually produced the intended `x-amz-content-sha256` mode (hex / UNSIGNED / STREAMING-* / trailer), auth carrier and addressing style. A run that silently fell back does not count. |

### 3.b Policy tests

Policies under test:

| Name | Rule |
|---|---|
| P-RO | identity read-only everywhere |
| P-BKT | write allowed only in bucket `w` |
| P-PFX | write allowed only under `w/up/` |
| P-MIX | RO in `a`, RW in `w`, prefix-RW in `p/x/` |

For every operation class × policy × identity, record expected allow/deny:

| Op class | Representative cases (each allowed and denied variant) |
|---|---|
| Read object | Get, Head, range GET, GetObjectTagging/ACL/Attributes, presigned GET by `ro` |
| List | ListObjects V1/V2/Versions with `prefix` inside, outside and spanning the writable prefix (policy decides whether listing is restricted) |
| Write object | PutObject; Put with `x-amz-acl` / grants / tagging / object-lock headers; Put on a key equal to the prefix with no trailing `/`; key `up` vs `up/` vs `up2/`; key reaching the prefix via `..` or `//` (must not match) |
| Delete | DeleteObject; DeleteObject with versionId; **DeleteObjects** with (a) all keys inside, (b) one key outside, (c) duplicate keys, (d) keys XML-escaped or with entity tricks, (e) `<Quiet>`, (f) > 1,000 keys, (g) body larger than the collect limit. Expected for (b): the whole request is denied, never partial (decision for design). |
| Copy | CopyObject with destination inside and source (i) readable, (ii) outside the identity's read scope, (iii) encoded via `x-amz-copy-source` percent-encoding and a `?versionId=` suffix. UploadPartCopy with the same variants; MetadataDirective REPLACE onto self |
| Multipart | Create allowed / denied; UploadPart to an uploadId created by another identity; Complete with a part list; Abort by `ro` (deny); ListMultipartUploads (read); ListParts |
| POST Object | form `key` inside/outside the prefix; `${filename}` substitution; URL bucket ≠ policy bucket ≠ form bucket; `success_action_redirect`; `x-amz-meta-*` and `acl` fields; oversize form |
| Presign | presigned PUT/DELETE generated by `ro` and `bkt` identities (must be denied the same way as header auth) |
| Bucket management | CreateBucket / DeleteBucket / Put{Policy,Acl,Lifecycle,Versioning,Cors,Encryption,ObjectLockConfiguration,Replication,Notification} for RO and BKT identities (deny); Get* equivalents (read) |
| Auth variants | SigV2 header and query; SigV4 header and query; anonymous; streaming signed; trailer; unknown or duplicate auth carriers |
| Non-S3 surface | `/minio/admin/v3/*`, `/minio/health/*`, RGW `/admin/*`, `?Action=` STS/IAM on the S3 port, Garage admin port: deny unless separately allowed |
| Vendor semantics | MinIO `x-minio-extract`/snowball, RGW `?append`, ECS PUT+Range: treated as writes; R2-style `cf-create-bucket-if-missing` |

Oracles:

- deny = firewall 403 S3 XML body **and** backend post-state unchanged;
- allow = same response as direct.

The expected-decision table should be generated from `catalog/access_classes.json` × the policy, so
tests and implementation share one source of truth.

### 3.c Negative / differential crafted requests

Needed capabilities:

- byte-exact request line, headers and body;
- duplicate or case-variant headers;
- odd encodings;
- valid SigV4 computed over **whatever canonical form the backend will compute**;
- signed aws-chunked bodies;
- HTTP/1.1 framing tricks.

| Tool | What it can do | Limits |
|---|---|---|
| Python `botocore.auth.S3SigV4Auth` + `AWSRequest`, then send the bytes with `socket`/`ssl` | Quick valid signatures; can add any signed or unsigned header after signing | `_normalize_url_path` collapses dot-segments, so it cannot sign `..`/`//` keys exactly as RGW/MinIO canonicalize them. No signed aws-chunked (botocore only does unsigned trailer). |
| `awscrt.auth.aws_sign_request` (Python CRT) | `AwsSigningConfig(should_normalize_uri_path=False, use_double_uri_encode=False, signed_body_value=..., signed_body_header_type=...)` gives byte-level control of canonicalization; supports SigV4A (UNVERIFIED parameter names) | Returns a signed `HttpRequest`; serialize it yourself. |
| aws-sdk-go-v2 `v4.Signer.SignHTTP(ctx, creds, req, payloadHash, "s3", region, t, opts)` | Arbitrary payload hash string (e.g. `UNSIGNED-PAYLOAD`, `STREAMING-…`); `DisableURIPathEscaping` | net/http normalizes header case and refuses some malformed requests; send through a raw `net.Conn` instead. |
| Rust `aws-sigv4` | `SigningSettings` for percent-encoding, path normalization, payload checksum kind | — |
| **Own ~150-line SigV4 / SigV2 / chunk signer** (recommended) | Exact control: separate "bytes on the wire" from "canonical request the backend will compute". Validate it against the aws-c-auth vectors and the S3 chunked-upload example. | Must be written and tested once. |
| `curl --aws-sigv4 aws:amz:<region>:s3` (since 7.75.0) | Signs host, `x-amz-date`, `x-amz-content-sha256` and **every `-H` header** (src: `lib/http_aws_sigv4.c`). Real SHA-256 only for GET/HEAD/empty or `--data` POST; uploads (`-T`) get `UNSIGNED-PAYLOAD`. Accepts a user-supplied `x-amz-content-sha256`. | Normalizes the query (max 128 components) and the path (dot-segments unless `--path-as-is`); no presign, no aws-chunked, no SigV2, no duplicate-header control. Good for quick positive cases only. |
| `awscurl` (MIT, 909★) | curl-like SigV4 in Python | same class of limits |
| versitygw `tests/rest_scripts/*.sh` | Hand-built SigV4 requests in bash+openssl per operation | Bash; adapt it. |
| s3-tests `test_headers.py` | Injects bad Content-Length, MD5, Date, Authorization through botocore events | Limited to what botocore can serialize. |
| http-garden (GPL-3.0, 950★) | Differential HTTP/1.1 parser fuzzing across implementations | Not S3-aware; use it for TMOS HTTP-profile-vs-backend framing disagreement (REPORT §2.4). |
| smuggler (MIT), boofuzz (GPL-2.0), RESTler (MIT) | Desync probes, generic fuzzing | Not S3-aware. |
| h2 / `nghttp` | HTTP/2 front-side cases, if the VIP offers h2 | — |

**Differential method.** Send each crafted request twice: direct to the backend and via the VIP. Compare:

1. the backend's action, via post-state and backend audit/ops log;
2. the firewall's classified operation, bucket, key and decision.

A defect is any case where the firewall classifies differently from the backend's actual action
(REPORT §2.4), regardless of status code. The corpus is generated from `findings/01`, `02`, `04`, `05` and `07`:

- duplicate or encoded sub-resources;
- multiple markers;
- `x-id` mismatch;
- unsigned `x-amz-*` headers;
- `STREAMING-UNSIGNED-PAYLOAD-TRAILER`;
- POST bucket mismatch;
- chunk-size lies;
- `Content-Length` together with `Transfer-Encoding`;
- an absolute-URI request line;
- a Host vs `:authority` mismatch.

### 3.d Matrix and sizing

Dimensions:

| Dim | Values (full) | Notes |
|---|---|---|
| Implementation | 10 (§1.2) + optional CRT, object_store | |
| Backend | MinIO (last community release or AIStor), Ceph RGW, Garage, SeaweedFS, versitygw, RustFS (36,811★, UNVERIFIED maturity), + commercial StorageGRID, ECS/ObjectScale, ONTAP S3 as available ≈ 8 | Community MinIO is archived; pin a version. |
| Addressing | path, virtual | Virtual needs wildcard DNS + backend domain config. |
| Transport | HTTPS, HTTP | HTTP changes payload mode (botocore, minio-go). |
| Checksum mode | default (WHEN_SUPPORTED), WHEN_REQUIRED | AWS SDK v2-generation rows only. |
| Sig | V4, V2 | Only s3cmd, minio-go, botocore (v1 CLI), s3fs, Java v1. |
| Identity × policy | rw/allow-all, ro, bkt, pfx (+ anon) | 4–5 |
| Scenario | ≈ 25 core ops (3a) + ≈ 35 policy cases (3b) ≈ 60 | |

**Full matrix estimate.**

1. Client configurations:
   - AWS-SDK-family rows (botocore, Java v2, Go v2, Java v1, JS v3, .NET): 2 addressing × 2 transport ×
     (2 checksum modes for the five with 2025 defaults, 1 for Java v1) = 8 each for five rows + 4 for
     Java v1 = 44;
   - the other four rows: 4 each, plus V2 variants for 3 of them = 19;
   - total ≈ **63 client configurations**.
2. × 8 backends ≈ 500.
3. × 4 identities ≈ 2,000 combinations.
4. × ≈ 60 scenarios ≈ **120,000 executions**.
5. × 2 for direct-vs-VIP differential ≈ 240,000.

At about 0.1–0.3 s per operation this is roughly 7–20 hours sequential. It parallelizes per backend.
This total excludes the s3-tests/Mint runs (~1,100 + Mint per backend × 2 paths) and the crafted corpus
(several hundred cases × backends × 2).

**Minimal viable subset** (covers every distinct wire mode at least once):

| Impl (adapter) | Configurations | Wire modes covered |
|---|---|---|
| botocore | HTTPS default (trailer CRC32); HTTPS WHEN_REQUIRED (signed SHA-256); virtual-hosted default; presign + POST policy | trailer, signed hex, virtual, query auth, form auth |
| Java v2 | HTTPS default; WHEN_REQUIRED + chunked off | aws-chunked/trailer from a second implementation; Expect 100-continue |
| Go v2 (own adapter; rclone smoke) | HTTPS WHEN_REQUIRED + UNSIGNED PutObject (rclone defaults) | UNSIGNED-PAYLOAD, `x-id` |
| minio-go | HTTPS (UNSIGNED); **HTTP (STREAMING-AWS4-HMAC-SHA256-PAYLOAD)** | signed streaming chunks, GetBucketLocation probe |
| Java v1 | HTTPS default | signed aws-chunked default (UNVERIFIED) |
| s3cmd | V4; V2 | SigV2 header auth, `?location` |

That gives **11 client configurations** (botocore 3, Java v2 2, Go v2 1, minio-go 2, Java v1 1,
s3cmd 2; presign and POST are scenarios, not configurations). They run across **3 backends** (MinIO,
Ceph RGW, plus one of Garage, versitygw or the commercial target) and 4 identities, over 60 scenarios:

```
11 × 3 × 4 × 60 ≈ 7,900 executions (× 2 with differential)
```

Add per backend:

- s3-tests known-pass list, direct and via the VIP;
- Mint core, direct and via the VIP;
- the crafted corpus, direct and via the VIP;
- one warp `mixed` run plus one `atomic` run through the VIP.

Next additions, in order: s3fs-fuse (virtual default, POSIX op mix), JS v3 (browser POST/CORS), .NET,
the virtual-hosted column for all rows, then the remaining backends.

---

## 4. Open questions

1. Can commercial backends (StorageGRID, ECS/ObjectScale, ONTAP S3) be obtained for the lab? Eval VMs exist for some (UNVERIFIED). Without them the matrix is OSS-only, while the product targets commercial stores.
2. Which pinned build should represent MinIO? Community `minio/minio` is archived (last push 2026-04-24); AIStor is the maintained product.
3. Should the firewall's decision log expose the classified tuple (operation, bucket, key, auth carrier, payload mode)? The harness needs it for wire-mode assertions and differential classification.
4. Java v1 and .NET payload and V2 defaults are UNVERIFIED. Confirm them from source before relying on those rows for the signed-aws-chunked coverage.
5. Veeam and other backup products: do they need a product-level qualification track? They cannot be driven by the adapter harness.
6. Licences: Mint is Apache-2.0, and s3-tests and versitygw are permissive. warp and Garage are AGPL-3.0 and elbencho is GPL-3.0. Running them unmodified is fine; redistributing a modified harness needs review.
