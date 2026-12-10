# S3 middlebox conformance: haproxy

- run `198163` label **haproxy** impl `haproxy` git `94b8e72`

## Totals

| backend | cases | ok | backend findings | MB defects | divergent | wire diffs |
|---|---|---|---|---|---|---|
| ceph-rados | 518 | 492 | 26 | 0 | 0 | 0 |
| s3proxy-path | 259 | 228 | 31 | 0 | 0 | 0 |

## Middlebox failures (0)

None: every case behaved through the middlebox exactly as direct, byte-transparent on the wire.

## Optimization evidence (backend-side connections)

No metrics recorded.

## Conformance matrix

| suite | case | style | ceph-rados | s3proxy-path | source |
|---|---|---|---|---|---|
| dialects | listbuckets | path | ok | ok | all clients |
| payload | P1-unsigned-payload | path | ok | ok | rclone PutObject, CLI v2 WHEN_REQUIRED, JS v3 WHEN_REQUIRED |
| dialects | listbuckets | vhost | ok |  | all clients |
| payload | P1-unsigned-payload | vhost | ok |  | rclone PutObject, CLI v2 WHEN_REQUIRED, JS v3 WHEN_REQUIRED |
| dialects | headbucket | path | ok | ok | rclone, restic, s5cmd |
| payload | P2-hex-sha256 | path | ok | ok | boto3/CLI v1, s3cmd, s5cmd, Go v2 |
| dialects | headbucket | vhost | ok |  | rclone, restic, s5cmd |
| payload | P2-hex-sha256 | vhost | ok |  | boto3/CLI v1, s3cmd, s5cmd, Go v2 |
| dialects | headbucket-slash | path | ok | ok | s3cmd/minio-go style |
| payload | P3-unsigned-trailer-crc32 | path | ok | ok | JS v3 stream body, Java v2 async UploadPart |
| dialects | headbucket-slash | vhost | ok |  | s3cmd/minio-go style |
| payload | P3-unsigned-trailer-crc32 | vhost | ok |  | JS v3 stream body, Java v2 async UploadPart |
| dialects | location | path | ok | ok | s3cmd, AWS SDKs |
| payload | P3b-unsigned-trailer-te | path | ok | ok | JS v3 (TE: chunked, no CL) |
| dialects | location | vhost | ok |  | s3cmd, AWS SDKs |
| payload | P3b-unsigned-trailer-te | vhost | ok |  | JS v3 (TE: chunked, no CL) |
| dialects | location-slash-empty | path | ok | ok | minio-go (probe before first use) |
| payload | P4-unsigned-trailer-crc64 | path | ok | ok | AWS CLI v2 CRT s3 cp |
| dialects | location-slash-empty | vhost | ok |  | minio-go (probe before first use) |
| payload | P4-unsigned-trailer-crc64 | vhost | ok |  | AWS CLI v2 CRT s3 cp |
| dialects | createbucket | path | ok | ok | botocore, Go v2, Java v2 (no trailing slash) |
| payload | P5-wrong-trailer | path | ok | ok | negative |
| dialects | createbucket | vhost | ok |  | botocore, Go v2, Java v2 (no trailing slash) |
| payload | P5-wrong-trailer | vhost | ok |  | negative |
| dialects | createbucket-slash | path | ok | ok | s3cmd mb, minio-go, JS v3 |
| payload | P6-signed-chunks | path | ok | ok | minio-go over HTTP, Java v2 WHEN_REQUIRED |
| dialects | createbucket-slash | vhost | ok |  | s3cmd mb, minio-go, JS v3 |
| payload | P6-signed-chunks | vhost | ok |  | minio-go over HTTP, Java v2 WHEN_REQUIRED |
| dialects | createbucket-locconstraint-us-east-1 | path | B:400 IllegalLocationConstraintException | ok | clients that always send LocationConstraint |
| payload | P6b-signed-chunks-te | path | ok | ok | crafted |
| dialects | createbucket-locconstraint-us-east-1 | vhost | B:400 IllegalLocationConstraintException |  | clients that always send LocationConstraint |
| payload | P6b-signed-chunks-te | vhost | ok |  | crafted |
| dialects | createbucket-locconstraint-US | path | B:400 IllegalLocationConstraintException | ok | s3cmd (bucket_location = US default) |
| payload | P7-bad-chunk0-sig | path | ok | ok | negative |
| dialects | createbucket-locconstraint-US | vhost | B:400 IllegalLocationConstraintException |  | s3cmd (bucket_location = US default) |
| payload | P7-bad-chunk0-sig | vhost | ok |  | negative |
| dialects | createbucket-existing | path | ok | ok | rclone (CreateBucket before every upload) |
| payload | P7b-bad-final-chunk-sig | path | B:200 | ok | negative (Ceph accepted it in the lab) |
| dialects | createbucket-existing | vhost | ok |  | rclone (CreateBucket before every upload) |
| payload | P7b-bad-final-chunk-sig | vhost | B:200 |  | negative (Ceph accepted it in the lab) |
| dialects | deletebucket-slash | path | ok | ok | s3cmd rb, minio-go, JS v3 |
| payload | P8-signed-trailer | path | ok | ok | Java v2 sync PutObject default, minio-go TrailingHeaders |
| dialects | deletebucket-slash | vhost | ok |  | s3cmd rb, minio-go, JS v3 |
| payload | P8-signed-trailer | vhost | ok |  | Java v2 sync PutObject default, minio-go TrailingHeaders |
| dialects | list-v1 | path | ok | ok | s3cmd ls (V1) |
| payload | P9a-decoded-len-plus | path | ok | ok | negative |
| dialects | list-v1 | vhost | ok |  | s3cmd ls (V1) |
| payload | P9a-decoded-len-plus | vhost | ok |  | negative |
| dialects | list-v1-slash | path | ok | ok | s3cmd ls (V1) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P9b-decoded-len-minus | path | ok | ok | negative |
| dialects | list-v1-slash | vhost | ok |  | s3cmd ls (V1) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P9b-decoded-len-minus | vhost | ok |  | negative |
| dialects | list-v1-slash-delim | path | ok | ok | s3cmd: GET /b/?delimiter=%2F |
| payload | P10-wrong-md5 | path | ok | ok | negative |
| dialects | list-v1-slash-delim | vhost | ok |  | s3cmd: GET /b/?delimiter=%2F |
| payload | P10-wrong-md5 | vhost | ok |  | negative |
| dialects | list-v1-slash-delim-slash | path | ok | ok | s3cmd: GET /b/?delimiter=%2F + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P11-wrong-crc32-header | path | B:200 | ok | negative |
| dialects | list-v1-slash-delim-slash | vhost | ok |  | s3cmd: GET /b/?delimiter=%2F + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P11-wrong-crc32-header | vhost | B:200 |  | negative |
| dialects | list-v2-cli-order | path | ok | ok | AWS CLI v1/v2 s3 ls |
| payload | P12-plain-te-unsigned | path | ok | ok | curl -T -, generic HTTP stacks |
| dialects | list-v2-cli-order | vhost | ok |  | AWS CLI v1/v2 s3 ls |
| payload | P12-plain-te-unsigned | vhost | ok |  | curl -T -, generic HTTP stacks |
| dialects | list-v2-cli-order-slash | path | ok | ok | AWS CLI v1/v2 s3 ls + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P12b-plain-te-hex | path | ok | ok | generic HTTP stacks |
| dialects | list-v2-cli-order-slash | vhost | ok |  | AWS CLI v1/v2 s3 ls + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P12b-plain-te-hex | vhost | ok |  | generic HTTP stacks |
| dialects | list-v2-rclone | path | ok | ok | rclone |
| payload | P12c-plain-te-http-trailer | path | ok | ok | generic HTTP stacks (RFC 9112 trailer section) |
| dialects | list-v2-rclone | vhost | ok |  | rclone |
| payload | P12c-plain-te-http-trailer | vhost | ok |  | generic HTTP stacks (RFC 9112 trailer section) |
| dialects | list-v2-rclone-slash | path | ok | ok | rclone + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P13-cl-and-te | path | ok | ok | negative (request smuggling shape) |
| dialects | list-v2-rclone-slash | vhost | ok |  | rclone + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P13-cl-and-te | vhost | ok |  | negative (request smuggling shape) |
| dialects | list-v2-miniogo | path | ok | ok | minio-go/mc |
| payload | P16-signed-chunk-8192 | path | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-miniogo | vhost | ok |  | minio-go/mc |
| payload | P16-signed-chunk-8192 | vhost | ok |  | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-miniogo-slash | path | ok | ok | minio-go/mc + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-8192 | path | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-miniogo-slash | vhost | ok |  | minio-go/mc + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-8192 | vhost | ok |  | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-bare | path | ok | ok | Go v2, JS v3, Java v2 |
| payload | P16-signed-chunk-8193 | path | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-bare | vhost | ok |  | Go v2, JS v3, Java v2 |
| payload | P16-signed-chunk-8193 | vhost | ok |  | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-bare-slash | path | ok | ok | Go v2, JS v3, Java v2 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-8193 | path | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-bare-slash | vhost | ok |  | Go v2, JS v3, Java v2 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-8193 | vhost | ok |  | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-unencoded-delim | path | ok | ok | hand-written clients (unencoded / in query) |
| payload | P16-signed-chunk-65535 | path | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-unencoded-delim | vhost | ok |  | hand-written clients (unencoded / in query) |
| payload | P16-signed-chunk-65535 | vhost | ok |  | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-unencoded-delim-slash | path | ok | ok | hand-written clients (unencoded / in query) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-65535 | path | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-unencoded-delim-slash | vhost | ok |  | hand-written clients (unencoded / in query) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-65535 | vhost | ok |  | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-slash-raw | path | ok | ok | unencoded / in prefix |
| payload | P16-signed-chunk-70000 | path | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-slash-raw | vhost | ok |  | unencoded / in prefix |
| payload | P16-signed-chunk-70000 | vhost | ok |  | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-slash-raw-slash | path | ok | ok | unencoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-70000 | path | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-slash-raw-slash | vhost | ok |  | unencoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-70000 | vhost | ok |  | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-encoded | path | ok | ok | encoded / in prefix |
| payload | P16-signed-chunk-69999 | path | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-encoded | vhost | ok |  | encoded / in prefix |
| payload | P16-signed-chunk-69999 | vhost | ok |  | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-encoded-slash | path | ok | ok | encoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-69999 | path | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-encoded-slash | vhost | ok |  | encoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-69999 | vhost | ok |  | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-lowerhex | path | ok | ok | lower-case percent hex |
| payload | P16-signed-chunk-17 | path | ok | ok | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-lowerhex | vhost | ok |  | lower-case percent hex |
| payload | P16-signed-chunk-17 | vhost | ok |  | SigV4 streaming chunk-size ladder (report C6) |
| dialects | list-v2-prefix-lowerhex-slash | path | ok | ok | lower-case percent hex + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-17 | path | ok | ok | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-prefix-lowerhex-slash | vhost | ok |  | lower-case percent hex + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P16t-unsigned-trailer-chunk-17 | vhost | ok |  | SDK default checksum mode (report C6/C7/F12) |
| dialects | list-v2-start-after | path | ok | ok | start-after |
| payload | P15-small-chunks-unsigned | path | ok | ok | edge (only versitygw enforces >= 8 KiB) |
| dialects | list-v2-start-after | vhost | ok |  | start-after |
| payload | P15-small-chunks-unsigned | vhost | ok |  | edge (only versitygw enforces >= 8 KiB) |
| dialects | list-v2-start-after-slash | path | ok | ok | start-after + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P15b-small-chunks-signed | path | ok | ok | edge |
| dialects | list-v2-start-after-slash | vhost | ok |  | start-after + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| payload | P15b-small-chunks-signed | vhost | ok |  | edge |
| dialects | list-v2-maxkeys-1 | path | ok | ok | paging |
| dialects | list-v2-maxkeys-1 | vhost | ok |  | paging |
| dialects | list-v2-maxkeys-1-slash | path | ok | ok | paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-maxkeys-1-slash | vhost | ok |  | paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-maxkeys-0 | path | ok | ok | max-keys=0 edge |
| dialects | list-v2-maxkeys-0 | vhost | ok |  | max-keys=0 edge |
| dialects | list-v2-maxkeys-0-slash | path | ok | ok | max-keys=0 edge + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-maxkeys-0-slash | vhost | ok |  | max-keys=0 edge + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v1-marker | path | ok | ok | V1 marker paging |
| dialects | list-v1-marker | vhost | ok |  | V1 marker paging |
| dialects | list-v1-marker-slash | path | ok | ok | V1 marker paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v1-marker-slash | vhost | ok |  | V1 marker paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-in-prefix | path | ok | ok | + encoded as %2B |
| dialects | list-v2-plus-in-prefix | vhost | ok |  | + encoded as %2B |
| dialects | list-v2-plus-in-prefix-slash | path | ok | ok | + encoded as %2B + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-in-prefix-slash | vhost | ok |  | + encoded as %2B + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-literal | path | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | literal + in query (form-encoding ambiguity) |
| dialects | list-v2-plus-literal | vhost | B:403 SignatureDoesNotMatch |  | literal + in query (form-encoding ambiguity) |
| dialects | list-v2-plus-literal-slash | path | B:403 SignatureDoesNotMatch | B:403 SignatureDoesNotMatch | literal + in query (form-encoding ambiguity) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-literal-slash | vhost | B:403 SignatureDoesNotMatch |  | literal + in query (form-encoding ambiguity) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-space-encoded | path | ok | ok | space as %20 |
| dialects | list-v2-space-encoded | vhost | ok |  | space as %20 |
| dialects | list-v2-space-encoded-slash | path | ok | ok | space as %20 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-space-encoded-slash | vhost | ok |  | space as %20 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-delim-nonslash | path | ok | B:501 NotImplemented | delimiter other than / |
| dialects | list-v2-delim-nonslash | vhost | ok |  | delimiter other than / |
| dialects | list-v2-delim-nonslash-slash | path | ok | B:501 NotImplemented | delimiter other than / + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-delim-nonslash-slash | vhost | ok |  | delimiter other than / + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-versions | path | ok | B:501 NotImplemented | ListObjectVersions |
| dialects | list-versions | vhost | ok |  | ListObjectVersions |
| dialects | list-versions-slash | path | ok | B:501 NotImplemented | ListObjectVersions + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-versions-slash | vhost | ok |  | ListObjectVersions + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-dup-param | path | ok | ok | duplicate parameter (first vs last wins) |
| dialects | list-v2-dup-param | vhost | ok |  | duplicate parameter (first vs last wins) |
| dialects | list-v2-dup-param-slash | path | ok | ok | duplicate parameter (first vs last wins) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-dup-param-slash | vhost | ok |  | duplicate parameter (first vs last wins) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unknown-param | path | ok | ok | unknown query parameter |
| dialects | list-v2-unknown-param | vhost | ok |  | unknown query parameter |
| dialects | list-v2-unknown-param-slash | path | ok | ok | unknown query parameter + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unknown-param-slash | vhost | ok |  | unknown query parameter + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-all-empty | path | ok | ok | empty-valued parameters |
| dialects | list-v2-all-empty | vhost | ok |  | empty-valued parameters |
| dialects | list-v2-all-empty-slash | path | ok | ok | empty-valued parameters + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-all-empty-slash | vhost | ok |  | empty-valued parameters + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-flag-noequals | path | ok | ok | parameter without '=' |
| dialects | list-v2-flag-noequals | vhost | ok |  | parameter without '=' |
| dialects | list-v2-flag-noequals-slash | path | ok | ok | parameter without '=' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-flag-noequals-slash | vhost | ok |  | parameter without '=' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-trailing-amp | path | ok | ok | trailing '&' |
| dialects | list-v2-trailing-amp | vhost | ok |  | trailing '&' |
| dialects | list-v2-trailing-amp-slash | path | ok | ok | trailing '&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-trailing-amp-slash | vhost | ok |  | trailing '&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-double-amp | path | ok | ok | empty parameter between '&&' |
| dialects | list-v2-double-amp | vhost | ok |  | empty parameter between '&&' |
| dialects | list-v2-double-amp-slash | path | ok | ok | empty parameter between '&&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-double-amp-slash | vhost | ok |  | empty parameter between '&&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-equals | path | ok | ok | '=' encoded inside a value |
| dialects | list-v2-encoded-equals | vhost | ok |  | '=' encoded inside a value |
| dialects | list-v2-encoded-equals-slash | path | ok | ok | '=' encoded inside a value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-equals-slash | vhost | ok |  | '=' encoded inside a value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-raw-semicolon | path | ok | ok | raw ';' (legacy query separator) |
| dialects | list-v2-raw-semicolon | vhost | ok |  | raw ';' (legacy query separator) |
| dialects | list-v2-raw-semicolon-slash | path | ok | ok | raw ';' (legacy query separator) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-raw-semicolon-slash | vhost | ok |  | raw ';' (legacy query separator) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unicode-prefix | path | ok | ok | UTF-8 percent-encoded value |
| dialects | list-v2-unicode-prefix | vhost | ok |  | UTF-8 percent-encoded value |
| dialects | list-v2-unicode-prefix-slash | path | ok | ok | UTF-8 percent-encoded value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unicode-prefix-slash | vhost | ok |  | UTF-8 percent-encoded value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-overencoded | path | ok | ok | double percent-encoding |
| dialects | list-v2-overencoded | vhost | ok |  | double percent-encoding |
| dialects | list-v2-overencoded-slash | path | ok | ok | double percent-encoding + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-overencoded-slash | vhost | ok |  | double percent-encoding + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-name | path | ok | ok | percent-encoded parameter name |
| dialects | list-v2-encoded-name | vhost | ok |  | percent-encoded parameter name |
| dialects | list-v2-encoded-name-slash | path | ok | ok | percent-encoded parameter name + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-name-slash | vhost | ok |  | percent-encoded parameter name + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-uppercase-name | path | B:200 | B:200 | parameter name case |
| dialects | list-v2-uppercase-name | vhost | B:200 |  | parameter name case |
| dialects | list-v2-uppercase-name-slash | path | B:200 | B:200 | parameter name case + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-uppercase-name-slash | vhost | B:200 |  | parameter name case + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | mpu-uploads-bare | path | ok | ok | botocore, Java v2, s3cmd |
| dialects | mpu-uploads-bare | vhost | ok |  | botocore, Java v2, s3cmd |
| dialects | mpu-uploads-empty | path | ok | ok | Go v2, JS v3, minio-go, rclone |
| dialects | mpu-uploads-empty | vhost | ok |  | Go v2, JS v3, minio-go, rclone |
| dialects | mpu-uploads-xid | path | ok | ok | Go v2 / JS v3 with x-id |
| dialects | mpu-uploads-xid | vhost | ok |  | Go v2 / JS v3 with x-id |
| dialects | mpu-param-order | path | ok | ok | uploadId before partNumber |
| dialects | mpu-param-order | vhost | ok |  | uploadId before partNumber |
| dialects | put-xid | path | ok | ok | Go v2, JS v3, rclone |
| dialects | put-xid | vhost | ok |  | Go v2, JS v3, rclone |
| dialects | get-xid | path | ok | ok | Go v2, JS v3, rclone |
| dialects | get-xid | vhost | ok |  | Go v2, JS v3, rclone |
| dialects | delete-xid | path | ok | ok | Go v2, JS v3, rclone |
| dialects | delete-xid | vhost | ok |  | Go v2, JS v3, rclone |
| dialects | get-xid-mismatch | path | ok | ok | crafted (RustFS selects op by x-id) |
| dialects | get-xid-mismatch | vhost | ok |  | crafted (RustFS selects op by x-id) |
| dialects | put-dir-marker | path | ok | ok | s3cmd/s3fs/console folder objects |
| dialects | put-dir-marker | vhost | ok |  | s3cmd/s3fs/console folder objects |
| dialects | put-trailing-slash-data | path | ok | B:400 InvalidArgument | s3cmd put to s3://b/name/ (key gets trailing /) |
| dialects | put-trailing-slash-data | vhost | ok |  | s3cmd put to s3://b/name/ (key gets trailing /) |
| dialects | get-obj-trailing-slash | path | ok | ok | s3cmd info/get with trailing / behind object name |
| dialects | get-obj-trailing-slash | vhost | ok |  | s3cmd info/get with trailing / behind object name |
| dialects | head-obj-trailing-slash | path | ok | ok | s3cmd |
| dialects | head-obj-trailing-slash | vhost | ok |  | s3cmd |
| dialects | delete-obj-trailing-slash | path | ok | ok | s3cmd del s3://b/obj/ |
| dialects | delete-obj-trailing-slash | vhost | ok |  | s3cmd del s3://b/obj/ |
| dialects | get-dir-marker | path | ok | ok | s3fs/s3cmd directory markers |
| dialects | get-dir-marker | vhost | ok |  | s3fs/s3cmd directory markers |
| dialects | put-key-space-%20 | path | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-space-%20 | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-space-%20 | path | ok | ok | key corpus |
| dialects | get-key-space-%20 | vhost | ok |  | key corpus |
| dialects | put-key-plus-literal | path | ok | B:403 SignatureDoesNotMatch | key corpus (findings 01 §4) |
| dialects | put-key-plus-literal | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-plus-literal | path | ok | B:403 SignatureDoesNotMatch | key corpus |
| dialects | get-key-plus-literal | vhost | ok |  | key corpus |
| dialects | put-key-plus-encoded | path | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-plus-encoded | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-plus-encoded | path | ok | ok | key corpus |
| dialects | get-key-plus-encoded | vhost | ok |  | key corpus |
| dialects | put-key-tilde-encoded | path | ok | B:403 SignatureDoesNotMatch | key corpus (findings 01 §4) |
| dialects | put-key-tilde-encoded | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-tilde-encoded | path | ok | B:403 SignatureDoesNotMatch | key corpus |
| dialects | get-key-tilde-encoded | vhost | ok |  | key corpus |
| dialects | put-key-lowerhex | path | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-lowerhex | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-lowerhex | path | ok | ok | key corpus |
| dialects | get-key-lowerhex | vhost | ok |  | key corpus |
| dialects | put-key-encoded-slash | path | ok | B:403 SignatureDoesNotMatch | key corpus (findings 01 §4) |
| dialects | put-key-encoded-slash | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-encoded-slash | path | ok | B:403 SignatureDoesNotMatch | key corpus |
| dialects | get-key-encoded-slash | vhost | ok |  | key corpus |
| dialects | put-key-double-slash | path | ok | B:400 InvalidArgument | key corpus (findings 01 §4) |
| dialects | put-key-double-slash | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-double-slash | path | ok | B:setup-refused | key corpus |
| dialects | get-key-double-slash | vhost | ok |  | key corpus |
| dialects | put-key-dot-segment | path | ok | B:400 InvalidArgument | key corpus (findings 01 §4) |
| dialects | put-key-dot-segment | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-dot-segment | path | ok | B:setup-refused | key corpus |
| dialects | get-key-dot-segment | vhost | ok |  | key corpus |
| dialects | put-key-dotdot-segment | path | ok | B:400 InvalidArgument | key corpus (findings 01 §4) |
| dialects | put-key-dotdot-segment | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-dotdot-segment | path | ok | B:setup-refused | key corpus |
| dialects | get-key-dotdot-segment | vhost | ok |  | key corpus |
| dialects | put-key-leading-slash | path | ok | B:400 InvalidArgument | key corpus (findings 01 §4) |
| dialects | put-key-leading-slash | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-leading-slash | path | ok | B:setup-refused | key corpus |
| dialects | get-key-leading-slash | vhost | ok |  | key corpus |
| dialects | put-key-unicode-encoded | path | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-unicode-encoded | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-unicode-encoded | path | ok | ok | key corpus |
| dialects | get-key-unicode-encoded | vhost | ok |  | key corpus |
| dialects | put-key-nfd | path | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-nfd | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-nfd | path | ok | ok | key corpus |
| dialects | get-key-nfd | vhost | ok |  | key corpus |
| dialects | put-key-semicolon | path | ok | B:403 SignatureDoesNotMatch | key corpus (findings 01 §4) |
| dialects | put-key-semicolon | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-semicolon | path | ok | B:403 SignatureDoesNotMatch | key corpus |
| dialects | get-key-semicolon | vhost | ok |  | key corpus |
| dialects | put-key-backslash | path | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-backslash | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-backslash | path | ok | ok | key corpus |
| dialects | get-key-backslash | vhost | ok |  | key corpus |
| dialects | put-key-hash-encoded | path | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-hash-encoded | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-hash-encoded | path | ok | ok | key corpus |
| dialects | get-key-hash-encoded | vhost | ok |  | key corpus |
| dialects | put-key-question-encoded | path | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-question-encoded | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-question-encoded | path | ok | ok | key corpus |
| dialects | get-key-question-encoded | vhost | ok |  | key corpus |
| dialects | put-key-percent-encoded | path | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-percent-encoded | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-percent-encoded | path | ok | ok | key corpus |
| dialects | get-key-percent-encoded | vhost | ok |  | key corpus |
| dialects | put-key-1024 | path | B:500 UnknownError | B:400 InvalidArgument | key corpus (findings 01 §4) |
| dialects | put-key-1024 | vhost | B:500 UnknownError |  | key corpus (findings 01 §4) |
| dialects | get-key-1024 | path | B:setup-refused | B:setup-refused | key corpus |
| dialects | get-key-1024 | vhost | B:setup-refused |  | key corpus |
| dialects | put-key-ctrl-tab | path | ok | ok | key corpus (findings 01 §4) |
| dialects | put-key-ctrl-tab | vhost | ok |  | key corpus (findings 01 §4) |
| dialects | get-key-ctrl-tab | path | ok | ok | key corpus |
| dialects | get-key-ctrl-tab | vhost | ok |  | key corpus |
| dialects | get-hdr-no-user-agent | path | ok | ok | s3cmd (sends no User-Agent) |
| dialects | get-hdr-no-user-agent | vhost | ok |  | s3cmd (sends no User-Agent) |
| dialects | get-hdr-ua-mozilla | path | ok | ok | browsers (MinIO changes behaviour on Mozilla) |
| dialects | get-hdr-ua-mozilla | vhost | ok |  | browsers (MinIO changes behaviour on Mozilla) |
| dialects | get-hdr-ua-boto | path | ok | ok | botocore |
| dialects | get-hdr-ua-boto | vhost | ok |  | botocore |
| dialects | get-hdr-sdk-invocation-headers | path | ok | ok | AWS SDKs v2 generation |
| dialects | get-hdr-sdk-invocation-headers | vhost | ok |  | AWS SDKs v2 generation |
| dialects | get-hdr-x-amz-user-agent | path | ok | ok | JS v3 (signed) |
| dialects | get-hdr-x-amz-user-agent | vhost | ok |  | JS v3 (signed) |
| dialects | get-hdr-checksum-mode-upper | path | ok | ok | boto3, Go v2, JS v3 |
| dialects | get-hdr-checksum-mode-upper | vhost | ok |  | boto3, Go v2, JS v3 |
| dialects | get-hdr-checksum-mode-lower | path | ok | ok | AWS CLI v2 CRT |
| dialects | get-hdr-checksum-mode-lower | vhost | ok |  | AWS CLI v2 CRT |
| dialects | get-hdr-java-te-append-md5 | path | ok | ok | AWS Java SDK v2 GetObject |
| dialects | get-hdr-java-te-append-md5 | vhost | ok |  | AWS Java SDK v2 GetObject |
| dialects | get-hdr-accept-encoding-gzip | path | ok | ok | most HTTP stacks |
| dialects | get-hdr-accept-encoding-gzip | vhost | ok |  | most HTTP stacks |
| dialects | get-hdr-accept-encoding-identity | path | ok | ok | aws-c-http |
| dialects | get-hdr-accept-encoding-identity | vhost | ok |  | aws-c-http |
| dialects | get-hdr-header-case-lower | path | ok | ok | Go net/http canonical vs raw |
| dialects | get-hdr-header-case-lower | vhost | ok |  | Go net/http canonical vs raw |
| dialects | get-hdr-dup-meta-headers | path | B:403 SignatureDoesNotMatch | B:403 AccessDenied | duplicate signed headers |
| dialects | get-hdr-dup-meta-headers | vhost | B:403 SignatureDoesNotMatch |  | duplicate signed headers |
| dialects | get-hdr-header-odd-whitespace | path | B:403 SignatureDoesNotMatch | ok | folded/odd whitespace (SigV4 trims) |
| dialects | get-hdr-header-odd-whitespace | vhost | B:403 SignatureDoesNotMatch |  | folded/odd whitespace (SigV4 trims) |
| dialects | get-hdr-date-and-amzdate | path | ok | ok | Date + x-amz-date both present |
| dialects | get-hdr-date-and-amzdate | vhost | ok |  | Date + x-amz-date both present |
| dialects | get-hdr-conn-keepalive | path | ok | ok | HTTP/1.0-era clients |
| dialects | get-hdr-conn-keepalive | vhost | ok |  | HTTP/1.0-era clients |
| dialects | put-unicode-meta | path | ok | B:403 SignatureDoesNotMatch | clients sending raw UTF-8 metadata |
| dialects | put-unicode-meta | vhost | ok |  | clients sending raw UTF-8 metadata |
| dialects | put-meta-120-headers | path | ok | B:500 InternalError | many small user-metadata fields (S3 limits bytes, not count) |
| dialects | put-meta-120-headers | vhost | ok |  | many small user-metadata fields (S3 limits bytes, not count) |
| dialects | put-big-meta | path | ok | ok | metadata near the 2 KiB limit |
| dialects | put-big-meta | vhost | ok |  | metadata near the 2 KiB limit |
| dialects | put-content-md5 | path | ok | ok | s5cmd, rclone, minio-go |
| dialects | put-content-md5 | vhost | ok |  | s5cmd, rclone, minio-go |
| dialects | put-checksum-crc32-hdr | path | ok | ok | boto3/CLI v1 2025 default (header form) |
| dialects | put-checksum-crc32-hdr | vhost | ok |  | boto3/CLI v1 2025 default (header form) |
| dialects | put-checksum-crc64-hdr | path | ok | ok | CLI v2 / C++ default algorithm |
| dialects | put-checksum-crc64-hdr | vhost | ok |  | CLI v2 / C++ default algorithm |
| dialects | put-unsigned-payload | path | ok | ok | rclone, minio-go over TLS, CLI v2 WHEN_REQUIRED |
| dialects | put-unsigned-payload | vhost | ok |  | rclone, minio-go over TLS, CLI v2 WHEN_REQUIRED |
| dialects | put-no-content-type | path | ok | ok | many |
| dialects | put-no-content-type | vhost | ok |  | many |
| dialects | put-expect-100 | path | ok | ok | botocore, Java v2, size-based in Go/JS/rclone/s5cmd |
| dialects | put-expect-100 | vhost | ok |  | botocore, Java v2, size-based in Go/JS/rclone/s5cmd |
| dialects | put-if-none-match | path | ok | ok | Terraform lockfile, Delta/Iceberg |
| dialects | put-if-none-match | vhost | ok |  | Terraform lockfile, Delta/Iceberg |
| dialects | put-zero-cl | path | ok | ok | all |
| dialects | put-zero-cl | vhost | ok |  | all |
| dialects | http10-get | path | ok | ok | HTTP/1.0 clients/monitors |
| dialects | http10-get | vhost | ok |  | HTTP/1.0 clients/monitors |
| dialects | delobjs-md5 | path | ok | ok | minio-go, s3cmd, s5cmd, pre-2025 SDKs |
| dialects | delobjs-md5 | vhost | ok |  | minio-go, s3cmd, s5cmd, pre-2025 SDKs |
| dialects | delobjs-md5-slash | path | ok | ok | s3cmd: POST /b/?delete |
| dialects | delobjs-md5-slash | vhost | ok |  | s3cmd: POST /b/?delete |
| dialects | delobjs-crc32 | path | ok | ok | AWS SDKs 2025+ (no Content-MD5) |
| dialects | delobjs-crc32 | vhost | ok |  | AWS SDKs 2025+ (no Content-MD5) |
| dialects | delobjs-crc64 | path | ok | ok | AWS CLI v2 |
| dialects | delobjs-crc64 | vhost | ok |  | AWS CLI v2 |
| dialects | delobjs-none | path | ok | B:400 InvalidRequest | no integrity header (ECS rejects) |
| dialects | delobjs-none | vhost | ok |  | no integrity header (ECS rejects) |
| dialects | delobjs-empty-value | path | ok | ok | Go v2, JS v3, s5cmd: ?delete= |
| dialects | delobjs-empty-value | vhost | ok |  | Go v2, JS v3, s5cmd: ?delete= |
| dialects | delobjs-form-ctype | path | ok | ok | curl default content-type (MinIO: form POST = STS) |
| dialects | delobjs-form-ctype | vhost | ok |  | curl default content-type (MinIO: form POST = STS) |
| dialects | get-range-mid | path | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-mid | vhost | ok |  | CLI v2/s5cmd ranged downloads |
| dialects | get-range-open | path | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-open | vhost | ok |  | CLI v2/s5cmd ranged downloads |
| dialects | get-range-suffix | path | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-suffix | vhost | ok |  | CLI v2/s5cmd ranged downloads |
| dialects | get-range-whole | path | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-whole | vhost | ok |  | CLI v2/s5cmd ranged downloads |
| dialects | get-range-beyond | path | ok | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-beyond | vhost | ok |  | CLI v2/s5cmd ranged downloads |
| dialects | get-range-416 | path | ok | ok | edge |
| dialects | get-range-416 | vhost | ok |  | edge |
| dialects | get-range-multi | path | ok | ok | edge (AWS ignores multi-range) |
| dialects | get-range-multi | vhost | ok |  | edge (AWS ignores multi-range) |
| dialects | get-partnumber-1 | path | ok | ok | CRT/parallel downloaders |
| dialects | get-partnumber-1 | vhost | ok |  | CRT/parallel downloaders |
| dialects | get-if-none-match-304 | path | ok | ok | caches/sync tools |
| dialects | get-if-none-match-304 | vhost | ok |  | caches/sync tools |
| dialects | get-if-match-412 | path | ok | ok | edge |
| dialects | get-if-match-412 | vhost | ok |  | edge |
| dialects | get-response-overrides | path | ok | ok | presigned download links |
| dialects | get-response-overrides | vhost | ok |  | presigned download links |
| dialects | head-object | path | ok | ok | all |
| dialects | head-object | vhost | ok |  | all |
| dialects | head-missing | path | ok | ok | rclone HEAD-before-PUT |
| dialects | head-missing | vhost | ok |  | rclone HEAD-before-PUT |
| dialects | copy-plain | path | ok | ok | bucket/key |
| dialects | copy-plain | vhost | ok |  | bucket/key |
| dialects | copy-leading-slash | path | ok | ok | /bucket/key (botocore) |
| dialects | copy-leading-slash | vhost | ok |  | /bucket/key (botocore) |
| dialects | copy-encoded-key | path | ok | ok | percent-encoded key |
| dialects | copy-encoded-key | vhost | ok |  | percent-encoded key |
| dialects | copy-unencoded-space | path | ok | ok | unencoded space |
| dialects | copy-unencoded-space | vhost | ok |  | unencoded space |
| dialects | sigv2-get | path | ok | ok | s3cmd --signature-v2, legacy Java/.NET |
| dialects | sigv2-get | vhost | ok |  | s3cmd --signature-v2, legacy Java/.NET |
| dialects | sigv2-put | path | ok | ok | s3cmd --signature-v2 |
| dialects | sigv2-put | vhost | ok |  | s3cmd --signature-v2 |
| dialects | sigv2-list | path | ok | ok | s3cmd --signature-v2 ls |
| dialects | sigv2-list | vhost | ok |  | s3cmd --signature-v2 ls |
| dialects | presign-v4-get | path | ok | ok | all SDK presigners |
| dialects | presign-v4-get | vhost | ok |  | all SDK presigners |
| dialects | presign-v4-head | path | ok | ok | SDK presigners |
| dialects | presign-v4-head | vhost | ok |  | SDK presigners |
| dialects | presign-v4-put | path | ok | ok | browser/curl uploads |
| dialects | presign-v4-put | vhost | ok |  | browser/curl uploads |
| dialects | presign-v4-delete | path | ok | ok | SDK presigners |
| dialects | presign-v4-delete | vhost | ok |  | SDK presigners |
| dialects | presign-v4-list | path | ok | ok | presigned listing |
| dialects | presign-v4-list | vhost | ok |  | presigned listing |
| dialects | presign-v4-overrides | path | ok | ok | download links |
| dialects | presign-v4-overrides | vhost | ok |  | download links |
| dialects | presign-v4-expired | path | ok | ok | edge |
| dialects | presign-v4-expired | vhost | ok |  | edge |
| dialects | presign-v4-7days-plus | path | ok | ok | edge (AWS max 604800) |
| dialects | presign-v4-7days-plus | vhost | ok |  | edge (AWS max 604800) |
| dialects | presign-v4-tampered | path | ok | ok | negative |
| dialects | presign-v4-tampered | vhost | ok |  | negative |
| dialects | presign-v2-get | path | ok | ok | s3cmd signurl, legacy SDKs |
| dialects | presign-v2-get | vhost | ok |  | s3cmd signurl, legacy SDKs |
| dialects | post-object | path | ok | ok | browser form upload (POST policy) |
| dialects | post-object | vhost | ok |  | browser form upload (POST policy) |
| dialects | post-object-201 | path | ok | ok | browser form upload |
| dialects | post-object-201 | vhost | ok |  | browser form upload |
| dialects | anonymous-get | path | ok | ok | unauthenticated |
| dialects | anonymous-get | vhost | ok |  | unauthenticated |
| dialects | options-preflight | path | ok | ok | browsers (CORS) |
| dialects | options-preflight | vhost | ok |  | browsers (CORS) |
| dialects | presign-v4-put-signed-ctype | path | ok | ok | browser uploads with signed Content-Type (S3 docs, re:Post) |
| dialects | presign-v4-put-signed-ctype | vhost | ok |  | browser uploads with signed Content-Type (S3 docs, re:Post) |
| dialects | presign-v4-put-signed-meta | path | ok | ok | SDK presigners with Metadata (header form) |
| dialects | presign-v4-put-signed-meta | vhost | ok |  | SDK presigners with Metadata (header form) |
| dialects | presign-v4-put-meta-in-query | path | ok | ok | SDK presigners hoisting x-amz-* into the query |
| dialects | presign-v4-put-meta-in-query | vhost | ok |  | SDK presigners hoisting x-amz-* into the query |
| dialects | presign-v4-put-ctype-mismatch | path | ok | ok | negative: signed header changed |
| dialects | presign-v4-put-ctype-mismatch | vhost | ok |  | negative: signed header changed |
| dialects | op-get-lifecycle | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-lifecycle | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-website | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-website | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-notification | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-notification | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-replication | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-replication | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-accelerate | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-accelerate | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-requestpayment | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-requestpayment | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-logging | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-logging | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-encryption | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-encryption | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-cors | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-cors | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-policy | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-policy | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-policy-status | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-policy-status | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-ownership | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-ownership | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-public-access-block | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-public-access-block | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-object-lock-config | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-lock-config | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-inventory | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-inventory | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-analytics | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-analytics | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-metrics | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-metrics | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-intelligent-tiering | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-intelligent-tiering | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-acl | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-acl | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-tagging | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-tagging | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-versioning | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-versioning | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-object-acl | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-acl | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-object-tagging | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-tagging | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-object-retention | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-retention | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-object-legal-hold | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-legal-hold | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-object-torrent | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-torrent | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-get-object-attributes | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-attributes | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-post-restore | path | ok | ok | backend feature coverage (report F8/C10) |
| dialects | op-post-restore | vhost | ok |  | backend feature coverage (report F8/C10) |
| dialects | op-post-select | path | B:ERR TransportError('eof in line') | ok | backend feature coverage (report F8/C10) |
| dialects | op-post-select | vhost | B:ERR TransportError('eof in line') |  | backend feature coverage (report F8/C10) |

## Backend findings (dialects the backend itself does not handle)

- ceph-rados · createbucket-locconstraint-us-east-1 [path]: 400 IllegalLocationConstraintException — 400 IllegalLocationConstraintException; HeadBucket=404 (AWS rejects us-east-1 here; stores differ)
- ceph-rados · createbucket-locconstraint-us-east-1 [vhost]: 400 IllegalLocationConstraintException — 400 IllegalLocationConstraintException; HeadBucket=404 (AWS rejects us-east-1 here; stores differ)
- ceph-rados · createbucket-locconstraint-US [path]: 400 IllegalLocationConstraintException — 400 IllegalLocationConstraintException; HeadBucket=404 (legacy US location constraint)
- ceph-rados · createbucket-locconstraint-US [vhost]: 400 IllegalLocationConstraintException — 400 IllegalLocationConstraintException; HeadBucket=404 (legacy US location constraint)
- ceph-rados · P7b-bad-final-chunk-sig [path]: 200 — 200; HEAD=200 (bad signature on final 0-byte chunk)
- ceph-rados · P7b-bad-final-chunk-sig [vhost]: 200 — 200; HEAD=200 (bad signature on final 0-byte chunk)
- ceph-rados · P11-wrong-crc32-header [path]: 200 — 200; HEAD=200 (wrong x-amz-checksum-crc32)
- ceph-rados · P11-wrong-crc32-header [vhost]: 200 — 200; HEAD=200 (wrong x-amz-checksum-crc32)
- ceph-rados · list-v2-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- s3proxy-path · list-v2-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- ceph-rados · list-v2-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- ceph-rados · list-v2-plus-literal-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- s3proxy-path · list-v2-plus-literal-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- ceph-rados · list-v2-plus-literal-slash [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- s3proxy-path · list-v2-delim-nonslash [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?list-type=2&delimiter=-)
- s3proxy-path · list-v2-delim-nonslash-slash [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?list-type=2&delimiter=-)
- s3proxy-path · list-versions [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?versions)
- s3proxy-path · list-versions-slash [path]: 501 NotImplemented — 501 NotImplemented (GET bucket?versions)
- ceph-rados · list-v2-uppercase-name [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- s3proxy-path · list-v2-uppercase-name [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- ceph-rados · list-v2-uppercase-name [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- ceph-rados · list-v2-uppercase-name-slash [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- s3proxy-path · list-v2-uppercase-name-slash [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- ceph-rados · list-v2-uppercase-name-slash [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- s3proxy-path · put-trailing-slash-data [path]: 400 InvalidArgument — 400 InvalidArgument (PUT data to key ending in /)
- s3proxy-path · put-key-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'plus+key' sent as 'plus+key')
- s3proxy-path · get-key-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=882 (GET key 'plus+key' sent as 'plus+key')
- s3proxy-path · put-key-tilde-encoded [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 't~ilde' sent as 't%7Eilde')
- s3proxy-path · get-key-tilde-encoded [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=882 (GET key 't~ilde' sent as 't%7Eilde')
- s3proxy-path · put-key-encoded-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'a/b' sent as 'a%2Fb')
- s3proxy-path · get-key-encoded-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=879 (GET key 'a/b' sent as 'a%2Fb')
- s3proxy-path · put-key-double-slash [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'a//b' sent as 'a//b')
- s3proxy-path · get-key-double-slash [path]: setup-refused — setup refused by backend: seed a//b: <Resp 400 InvalidArgument len=238 b"<?xml version='1.0' encoding='UTF-8'?><Error><Code>InvalidArgument</Code><Message>The key holds an empty path segment, a"> (GET key 'a//b' sent as 'a//b')
- s3proxy-path · put-key-dot-segment [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'a/./b' sent as 'a/./b')
- s3proxy-path · get-key-dot-segment [path]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 InvalidArgument len=218 b'<?xml version=\'1.0\' encoding=\'UTF-8\'?><Error><Code>InvalidArgument</Code><Message>The key holds a "." path segment, whic'> (GET key 'a/./b' sent as 'a/./b')
- s3proxy-path · put-key-dotdot-segment [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'x/../y' sent as 'x/../y')
- s3proxy-path · get-key-dotdot-segment [path]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 InvalidArgument len=219 b'<?xml version=\'1.0\' encoding=\'UTF-8\'?><Error><Code>InvalidArgument</Code><Message>The key holds a ".." path segment, whi'> (GET key 'x/../y' sent as 'x/../y')
- s3proxy-path · put-key-leading-slash [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key '/lead' sent as '/lead')
- s3proxy-path · get-key-leading-slash [path]: setup-refused — setup refused by backend: seed /lead: <Resp 400 InvalidArgument len=190 b"<?xml version='1.0' encoding='UTF-8'?><Error><Code>InvalidArgument</Code><Message>The name leads outside the directory i"> (GET key '/lead' sent as '/lead')
- s3proxy-path · put-key-semicolon [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (PUT key 'a;b' sent as 'a;b')
- s3proxy-path · get-key-semicolon [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=877 (GET key 'a;b' sent as 'a;b')
- ceph-rados · put-key-1024 [path]: 500 UnknownError — 500 UnknownError (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- s3proxy-path · put-key-1024 [path]: 400 InvalidArgument — 400 InvalidArgument (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- ceph-rados · put-key-1024 [vhost]: 500 UnknownError — 500 UnknownError (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- ceph-rados · get-key-1024 [path]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- s3proxy-path · get-key-1024 [path]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- ceph-rados · get-key-1024 [vhost]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- ceph-rados · get-hdr-dup-meta-headers [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=215 (GET with [('x-amz-meta-dup', 'one'), ('x-amz-meta-dup', 'two')])
- s3proxy-path · get-hdr-dup-meta-headers [path]: 403 AccessDenied — 403 AccessDenied len=202 (GET with [('x-amz-meta-dup', 'one'), ('x-amz-meta-dup', 'two')])
- ceph-rados · get-hdr-dup-meta-headers [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=215 (GET with [('x-amz-meta-dup', 'one'), ('x-amz-meta-dup', 'two')])
- ceph-rados · get-hdr-header-odd-whitespace [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=215 (GET with [('x-amz-meta-ws', '  a   b\t c  ')])
- ceph-rados · get-hdr-header-odd-whitespace [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch len=215 (GET with [('x-amz-meta-ws', '  a   b\t c  ')])
- s3proxy-path · put-unicode-meta [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (non-ASCII x-amz-meta value)
- s3proxy-path · put-meta-120-headers [path]: 500 InternalError — 500 InternalError (120 x-amz-meta-* headers (>101: default haproxy tune.http.maxhdr))
- s3proxy-path · delobjs-none [path]: 400 InvalidRequest — 400 InvalidRequest; still present=['d1', 'd2', 'd 3'] (DeleteObjects)
- ceph-rados · op-post-select [path]: ERR TransportError('eof in line') — backend crashed on this request (back after 10s); ERR TransportError('eof in line') (POST object?select&select-type=2: any answer, passed through unchanged)
- ceph-rados · op-post-select [vhost]: ERR TransportError('eof in line') — backend crashed on this request (back after 16s); ERR TransportError('eof in line') (POST object?select&select-type=2: any answer, passed through unchanged)
