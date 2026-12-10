# S3 middlebox conformance: haproxy

- run `ac4e57` label **haproxy** impl `haproxy` git `4994fef`

## Totals

| backend | cases | ok | backend findings | MB defects | divergent | wire diffs |
|---|---|---|---|---|---|---|
| cloudserver | 522 | 476 | 38 | 2 | 6 | 6 |
| garage | 522 | 470 | 46 | 4 | 2 | 6 |
| rustfs | 522 | 473 | 43 | 4 | 2 | 6 |
| s3proxy | 522 | 454 | 60 | 0 | 8 | 6 |
| seaweedfs | 522 | 488 | 28 | 6 | 0 | 6 |
| versitygw | 522 | 474 | 42 | 6 | 0 | 6 |

## Middlebox failures (40)

- **put-key-unicode-raw-utf8** [path] on garage: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [vhost] on garage: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [path] on garage: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [vhost] on garage: request not seen by the backend-side tap
- **put-meta-120-headers** [path] on garage: request not seen by the backend-side tap
- **put-meta-120-headers** [vhost] on garage: request not seen by the backend-side tap
- **P13-cl-and-te** [path] on cloudserver: direct=ERR TransportError("ConnectionResetError(104, 'Connection reset by peer')") via=411 MissingContentLength transport: direct=ERR TransportError("ConnectionResetError(104, 'Connection reset by peer')") via=411 MissingContentLength
- **P13-cl-and-te** [vhost] on cloudserver: direct=ERR TransportError("ConnectionResetError(104, 'Connection reset by peer')") via=411 MissingContentLength transport: direct=ERR TransportError("ConnectionResetError(104, 'Connection reset by peer')") via=411 MissingContentLength
- **P13-cl-and-te** [path] on s3proxy: direct=400 InvalidRequest via=200 status: direct=400 InvalidRequest via=200; state: keys direct-only=[] via-only=['p']
- **P13-cl-and-te** [vhost] on s3proxy: direct=400 InvalidRequest via=200 status: direct=400 InvalidRequest via=200; state: keys direct-only=[] via-only=['p']
- **put-key-unicode-raw-utf8** [path] on seaweedfs: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [vhost] on seaweedfs: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [path] on seaweedfs: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [vhost] on seaweedfs: request not seen by the backend-side tap
- **put-meta-120-headers** [path] on seaweedfs: request not seen by the backend-side tap
- **put-meta-120-headers** [vhost] on seaweedfs: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [path] on rustfs: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [vhost] on rustfs: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [path] on rustfs: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [vhost] on rustfs: request not seen by the backend-side tap
- **put-meta-120-headers** [path] on rustfs: request not seen by the backend-side tap
- **put-meta-120-headers** [vhost] on rustfs: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [path] on versitygw: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [vhost] on versitygw: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [path] on versitygw: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [vhost] on versitygw: request not seen by the backend-side tap
- **put-meta-120-headers** [path] on versitygw: request not seen by the backend-side tap
- **put-meta-120-headers** [vhost] on versitygw: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [path] on cloudserver: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [vhost] on cloudserver: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [path] on cloudserver: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [vhost] on cloudserver: request not seen by the backend-side tap
- **put-meta-120-headers** [path] on cloudserver: request not seen by the backend-side tap
- **put-meta-120-headers** [vhost] on cloudserver: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [path] on s3proxy: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [vhost] on s3proxy: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [path] on s3proxy: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [vhost] on s3proxy: request not seen by the backend-side tap
- **put-meta-120-headers** [path] on s3proxy: request not seen by the backend-side tap
- **put-meta-120-headers** [vhost] on s3proxy: request not seen by the backend-side tap

## Optimization evidence (backend-side connections)

No metrics recorded.

## Conformance matrix

| suite | case | style | cloudserver | garage | rustfs | s3proxy | seaweedfs | versitygw | source |
|---|---|---|---|---|---|---|---|---|---|
| dialects | listbuckets | path | ok | ok | ok | ok | ok | ok | all clients |
| payload | P1-unsigned-payload | path | ok | ok | ok | ok | ok | ok | rclone PutObject, CLI v2 WHEN_REQUIRED, JS v3 WHEN_REQUIRED |
| dialects | listbuckets | vhost | ok | ok | ok | ok | ok | ok | all clients |
| payload | P1-unsigned-payload | vhost | ok | ok | ok | ok | ok | ok | rclone PutObject, CLI v2 WHEN_REQUIRED, JS v3 WHEN_REQUIRED |
| dialects | headbucket | path | ok | ok | ok | ok | ok | ok | rclone, restic, s5cmd |
| payload | P2-hex-sha256 | path | ok | ok | ok | ok | ok | ok | boto3/CLI v1, s3cmd, s5cmd, Go v2 |
| dialects | headbucket | vhost | ok | ok | ok | ok | ok | ok | rclone, restic, s5cmd |
| payload | P2-hex-sha256 | vhost | ok | ok | ok | ok | ok | ok | boto3/CLI v1, s3cmd, s5cmd, Go v2 |
| dialects | headbucket-slash | path | ok | ok | ok | ok | ok | ok | s3cmd/minio-go style |
| payload | P3-unsigned-trailer-crc32 | path | ok | ok | ok | ok | ok | ok | JS v3 stream body, Java v2 async UploadPart |
| dialects | headbucket-slash | vhost | ok | ok | ok | ok | ok | ok | s3cmd/minio-go style |
| payload | P3-unsigned-trailer-crc32 | vhost | ok | ok | ok | ok | ok | ok | JS v3 stream body, Java v2 async UploadPart |
| dialects | location | path | ok | ok | ok | ok | ok | ok | s3cmd, AWS SDKs |
| payload | P3b-unsigned-trailer-te | path | ok | ok | ok | ok | ok | ok | JS v3 (TE: chunked, no CL) |
| dialects | location | vhost | ok | ok | ok | ok | ok | ok | s3cmd, AWS SDKs |
| payload | P3b-unsigned-trailer-te | vhost | ok | ok | ok | ok | ok | ok | JS v3 (TE: chunked, no CL) |
| dialects | location-slash-empty | path | ok | ok | ok | ok | ok | ok | minio-go (probe before first use) |
| payload | P4-unsigned-trailer-crc64 | path | ok | ok | ok | ok | ok | ok | AWS CLI v2 CRT s3 cp |
| dialects | location-slash-empty | vhost | ok | ok | ok | ok | ok | ok | minio-go (probe before first use) |
| payload | P4-unsigned-trailer-crc64 | vhost | ok | ok | ok | ok | ok | ok | AWS CLI v2 CRT s3 cp |
| dialects | createbucket | path | ok | ok | ok | ok | ok | ok | botocore, Go v2, Java v2 (no trailing slash) |
| payload | P5-wrong-trailer | path | ok | ok | ok | ok | ok | ok | negative |
| dialects | createbucket | vhost | ok | ok | ok | ok | ok | ok | botocore, Go v2, Java v2 (no trailing slash) |
| payload | P5-wrong-trailer | vhost | ok | ok | ok | ok | ok | ok | negative |
| dialects | createbucket-slash | path | ok | ok | ok | ok | ok | ok | s3cmd mb, minio-go, JS v3 |
| payload | P6-signed-chunks | path | ok | ok | ok | ok | ok | ok | minio-go over HTTP, Java v2 WHEN_REQUIRED |
| dialects | createbucket-slash | vhost | ok | ok | ok | ok | ok | ok | s3cmd mb, minio-go, JS v3 |
| payload | P6-signed-chunks | vhost | ok | ok | ok | ok | ok | ok | minio-go over HTTP, Java v2 WHEN_REQUIRED |
| dialects | createbucket-locconstraint-us-east-1 | path | ok | B:400 InvalidRequest | ok | ok | ok | B:400 InvalidLocationConstraint | clients that always send LocationConstraint |
| payload | P6b-signed-chunks-te | path | ok | ok | ok | ok | ok | ok | crafted |
| dialects | createbucket-locconstraint-us-east-1 | vhost | ok | B:400 InvalidRequest | ok | ok | ok | B:400 InvalidLocationConstraint | clients that always send LocationConstraint |
| payload | P6b-signed-chunks-te | vhost | ok | ok | ok | ok | ok | ok | crafted |
| dialects | createbucket-locconstraint-US | path | B:400 InvalidLocationConstraint | B:400 InvalidRequest | B:400 InvalidLocationConstraint | ok | ok | B:400 InvalidLocationConstraint | s3cmd (bucket_location = US default) |
| payload | P7-bad-chunk0-sig | path | ok | ok | ok | ok | ok | ok | negative |
| dialects | createbucket-locconstraint-US | vhost | B:400 InvalidLocationConstraint | B:400 InvalidRequest | B:400 InvalidLocationConstraint | ok | ok | B:400 InvalidLocationConstraint | s3cmd (bucket_location = US default) |
| payload | P7-bad-chunk0-sig | vhost | ok | ok | ok | ok | ok | ok | negative |
| dialects | createbucket-existing | path | ok | ok | ok | ok | ok | ok | rclone (CreateBucket before every upload) |
| payload | P7b-bad-final-chunk-sig | path | ok | ok | ok | ok | ok | ok | negative (Ceph accepted it in the lab) |
| dialects | createbucket-existing | vhost | ok | ok | ok | ok | ok | ok | rclone (CreateBucket before every upload) |
| payload | P7b-bad-final-chunk-sig | vhost | ok | ok | ok | ok | ok | ok | negative (Ceph accepted it in the lab) |
| dialects | deletebucket-slash | path | ok | ok | ok | ok | ok | ok | s3cmd rb, minio-go, JS v3 |
| payload | P8-signed-trailer | path | B:400 BadRequest | B:400 InvalidRequest | ok | ok | ok | ok | Java v2 sync PutObject default, minio-go TrailingHeaders |
| dialects | deletebucket-slash | vhost | ok | ok | ok | ok | ok | ok | s3cmd rb, minio-go, JS v3 |
| payload | P8-signed-trailer | vhost | B:400 BadRequest | B:400 InvalidRequest | ok | ok | ok | ok | Java v2 sync PutObject default, minio-go TrailingHeaders |
| dialects | list-v1 | path | ok | B:200 | ok | ok | ok | ok | s3cmd ls (V1) |
| payload | P9a-decoded-len-plus | path | B:200 | ok | ok | ok | ok | ok | negative |
| dialects | list-v1 | vhost | ok | B:200 | ok | ok | ok | ok | s3cmd ls (V1) |
| payload | P9a-decoded-len-plus | vhost | B:200 | ok | ok | ok | ok | ok | negative |
| dialects | list-v1-slash | path | ok | B:200 | ok | ok | ok | ok | s3cmd ls (V1) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P9b-decoded-len-minus | path | ok | ok | ok | ok | ok | ok | negative |
| dialects | list-v1-slash | vhost | ok | B:200 | ok | ok | ok | ok | s3cmd ls (V1) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P9b-decoded-len-minus | vhost | ok | ok | ok | ok | ok | ok | negative |
| dialects | list-v1-slash-delim | path | ok | B:200 | ok | ok | ok | ok | s3cmd: GET /b/?delimiter=%2F |
| payload | P10-wrong-md5 | path | ok | ok | ok | ok | ok | ok | negative |
| dialects | list-v1-slash-delim | vhost | ok | B:200 | ok | ok | ok | ok | s3cmd: GET /b/?delimiter=%2F |
| payload | P10-wrong-md5 | vhost | ok | ok | ok | ok | ok | ok | negative |
| dialects | list-v1-slash-delim-slash | path | ok | B:200 | ok | ok | ok | ok | s3cmd: GET /b/?delimiter=%2F + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P11-wrong-crc32-header | path | ok | ok | ok | ok | ok | ok | negative |
| dialects | list-v1-slash-delim-slash | vhost | ok | B:200 | ok | ok | ok | ok | s3cmd: GET /b/?delimiter=%2F + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P11-wrong-crc32-header | vhost | ok | ok | ok | ok | ok | ok | negative |
| dialects | list-v2-cli-order | path | ok | ok | ok | ok | ok | ok | AWS CLI v1/v2 s3 ls |
| payload | P12-plain-te-unsigned | path | ok | ok | ok | ok | ok | ok | curl -T -, generic HTTP stacks |
| dialects | list-v2-cli-order | vhost | ok | ok | ok | ok | ok | ok | AWS CLI v1/v2 s3 ls |
| payload | P12-plain-te-unsigned | vhost | ok | ok | ok | ok | ok | ok | curl -T -, generic HTTP stacks |
| dialects | list-v2-cli-order-slash | path | ok | ok | ok | ok | ok | ok | AWS CLI v1/v2 s3 ls + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P12b-plain-te-hex | path | ok | ok | ok | ok | ok | ok | generic HTTP stacks |
| dialects | list-v2-cli-order-slash | vhost | ok | ok | ok | ok | ok | ok | AWS CLI v1/v2 s3 ls + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P12b-plain-te-hex | vhost | ok | ok | ok | ok | ok | ok | generic HTTP stacks |
| dialects | list-v2-rclone | path | ok | ok | ok | ok | ok | ok | rclone |
| payload | P12c-plain-te-http-trailer | path | ok | B:ERR TransportError('eof in line') | ok | ok | ok | ok | generic HTTP stacks (RFC 9112 trailer section) |
| dialects | list-v2-rclone | vhost | ok | ok | ok | ok | ok | ok | rclone |
| payload | P12c-plain-te-http-trailer | vhost | ok | B:ERR TransportError('eof in line') | ok | ok | ok | ok | generic HTTP stacks (RFC 9112 trailer section) |
| dialects | list-v2-rclone-slash | path | ok | ok | ok | ok | ok | ok | rclone + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P13-cl-and-te | path | ≠ | ok | ok | ≠ | ok | ok | negative (request smuggling shape) |
| dialects | list-v2-rclone-slash | vhost | ok | ok | ok | ok | ok | ok | rclone + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P13-cl-and-te | vhost | ≠ | ok | ok | ≠ | ok | ok | negative (request smuggling shape) |
| dialects | list-v2-miniogo | path | ok | ok | ok | ok | ok | ok | minio-go/mc |
| payload | P16-signed-chunk-8192 | path | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-miniogo | vhost | ok | ok | ok | ok | ok | ok | minio-go/mc |
| payload | P16-signed-chunk-8192 | vhost | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-miniogo-slash | path | ok | ok | ok | ok | ok | ok | minio-go/mc + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-8192 | path | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-miniogo-slash | vhost | ok | ok | ok | ok | ok | ok | minio-go/mc + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-8192 | vhost | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-bare | path | ok | ok | ok | ok | ok | ok | Go v2, JS v3, Java v2 |
| payload | P16-signed-chunk-8193 | path | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-bare | vhost | ok | ok | ok | ok | ok | ok | Go v2, JS v3, Java v2 |
| payload | P16-signed-chunk-8193 | vhost | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-bare-slash | path | ok | ok | ok | ok | ok | ok | Go v2, JS v3, Java v2 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-8193 | path | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-bare-slash | vhost | ok | ok | ok | ok | ok | ok | Go v2, JS v3, Java v2 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-8193 | vhost | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-unencoded-delim | path | ok | ok | ok | ok | ok | ok | hand-written clients (unencoded / in query) |
| payload | P16-signed-chunk-65535 | path | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-unencoded-delim | vhost | ok | ok | ok | ok | ok | ok | hand-written clients (unencoded / in query) |
| payload | P16-signed-chunk-65535 | vhost | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-unencoded-delim-slash | path | ok | ok | ok | ok | ok | ok | hand-written clients (unencoded / in query) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-65535 | path | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-unencoded-delim-slash | vhost | ok | ok | ok | ok | ok | ok | hand-written clients (unencoded / in query) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-65535 | vhost | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-slash-raw | path | ok | ok | ok | ok | ok | ok | unencoded / in prefix |
| payload | P16-signed-chunk-70000 | path | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-slash-raw | vhost | ok | ok | ok | ok | ok | ok | unencoded / in prefix |
| payload | P16-signed-chunk-70000 | vhost | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-slash-raw-slash | path | ok | ok | ok | ok | ok | ok | unencoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-70000 | path | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-slash-raw-slash | vhost | ok | ok | ok | ok | ok | ok | unencoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-70000 | vhost | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-encoded | path | ok | ok | ok | ok | ok | ok | encoded / in prefix |
| payload | P16-signed-chunk-69999 | path | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-encoded | vhost | ok | ok | ok | ok | ok | ok | encoded / in prefix |
| payload | P16-signed-chunk-69999 | vhost | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-encoded-slash | path | ok | ok | ok | ok | ok | ok | encoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-69999 | path | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-encoded-slash | vhost | ok | ok | ok | ok | ok | ok | encoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-69999 | vhost | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-lowerhex | path | ok | ok | ok | ok | ok | ok | lower-case percent hex |
| payload | P16-signed-chunk-17 | path | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-lowerhex | vhost | ok | ok | ok | ok | ok | ok | lower-case percent hex |
| payload | P16-signed-chunk-17 | vhost | ok | ok | ok | ok | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-lowerhex-slash | path | ok | ok | ok | ok | ok | ok | lower-case percent hex + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-17 | path | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-lowerhex-slash | vhost | ok | ok | ok | ok | ok | ok | lower-case percent hex + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-17 | vhost | ok | ok | ok | ok | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-start-after | path | ok | ok | ok | ok | ok | ok | start-after |
| payload | P15-small-chunks-unsigned | path | ok | ok | ok | ok | ok | ok | edge (only versitygw enforces >= 8 KiB) |
| dialects | list-v2-start-after | vhost | ok | ok | ok | ok | ok | ok | start-after |
| payload | P15-small-chunks-unsigned | vhost | ok | ok | ok | ok | ok | ok | edge (only versitygw enforces >= 8 KiB) |
| dialects | list-v2-start-after-slash | path | ok | ok | ok | ok | ok | ok | start-after + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P15b-small-chunks-signed | path | ok | ok | ok | ok | ok | ok | edge |
| dialects | list-v2-start-after-slash | vhost | ok | ok | ok | ok | ok | ok | start-after + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P15b-small-chunks-signed | vhost | ok | ok | ok | ok | ok | ok | edge |
| dialects | list-v2-maxkeys-1 | path | ok | ok | ok | ok | ok | ok | paging |
| dialects | list-v2-maxkeys-1 | vhost | ok | ok | ok | ok | ok | ok | paging |
| dialects | list-v2-maxkeys-1-slash | path | ok | ok | ok | ok | ok | ok | paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-maxkeys-1-slash | vhost | ok | ok | ok | ok | ok | ok | paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-maxkeys-0 | path | ok | ok | ok | ok | ok | ok | max-keys=0 edge |
| dialects | list-v2-maxkeys-0 | vhost | ok | ok | ok | ok | ok | ok | max-keys=0 edge |
| dialects | list-v2-maxkeys-0-slash | path | ok | ok | ok | ok | ok | ok | max-keys=0 edge + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-maxkeys-0-slash | vhost | ok | ok | ok | ok | ok | ok | max-keys=0 edge + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v1-marker | path | ok | B:200 | ok | ok | ok | ok | V1 marker paging |
| dialects | list-v1-marker | vhost | ok | B:200 | ok | ok | ok | ok | V1 marker paging |
| dialects | list-v1-marker-slash | path | ok | B:200 | ok | ok | ok | ok | V1 marker paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v1-marker-slash | vhost | ok | B:200 | ok | ok | ok | ok | V1 marker paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-in-prefix | path | ok | ok | ok | ok | ok | ok | + encoded as %2B |
| dialects | list-v2-plus-in-prefix | vhost | ok | ok | ok | ok | ok | ok | + encoded as %2B |
| dialects | list-v2-plus-in-prefix-slash | path | ok | ok | ok | ok | ok | ok | + encoded as %2B + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-in-prefix-slash | vhost | ok | ok | ok | ok | ok | ok | + encoded as %2B + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-literal | path | B:403 SignatureDoesNotMatch | B:403 AccessDenied | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | literal + in query (form-encoding ambiguity) |
| dialects | list-v2-plus-literal | vhost | B:403 SignatureDoesNotMatch | B:403 AccessDenied | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | literal + in query (form-encoding ambiguity) |
| dialects | list-v2-plus-literal-slash | path | B:403 SignatureDoesNotMatch | B:403 AccessDenied | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | literal + in query (form-encoding ambiguity) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-literal-slash | vhost | B:403 SignatureDoesNotMatch | B:403 AccessDenied | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | literal + in query (form-encoding ambiguity) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-space-encoded | path | ok | ok | ok | ok | ok | ok | space as %20 |
| dialects | list-v2-space-encoded | vhost | ok | ok | ok | ok | ok | ok | space as %20 |
| dialects | list-v2-space-encoded-slash | path | ok | ok | ok | ok | ok | ok | space as %20 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-space-encoded-slash | vhost | ok | ok | ok | ok | ok | ok | space as %20 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-delim-nonslash | path | ok | ok | ok | B:501 NotImplemented | ok | ok | delimiter other than / |
| dialects | list-v2-delim-nonslash | vhost | ok | ok | ok | B:501 NotImplemented | ok | ok | delimiter other than / |
| dialects | list-v2-delim-nonslash-slash | path | ok | ok | ok | B:501 NotImplemented | ok | ok | delimiter other than / + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-delim-nonslash-slash | vhost | ok | ok | ok | B:501 NotImplemented | ok | ok | delimiter other than / + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-versions | path | ok | B:501 NotImplemented | ok | B:501 NotImplemented | ok | ok | ListObjectVersions |
| dialects | list-versions | vhost | ok | B:501 NotImplemented | ok | B:501 NotImplemented | ok | ok | ListObjectVersions |
| dialects | list-versions-slash | path | ok | B:501 NotImplemented | ok | B:501 NotImplemented | ok | ok | ListObjectVersions + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-versions-slash | vhost | ok | B:501 NotImplemented | ok | B:501 NotImplemented | ok | ok | ListObjectVersions + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-dup-param | path | B:403 SignatureDoesNotMatch | B:400 InvalidRequest | B:400 InvalidRequest | ok | ok | ok | duplicate parameter (first vs last wins) |
| dialects | list-v2-dup-param | vhost | B:403 SignatureDoesNotMatch | B:400 InvalidRequest | B:400 InvalidRequest | ok | ok | ok | duplicate parameter (first vs last wins) |
| dialects | list-v2-dup-param-slash | path | B:403 SignatureDoesNotMatch | B:400 InvalidRequest | B:400 InvalidRequest | ok | ok | ok | duplicate parameter (first vs last wins) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-dup-param-slash | vhost | B:403 SignatureDoesNotMatch | B:400 InvalidRequest | B:400 InvalidRequest | ok | ok | ok | duplicate parameter (first vs last wins) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unknown-param | path | ok | ok | ok | ok | ok | ok | unknown query parameter |
| dialects | list-v2-unknown-param | vhost | ok | ok | ok | ok | ok | ok | unknown query parameter |
| dialects | list-v2-unknown-param-slash | path | ok | ok | ok | ok | ok | ok | unknown query parameter + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unknown-param-slash | vhost | ok | ok | ok | ok | ok | ok | unknown query parameter + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-all-empty | path | ok | ok | ok | ok | ok | ok | empty-valued parameters |
| dialects | list-v2-all-empty | vhost | ok | ok | ok | ok | ok | ok | empty-valued parameters |
| dialects | list-v2-all-empty-slash | path | ok | ok | ok | ok | ok | ok | empty-valued parameters + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-all-empty-slash | vhost | ok | ok | ok | ok | ok | ok | empty-valued parameters + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-flag-noequals | path | ok | ok | B:400 InvalidArgument | ok | ok | ok | parameter without '=' |
| dialects | list-v2-flag-noequals | vhost | ok | ok | B:400 InvalidArgument | ok | ok | ok | parameter without '=' |
| dialects | list-v2-flag-noequals-slash | path | ok | ok | B:400 InvalidArgument | ok | ok | ok | parameter without '=' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-flag-noequals-slash | vhost | ok | ok | B:400 InvalidArgument | ok | ok | ok | parameter without '=' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-trailing-amp | path | ok | ok | ok | ok | ok | ok | trailing '&' |
| dialects | list-v2-trailing-amp | vhost | ok | ok | ok | ok | ok | ok | trailing '&' |
| dialects | list-v2-trailing-amp-slash | path | ok | ok | ok | ok | ok | ok | trailing '&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-trailing-amp-slash | vhost | ok | ok | ok | ok | ok | ok | trailing '&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-double-amp | path | ok | ok | ok | ok | ok | ok | empty parameter between '&&' |
| dialects | list-v2-double-amp | vhost | ok | ok | ok | ok | ok | ok | empty parameter between '&&' |
| dialects | list-v2-double-amp-slash | path | ok | ok | ok | ok | ok | ok | empty parameter between '&&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-double-amp-slash | vhost | ok | ok | ok | ok | ok | ok | empty parameter between '&&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-equals | path | ok | ok | ok | ok | ok | ok | '=' encoded inside a value |
| dialects | list-v2-encoded-equals | vhost | ok | ok | ok | ok | ok | ok | '=' encoded inside a value |
| dialects | list-v2-encoded-equals-slash | path | ok | ok | ok | ok | ok | ok | '=' encoded inside a value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-equals-slash | vhost | ok | ok | ok | ok | ok | ok | '=' encoded inside a value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-raw-semicolon | path | ok | ok | ok | ok | ok | ok | raw ';' (legacy query separator) |
| dialects | list-v2-raw-semicolon | vhost | ok | ok | ok | ok | ok | ok | raw ';' (legacy query separator) |
| dialects | list-v2-raw-semicolon-slash | path | ok | ok | ok | ok | ok | ok | raw ';' (legacy query separator) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-raw-semicolon-slash | vhost | ok | ok | ok | ok | ok | ok | raw ';' (legacy query separator) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unicode-prefix | path | ok | ok | ok | ok | ok | ok | UTF-8 percent-encoded value |
| dialects | list-v2-unicode-prefix | vhost | ok | ok | ok | ok | ok | ok | UTF-8 percent-encoded value |
| dialects | list-v2-unicode-prefix-slash | path | ok | ok | ok | ok | ok | ok | UTF-8 percent-encoded value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unicode-prefix-slash | vhost | ok | ok | ok | ok | ok | ok | UTF-8 percent-encoded value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-overencoded | path | ok | ok | ok | ok | ok | ok | double percent-encoding |
| dialects | list-v2-overencoded | vhost | ok | ok | ok | ok | ok | ok | double percent-encoding |
| dialects | list-v2-overencoded-slash | path | ok | ok | ok | ok | ok | ok | double percent-encoding + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-overencoded-slash | vhost | ok | ok | ok | ok | ok | ok | double percent-encoding + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-name | path | ok | ok | ok | ok | ok | ok | percent-encoded parameter name |
| dialects | list-v2-encoded-name | vhost | ok | ok | ok | ok | ok | ok | percent-encoded parameter name |
| dialects | list-v2-encoded-name-slash | path | ok | ok | ok | ok | ok | ok | percent-encoded parameter name + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-name-slash | vhost | ok | ok | ok | ok | ok | ok | percent-encoded parameter name + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-uppercase-name | path | B:200 | ok | B:200 | B:200 | B:501 NotImplemented | B:200 | parameter name case |
| dialects | list-v2-uppercase-name | vhost | B:200 | ok | B:200 | B:200 | B:501 NotImplemented | B:200 | parameter name case |
| dialects | list-v2-uppercase-name-slash | path | B:200 | ok | B:200 | B:200 | B:501 NotImplemented | B:200 | parameter name case + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-uppercase-name-slash | vhost | B:200 | ok | B:200 | B:200 | B:501 NotImplemented | B:200 | parameter name case + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | mpu-uploads-bare | path | ok | ok | ok | ok | ok | ok | botocore, Java v2, s3cmd |
| dialects | mpu-uploads-bare | vhost | ok | ok | ok | ok | ok | ok | botocore, Java v2, s3cmd |
| dialects | mpu-uploads-empty | path | ok | ok | ok | ok | ok | ok | Go v2, JS v3, minio-go, rclone |
| dialects | mpu-uploads-empty | vhost | ok | ok | ok | ok | ok | ok | Go v2, JS v3, minio-go, rclone |
| dialects | mpu-uploads-xid | path | ok | ok | ok | ok | ok | ok | Go v2 / JS v3 with x-id |
| dialects | mpu-uploads-xid | vhost | ok | ok | ok | ok | ok | ok | Go v2 / JS v3 with x-id |
| dialects | mpu-param-order | path | ok | ok | ok | ok | ok | ok | uploadId before partNumber |
| dialects | mpu-param-order | vhost | ok | ok | ok | ok | ok | ok | uploadId before partNumber |
| dialects | put-xid | path | ok | ok | ok | ok | ok | ok | Go v2, JS v3, rclone |
| dialects | put-xid | vhost | ok | ok | ok | ok | ok | ok | Go v2, JS v3, rclone |
| dialects | get-xid | path | ok | ok | ok | ok | ok | ok | Go v2, JS v3, rclone |
| dialects | get-xid | vhost | ok | ok | ok | ok | ok | ok | Go v2, JS v3, rclone |
| dialects | delete-xid | path | ok | ok | ok | ok | ok | ok | Go v2, JS v3, rclone |
| dialects | delete-xid | vhost | ok | ok | ok | ok | ok | ok | Go v2, JS v3, rclone |
| dialects | get-xid-mismatch | path | ok | ok | B:400 InvalidRequest | ok | ok | ok | crafted (RustFS selects op by x-id) |
| dialects | get-xid-mismatch | vhost | ok | ok | B:400 InvalidRequest | ok | ok | ok | crafted (RustFS selects op by x-id) |
| dialects | put-dir-marker | path | ok | ok | ok | ok | ok | ok | s3cmd/s3fs/console folder objects |
| dialects | put-dir-marker | vhost | ok | ok | ok | ok | ok | ok | s3cmd/s3fs/console folder objects |
| dialects | put-trailing-slash-data | path | ok | ok | ok | B:400 InvalidArgument | B:400 EntityTooLarge | B:400 DirectoryObjectContainsData | s3cmd put to s3://b/name/ (key gets trailing /) |
| dialects | put-trailing-slash-data | vhost | ok | ok | ok | B:400 InvalidArgument | B:400 EntityTooLarge | B:400 DirectoryObjectContainsData | s3cmd put to s3://b/name/ (key gets trailing /) |
| dialects | get-obj-trailing-slash | path | ok | ok | ok | ok | ok | ok | s3cmd info/get with trailing / behind object name |
| dialects | get-obj-trailing-slash | vhost | ok | ok | ok | ok | ok | ok | s3cmd info/get with trailing / behind object name |
| dialects | head-obj-trailing-slash | path | ok | ok | ok | ok | ok | ok | s3cmd |
| dialects | head-obj-trailing-slash | vhost | ok | ok | ok | ok | ok | ok | s3cmd |
| dialects | delete-obj-trailing-slash | path | ok | ok | ok | ok | ok | ok | s3cmd del s3://b/obj/ |
| dialects | delete-obj-trailing-slash | vhost | ok | ok | ok | ok | ok | ok | s3cmd del s3://b/obj/ |
| dialects | get-dir-marker | path | ok | ok | ok | ok | ok | ok | s3fs/s3cmd directory markers |
| dialects | get-dir-marker | vhost | ok | ok | ok | ok | ok | ok | s3fs/s3cmd directory markers |
| dialects | put-key-space-%20 | path | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-space-%20 | vhost | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-space-%20 | path | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | get-key-space-%20 | vhost | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | put-key-plus-literal | path | B:403 SignatureDoesNotMatch | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-plus-literal | vhost | B:403 SignatureDoesNotMatch | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-plus-literal | path | B:403 SignatureDoesNotMatch | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus |
| dialects | get-key-plus-literal | vhost | B:403 SignatureDoesNotMatch | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus |
| dialects | put-key-plus-encoded | path | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-plus-encoded | vhost | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-plus-encoded | path | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | get-key-plus-encoded | vhost | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | put-key-tilde-encoded | path | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-tilde-encoded | vhost | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-tilde-encoded | path | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus |
| dialects | get-key-tilde-encoded | vhost | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus |
| dialects | put-key-lowerhex | path | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-lowerhex | vhost | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-lowerhex | path | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | get-key-lowerhex | vhost | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | put-key-encoded-slash | path | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-encoded-slash | vhost | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-encoded-slash | path | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus |
| dialects | get-key-encoded-slash | vhost | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus |
| dialects | put-key-double-slash | path | ok | ok | B:400 InvalidArgument | B:400 InvalidArgument | B:200 | B:200 | key corpus (findings 01 §4) |
| dialects | put-key-double-slash | vhost | ok | ok | B:400 InvalidArgument | B:400 InvalidArgument | B:200 | B:200 | key corpus (findings 01 §4) |
| dialects | get-key-double-slash | path | ok | ok | B:setup-refused | B:setup-refused | ok | ok | key corpus |
| dialects | get-key-double-slash | vhost | ok | ok | B:setup-refused | B:setup-refused | ok | ok | key corpus |
| dialects | put-key-dot-segment | path | ok | ok | B:400 InvalidArgument | B:400 InvalidArgument | B:400 InvalidRequest | B:400 400 | key corpus (findings 01 §4) |
| dialects | put-key-dot-segment | vhost | ok | ok | B:400 InvalidArgument | B:400 InvalidArgument | B:400 InvalidRequest | B:400 400 | key corpus (findings 01 §4) |
| dialects | get-key-dot-segment | path | ok | ok | B:setup-refused | B:setup-refused | B:setup-refused | B:setup-refused | key corpus |
| dialects | get-key-dot-segment | vhost | ok | ok | B:setup-refused | B:setup-refused | B:setup-refused | B:setup-refused | key corpus |
| dialects | put-key-dotdot-segment | path | ok | ok | B:400 InvalidArgument | B:400 InvalidArgument | B:400 InvalidRequest | B:400 400 | key corpus (findings 01 §4) |
| dialects | put-key-dotdot-segment | vhost | ok | ok | B:400 InvalidArgument | B:400 InvalidArgument | B:400 InvalidRequest | B:400 400 | key corpus (findings 01 §4) |
| dialects | get-key-dotdot-segment | path | ok | ok | B:setup-refused | B:setup-refused | B:setup-refused | B:setup-refused | key corpus |
| dialects | get-key-dotdot-segment | vhost | ok | ok | B:setup-refused | B:setup-refused | B:setup-refused | B:setup-refused | key corpus |
| dialects | put-key-leading-slash | path | ok | B:200 | B:200 | B:400 InvalidArgument | B:200 | B:200 | key corpus (findings 01 §4) |
| dialects | put-key-leading-slash | vhost | ok | B:200 | B:200 | B:400 InvalidArgument | B:200 | B:200 | key corpus (findings 01 §4) |
| dialects | get-key-leading-slash | path | ok | ok | ok | B:setup-refused | ok | ok | key corpus |
| dialects | get-key-leading-slash | vhost | ok | ok | ok | B:setup-refused | ok | ok | key corpus |
| dialects | put-key-unicode-encoded | path | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-unicode-encoded | vhost | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-unicode-encoded | path | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | get-key-unicode-encoded | vhost | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | put-key-unicode-raw-utf8 | path | W | W | W | W | W | W | key corpus (findings 01 §4) |
| dialects | put-key-unicode-raw-utf8 | vhost | W | W | W | W | W | W | key corpus (findings 01 §4) |
| dialects | get-key-unicode-raw-utf8 | path | W | W | W | W | W | W | key corpus |
| dialects | get-key-unicode-raw-utf8 | vhost | W | W | W | W | W | W | key corpus |
| dialects | put-key-nfd | path | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-nfd | vhost | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-nfd | path | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | get-key-nfd | vhost | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | put-key-semicolon | path | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-semicolon | vhost | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-semicolon | path | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus |
| dialects | get-key-semicolon | vhost | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | key corpus |
| dialects | put-key-backslash | path | ok | ok | ok | ok | B:200 | ok | key corpus (findings 01 §4) |
| dialects | put-key-backslash | vhost | ok | ok | ok | ok | B:200 | ok | key corpus (findings 01 §4) |
| dialects | get-key-backslash | path | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | get-key-backslash | vhost | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | put-key-hash-encoded | path | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-hash-encoded | vhost | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-hash-encoded | path | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | get-key-hash-encoded | vhost | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | put-key-question-encoded | path | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-question-encoded | vhost | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-question-encoded | path | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | get-key-question-encoded | vhost | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | put-key-percent-encoded | path | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-percent-encoded | vhost | ok | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-percent-encoded | path | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | get-key-percent-encoded | vhost | ok | ok | ok | ok | ok | ok | key corpus |
| dialects | put-key-1024 | path | B:400 KeyTooLong | ok | B:400 InvalidArgument | B:400 InvalidArgument | B:400 KeyTooLongError | B:400 KeyTooLongError | key corpus (findings 01 §4) |
| dialects | put-key-1024 | vhost | B:400 KeyTooLong | ok | B:400 InvalidArgument | B:400 InvalidArgument | B:400 KeyTooLongError | B:400 KeyTooLongError | key corpus (findings 01 §4) |
| dialects | get-key-1024 | path | B:setup-refused | ok | B:setup-refused | B:setup-refused | B:setup-refused | B:setup-refused | key corpus |
| dialects | get-key-1024 | vhost | B:setup-refused | ok | B:setup-refused | B:setup-refused | B:setup-refused | B:setup-refused | key corpus |
| dialects | put-key-ctrl-tab | path | B:400 InvalidInput | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-ctrl-tab | vhost | B:400 InvalidInput | ok | ok | ok | ok | ok | key corpus (findings 01 §4) |
| dialects | get-key-ctrl-tab | path | B:setup-refused | ok | ok | ok | ok | ok | key corpus |
| dialects | get-key-ctrl-tab | vhost | B:setup-refused | ok | ok | ok | ok | ok | key corpus |
| dialects | get-hdr-no-user-agent | path | ok | ok | ok | ok | ok | ok | s3cmd (sends no User-Agent) |
| dialects | get-hdr-no-user-agent | vhost | ok | ok | ok | ok | ok | ok | s3cmd (sends no User-Agent) |
| dialects | get-hdr-ua-mozilla | path | ok | ok | ok | ok | ok | ok | browsers (MinIO changes behaviour on Mozilla) |
| dialects | get-hdr-ua-mozilla | vhost | ok | ok | ok | ok | ok | ok | browsers (MinIO changes behaviour on Mozilla) |
| dialects | get-hdr-ua-boto | path | ok | ok | ok | ok | ok | ok | botocore |
| dialects | get-hdr-ua-boto | vhost | ok | ok | ok | ok | ok | ok | botocore |
| dialects | get-hdr-sdk-invocation-headers | path | ok | ok | ok | ok | ok | ok | AWS SDKs v2 generation |
| dialects | get-hdr-sdk-invocation-headers | vhost | ok | ok | ok | ok | ok | ok | AWS SDKs v2 generation |
| dialects | get-hdr-x-amz-user-agent | path | ok | ok | ok | ok | ok | ok | JS v3 (signed) |
| dialects | get-hdr-x-amz-user-agent | vhost | ok | ok | ok | ok | ok | ok | JS v3 (signed) |
| dialects | get-hdr-checksum-mode-upper | path | ok | ok | ok | ok | ok | ok | boto3, Go v2, JS v3 |
| dialects | get-hdr-checksum-mode-upper | vhost | ok | ok | ok | ok | ok | ok | boto3, Go v2, JS v3 |
| dialects | get-hdr-checksum-mode-lower | path | ok | ok | ok | ok | ok | ok | AWS CLI v2 CRT |
| dialects | get-hdr-checksum-mode-lower | vhost | ok | ok | ok | ok | ok | ok | AWS CLI v2 CRT |
| dialects | get-hdr-java-te-append-md5 | path | ok | ok | ok | ok | ok | ok | AWS Java SDK v2 GetObject |
| dialects | get-hdr-java-te-append-md5 | vhost | ok | ok | ok | ok | ok | ok | AWS Java SDK v2 GetObject |
| dialects | get-hdr-accept-encoding-gzip | path | ok | ok | ok | ok | ok | ok | most HTTP stacks |
| dialects | get-hdr-accept-encoding-gzip | vhost | ok | ok | ok | ok | ok | ok | most HTTP stacks |
| dialects | get-hdr-accept-encoding-identity | path | ok | ok | ok | ok | ok | ok | aws-c-http |
| dialects | get-hdr-accept-encoding-identity | vhost | ok | ok | ok | ok | ok | ok | aws-c-http |
| dialects | get-hdr-header-case-lower | path | ok | ok | ok | ok | ok | ok | Go net/http canonical vs raw |
| dialects | get-hdr-header-case-lower | vhost | ok | ok | ok | ok | ok | ok | Go net/http canonical vs raw |
| dialects | get-hdr-dup-meta-headers | path | B:403 SignatureDoesNotMatch | ok | ok | B:403 AccessDenied | ok | ok | duplicate signed headers |
| dialects | get-hdr-dup-meta-headers | vhost | B:403 SignatureDoesNotMatch | ok | ok | B:403 AccessDenied | ok | ok | duplicate signed headers |
| dialects | get-hdr-header-odd-whitespace | path | ok | ok | ok | ok | ok | B:403 SignatureDoesNotMatch | folded/odd whitespace (SigV4 trims) |
| dialects | get-hdr-header-odd-whitespace | vhost | ok | ok | ok | ok | ok | B:403 SignatureDoesNotMatch | folded/odd whitespace (SigV4 trims) |
| dialects | get-hdr-date-and-amzdate | path | ok | ok | ok | ok | ok | ok | Date + x-amz-date both present |
| dialects | get-hdr-date-and-amzdate | vhost | ok | ok | ok | ok | ok | ok | Date + x-amz-date both present |
| dialects | get-hdr-conn-keepalive | path | ok | ok | ok | ok | ok | ok | HTTP/1.0-era clients |
| dialects | get-hdr-conn-keepalive | vhost | ok | ok | ok | ok | ok | ok | HTTP/1.0-era clients |
| dialects | put-unicode-meta | path | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | clients sending raw UTF-8 metadata |
| dialects | put-unicode-meta | vhost | ok | ok | ok | B:403 SignatureDoesNotMatch | ok | ok | clients sending raw UTF-8 metadata |
| dialects | put-meta-120-headers | path | W | W | W | W | W | W | many small user-metadata fields (S3 limits bytes, not count) |
| dialects | put-meta-120-headers | vhost | W | W | W | W | W | W | many small user-metadata fields (S3 limits bytes, not count) |
| dialects | put-big-meta | path | ok | ok | ok | ok | ok | ok | metadata near the 2 KiB limit |
| dialects | put-big-meta | vhost | ok | ok | ok | ok | ok | ok | metadata near the 2 KiB limit |
| dialects | put-content-md5 | path | ok | ok | ok | ok | ok | ok | s5cmd, rclone, minio-go |
| dialects | put-content-md5 | vhost | ok | ok | ok | ok | ok | ok | s5cmd, rclone, minio-go |
| dialects | put-checksum-crc32-hdr | path | ok | ok | ok | ok | ok | ok | boto3/CLI v1 2025 default (header form) |
| dialects | put-checksum-crc32-hdr | vhost | ok | ok | ok | ok | ok | ok | boto3/CLI v1 2025 default (header form) |
| dialects | put-checksum-crc64-hdr | path | ok | ok | ok | ok | ok | ok | CLI v2 / C++ default algorithm |
| dialects | put-checksum-crc64-hdr | vhost | ok | ok | ok | ok | ok | ok | CLI v2 / C++ default algorithm |
| dialects | put-unsigned-payload | path | ok | ok | ok | ok | ok | ok | rclone, minio-go over TLS, CLI v2 WHEN_REQUIRED |
| dialects | put-unsigned-payload | vhost | ok | ok | ok | ok | ok | ok | rclone, minio-go over TLS, CLI v2 WHEN_REQUIRED |
| dialects | put-no-content-type | path | ok | ok | ok | ok | ok | ok | many |
| dialects | put-no-content-type | vhost | ok | ok | ok | ok | ok | ok | many |
| dialects | put-expect-100 | path | ok | ok | ok | ok | ok | ok | botocore, Java v2, size-based in Go/JS/rclone/s5cmd |
| dialects | put-expect-100 | vhost | ok | ok | ok | ok | ok | ok | botocore, Java v2, size-based in Go/JS/rclone/s5cmd |
| dialects | put-if-none-match | path | B:200 | B:200 | ok | ok | ok | ok | Terraform lockfile, Delta/Iceberg |
| dialects | put-if-none-match | vhost | B:200 | B:200 | ok | ok | ok | ok | Terraform lockfile, Delta/Iceberg |
| dialects | put-zero-cl | path | ok | ok | ok | ok | ok | ok | all |
| dialects | put-zero-cl | vhost | ok | ok | ok | ok | ok | ok | all |
| dialects | http10-get | path | ok | ok | ok | ok | ok | ok | HTTP/1.0 clients/monitors |
| dialects | http10-get | vhost | ok | ok | ok | ok | ok | ok | HTTP/1.0 clients/monitors |
| dialects | delobjs-md5 | path | ok | ok | ok | ok | ok | ok | minio-go, s3cmd, s5cmd, pre-2025 SDKs |
| dialects | delobjs-md5 | vhost | ok | ok | ok | ok | ok | ok | minio-go, s3cmd, s5cmd, pre-2025 SDKs |
| dialects | delobjs-md5-slash | path | ok | ok | ok | ok | ok | ok | s3cmd: POST /b/?delete |
| dialects | delobjs-md5-slash | vhost | ok | ok | ok | ok | ok | ok | s3cmd: POST /b/?delete |
| dialects | delobjs-crc32 | path | ok | ok | ok | ok | ok | ok | AWS SDKs 2025+ (no Content-MD5) |
| dialects | delobjs-crc32 | vhost | ok | ok | ok | ok | ok | ok | AWS SDKs 2025+ (no Content-MD5) |
| dialects | delobjs-crc64 | path | ok | ok | ok | ok | ok | ok | AWS CLI v2 |
| dialects | delobjs-crc64 | vhost | ok | ok | ok | ok | ok | ok | AWS CLI v2 |
| dialects | delobjs-none | path | ok | ok | B:400 MissingContentMD5 | B:400 InvalidRequest | ok | B:400 InvalidRequest | no integrity header (ECS rejects) |
| dialects | delobjs-none | vhost | ok | ok | B:400 MissingContentMD5 | B:400 InvalidRequest | ok | B:400 InvalidRequest | no integrity header (ECS rejects) |
| dialects | delobjs-empty-value | path | ok | ok | ok | ok | ok | ok | Go v2, JS v3, s5cmd: ?delete= |
| dialects | delobjs-empty-value | vhost | ok | ok | ok | ok | ok | ok | Go v2, JS v3, s5cmd: ?delete= |
| dialects | delobjs-form-ctype | path | ok | ok | ok | ok | ok | ok | curl default content-type (MinIO: form POST = STS) |
| dialects | delobjs-form-ctype | vhost | ok | ok | B:400 InvalidArgument | ok | ok | ok | curl default content-type (MinIO: form POST = STS) |
| dialects | get-range-mid | path | ok | ok | ok | ok | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-mid | vhost | ok | ok | ok | ok | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-open | path | ok | ok | ok | ok | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-open | vhost | ok | ok | ok | ok | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-suffix | path | ok | ok | ok | ok | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-suffix | vhost | ok | ok | ok | ok | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-whole | path | ok | ok | ok | ok | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-whole | vhost | ok | ok | ok | ok | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-beyond | path | ok | ok | ok | ok | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-beyond | vhost | ok | ok | ok | ok | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-416 | path | ok | ok | ok | ok | ok | ok | edge |
| dialects | get-range-416 | vhost | ok | ok | ok | ok | ok | ok | edge |
| dialects | get-range-multi | path | ok | ok | B:400 InvalidArgument | ok | ok | ok | edge (AWS ignores multi-range) |
| dialects | get-range-multi | vhost | ok | ok | B:400 InvalidArgument | ok | ok | ok | edge (AWS ignores multi-range) |
| dialects | get-partnumber-1 | path | ok | ok | ok | ok | ok | ok | CRT/parallel downloaders |
| dialects | get-partnumber-1 | vhost | ok | ok | ok | ok | ok | ok | CRT/parallel downloaders |
| dialects | get-if-none-match-304 | path | ok | ok | ok | ok | ok | ok | caches/sync tools |
| dialects | get-if-none-match-304 | vhost | ok | ok | ok | ok | ok | ok | caches/sync tools |
| dialects | get-if-match-412 | path | ok | ok | ok | ok | ok | ok | edge |
| dialects | get-if-match-412 | vhost | ok | ok | ok | ok | ok | ok | edge |
| dialects | get-response-overrides | path | ok | ok | ok | ok | ok | ok | presigned download links |
| dialects | get-response-overrides | vhost | ok | ok | ok | ok | ok | ok | presigned download links |
| dialects | head-object | path | ok | ok | ok | ok | ok | ok | all |
| dialects | head-object | vhost | ok | ok | ok | ok | ok | ok | all |
| dialects | head-missing | path | ok | ok | ok | ok | ok | ok | rclone HEAD-before-PUT |
| dialects | head-missing | vhost | ok | ok | ok | ok | ok | ok | rclone HEAD-before-PUT |
| dialects | copy-plain | path | ok | ok | ok | ok | ok | ok | bucket/key |
| dialects | copy-plain | vhost | ok | ok | ok | ok | ok | ok | bucket/key |
| dialects | copy-leading-slash | path | ok | ok | ok | ok | ok | ok | /bucket/key (botocore) |
| dialects | copy-leading-slash | vhost | ok | ok | ok | ok | ok | ok | /bucket/key (botocore) |
| dialects | copy-encoded-key | path | ok | ok | ok | ok | ok | ok | percent-encoded key |
| dialects | copy-encoded-key | vhost | ok | ok | ok | ok | ok | ok | percent-encoded key |
| dialects | copy-unencoded-space | path | ok | ok | ok | ok | ok | ok | unencoded space |
| dialects | copy-unencoded-space | vhost | ok | ok | ok | ok | ok | ok | unencoded space |
| dialects | sigv2-get | path | ok | B:400 InvalidRequest | ok | ok | ok | B:403 AccessDenied | s3cmd --signature-v2, legacy Java/.NET |
| dialects | sigv2-get | vhost | ok | B:400 InvalidRequest | ok | ok | ok | B:403 AccessDenied | s3cmd --signature-v2, legacy Java/.NET |
| dialects | sigv2-put | path | ok | B:400 InvalidRequest | ok | ok | ok | B:403 AccessDenied | s3cmd --signature-v2 |
| dialects | sigv2-put | vhost | ok | B:400 InvalidRequest | ok | ok | ok | B:403 AccessDenied | s3cmd --signature-v2 |
| dialects | sigv2-list | path | ok | B:400 InvalidRequest | ok | ok | ok | B:403 AccessDenied | s3cmd --signature-v2 ls |
| dialects | sigv2-list | vhost | ok | B:400 InvalidRequest | ok | ok | ok | B:403 AccessDenied | s3cmd --signature-v2 ls |
| dialects | presign-v4-get | path | ok | ok | ok | ok | ok | ok | all SDK presigners |
| dialects | presign-v4-get | vhost | ok | ok | ok | ok | ok | ok | all SDK presigners |
| dialects | presign-v4-head | path | ok | ok | ok | ok | ok | ok | SDK presigners |
| dialects | presign-v4-head | vhost | ok | ok | ok | ok | ok | ok | SDK presigners |
| dialects | presign-v4-put | path | ok | ok | ok | ok | ok | ok | browser/curl uploads |
| dialects | presign-v4-put | vhost | ok | ok | ok | ok | ok | ok | browser/curl uploads |
| dialects | presign-v4-delete | path | ok | ok | ok | ok | ok | ok | SDK presigners |
| dialects | presign-v4-delete | vhost | ok | ok | ok | ok | ok | ok | SDK presigners |
| dialects | presign-v4-list | path | ok | ok | ok | ok | ok | ok | presigned listing |
| dialects | presign-v4-list | vhost | ok | ok | ok | ok | ok | ok | presigned listing |
| dialects | presign-v4-overrides | path | ok | ok | ok | ok | ok | ok | download links |
| dialects | presign-v4-overrides | vhost | ok | ok | ok | ok | ok | ok | download links |
| dialects | presign-v4-expired | path | ok | B:400 InvalidRequest | ok | ok | ok | ok | edge |
| dialects | presign-v4-expired | vhost | ok | B:400 InvalidRequest | ok | ok | ok | ok | edge |
| dialects | presign-v4-7days-plus | path | ok | ok | ok | ok | ok | ok | edge (AWS max 604800) |
| dialects | presign-v4-7days-plus | vhost | ok | ok | ok | ok | ok | ok | edge (AWS max 604800) |
| dialects | presign-v4-tampered | path | ok | ok | ok | ok | ok | ok | negative |
| dialects | presign-v4-tampered | vhost | ok | ok | ok | ok | ok | ok | negative |
| dialects | presign-v2-get | path | ok | B:403 AccessDenied | ok | ok | ok | B:400 InvalidRequest | s3cmd signurl, legacy SDKs |
| dialects | presign-v2-get | vhost | ok | B:403 AccessDenied | ok | ok | ok | B:400 InvalidRequest | s3cmd signurl, legacy SDKs |
| dialects | post-object | path | B:501 NotImplemented | ok | ok | ok | ok | ok | browser form upload (POST policy) |
| dialects | post-object | vhost | B:501 NotImplemented | ok | ok | ok | ok | ok | browser form upload (POST policy) |
| dialects | post-object-201 | path | B:501 NotImplemented | ok | ok | ok | ok | ok | browser form upload |
| dialects | post-object-201 | vhost | B:501 NotImplemented | ok | ok | ok | ok | ok | browser form upload |
| dialects | anonymous-get | path | ok | ok | ok | ok | ok | ok | unauthenticated |
| dialects | anonymous-get | vhost | ok | ok | ok | ok | ok | ok | unauthenticated |
| dialects | options-preflight | path | ok | ok | ok | ok | ok | ok | browsers (CORS) |
| dialects | options-preflight | vhost | ok | ok | ok | ok | ok | ok | browsers (CORS) |
| dialects | presign-v4-put-signed-ctype | path | ok | ok | ok | ok | ok | ok | browser uploads with signed Content-Type (S3 docs, re:Post) |
| dialects | presign-v4-put-signed-ctype | vhost | ok | ok | ok | ok | ok | ok | browser uploads with signed Content-Type (S3 docs, re:Post) |
| dialects | presign-v4-put-signed-meta | path | ok | ok | ok | ok | ok | ok | SDK presigners with Metadata (header form) |
| dialects | presign-v4-put-signed-meta | vhost | ok | ok | ok | ok | ok | ok | SDK presigners with Metadata (header form) |
| dialects | presign-v4-put-meta-in-query | path | ok | ok | ok | ok | ok | ok | SDK presigners hoisting x-amz-* into the query |
| dialects | presign-v4-put-meta-in-query | vhost | ok | ok | ok | ok | ok | ok | SDK presigners hoisting x-amz-* into the query |
| dialects | presign-v4-put-ctype-mismatch | path | ok | ok | ok | ok | ok | ok | negative: signed header changed |
| dialects | presign-v4-put-ctype-mismatch | vhost | ok | ok | ok | ok | ok | ok | negative: signed header changed |
| dialects | op-get-lifecycle | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-lifecycle | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-website | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-website | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-notification | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-notification | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-replication | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-replication | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-accelerate | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-accelerate | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-requestpayment | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-requestpayment | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-logging | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-logging | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-encryption | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-encryption | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-cors | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-cors | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-policy | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-policy | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-policy-status | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-policy-status | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-ownership | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-ownership | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-public-access-block | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-public-access-block | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-lock-config | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-lock-config | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-inventory | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-inventory | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-analytics | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-analytics | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-metrics | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-metrics | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-intelligent-tiering | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-intelligent-tiering | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-acl | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-acl | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-tagging | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-tagging | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-versioning | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-versioning | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-acl | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-acl | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-tagging | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-tagging | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-retention | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-retention | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-legal-hold | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-legal-hold | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-torrent | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-torrent | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-attributes | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-attributes | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-post-restore | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-post-restore | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-post-select | path | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-post-select | vhost | ok | ok | ok | ok | ok | ok | backend feature coverage (report F8/C10) |

## Backend findings (dialects the backend itself does not handle)

- garage · createbucket-locconstraint-us-east-1 [path]: 400 InvalidRequest — 400 InvalidRequest; HeadBucket=404 (AWS rejects us-east-1 here; stores differ)
- versitygw · createbucket-locconstraint-us-east-1 [path]: 400 InvalidLocationConstraint — 400 InvalidLocationConstraint; HeadBucket=404 (AWS rejects us-east-1 here; stores differ)
- garage · createbucket-locconstraint-us-east-1 [vhost]: 400 InvalidRequest — 400 InvalidRequest; HeadBucket=404 (AWS rejects us-east-1 here; stores differ)
- versitygw · createbucket-locconstraint-us-east-1 [vhost]: 400 InvalidLocationConstraint — 400 InvalidLocationConstraint; HeadBucket=404 (AWS rejects us-east-1 here; stores differ)
- cloudserver · createbucket-locconstraint-US [path]: 400 InvalidLocationConstraint — 400 InvalidLocationConstraint; HeadBucket=404 (legacy US location constraint)
- garage · createbucket-locconstraint-US [path]: 400 InvalidRequest — 400 InvalidRequest; HeadBucket=404 (legacy US location constraint)
- rustfs · createbucket-locconstraint-US [path]: 400 InvalidLocationConstraint — 400 InvalidLocationConstraint; HeadBucket=404 (legacy US location constraint)
- versitygw · createbucket-locconstraint-US [path]: 400 InvalidLocationConstraint — 400 InvalidLocationConstraint; HeadBucket=404 (legacy US location constraint)
- cloudserver · createbucket-locconstraint-US [vhost]: 400 InvalidLocationConstraint — 400 InvalidLocationConstraint; HeadBucket=404 (legacy US location constraint)
- garage · createbucket-locconstraint-US [vhost]: 400 InvalidRequest — 400 InvalidRequest; HeadBucket=404 (legacy US location constraint)
- rustfs · createbucket-locconstraint-US [vhost]: 400 InvalidLocationConstraint — 400 InvalidLocationConstraint; HeadBucket=404 (legacy US location constraint)
- versitygw · createbucket-locconstraint-US [vhost]: 400 InvalidLocationConstraint — 400 InvalidLocationConstraint; HeadBucket=404 (legacy US location constraint)
- cloudserver · P8-signed-trailer [path]: 400 BadRequest — 400 BadRequest (signed chunks + signed trailer)
- garage · P8-signed-trailer [path]: 400 InvalidRequest — 400 InvalidRequest (signed chunks + signed trailer)
- cloudserver · P8-signed-trailer [vhost]: 400 BadRequest — 400 BadRequest (signed chunks + signed trailer)
- garage · P8-signed-trailer [vhost]: 400 InvalidRequest — 400 InvalidRequest (signed chunks + signed trailer)
- garage · list-v1 [path]: 200 — answered as ListObjectsV2 (GET bucket?)
- cloudserver · P9a-decoded-len-plus [path]: 200 — 200; stored len=70100 (x-amz-decoded-content-length +100)
- garage · list-v1 [vhost]: 200 — answered as ListObjectsV2 (GET bucket?)
- cloudserver · P9a-decoded-len-plus [vhost]: 200 — 200; stored len=70100 (x-amz-decoded-content-length +100)
- garage · list-v1-slash [path]: 200 — answered as ListObjectsV2 (GET bucket?)
- garage · list-v1-slash [vhost]: 200 — answered as ListObjectsV2 (GET bucket?)
- garage · list-v1-slash-delim [path]: 200 — answered as ListObjectsV2 (GET bucket?delimiter=%2F)
- garage · list-v1-slash-delim [vhost]: 200 — answered as ListObjectsV2 (GET bucket?delimiter=%2F)
- garage · list-v1-slash-delim-slash [path]: 200 — answered as ListObjectsV2 (GET bucket?delimiter=%2F)
- garage · list-v1-slash-delim-slash [vhost]: 200 — answered as ListObjectsV2 (GET bucket?delimiter=%2F)
- garage · P12c-plain-te-http-trailer [path]: ERR TransportError('eof in line') — backend crashed on this request (back after 3s); ERR TransportError('eof in line'); GET=404 NoSuchKey (TE: chunked with HTTP-level trailer fields; the trailer section must reach the backend unchanged)
- garage · P12c-plain-te-http-trailer [vhost]: ERR TransportError('eof in line') — backend crashed on this request (back after 3s); ERR TransportError('eof in line'); GET=404 NoSuchKey (TE: chunked with HTTP-level trailer fields; the trailer section must reach the backend unchanged)
- garage · list-v1-marker [path]: 200 — answered as ListObjectsV2 (GET bucket?marker=a%2F2)
- garage · list-v1-marker [vhost]: 200 — answered as ListObjectsV2 (GET bucket?marker=a%2F2)
- garage · list-v1-marker-slash [path]: 200 — answered as ListObjectsV2 (GET bucket?marker=a%2F2)
- garage · list-v1-marker-slash [vhost]: 200 — answered as ListObjectsV2 (GET bucket?marker=a%2F2)
- cloudserver · list-v2-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- garage · list-v2-plus-literal [path]: 403 AccessDenied — 403 AccessDenied (GET bucket?list-type=2&prefix=plus+key)
- rustfs · list-v2-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- s3proxy · list-v2-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- seaweedfs · list-v2-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- versitygw · list-v2-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- cloudserver · list-v2-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- garage · list-v2-plus-literal [vhost]: 403 AccessDenied — 403 AccessDenied (GET bucket?list-type=2&prefix=plus+key)
- rustfs · list-v2-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- s3proxy · list-v2-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- seaweedfs · list-v2-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- versitygw · list-v2-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- cloudserver · list-v2-plus-literal-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- garage · list-v2-plus-literal-slash [path]: 403 AccessDenied — 403 AccessDenied (GET bucket?list-type=2&prefix=plus+key)
- rustfs · list-v2-plus-literal-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- s3proxy · list-v2-plus-literal-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- seaweedfs · list-v2-plus-literal-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- versitygw · list-v2-plus-literal-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- cloudserver · list-v2-plus-literal-slash [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- garage · list-v2-plus-literal-slash [vhost]: 403 AccessDenied — 403 AccessDenied (GET bucket?list-type=2&prefix=plus+key)
- rustfs · list-v2-plus-literal-slash [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- s3proxy · list-v2-plus-literal-slash [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- seaweedfs · list-v2-plus-literal-slash [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- versitygw · list-v2-plus-literal-slash [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- s3proxy · list-v2-delim-nonslash [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?list-type=2&delimiter=-)
- s3proxy · list-v2-delim-nonslash [vhost]: 501 NotImplemented — 501 NotImplemented (GET bucket?list-type=2&delimiter=-)
- s3proxy · list-v2-delim-nonslash-slash [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?list-type=2&delimiter=-)
- s3proxy · list-v2-delim-nonslash-slash [vhost]: 501 NotImplemented — 501 NotImplemented (GET bucket?list-type=2&delimiter=-)
- garage · list-versions [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?versions)
- s3proxy · list-versions [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?versions)
- garage · list-versions [vhost]: 501 NotImplemented — 501 NotImplemented (GET bucket?versions)
- s3proxy · list-versions [vhost]: 501 NotImplemented — 501 NotImplemented (GET bucket?versions)
- garage · list-versions-slash [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?versions)
- s3proxy · list-versions-slash [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?versions)
- garage · list-versions-slash [vhost]: 501 NotImplemented — 501 NotImplemented (GET bucket?versions)
- s3proxy · list-versions-slash [vhost]: 501 NotImplemented — 501 NotImplemented (GET bucket?versions)
- cloudserver · list-v2-dup-param [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- garage · list-v2-dup-param [path]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- rustfs · list-v2-dup-param [path]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- cloudserver · list-v2-dup-param [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- garage · list-v2-dup-param [vhost]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- rustfs · list-v2-dup-param [vhost]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- cloudserver · list-v2-dup-param-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- garage · list-v2-dup-param-slash [path]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- rustfs · list-v2-dup-param-slash [path]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- cloudserver · list-v2-dup-param-slash [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- garage · list-v2-dup-param-slash [vhost]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- rustfs · list-v2-dup-param-slash [vhost]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a%2F&prefix=b%2F)
- rustfs · list-v2-flag-noequals [path]: 400 InvalidArgument — 400 InvalidArgument (GET bucket?list-type=2&fetch-owner)
- rustfs · list-v2-flag-noequals [vhost]: 400 InvalidArgument — 400 InvalidArgument (GET bucket?list-type=2&fetch-owner)
- rustfs · list-v2-flag-noequals-slash [path]: 400 InvalidArgument — 400 InvalidArgument (GET bucket?list-type=2&fetch-owner)
- rustfs · list-v2-flag-noequals-slash [vhost]: 400 InvalidArgument — 400 InvalidArgument (GET bucket?list-type=2&fetch-owner)
- cloudserver · list-v2-uppercase-name [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- rustfs · list-v2-uppercase-name [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- s3proxy · list-v2-uppercase-name [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- seaweedfs · list-v2-uppercase-name [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?LIST-TYPE=2)
- versitygw · list-v2-uppercase-name [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- cloudserver · list-v2-uppercase-name [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- rustfs · list-v2-uppercase-name [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- s3proxy · list-v2-uppercase-name [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- seaweedfs · list-v2-uppercase-name [vhost]: 501 NotImplemented — 501 NotImplemented (GET bucket?LIST-TYPE=2)
- versitygw · list-v2-uppercase-name [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- cloudserver · list-v2-uppercase-name-slash [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- rustfs · list-v2-uppercase-name-slash [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- s3proxy · list-v2-uppercase-name-slash [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- seaweedfs · list-v2-uppercase-name-slash [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?LIST-TYPE=2)
- versitygw · list-v2-uppercase-name-slash [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- cloudserver · list-v2-uppercase-name-slash [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- rustfs · list-v2-uppercase-name-slash [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- s3proxy · list-v2-uppercase-name-slash [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- seaweedfs · list-v2-uppercase-name-slash [vhost]: 501 NotImplemented — 501 NotImplemented (GET bucket?LIST-TYPE=2)
- versitygw · list-v2-uppercase-name-slash [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- rustfs · get-xid-mismatch [path]: 400 InvalidRequest — 400 InvalidRequest len=166 (x-id naming another operation)
- rustfs · get-xid-mismatch [vhost]: 400 InvalidRequest — 400 InvalidRequest len=166 (x-id naming another operation)
- s3proxy · put-trailing-slash-data [path]: 400 InvalidArgument — 400 InvalidArgument (PUT data to key ending in /)
- seaweedfs · put-trailing-slash-data [path]: 400 EntityTooLarge — 400 EntityTooLarge (PUT data to key ending in /)
- versitygw · put-trailing-slash-data [path]: 400 DirectoryObjectContainsData — 400 DirectoryObjectContainsData (PUT data to key ending in /)
- s3proxy · put-trailing-slash-data [vhost]: 400 InvalidArgument — 400 InvalidArgument (PUT data to key ending in /)
- seaweedfs · put-trailing-slash-data [vhost]: 400 EntityTooLarge — 400 EntityTooLarge (PUT data to key ending in /)
- versitygw · put-trailing-slash-data [vhost]: 400 DirectoryObjectContainsData — 400 DirectoryObjectContainsData (PUT data to key ending in /)
- cloudserver · put-key-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'plus+key' sent as 'plus+key')
- s3proxy · put-key-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'plus+key' sent as 'plus+key')
- cloudserver · put-key-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'plus+key' sent as 'plus+key')
- s3proxy · put-key-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'plus+key' sent as 'plus+key')
- cloudserver · get-key-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=248 (GET key 'plus+key' sent as 'plus+key')
- s3proxy · get-key-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=883 (GET key 'plus+key' sent as 'plus+key')
- cloudserver · get-key-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=248 (GET key 'plus+key' sent as 'plus+key')
- s3proxy · get-key-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=883 (GET key 'plus+key' sent as 'plus+key')
- s3proxy · put-key-tilde-encoded [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 't~ilde' sent as 't%7Eilde')
- s3proxy · put-key-tilde-encoded [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 't~ilde' sent as 't%7Eilde')
- s3proxy · get-key-tilde-encoded [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=883 (GET key 't~ilde' sent as 't%7Eilde')
- s3proxy · get-key-tilde-encoded [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=883 (GET key 't~ilde' sent as 't%7Eilde')
- s3proxy · put-key-encoded-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'a/b' sent as 'a%2Fb')
- s3proxy · put-key-encoded-slash [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'a/b' sent as 'a%2Fb')
- s3proxy · get-key-encoded-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=880 (GET key 'a/b' sent as 'a%2Fb')
- s3proxy · get-key-encoded-slash [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=880 (GET key 'a/b' sent as 'a%2Fb')
- rustfs · put-key-double-slash [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'a//b' sent as 'a//b')
- s3proxy · put-key-double-slash [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'a//b' sent as 'a//b')
- seaweedfs · put-key-double-slash [path]: 200 — 200; listed=['a/b'] (PUT key 'a//b' sent as 'a//b')
- versitygw · put-key-double-slash [path]: 200 — 200; listed=['a/b'] (PUT key 'a//b' sent as 'a//b')
- rustfs · put-key-double-slash [vhost]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'a//b' sent as 'a//b')
- s3proxy · put-key-double-slash [vhost]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'a//b' sent as 'a//b')
- seaweedfs · put-key-double-slash [vhost]: 200 — 200; listed=['a/b'] (PUT key 'a//b' sent as 'a//b')
- versitygw · put-key-double-slash [vhost]: 200 — 200; listed=['a/b'] (PUT key 'a//b' sent as 'a//b')
- rustfs · get-key-double-slash [path]: setup-refused — setup refused by backend: seed a//b: <Resp 400 InvalidArgument len=118 b'<?xml version="1.0" encoding="UTF-8"?><Error><Code>InvalidArgument</Code><Message>Invalid object key</Message></Error>'> (GET key 'a//b' sent as 'a//b')
- s3proxy · get-key-double-slash [path]: setup-refused — setup refused by backend: seed a//b: <Resp 400 InvalidArgument len=238 b"<?xml version='1.0' encoding='UTF-8'?><Error><Code>InvalidArgument</Code><Message>The key holds an empty path segment, a"> (GET key 'a//b' sent as 'a//b')
- rustfs · get-key-double-slash [vhost]: setup-refused — setup refused by backend: seed a//b: <Resp 400 InvalidArgument len=118 b'<?xml version="1.0" encoding="UTF-8"?><Error><Code>InvalidArgument</Code><Message>Invalid object key</Message></Error>'> (GET key 'a//b' sent as 'a//b')
- s3proxy · get-key-double-slash [vhost]: setup-refused — setup refused by backend: seed a//b: <Resp 400 InvalidArgument len=238 b"<?xml version='1.0' encoding='UTF-8'?><Error><Code>InvalidArgument</Code><Message>The key holds an empty path segment, a"> (GET key 'a//b' sent as 'a//b')
- rustfs · put-key-dot-segment [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'a/./b' sent as 'a/./b')
- s3proxy · put-key-dot-segment [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'a/./b' sent as 'a/./b')
- seaweedfs · put-key-dot-segment [path]: 400 InvalidRequest — 400 InvalidRequest (PUT key 'a/./b' sent as 'a/./b')
- versitygw · put-key-dot-segment [path]: 400 400 — 400 400 (PUT key 'a/./b' sent as 'a/./b')
- rustfs · put-key-dot-segment [vhost]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'a/./b' sent as 'a/./b')
- s3proxy · put-key-dot-segment [vhost]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'a/./b' sent as 'a/./b')
- seaweedfs · put-key-dot-segment [vhost]: 400 InvalidRequest — 400 InvalidRequest (PUT key 'a/./b' sent as 'a/./b')
- versitygw · put-key-dot-segment [vhost]: 400 400 — 400 400 (PUT key 'a/./b' sent as 'a/./b')
- rustfs · get-key-dot-segment [path]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 InvalidArgument len=118 b'<?xml version="1.0" encoding="UTF-8"?><Error><Code>InvalidArgument</Code><Message>Invalid object key</Message></Error>'> (GET key 'a/./b' sent as 'a/./b')
- s3proxy · get-key-dot-segment [path]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 InvalidArgument len=218 b'<?xml version=\'1.0\' encoding=\'UTF-8\'?><Error><Code>InvalidArgument</Code><Message>The key holds a "." path segment, whic'> (GET key 'a/./b' sent as 'a/./b')
- seaweedfs · get-key-dot-segment [path]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 InvalidRequest len=265 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>InvalidRequest</Code><Message>Invalid Request</Message><Resource>/mb'> (GET key 'a/./b' sent as 'a/./b')
- versitygw · get-key-dot-segment [path]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 400 len=244 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>400</Code><Message>Bad Request</Message><RequestId>CMVSB455H3ZPNUJD<'> (GET key 'a/./b' sent as 'a/./b')
- rustfs · get-key-dot-segment [vhost]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 InvalidArgument len=118 b'<?xml version="1.0" encoding="UTF-8"?><Error><Code>InvalidArgument</Code><Message>Invalid object key</Message></Error>'> (GET key 'a/./b' sent as 'a/./b')
- s3proxy · get-key-dot-segment [vhost]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 InvalidArgument len=218 b'<?xml version=\'1.0\' encoding=\'UTF-8\'?><Error><Code>InvalidArgument</Code><Message>The key holds a "." path segment, whic'> (GET key 'a/./b' sent as 'a/./b')
- seaweedfs · get-key-dot-segment [vhost]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 InvalidRequest len=265 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>InvalidRequest</Code><Message>Invalid Request</Message><Resource>/mb'> (GET key 'a/./b' sent as 'a/./b')
- versitygw · get-key-dot-segment [vhost]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 400 len=244 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>400</Code><Message>Bad Request</Message><RequestId>6K4SUJ6VXAN2G5OV<'> (GET key 'a/./b' sent as 'a/./b')
- rustfs · put-key-dotdot-segment [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'x/../y' sent as 'x/../y')
- s3proxy · put-key-dotdot-segment [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'x/../y' sent as 'x/../y')
- seaweedfs · put-key-dotdot-segment [path]: 400 InvalidRequest — 400 InvalidRequest (PUT key 'x/../y' sent as 'x/../y')
- versitygw · put-key-dotdot-segment [path]: 400 400 — 400 400 (PUT key 'x/../y' sent as 'x/../y')
- rustfs · put-key-dotdot-segment [vhost]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'x/../y' sent as 'x/../y')
- s3proxy · put-key-dotdot-segment [vhost]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'x/../y' sent as 'x/../y')
- seaweedfs · put-key-dotdot-segment [vhost]: 400 InvalidRequest — 400 InvalidRequest (PUT key 'x/../y' sent as 'x/../y')
- versitygw · put-key-dotdot-segment [vhost]: 400 400 — 400 400 (PUT key 'x/../y' sent as 'x/../y')
- rustfs · get-key-dotdot-segment [path]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 InvalidArgument len=118 b'<?xml version="1.0" encoding="UTF-8"?><Error><Code>InvalidArgument</Code><Message>Invalid object key</Message></Error>'> (GET key 'x/../y' sent as 'x/../y')
- s3proxy · get-key-dotdot-segment [path]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 InvalidArgument len=219 b'<?xml version=\'1.0\' encoding=\'UTF-8\'?><Error><Code>InvalidArgument</Code><Message>The key holds a ".." path segment, whi'> (GET key 'x/../y' sent as 'x/../y')
- seaweedfs · get-key-dotdot-segment [path]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 InvalidRequest len=267 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>InvalidRequest</Code><Message>Invalid Request</Message><Resource>/mb'> (GET key 'x/../y' sent as 'x/../y')
- versitygw · get-key-dotdot-segment [path]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 400 len=244 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>400</Code><Message>Bad Request</Message><RequestId>75V6W1IH2Y7CR15I<'> (GET key 'x/../y' sent as 'x/../y')
- rustfs · get-key-dotdot-segment [vhost]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 InvalidArgument len=118 b'<?xml version="1.0" encoding="UTF-8"?><Error><Code>InvalidArgument</Code><Message>Invalid object key</Message></Error>'> (GET key 'x/../y' sent as 'x/../y')
- s3proxy · get-key-dotdot-segment [vhost]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 InvalidArgument len=219 b'<?xml version=\'1.0\' encoding=\'UTF-8\'?><Error><Code>InvalidArgument</Code><Message>The key holds a ".." path segment, whi'> (GET key 'x/../y' sent as 'x/../y')
- seaweedfs · get-key-dotdot-segment [vhost]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 InvalidRequest len=267 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>InvalidRequest</Code><Message>Invalid Request</Message><Resource>/mb'> (GET key 'x/../y' sent as 'x/../y')
- versitygw · get-key-dotdot-segment [vhost]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 400 len=244 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>400</Code><Message>Bad Request</Message><RequestId>ABVQ9FX8XCNMTTUV<'> (GET key 'x/../y' sent as 'x/../y')
- garage · put-key-leading-slash [path]: 200 — 200; listed=['lead'] (PUT key '/lead' sent as '/lead')
- rustfs · put-key-leading-slash [path]: 200 — 200; listed=['lead'] (PUT key '/lead' sent as '/lead')
- s3proxy · put-key-leading-slash [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key '/lead' sent as '/lead')
- seaweedfs · put-key-leading-slash [path]: 200 — 200; listed=['lead'] (PUT key '/lead' sent as '/lead')
- versitygw · put-key-leading-slash [path]: 200 — 200; listed=['lead'] (PUT key '/lead' sent as '/lead')
- garage · put-key-leading-slash [vhost]: 200 — 200; listed=['lead'] (PUT key '/lead' sent as '/lead')
- rustfs · put-key-leading-slash [vhost]: 200 — 200; listed=['lead'] (PUT key '/lead' sent as '/lead')
- s3proxy · put-key-leading-slash [vhost]: 400 InvalidArgument — 400 InvalidArgument (PUT key '/lead' sent as '/lead')
- seaweedfs · put-key-leading-slash [vhost]: 200 — 200; listed=['lead'] (PUT key '/lead' sent as '/lead')
- versitygw · put-key-leading-slash [vhost]: 200 — 200; listed=['lead'] (PUT key '/lead' sent as '/lead')
- s3proxy · get-key-leading-slash [path]: setup-refused — setup refused by backend: seed /lead: <Resp 400 InvalidArgument len=190 b"<?xml version='1.0' encoding='UTF-8'?><Error><Code>InvalidArgument</Code><Message>The name leads outside the directory i"> (GET key '/lead' sent as '/lead')
- s3proxy · get-key-leading-slash [vhost]: setup-refused — setup refused by backend: seed /lead: <Resp 400 InvalidArgument len=190 b"<?xml version='1.0' encoding='UTF-8'?><Error><Code>InvalidArgument</Code><Message>The name leads outside the directory i"> (GET key '/lead' sent as '/lead')
- s3proxy · put-key-semicolon [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'a;b' sent as 'a;b')
- s3proxy · put-key-semicolon [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'a;b' sent as 'a;b')
- s3proxy · get-key-semicolon [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=878 (GET key 'a;b' sent as 'a;b')
- s3proxy · get-key-semicolon [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=878 (GET key 'a;b' sent as 'a;b')
- seaweedfs · put-key-backslash [path]: 200 — 200; listed=['a/b'] (PUT key 'a\\b' sent as 'a%5Cb')
- seaweedfs · put-key-backslash [vhost]: 200 — 200; listed=['a/b'] (PUT key 'a\\b' sent as 'a%5Cb')
- cloudserver · put-key-1024 [path]: 400 KeyTooLong — 400 KeyTooLong (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- rustfs · put-key-1024 [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- s3proxy · put-key-1024 [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- seaweedfs · put-key-1024 [path]: 400 KeyTooLongError — 400 KeyTooLongError (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- versitygw · put-key-1024 [path]: 400 KeyTooLongError — 400 KeyTooLongError (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- cloudserver · put-key-1024 [vhost]: 400 KeyTooLong — 400 KeyTooLong (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- rustfs · put-key-1024 [vhost]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- s3proxy · put-key-1024 [vhost]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- seaweedfs · put-key-1024 [vhost]: 400 KeyTooLongError — 400 KeyTooLongError (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- versitygw · put-key-1024 [vhost]: 400 KeyTooLongError — 400 KeyTooLongError (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- cloudserver · get-key-1024 [path]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- rustfs · get-key-1024 [path]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- s3proxy · get-key-1024 [path]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- seaweedfs · get-key-1024 [path]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- versitygw · get-key-1024 [path]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- cloudserver · get-key-1024 [vhost]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- rustfs · get-key-1024 [vhost]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- s3proxy · get-key-1024 [vhost]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- seaweedfs · get-key-1024 [vhost]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- versitygw · get-key-1024 [vhost]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- cloudserver · put-key-ctrl-tab [path]: 400 InvalidInput — 400 InvalidInput (PUT key 't\tab' sent as 't%09ab')
- cloudserver · put-key-ctrl-tab [vhost]: 400 InvalidInput — 400 InvalidInput (PUT key 't\tab' sent as 't%09ab')
- cloudserver · get-key-ctrl-tab [path]: setup-refused — setup refused by backend: seed t	ab: <Resp 400 InvalidInput len=212 b'<?xml version="1.0" encoding="UTF-8"?><Error><Code>InvalidInput</Code><Message>object keys cannot contain non-printable '> (GET key 't\tab' sent as 't%09ab')
- cloudserver · get-key-ctrl-tab [vhost]: setup-refused — setup refused by backend: seed t	ab: <Resp 400 InvalidInput len=212 b'<?xml version="1.0" encoding="UTF-8"?><Error><Code>InvalidInput</Code><Message>object keys cannot contain non-printable '> (GET key 't\tab' sent as 't%09ab')
- cloudserver · get-hdr-dup-meta-headers [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=248 (GET with [('x-amz-meta-dup', 'one'), ('x-amz-meta-dup', 'two')])
- s3proxy · get-hdr-dup-meta-headers [path]: 403 AccessDenied — 403 AccessDenied len=202 (GET with [('x-amz-meta-dup', 'one'), ('x-amz-meta-dup', 'two')])
- cloudserver · get-hdr-dup-meta-headers [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=248 (GET with [('x-amz-meta-dup', 'one'), ('x-amz-meta-dup', 'two')])
- s3proxy · get-hdr-dup-meta-headers [vhost]: 403 AccessDenied — 403 AccessDenied len=202 (GET with [('x-amz-meta-dup', 'one'), ('x-amz-meta-dup', 'two')])
- versitygw · get-hdr-header-odd-whitespace [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=2450 (GET with [('x-amz-meta-ws', '  a   b\t c  ')])
- versitygw · get-hdr-header-odd-whitespace [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=2454 (GET with [('x-amz-meta-ws', '  a   b\t c  ')])
- s3proxy · put-unicode-meta [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (non-ASCII x-amz-meta value)
- s3proxy · put-unicode-meta [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (non-ASCII x-amz-meta value)
- cloudserver · put-if-none-match [path]: 200 — 200; obj unchanged (conditional create on existing key (expect 412))
- garage · put-if-none-match [path]: 200 — 200; obj unchanged (conditional create on existing key (expect 412))
- cloudserver · put-if-none-match [vhost]: 200 — 200; obj unchanged (conditional create on existing key (expect 412))
- garage · put-if-none-match [vhost]: 200 — 200; obj unchanged (conditional create on existing key (expect 412))
- rustfs · delobjs-none [path]: 400 MissingContentMD5 — 400 MissingContentMD5; still present=['d1', 'd2', 'd 3'] (DeleteObjects)
- s3proxy · delobjs-none [path]: 400 InvalidRequest — 400 InvalidRequest; still present=['d1', 'd2', 'd 3'] (DeleteObjects)
- versitygw · delobjs-none [path]: 400 InvalidRequest — 400 InvalidRequest; still present=['d1', 'd2', 'd 3'] (DeleteObjects)
- rustfs · delobjs-none [vhost]: 400 MissingContentMD5 — 400 MissingContentMD5; still present=['d1', 'd2', 'd 3'] (DeleteObjects)
- s3proxy · delobjs-none [vhost]: 400 InvalidRequest — 400 InvalidRequest; still present=['d1', 'd2', 'd 3'] (DeleteObjects)
- versitygw · delobjs-none [vhost]: 400 InvalidRequest — 400 InvalidRequest; still present=['d1', 'd2', 'd 3'] (DeleteObjects)
- rustfs · delobjs-form-ctype [vhost]: 400 InvalidArgument — 400 InvalidArgument; still present=['d1', 'd2', 'd 3'] (DeleteObjects)
- rustfs · get-range-multi [path]: 400 InvalidArgument — 400 InvalidArgument (multi-range)
- rustfs · get-range-multi [vhost]: 400 InvalidArgument — 400 InvalidArgument (multi-range)
- garage · sigv2-get [path]: 400 InvalidRequest — 400 InvalidRequest len=210 (SigV2 header auth)
- versitygw · sigv2-get [path]: 403 AccessDenied — 403 AccessDenied len=304 (SigV2 header auth)
- garage · sigv2-get [vhost]: 400 InvalidRequest — 400 InvalidRequest len=192 (SigV2 header auth)
- versitygw · sigv2-get [vhost]: 403 AccessDenied — 403 AccessDenied len=304 (SigV2 header auth)
- garage · sigv2-put [path]: 400 InvalidRequest — 400 InvalidRequest (SigV2 PUT)
- versitygw · sigv2-put [path]: 403 AccessDenied — 403 AccessDenied (SigV2 PUT)
- garage · sigv2-put [vhost]: 400 InvalidRequest — 400 InvalidRequest (SigV2 PUT)
- versitygw · sigv2-put [vhost]: 403 AccessDenied — 403 AccessDenied (SigV2 PUT)
- garage · sigv2-list [path]: 400 InvalidRequest — 400 InvalidRequest (SigV2 ListObjects /b/)
- versitygw · sigv2-list [path]: 403 AccessDenied — 403 AccessDenied (SigV2 ListObjects /b/)
- garage · sigv2-list [vhost]: 400 InvalidRequest — 400 InvalidRequest (SigV2 ListObjects /b/)
- versitygw · sigv2-list [vhost]: 403 AccessDenied — 403 AccessDenied (SigV2 ListObjects /b/)
- garage · presign-v4-expired [path]: 400 InvalidRequest — 400 InvalidRequest (expired presigned URL -> 403)
- garage · presign-v4-expired [vhost]: 400 InvalidRequest — 400 InvalidRequest (expired presigned URL -> 403)
- garage · presign-v2-get [path]: 403 AccessDenied — 403 AccessDenied len=218 (SigV2 presigned GET)
- versitygw · presign-v2-get [path]: 400 InvalidRequest — 400 InvalidRequest len=336 (SigV2 presigned GET)
- garage · presign-v2-get [vhost]: 403 AccessDenied — 403 AccessDenied len=200 (SigV2 presigned GET)
- versitygw · presign-v2-get [vhost]: 400 InvalidRequest — 400 InvalidRequest len=336 (SigV2 presigned GET)
- cloudserver · post-object [path]: 501 NotImplemented — 501 NotImplemented (POST Object multipart/form-data)
- cloudserver · post-object [vhost]: 501 NotImplemented — 501 NotImplemented (POST Object multipart/form-data)
- cloudserver · post-object-201 [path]: 501 NotImplemented — 501 NotImplemented (success_action_status=201)
- cloudserver · post-object-201 [vhost]: 501 NotImplemented — 501 NotImplemented (success_action_status=201)
