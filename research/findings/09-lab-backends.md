# 09 — Lab backends: S3 servers we can actually run

Research date: 2026-12-09. Purpose: pick backends for a lab that tests the S3 firewall (BIG-IP, ingress) against
real server behaviour: parser differentials, auth strictness, payload modes. Protocol dialect details are in
`../firewall-tests/findings/06-dialects.md` and are not repeated here. This file covers only what can be obtained, how it is deployed, and
which knobs matter in a lab.

Marking as in `06`: no mark = checked this session against the cited primary source (repo, registry API,
vendor doc); **UNVERIFIED** = not confirmed; **REPORTED** = forum/third-party only.
Registry facts (tags, dates) were read directly from the Docker Hub / quay.io / ghcr.io APIs on 2026-12-09.

---

## 1. Open-source servers: status and versions

| Server | Language / HTTP stack | Current version (date) | Status | Licence | Image / artefact |
|---|---|---|---|---|---|
| **MinIO CE (upstream)** | Go, `net/http` | Last tag `RELEASE.2025-10-15T17-29-55Z` (2025-10-15), source only | **Archived** 2026-04-25 (read-only) | AGPL-3.0 | No official image: `docker.io/minio/minio` returns 404, `quay.io/minio/minio` requires auth (401). Community mirrors exist (e.g. `dappros/minio`, said to be byte-identical to `RELEASE.2025-09-07T16-13-09Z`, REPORTED; check digests) |
| **SILO (pgsty, ex-`pgsty/minio`)** | Go, MinIO code | `RELEASE.2026-12-07T07-00-00Z` (2026-12-07) | Active community fork | AGPL-3.0-or-later | `docker.io/pgsty/silo:RELEASE.2026-12-07T07-00-00Z` (+ `-distroless`); old name `pgsty/minio` last tag `RELEASE.2026-08-04T00-00-00Z` |
| OtterIO | Go, MinIO code from ~`RELEASE.2021-04-22` (last Apache-2.0 MinIO) | no release shown | Small fork | Apache-2.0 | `soulteary/otterio`, `ghcr.io/soulteary/otterio` |
| OpenMaxIO | — | — | **Console UI fork only**, last update 2025-06-24; no server fork | AGPL-3.0 | n/a |
| MinIO AIStor Free | Go, proprietary MinIO line | needs ≥ `RELEASE.2025-12-20T04-58-37Z` for Free licence | Commercial, free single-node tier | AIStor Free agreement (redistribution prohibited) | `quay.io/minio/aistor/minio` + licence key; anonymous pull now 401 (REPORTED since 2026-09-24) |
| **Ceph RGW** | C++, Boost.Beast frontend | Umbrella 21.2.0 (2026-10-28); Tentacle 20.2.5 (2026-11-02); Squid 19.2.7 (2026-10-12, EOL 2026-12-02) | Active | LGPL-2.1/3 (UNVERIFIED) | `quay.io/ceph/ceph:v21.2.0`, `:v20.2.5`; MicroCeph snap `squid/stable` 19.2.3, `tentacle/candidate` |
| **SeaweedFS** | Go, `net/http`. Signature code header: *"mostly copied from minio implementation"* | 4.57 (2026-12-07) | Active | Apache-2.0 | `chrislusf/seaweedfs:4.57` |
| **Garage** | Rust, hyper, own S3 implementation | v2.6.0 (2026-11-24); v1.3.1 (2026-01-24) | Active | AGPL-3.0 (UNVERIFIED this session) | `dxflrs/garage:v2.6.0` |
| **RustFS** | Rust, hyper; S3 layer = `s3s` crate (feature `minio`) in 1.0.7; `main` is moving to its own `rustfs/gateway` (pre-alpha, "not a fork" of s3s) | 1.0.7 (2026-11-26); 1.0.0 GA was 16 Sep (year not shown on page; UNVERIFIED) | Active | Apache-2.0 | `rustfs/rustfs:1.0.7` |
| **Versity Gateway** | Go, **gofiber v3 / fasthttp** (not `net/http`) | v1.12.0 (2026-12-07) | Active | Apache-2.0 | `versity/versitygw:v1.12.0` |
| **Zenko CloudServer** (Scality) | Node.js; auth via `scality/arsenal` | 9.6.4 / 9.5.14 / 9.4.24 / 9.3.34 / 9.2.45 (all 8–9 Dec 2026) | Active | Apache-2.0 | `ghcr.io/scality/cloudserver:9.6.4`. Docker Hub `zenko/cloudserver` is stale (last 2023-01-10) |
| **OpenStack Swift + s3api** | Python (eventlet) | 2.38.1 (OpenStack 2026.2 "Hibiscus") | Active | Apache-2.0 | `openstackswift/saio:latest` / `:py3` (SAIO all-in-one, updated 2026-12-09) |
| **s3proxy** (gaul) | Java 17+, Jetty | 4.3.0 (2026-11-28) | Active | Apache-2.0 | `andrewgaul/s3proxy:4.3.0` |
| **Apache Ozone S3 gateway** | Java | 2.2.2 (2026-10-30) | Active | Apache-2.0 | `apache/ozone:2.2.2`; compose files in release tarball `compose/ozone` |
| **LocalStack** (AWS emulator) | Python; request parsing from botocore service models | 2026.11.3 (2026-12-09). Last community tag `4.14.0` (2026-02-26); also `s3-community-archive` (2026-03-18) | Since 2026.03.0 an **auth token is required**; free "Hobby" plan is non-commercial only; community repo archived (REPORTED) | Old community code Apache-2.0; current image commercial terms | `localstack/localstack:4.14.0` (last tokenless), `localstack/localstack:2026.11.3` (token) |
| JuiceFS gateway | Go, **MinIO gateway code** (pinned MinIO commit) | not checked | Active | Apache-2.0 (UNVERIFIED) | `juicedata/mount` (UNVERIFIED) |
| Alarik | Swift (language) | `1.0.0-beta-17` on ghcr | Alpha | Apache-2.0 (REPORTED) | `ghcr.io/achtungsoftware/alarik` |

Sources: https://github.com/minio/minio/tags ; https://github.com/pgsty/minio/releases ; https://github.com/pgsty/silo ;
https://github.com/soulteary/otterio ; https://github.com/OpenMaxIO ; https://byteiota.com/minio-docker-hub-quay-anonymous-pull-fix/ (REPORTED dates of Docker Hub deletion 2026-09-11 and quay auth 2026-09-24; registry 404/401 confirmed this session) ;
https://docs.min.io/aistor/installation/container/install/ ; https://www.min.io/legal/aistor-free-agreement ;
https://docs.ceph.com/en/latest/releases/ ; https://snapcraft.io/microceph ;
https://github.com/seaweedfs/seaweedfs/blob/master/weed/s3api/auth_signature_v4.go (header comment) ;
https://garagehq.deuxfleurs.fr/documentation/quick-start/ ; https://github.com/rustfs/rustfs (Cargo.toml at tag `1.0.7`: `s3s = { git = "https://github.com/s3s-project/s3s", … features = ["minio"] }`) ; https://github.com/rustfs/gateway ;
https://github.com/versity/versitygw (go.mod: `gofiber/fiber/v3`, `valyala/fasthttp`) ; https://github.com/scality/cloudserver/releases ;
https://github.com/openstack/swift/blob/master/CHANGELOG ; https://github.com/gaul/s3proxy ;
https://ozone.apache.org/docs/user-guide/client-interfaces/s3/s3-api ;
https://blog.localstack.cloud/the-road-ahead-for-localstack/ ; https://blog.localstack.cloud/localstack-for-aws-release-2026-03-0/ ;
https://juicefs.com/docs/community/guide/gateway/ .

Not inventoried (dead or out of scope): Ceph `ceph/demo` / `ceph/daemon` images (last tags `latest-*-devel` 2024-12-10 on quay, 2021 on Docker Hub — unmaintained, do not use); OpenIO, LeoFS, Riak CS (UNVERIFIED status); NVIDIA AIStore and SUSE s3gw not checked.

---

## 2. Open-source servers: lab configuration knobs

| Server | Min. lab footprint | Addressing (vhost domain) | SigV2 / SigV4 | TLS | Multi-user / policy (read-only identity, per-bucket rights) | Lab awkwardness |
|---|---|---|---|---|---|---|
| SILO / MinIO | 1 container, 1 dir (UNVERIFIED RAM) | Path always; vhost when `MINIO_DOMAIN` set | V2 and V4 both always on (`cmd/signature-v2.go`, `cmd/streaming-signature-v4.go`, `cmd/streaming-v4-unsigned.go`); no V2 off-switch found | Cert/key in `~/.minio/certs` (`--certs-dir`) | Users + IAM policies via `mc admin user/policy`; built-in `readonly`, `readwrite`, `writeonly`; bucket policies; STS | Upstream community console has no admin UI; SILO ships a full console. Upstream has unfixed CVEs (see REPORT D2) — run both upstream-last and SILO to see fixed vs frozen behaviour |
| Ceph RGW | MicroCeph: 1 VM, `microceph disk add loop,4G,3` (3 file-backed OSDs). cephadm: `cephadm bootstrap --single-host-defaults` + raw disks | Path always; vhost when `rgw_dns_name` set | V2 and V4 (all payload modes, see `06` §2.2) | Beast `ssl_port`, `ssl_certificate`, `ssl_private_key`; MicroCeph `enable rgw --ssl-port --ssl-certificate <b64> --ssl-private-key <b64>` | Users via `radosgw-admin`; bucket policies, ACLs; **accounts + IAM API (users, groups, roles, managed/inline policies) since Squid** | Heaviest OSS option (full cluster: MON/MGR/OSD); RGW also serves Swift API and admin API on the same port |
| SeaweedFS | 1 container `weed server -s3` (or `weed mini`) | `-domainName` (comma list, `{bucket}.{domainName}`) | V2 code present (`auth_signature_v2.go`) and V4; toggle UNVERIFIED | `-s3.port.https`, `-cert.file`, `-key.file`, `-cacert.file` | `-s3.config` identities with actions `Read`, `Write`, `List`, `Tagging`, `Admin`, bucket-scoped `Read:bucket1`; `-s3.iam.config` for IAM-style policies + STS | **Zero-config default allows anonymous**; IAM policy file default effect is Allow unless `"defaultEffect": "Deny"` |
| Garage | 1 container, `--single-node --default-bucket`, sqlite | `root_domain` in `[s3_api]`; path always works | **No SigV2**; V4 only | **None on S3 listener** ("a reverse proxy should be used") — TLS must be on BIG-IP or a sidecar | No IAM/policy/ACL; native per-key-per-bucket `--read` / `--write` / `--owner` (`garage bucket allow`) — a direct model of "read-only identity" | No versioning, object lock, policies |
| RustFS | 1 container (runs as UID 10001) | `RUSTFS_SERVER_DOMAINS` | V4; V2: s3s `main` has `enable_sig_v2` **off by default** — state in the 1.0.7 pin UNVERIFIED | `RUSTFS_TLS_PATH` (cert dir) | IAM users/policies, OIDC (MinIO-like admin API `crates/madmin`) | Default creds `rustfsadmin/rustfsadmin`; next release changes S3 HTTP layer (s3s → rustfs/gateway) — pin version |
| Versity Gateway | 1 container, POSIX dir backend | `--virtual-domain` / `VGW_VIRTUAL_DOMAIN` | **No SigV2** (400 `InvalidRequest`) | `--cert`, `--key` | Roles root/admin/userplus/user; bucket ownership; bucket policies with `Condition`; canned bucket ACLs; standalone IAM with inline policies + STS; **`--readonly` global switch** | Root/admin bypass policy evaluation; identities in plain JSON with `--iam-dir` |
| Zenko CloudServer | 1 container, mem or file backend, port 8000 | `restEndpoints` in `locationConfig.json`; vhost fails for IP hosts | V2 + V4 via arsenal (`lib/auth/v2/…` exists; runtime enablement UNVERIFIED) | `certFilePaths` in `config.json` | Accounts in `conf/authdata.json` or `SCALITY_ACCESS_KEY_ID/SECRET`; IAM users/policies need **Vault (proprietary)** (`S3VAULT=vault`); bucket policy support UNVERIFIED | Default creds `accessKey1/verySecretKey1`; exposes `/_/*` admin paths (see `06`) |
| Swift s3api | `openstackswift/saio` single container | `storage_domain` in `[filter:s3api]` | V2 and V4 (`SigV4Mixin`); no toggle found | Swift proxy TLS UNVERIFIED; terminate on BIG-IP | tempauth or Keystone (`s3token`); `s3_acl = true` for S3 ACLs; no bucket policy | **`max_upload_part_num = 1000`** (not 10 000), `min_segment_size` 5 MiB, `allowable_clock_skew = 900`; Swift API on same port |
| s3proxy | 1 container (JVM) | `s3proxy.virtual-host` | **Configurable**: `s3proxy.authorization = aws-v2 \| aws-v4 \| aws-v2-or-v4 \| none` | `s3proxy.secure-endpoint` + `s3proxy.keystore-path/-password` | One identity per properties file; no policies; canned ACLs only | Not a store but a translator (backends: filesystem, transient, S3, Azure, GCS, Swift, sftp); behaviour depends on backend |
| Apache Ozone | docker-compose (OM, SCM, ≥1 datanode, S3G); `--scale datanode=3` in docs | `ozone.s3g.domain.name` | V4 documented; V2 not documented | UNVERIFIED | Non-secure mode: **any access key accepted (no signature check)**; secure mode needs **Kerberos** + `ozone s3 getsecret`; no ACL/bucket policy (Ozone/Ranger model) | Heavy; signature validation only in Kerberized mode |
| LocalStack | 1 container, port 4566 | vhost default `<bucket>.s3.localhost.localstack.cloud`; path fallback | **Signatures not validated by default**; `S3_VALIDATE_SIGNATURES=1`, `S3_SKIP_SIGNATURE_VALIDATION=0` | UNVERIFIED | IAM enforcement separate, plan requirement UNVERIFIED | Auth token needed for current images; emulator, not a storage product |
| JuiceFS gateway | needs JuiceFS metadata engine + object store | `MINIO_DOMAIN` | as MinIO gateway (UNVERIFIED) | UNVERIFIED | `mc admin user/policy` (MinIO IAM) | Duplicates MinIO code — low value |

Sources: https://github.com/minio/minio/blob/master/internal/config/constants.go (`MINIO_DOMAIN`) ;
https://raw.githubusercontent.com/canonical/microceph/main/docs/snap/tutorial/get-started.rst ;
https://raw.githubusercontent.com/canonical/microceph/main/docs/snap/reference/commands/enable.rst ;
https://github.com/ceph/ceph/blob/main/doc/cephadm/install.rst (`--single-host-defaults`) ; https://docs.ceph.com/en/latest/radosgw/frontends/ ;
https://docs.ceph.com/en/latest/radosgw/account/ ; https://github.com/seaweedfs/seaweedfs/blob/master/weed/command/s3.go ;
https://github.com/seaweedfs/seaweedfs/wiki/S3-Configuration ; https://garagehq.deuxfleurs.fr/documentation/reference-manual/configuration/ ;
https://garagehq.deuxfleurs.fr/documentation/reference-manual/s3-compatibility/ ; RustFS `rustfs/src/config/cli.rs` at tag 1.0.7 ;
https://github.com/s3s-project/s3s/blob/main/crates/s3s/src/ops/signature.rs (`enable_sig_v2`) ;
https://github.com/versity/versitygw/wiki/Multi-Tenant , `/VHost`, `/TLS`, `/Differences-from-AWS-S3`, `/Incompatibilities-With-AWS-S3` ;
https://github.com/scality/cloudserver/blob/development/9.6/docs/GETTING_STARTED.rst ;
https://github.com/openstack/swift/blob/master/etc/proxy-server.conf-sample ; https://docs.openstack.org/swift/latest/middleware.html ;
https://github.com/gaul/s3proxy (README; `S3ProxyConstants.java`; `S3ProxyHandler.java` `AuthenticationType.AWS_V2_OR_V4`) ;
https://ozone.apache.org/docs/user-guide/client-interfaces/s3/s3-api ; https://docs.localstack.cloud/aws/services/s3/ .

---

## 3. Commercial on-prem products: free / evaluation builds

| Product | Obtainable build | Terms | Form factor / resources | Usable for an ingress lab? |
|---|---|---|---|---|
| **Dell ECS Community Edition** | GitHub `EMCECS/ECS-CommunityEdition` (not archived per page) — ECS **3.5.0** | ECS Limited-Use Licence: trial/PoC only, no production, no support, **no updates**; lacks encryption | OVA or install script on CentOS; min 4 vCPU / 16 GB RAM / 16 GB + 104 GB disk; docker images `emccorp/ecs-install`, `emccorp/ecs-software-3.5.0` | Yes, but old (3.5, CentOS 7 era): dialect will not match current ObjectScale 4.x |
| **Dell ObjectScale Community Edition** | Dell software-download form (gated; users report "missing user information" errors and links sent by moderators by email) | Free, non-production, no time limit, capacity cap (30 TB in 2022 announcement) | Historic 1.4.0 (2024) needed **OpenShift 4.13/4.14, ≥4 nodes × 192 GiB RAM**. A **4.0 OVA (3.5 GB, 2025-03-11)** is REPORTED; stated 8 vCPU / 64 GB / 50 GB + 1 TB (REPORTED, looks copied from ECS CE) | Possibly (4.0 OVA); availability and single-node support UNVERIFIED |
| Dell PowerScale (OneFS) simulator | Dell download (gated as above) — OneFS 9.12 / **9.13** simulator zip (OVA) | Free simulator (terms UNVERIFIED) | VMware OVA, virtual cluster | Yes for OneFS S3 (supported since 9.0 per `06`, UNVERIFIED) — REPORTED via Dell community, Jan 2026 |
| **NetApp StorageGRID** | **No free download**; "evaluation software" via NetApp registration + support case, aimed at prospects/partners | Eval terms UNVERIFIED | Software nodes on VMware or Linux (containers on RHEL/Ubuntu) — multi-node grid (admin + storage + gateway) | Only via NetApp account team |
| **NetApp ONTAP Select** | Eval OVF from NetApp Evaluation Products Program (login) | **90 days**, not extendable; data inaccessible after expiry | VMware ESXi via **vCenter only**; single node to multi-node; sizing UNVERIFIED | Yes; S3 licence in eval UNVERIFIED |
| **NetApp ONTAP Simulator** | "ONTAP Simulate" on NetApp Support Site (login; 9.17.1 posted, REPORTED) | Tool EULA; best-effort community support | VMware VM | S3 key historically **not** in simulator licence file (REPORTED, 9.8); S3 eval licence via NetApp Evaluation Central (REPORTED) |
| **Cloudian HyperStore** | 45-day free trial (registration + EULA) | 45 days | "Physical hardware or virtual machine", 16 GB RAM, 1 GbE (trial page); other Cloudian pages say 32 GB / 3 nodes min (REPORTED) | Yes; single-node support UNVERIFIED. The 2012 "Community Edition" (100 TB free) is historic |
| **Scality ARTESCA** | 30-day trial OVA by email after form | 30 days, no updates/support (REPORTED); 2023 offer was 90 days | vSphere 7.0U2+, **8 vCPU min (12 rec.), 32 GB RAM min (64 rec.), 600 GB datastore**, static IP, DNS, NTP | Yes |
| Scality RING | No public trial found | — | — | Via sales only. Zenko CloudServer is Scality's open S3 server; that it shares RING's S3 front-end code is UNVERIFIED |
| IBM Cloud Object Storage (ClevOS) | OVAs on IBM FixCentral, "authorization might be required" (IBM rep) | IBM `ibm-cos-vm-iac` project: unsupported, evaluation/demo only | KVM: manager + accesser + 3 slicestors; ClevOS 3.17.2.40 tested; 64 GB RAM reference host | Only with IBM entitlement |
| Hitachi HCP / VSP One Object | HCP-VM exists (v10.0 doc, Nov 2025) but no public eval found; community points to labs.hitachivantara.com (REPORTED) | — | VMware | Via sales only (UNVERIFIED) |
| Nutanix Objects | Nutanix CE 2.1 (AOS 6.8.1) is free; whether Objects deploys on CE: **UNVERIFIED**. Hosted Test Drive includes Objects | CE: non-production | CE needs ≥ 1 bare-metal/nested node; Objects needs Prism Central + worker VMs (heavy) | Unclear |
| Qumulo | Historic free VMware OVA "virtual cluster" (qumulo.com/try); current page shows only cloud marketplace trial and "On-Prem Trial" via partners | UNVERIFIED | VMware OVA | Unclear; cloud trial is not useful for on-prem ingress |
| Pure FlashBlade | **None**; hosted Pure Test Drive / WWT lab only | — | Hosted | No (cannot place BIG-IP in front) |
| VAST Data | **None**; hosted VAST Labs only | — | Hosted | No |

Sources: https://github.com/EMCECS/ECS-CommunityEdition ; https://www.dell.com/community/en/conversations/objectscale/download-a-free-edition-of-dell-objectscale-software-missing-user-information/6887cb7ebee15227786b0d53 (REPORTED) ;
https://www.dell.com/en-au/dt/software-downloads/forms/dell-objectscale.htm (1.4.0 requirements, via search snippet) ;
https://www.dell.com/community/en/conversations/isilon/can-i-get-powerscale-onefs-simulator-download/695dca5fa056e951ee37698d (REPORTED) ;
https://kb.netapp.com/nss/Support_Site/Can_StorageGRID_software_be_downloaded_for_free_on_the_NetApp_Support_Site ;
https://docs.netapp.com/us-en/storagegrid-enable/evaluation-software.html (403 this session; content via search snippet) ;
https://docs.netapp.com/us-en/ontap-select/deploy-evaluation-ontap-select-ovf-template.html (via search snippet) ;
https://kb.netapp.com/on-prem/ontap/Ontap_OS/OS-KBs/Where_can_the_NetApp_ONTAP_9_Simulator_be_downloaded ;
https://community.netapp.com/t5/Simulator-Discussions/S3-License/m-p/442446 (REPORTED) ; https://cloudian.com/free-trial/ ;
https://www.artesca.scality.com/artesca-trial ; https://github.com/IBM/ibm-cos-vm-iac ;
https://community.hitachivantara.com/question/how-download-hcp-simulator (REPORTED) ;
https://next.nutanix.com/community-blog-154/announcing-nutanix-community-edition-2-1-empowering-your-lab-experience-43408 ;
https://purestorage.com/products/file-and-object/flashblade/test-drive.html ; https://community.vastdata.com/t/can-i-use-the-product-before-buying/1404 .

---

## 4. Code lineage (which backends are not independent)

| Family | Members | Shared component | Consequence for the lab |
|---|---|---|---|
| MinIO | MinIO CE (frozen 2025-10), SILO, OtterIO (2021 base), AIStor (proprietary continuation), JuiceFS gateway (MinIO gateway code) | Whole server incl. router, SigV2/V4, streaming decoder | One SILO + one upstream-last build cover the family; OtterIO = 2021 behaviour |
| MinIO-derived auth | **SeaweedFS** | SigV2/SigV4 code "mostly copied from minio" | Signature canonicalisation differentials likely shared with MinIO; routing/HTTP handling is SeaweedFS's own |
| MinIO-shaped, independent code | RustFS | Admin API/`madmin` model, `xl.meta` import; S3 parsing via `s3s` (independent Rust crate) | Different parser, MinIO-like semantics |
| s3s | RustFS 1.0.x; any other `s3s` user (e.g. `s3s-fs`, `s3s-proxy`) | Rust S3 protocol crate | RustFS 1.1 will switch to `rustfs/gateway` — another new parser |
| AWS-model-driven | LocalStack | botocore JSON service models for parsing/serialising | Closest to the AWS wire model, but not real AWS and lax auth by default |
| Scality | Zenko CloudServer, `arsenal` auth library; ARTESCA/RING relationship UNVERIFIED | Node.js | One CloudServer instance represents the open Scality code |
| Independent | Ceph RGW (C++/Beast), Garage (Rust/hyper), Versity (Go/fasthttp), Swift s3api (Python/eventlet), s3proxy (Java/Jetty), Ozone (Java), StorageGRID, ECS/ObjectScale, ONTAP, Cloudian, ARTESCA | — | Each is a distinct parser/auth implementation |

HTTP-layer diversity matters for parser differentials independently of S3 logic: Go `net/http` (MinIO, SILO,
SeaweedFS), Go `fasthttp` (Versity), Rust `hyper` (Garage, RustFS), Boost.Beast (Ceph), Python eventlet/WSGI
(Swift), Node.js `http` (CloudServer), Jetty (s3proxy).

---

## 5. Recommended lab matrix

Core (all containers or one small VM each; can run on one host):

| # | Backend + version | Why |
|---|---|---|
| 1 | **Ceph RGW** Tentacle 20.2.5 or Umbrella 21.2.0 (MicroCeph `tentacle` track or cephadm single host) | Most-deployed open on-prem store; C++/Beast; widest payload-mode support; SigV2 on; IAM accounts (Squid+) allow real read-only users and per-bucket policies; multiplexes Swift/admin on same port |
| 2 | **SILO** `RELEASE.2026-12-07T07-00-00Z` | Maintained MinIO line; Go `net/http`; MinIO IAM (`readonly` policy); MinIO admin/STS endpoints on the S3 port |
| 3 | **MinIO CE upstream last** (`RELEASE.2025-10-15T17-29-55Z`, built from source or a digest-checked mirror) | What customers actually run, frozen with known CVEs; differential vs SILO shows which bugs the firewall must still cover |
| 4 | **Garage** v2.6.0 | Independent Rust implementation; no SigV2; no TLS (BIG-IP must terminate); per-key read/write/owner grants = native read-only identity |
| 5 | **Versity Gateway** v1.12.0 | Go but **fasthttp** HTTP parser (differs from `net/http`); SigV2 rejected; bucket policies with conditions; `--readonly`; vhost flag |
| 6 | **RustFS** 1.0.7 | Rust + `s3s`; MinIO-like IAM; rapidly changing; pin the version |
| 7 | **Zenko CloudServer** 9.6.4 | Only Node.js implementation; Scality code base; `/_/` admin paths |
| 8 | **OpenStack Swift s3api** (SAIO) | Python/eventlet; different limits (1000 parts); S3+Swift on one port; tempauth |
| 9 | **s3proxy** 4.3.0 | Java/Jetty; **switchable auth (`aws-v2`, `aws-v4`, `aws-v2-or-v4`, `none`)** makes it a controllable strictness reference |
| 10 | SeaweedFS 4.57 (optional) | Popular MinIO replacement; MinIO-derived signatures but own HTTP handling; anonymous-by-default trap |

Commercial (add when obtainable; these are the customer targets per `06`):

| Priority | Product | Route |
|---|---|---|
| A | NetApp StorageGRID | NetApp account team (no public eval) |
| A | Dell ObjectScale 4.x / ECS | ObjectScale CE 4.0 OVA via Dell (REPORTED) — ECS CE 3.5 only as fallback |
| B | NetApp ONTAP S3 | ONTAP Select 90-day eval or ONTAP simulator + S3 eval licence |
| B | Scality ARTESCA | 30-day OVA |
| B | Cloudian HyperStore | 45-day trial |
| C | PowerScale OneFS simulator, IBM COS (entitlement), Nutanix Objects | Only if these backends are in scope (decision D2 in REPORT) |

Not recommended as backends: LocalStack (token required since 2026.03; signatures off by default; emulator),
Ozone (Kerberos needed for any signature check), JuiceFS gateway and OtterIO (MinIO code duplicates),
Alarik (alpha), hosted-only offerings (Pure, VAST, Nutanix Test Drive).

Lab-wide notes:
- Several backends accept unsigned or any-key requests by default (SeaweedFS zero-config, Ozone non-secure,
  LocalStack). Configure strict auth explicitly before running auth-strictness tests, or the differential is meaningless.
- Garage has no TLS and Ceph/MicroCeph defaults to port 80: the BIG-IP must terminate TLS for these; re-encrypt
  tests need a sidecar (UNVERIFIED which is simplest).
- Virtual-host tests need wildcard DNS + wildcard certificate per backend domain setting (`MINIO_DOMAIN`,
  `rgw_dns_name`, `root_domain`, `--virtual-domain`, `RUSTFS_SERVER_DOMAINS`, `-domainName`, `storage_domain`,
  `restEndpoints`, `s3proxy.virtual-host`).

---

## 6. Open questions

1. Is a single-node ObjectScale 4.x CE OVA really downloadable and supported? (REPORTED only.)
2. Can we obtain StorageGRID evaluation without a sales engagement? NetApp says registration + approval.
3. Does the ONTAP Select evaluation include the S3 protocol licence?
4. Does RustFS 1.0.7 accept SigV2 by default (s3s revision pinned in that release)?
5. Does Zenko CloudServer share S3 front-end code with RING S3 Connector / ARTESCA?
6. Can Nutanix Objects be deployed on Community Edition?
7. Licences not checked this session: Ceph (LGPL), Garage (AGPL), JuiceFS (Apache).
