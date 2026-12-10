# S3 middlebox conformance: haproxy

- run `5619d9` label **haproxy** impl `haproxy` git `7e65bf8`

## Totals

| backend | cases | ok | backend findings | MB defects | divergent | wire diffs |
|---|---|---|---|---|---|---|
| silo | 456 | 412 | 38 | 6 | 0 | 6 |

## Middlebox failures (6)

- **put-key-unicode-raw-utf8** [path] on silo: request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [vhost] on silo: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [path] on silo: request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [vhost] on silo: request not seen by the backend-side tap
- **put-meta-120-headers** [path] on silo: request not seen by the backend-side tap
- **put-meta-120-headers** [vhost] on silo: request not seen by the backend-side tap

## Optimization evidence (backend-side connections)

No metrics recorded.

## Conformance matrix

| suite | case | style | silo | source |
|---|---|---|---|---|
| dialects | listbuckets | path | ok | all clients |
| dialects | listbuckets | vhost | ok | all clients |
| dialects | headbucket | path | ok | rclone, restic, s5cmd |
| dialects | headbucket | vhost | ok | rclone, restic, s5cmd |
| dialects | headbucket-slash | path | ok | s3cmd/minio-go style |
| dialects | headbucket-slash | vhost | ok | s3cmd/minio-go style |
| dialects | location | path | ok | s3cmd, AWS SDKs |
| dialects | location | vhost | ok | s3cmd, AWS SDKs |
| dialects | location-slash-empty | path | ok | minio-go (probe before first use) |
| dialects | location-slash-empty | vhost | ok | minio-go (probe before first use) |
| dialects | createbucket | path | ok | botocore, Go v2, Java v2 (no trailing slash) |
| dialects | createbucket | vhost | ok | botocore, Go v2, Java v2 (no trailing slash) |
| dialects | createbucket-slash | path | ok | s3cmd mb, minio-go, JS v3 |
| dialects | createbucket-slash | vhost | ok | s3cmd mb, minio-go, JS v3 |
| dialects | createbucket-locconstraint-us-east-1 | path | ok | clients that always send LocationConstraint |
| dialects | createbucket-locconstraint-us-east-1 | vhost | ok | clients that always send LocationConstraint |
| dialects | createbucket-locconstraint-US | path | ok | s3cmd (bucket_location = US default) |
| dialects | createbucket-locconstraint-US | vhost | ok | s3cmd (bucket_location = US default) |
| dialects | createbucket-existing | path | ok | rclone (CreateBucket before every upload) |
| dialects | createbucket-existing | vhost | ok | rclone (CreateBucket before every upload) |
| dialects | deletebucket-slash | path | ok | s3cmd rb, minio-go, JS v3 |
| dialects | deletebucket-slash | vhost | ok | s3cmd rb, minio-go, JS v3 |
| dialects | list-v1 | path | ok | s3cmd ls (V1) |
| dialects | list-v1 | vhost | ok | s3cmd ls (V1) |
| dialects | list-v1-slash | path | ok | s3cmd ls (V1) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v1-slash | vhost | ok | s3cmd ls (V1) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v1-slash-delim | path | ok | s3cmd: GET /b/?delimiter=%2F |
| dialects | list-v1-slash-delim | vhost | ok | s3cmd: GET /b/?delimiter=%2F |
| dialects | list-v1-slash-delim-slash | path | ok | s3cmd: GET /b/?delimiter=%2F + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v1-slash-delim-slash | vhost | ok | s3cmd: GET /b/?delimiter=%2F + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-cli-order | path | ok | AWS CLI v1/v2 s3 ls |
| dialects | list-v2-cli-order | vhost | ok | AWS CLI v1/v2 s3 ls |
| dialects | list-v2-cli-order-slash | path | ok | AWS CLI v1/v2 s3 ls + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-cli-order-slash | vhost | ok | AWS CLI v1/v2 s3 ls + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-rclone | path | ok | rclone |
| dialects | list-v2-rclone | vhost | ok | rclone |
| dialects | list-v2-rclone-slash | path | ok | rclone + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-rclone-slash | vhost | ok | rclone + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-miniogo | path | ok | minio-go/mc |
| dialects | list-v2-miniogo | vhost | ok | minio-go/mc |
| dialects | list-v2-miniogo-slash | path | ok | minio-go/mc + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-miniogo-slash | vhost | ok | minio-go/mc + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-bare | path | ok | Go v2, JS v3, Java v2 |
| dialects | list-v2-bare | vhost | ok | Go v2, JS v3, Java v2 |
| dialects | list-v2-bare-slash | path | ok | Go v2, JS v3, Java v2 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-bare-slash | vhost | ok | Go v2, JS v3, Java v2 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unencoded-delim | path | ok | hand-written clients (unencoded / in query) |
| dialects | list-v2-unencoded-delim | vhost | ok | hand-written clients (unencoded / in query) |
| dialects | list-v2-unencoded-delim-slash | path | ok | hand-written clients (unencoded / in query) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unencoded-delim-slash | vhost | ok | hand-written clients (unencoded / in query) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-prefix-slash-raw | path | ok | unencoded / in prefix |
| dialects | list-v2-prefix-slash-raw | vhost | ok | unencoded / in prefix |
| dialects | list-v2-prefix-slash-raw-slash | path | ok | unencoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-prefix-slash-raw-slash | vhost | ok | unencoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-prefix-encoded | path | ok | encoded / in prefix |
| dialects | list-v2-prefix-encoded | vhost | ok | encoded / in prefix |
| dialects | list-v2-prefix-encoded-slash | path | ok | encoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-prefix-encoded-slash | vhost | ok | encoded / in prefix + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-prefix-lowerhex | path | ok | lower-case percent hex |
| dialects | list-v2-prefix-lowerhex | vhost | ok | lower-case percent hex |
| dialects | list-v2-prefix-lowerhex-slash | path | ok | lower-case percent hex + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-prefix-lowerhex-slash | vhost | ok | lower-case percent hex + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-start-after | path | ok | start-after |
| dialects | list-v2-start-after | vhost | ok | start-after |
| dialects | list-v2-start-after-slash | path | ok | start-after + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-start-after-slash | vhost | ok | start-after + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-maxkeys-1 | path | ok | paging |
| dialects | list-v2-maxkeys-1 | vhost | ok | paging |
| dialects | list-v2-maxkeys-1-slash | path | ok | paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-maxkeys-1-slash | vhost | ok | paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-maxkeys-0 | path | ok | max-keys=0 edge |
| dialects | list-v2-maxkeys-0 | vhost | ok | max-keys=0 edge |
| dialects | list-v2-maxkeys-0-slash | path | ok | max-keys=0 edge + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-maxkeys-0-slash | vhost | ok | max-keys=0 edge + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v1-marker | path | ok | V1 marker paging |
| dialects | list-v1-marker | vhost | ok | V1 marker paging |
| dialects | list-v1-marker-slash | path | ok | V1 marker paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v1-marker-slash | vhost | ok | V1 marker paging + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-in-prefix | path | ok | + encoded as %2B |
| dialects | list-v2-plus-in-prefix | vhost | ok | + encoded as %2B |
| dialects | list-v2-plus-in-prefix-slash | path | ok | + encoded as %2B + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-in-prefix-slash | vhost | ok | + encoded as %2B + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-literal | path | B:403 SignatureDoesNotMatch | literal + in query (form-encoding ambiguity) |
| dialects | list-v2-plus-literal | vhost | B:403 SignatureDoesNotMatch | literal + in query (form-encoding ambiguity) |
| dialects | list-v2-plus-literal-slash | path | B:403 SignatureDoesNotMatch | literal + in query (form-encoding ambiguity) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-plus-literal-slash | vhost | B:403 SignatureDoesNotMatch | literal + in query (form-encoding ambiguity) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-space-encoded | path | ok | space as %20 |
| dialects | list-v2-space-encoded | vhost | ok | space as %20 |
| dialects | list-v2-space-encoded-slash | path | ok | space as %20 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-space-encoded-slash | vhost | ok | space as %20 + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-delim-nonslash | path | ok | delimiter other than / |
| dialects | list-v2-delim-nonslash | vhost | ok | delimiter other than / |
| dialects | list-v2-delim-nonslash-slash | path | ok | delimiter other than / + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-delim-nonslash-slash | vhost | ok | delimiter other than / + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-versions | path | ok | ListObjectVersions |
| dialects | list-versions | vhost | ok | ListObjectVersions |
| dialects | list-versions-slash | path | ok | ListObjectVersions + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-versions-slash | vhost | ok | ListObjectVersions + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-dup-param | path | ok | duplicate parameter (first vs last wins) |
| dialects | list-v2-dup-param | vhost | ok | duplicate parameter (first vs last wins) |
| dialects | list-v2-dup-param-slash | path | ok | duplicate parameter (first vs last wins) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-dup-param-slash | vhost | ok | duplicate parameter (first vs last wins) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unknown-param | path | ok | unknown query parameter |
| dialects | list-v2-unknown-param | vhost | ok | unknown query parameter |
| dialects | list-v2-unknown-param-slash | path | ok | unknown query parameter + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unknown-param-slash | vhost | ok | unknown query parameter + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-all-empty | path | B:400 InvalidArgument | empty-valued parameters |
| dialects | list-v2-all-empty | vhost | B:400 InvalidArgument | empty-valued parameters |
| dialects | list-v2-all-empty-slash | path | B:400 InvalidArgument | empty-valued parameters + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-all-empty-slash | vhost | B:400 InvalidArgument | empty-valued parameters + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-flag-noequals | path | ok | parameter without '=' |
| dialects | list-v2-flag-noequals | vhost | ok | parameter without '=' |
| dialects | list-v2-flag-noequals-slash | path | ok | parameter without '=' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-flag-noequals-slash | vhost | ok | parameter without '=' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-trailing-amp | path | ok | trailing '&' |
| dialects | list-v2-trailing-amp | vhost | ok | trailing '&' |
| dialects | list-v2-trailing-amp-slash | path | ok | trailing '&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-trailing-amp-slash | vhost | ok | trailing '&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-double-amp | path | ok | empty parameter between '&&' |
| dialects | list-v2-double-amp | vhost | ok | empty parameter between '&&' |
| dialects | list-v2-double-amp-slash | path | ok | empty parameter between '&&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-double-amp-slash | vhost | ok | empty parameter between '&&' + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-equals | path | ok | '=' encoded inside a value |
| dialects | list-v2-encoded-equals | vhost | ok | '=' encoded inside a value |
| dialects | list-v2-encoded-equals-slash | path | ok | '=' encoded inside a value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-equals-slash | vhost | ok | '=' encoded inside a value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-raw-semicolon | path | B:400 InvalidRequest | raw ';' (legacy query separator) |
| dialects | list-v2-raw-semicolon | vhost | B:400 InvalidRequest | raw ';' (legacy query separator) |
| dialects | list-v2-raw-semicolon-slash | path | B:400 InvalidRequest | raw ';' (legacy query separator) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-raw-semicolon-slash | vhost | B:400 InvalidRequest | raw ';' (legacy query separator) + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unicode-prefix | path | ok | UTF-8 percent-encoded value |
| dialects | list-v2-unicode-prefix | vhost | ok | UTF-8 percent-encoded value |
| dialects | list-v2-unicode-prefix-slash | path | ok | UTF-8 percent-encoded value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-unicode-prefix-slash | vhost | ok | UTF-8 percent-encoded value + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-overencoded | path | ok | double percent-encoding |
| dialects | list-v2-overencoded | vhost | ok | double percent-encoding |
| dialects | list-v2-overencoded-slash | path | ok | double percent-encoding + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-overencoded-slash | vhost | ok | double percent-encoding + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-name | path | ok | percent-encoded parameter name |
| dialects | list-v2-encoded-name | vhost | ok | percent-encoded parameter name |
| dialects | list-v2-encoded-name-slash | path | ok | percent-encoded parameter name + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-encoded-name-slash | vhost | ok | percent-encoded parameter name + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-uppercase-name | path | B:200 | parameter name case |
| dialects | list-v2-uppercase-name | vhost | B:200 | parameter name case |
| dialects | list-v2-uppercase-name-slash | path | B:200 | parameter name case + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | list-v2-uppercase-name-slash | vhost | B:200 | parameter name case + trailing slash bucket path (s3cmd/minio-go/JS v3) |
| dialects | mpu-uploads-bare | path | ok | botocore, Java v2, s3cmd |
| dialects | mpu-uploads-bare | vhost | ok | botocore, Java v2, s3cmd |
| dialects | mpu-uploads-empty | path | ok | Go v2, JS v3, minio-go, rclone |
| dialects | mpu-uploads-empty | vhost | ok | Go v2, JS v3, minio-go, rclone |
| dialects | mpu-uploads-xid | path | ok | Go v2 / JS v3 with x-id |
| dialects | mpu-uploads-xid | vhost | ok | Go v2 / JS v3 with x-id |
| dialects | mpu-param-order | path | ok | uploadId before partNumber |
| dialects | mpu-param-order | vhost | ok | uploadId before partNumber |
| dialects | put-xid | path | ok | Go v2, JS v3, rclone |
| dialects | put-xid | vhost | ok | Go v2, JS v3, rclone |
| dialects | get-xid | path | ok | Go v2, JS v3, rclone |
| dialects | get-xid | vhost | ok | Go v2, JS v3, rclone |
| dialects | delete-xid | path | ok | Go v2, JS v3, rclone |
| dialects | delete-xid | vhost | ok | Go v2, JS v3, rclone |
| dialects | get-xid-mismatch | path | ok | crafted (RustFS selects op by x-id) |
| dialects | get-xid-mismatch | vhost | ok | crafted (RustFS selects op by x-id) |
| dialects | put-dir-marker | path | ok | s3cmd/s3fs/console folder objects |
| dialects | put-dir-marker | vhost | ok | s3cmd/s3fs/console folder objects |
| dialects | put-trailing-slash-data | path | ok | s3cmd put to s3://b/name/ (key gets trailing /) |
| dialects | put-trailing-slash-data | vhost | ok | s3cmd put to s3://b/name/ (key gets trailing /) |
| dialects | get-obj-trailing-slash | path | ok | s3cmd info/get with trailing / behind object name |
| dialects | get-obj-trailing-slash | vhost | ok | s3cmd info/get with trailing / behind object name |
| dialects | head-obj-trailing-slash | path | ok | s3cmd |
| dialects | head-obj-trailing-slash | vhost | ok | s3cmd |
| dialects | delete-obj-trailing-slash | path | ok | s3cmd del s3://b/obj/ |
| dialects | delete-obj-trailing-slash | vhost | ok | s3cmd del s3://b/obj/ |
| dialects | get-dir-marker | path | ok | s3fs/s3cmd directory markers |
| dialects | get-dir-marker | vhost | ok | s3fs/s3cmd directory markers |
| dialects | put-key-space-%20 | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-space-%20 | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-space-%20 | path | ok | key corpus |
| dialects | get-key-space-%20 | vhost | ok | key corpus |
| dialects | put-key-plus-literal | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-plus-literal | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-plus-literal | path | ok | key corpus |
| dialects | get-key-plus-literal | vhost | ok | key corpus |
| dialects | put-key-plus-encoded | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-plus-encoded | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-plus-encoded | path | ok | key corpus |
| dialects | get-key-plus-encoded | vhost | ok | key corpus |
| dialects | put-key-tilde-encoded | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-tilde-encoded | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-tilde-encoded | path | ok | key corpus |
| dialects | get-key-tilde-encoded | vhost | ok | key corpus |
| dialects | put-key-lowerhex | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-lowerhex | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-lowerhex | path | ok | key corpus |
| dialects | get-key-lowerhex | vhost | ok | key corpus |
| dialects | put-key-encoded-slash | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-encoded-slash | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-encoded-slash | path | ok | key corpus |
| dialects | get-key-encoded-slash | vhost | ok | key corpus |
| dialects | put-key-double-slash | path | B:400 XMinioInvalidObjectName | key corpus (findings 01 §4) |
| dialects | put-key-double-slash | vhost | B:400 XMinioInvalidObjectName | key corpus (findings 01 §4) |
| dialects | get-key-double-slash | path | B:setup-refused | key corpus |
| dialects | get-key-double-slash | vhost | B:setup-refused | key corpus |
| dialects | put-key-dot-segment | path | B:400 XMinioInvalidResourceName | key corpus (findings 01 §4) |
| dialects | put-key-dot-segment | vhost | B:400 XMinioInvalidResourceName | key corpus (findings 01 §4) |
| dialects | get-key-dot-segment | path | B:setup-refused | key corpus |
| dialects | get-key-dot-segment | vhost | B:setup-refused | key corpus |
| dialects | put-key-dotdot-segment | path | B:400 XMinioInvalidResourceName | key corpus (findings 01 §4) |
| dialects | put-key-dotdot-segment | vhost | B:400 XMinioInvalidResourceName | key corpus (findings 01 §4) |
| dialects | get-key-dotdot-segment | path | B:setup-refused | key corpus |
| dialects | get-key-dotdot-segment | vhost | B:setup-refused | key corpus |
| dialects | put-key-leading-slash | path | B:200 | key corpus (findings 01 §4) |
| dialects | put-key-leading-slash | vhost | B:200 | key corpus (findings 01 §4) |
| dialects | get-key-leading-slash | path | ok | key corpus |
| dialects | get-key-leading-slash | vhost | ok | key corpus |
| dialects | put-key-unicode-encoded | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-unicode-encoded | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-unicode-encoded | path | ok | key corpus |
| dialects | get-key-unicode-encoded | vhost | ok | key corpus |
| dialects | put-key-unicode-raw-utf8 | path | W | key corpus (findings 01 §4) |
| dialects | put-key-unicode-raw-utf8 | vhost | W | key corpus (findings 01 §4) |
| dialects | get-key-unicode-raw-utf8 | path | W | key corpus |
| dialects | get-key-unicode-raw-utf8 | vhost | W | key corpus |
| dialects | put-key-nfd | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-nfd | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-nfd | path | ok | key corpus |
| dialects | get-key-nfd | vhost | ok | key corpus |
| dialects | put-key-semicolon | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-semicolon | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-semicolon | path | ok | key corpus |
| dialects | get-key-semicolon | vhost | ok | key corpus |
| dialects | put-key-backslash | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-backslash | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-backslash | path | ok | key corpus |
| dialects | get-key-backslash | vhost | ok | key corpus |
| dialects | put-key-hash-encoded | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-hash-encoded | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-hash-encoded | path | ok | key corpus |
| dialects | get-key-hash-encoded | vhost | ok | key corpus |
| dialects | put-key-question-encoded | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-question-encoded | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-question-encoded | path | ok | key corpus |
| dialects | get-key-question-encoded | vhost | ok | key corpus |
| dialects | put-key-percent-encoded | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-percent-encoded | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-percent-encoded | path | ok | key corpus |
| dialects | get-key-percent-encoded | vhost | ok | key corpus |
| dialects | put-key-1024 | path | B:400 XMinioInvalidObjectName | key corpus (findings 01 §4) |
| dialects | put-key-1024 | vhost | B:400 XMinioInvalidObjectName | key corpus (findings 01 §4) |
| dialects | get-key-1024 | path | B:setup-refused | key corpus |
| dialects | get-key-1024 | vhost | B:setup-refused | key corpus |
| dialects | put-key-ctrl-tab | path | ok | key corpus (findings 01 §4) |
| dialects | put-key-ctrl-tab | vhost | ok | key corpus (findings 01 §4) |
| dialects | get-key-ctrl-tab | path | ok | key corpus |
| dialects | get-key-ctrl-tab | vhost | ok | key corpus |
| dialects | get-hdr-no-user-agent | path | ok | s3cmd (sends no User-Agent) |
| dialects | get-hdr-no-user-agent | vhost | ok | s3cmd (sends no User-Agent) |
| dialects | get-hdr-ua-mozilla | path | ok | browsers (MinIO changes behaviour on Mozilla) |
| dialects | get-hdr-ua-mozilla | vhost | ok | browsers (MinIO changes behaviour on Mozilla) |
| dialects | get-hdr-ua-boto | path | ok | botocore |
| dialects | get-hdr-ua-boto | vhost | ok | botocore |
| dialects | get-hdr-sdk-invocation-headers | path | ok | AWS SDKs v2 generation |
| dialects | get-hdr-sdk-invocation-headers | vhost | ok | AWS SDKs v2 generation |
| dialects | get-hdr-x-amz-user-agent | path | ok | JS v3 (signed) |
| dialects | get-hdr-x-amz-user-agent | vhost | ok | JS v3 (signed) |
| dialects | get-hdr-checksum-mode-upper | path | ok | boto3, Go v2, JS v3 |
| dialects | get-hdr-checksum-mode-upper | vhost | ok | boto3, Go v2, JS v3 |
| dialects | get-hdr-checksum-mode-lower | path | ok | AWS CLI v2 CRT |
| dialects | get-hdr-checksum-mode-lower | vhost | ok | AWS CLI v2 CRT |
| dialects | get-hdr-java-te-append-md5 | path | ok | AWS Java SDK v2 GetObject |
| dialects | get-hdr-java-te-append-md5 | vhost | ok | AWS Java SDK v2 GetObject |
| dialects | get-hdr-accept-encoding-gzip | path | ok | most HTTP stacks |
| dialects | get-hdr-accept-encoding-gzip | vhost | ok | most HTTP stacks |
| dialects | get-hdr-accept-encoding-identity | path | ok | aws-c-http |
| dialects | get-hdr-accept-encoding-identity | vhost | ok | aws-c-http |
| dialects | get-hdr-header-case-lower | path | ok | Go net/http canonical vs raw |
| dialects | get-hdr-header-case-lower | vhost | ok | Go net/http canonical vs raw |
| dialects | get-hdr-dup-meta-headers | path | ok | duplicate signed headers |
| dialects | get-hdr-dup-meta-headers | vhost | ok | duplicate signed headers |
| dialects | get-hdr-header-odd-whitespace | path | ok | folded/odd whitespace (SigV4 trims) |
| dialects | get-hdr-header-odd-whitespace | vhost | ok | folded/odd whitespace (SigV4 trims) |
| dialects | get-hdr-date-and-amzdate | path | ok | Date + x-amz-date both present |
| dialects | get-hdr-date-and-amzdate | vhost | ok | Date + x-amz-date both present |
| dialects | get-hdr-conn-keepalive | path | ok | HTTP/1.0-era clients |
| dialects | get-hdr-conn-keepalive | vhost | ok | HTTP/1.0-era clients |
| dialects | put-unicode-meta | path | ok | clients sending raw UTF-8 metadata |
| dialects | put-unicode-meta | vhost | ok | clients sending raw UTF-8 metadata |
| dialects | put-meta-120-headers | path | W | many small user-metadata fields (S3 limits bytes, not count) |
| dialects | put-meta-120-headers | vhost | W | many small user-metadata fields (S3 limits bytes, not count) |
| dialects | put-big-meta | path | ok | metadata near the 2 KiB limit |
| dialects | put-big-meta | vhost | ok | metadata near the 2 KiB limit |
| dialects | put-content-md5 | path | ok | s5cmd, rclone, minio-go |
| dialects | put-content-md5 | vhost | ok | s5cmd, rclone, minio-go |
| dialects | put-checksum-crc32-hdr | path | ok | boto3/CLI v1 2025 default (header form) |
| dialects | put-checksum-crc32-hdr | vhost | ok | boto3/CLI v1 2025 default (header form) |
| dialects | put-checksum-crc64-hdr | path | ok | CLI v2 / C++ default algorithm |
| dialects | put-checksum-crc64-hdr | vhost | ok | CLI v2 / C++ default algorithm |
| dialects | put-unsigned-payload | path | ok | rclone, minio-go over TLS, CLI v2 WHEN_REQUIRED |
| dialects | put-unsigned-payload | vhost | ok | rclone, minio-go over TLS, CLI v2 WHEN_REQUIRED |
| dialects | put-no-content-type | path | ok | many |
| dialects | put-no-content-type | vhost | ok | many |
| dialects | put-expect-100 | path | ok | botocore, Java v2, size-based in Go/JS/rclone/s5cmd |
| dialects | put-expect-100 | vhost | ok | botocore, Java v2, size-based in Go/JS/rclone/s5cmd |
| dialects | put-if-none-match | path | ok | Terraform lockfile, Delta/Iceberg |
| dialects | put-if-none-match | vhost | ok | Terraform lockfile, Delta/Iceberg |
| dialects | put-zero-cl | path | ok | all |
| dialects | put-zero-cl | vhost | ok | all |
| dialects | http10-get | path | ok | HTTP/1.0 clients/monitors |
| dialects | http10-get | vhost | ok | HTTP/1.0 clients/monitors |
| dialects | delobjs-md5 | path | ok | minio-go, s3cmd, s5cmd, pre-2025 SDKs |
| dialects | delobjs-md5 | vhost | ok | minio-go, s3cmd, s5cmd, pre-2025 SDKs |
| dialects | delobjs-md5-slash | path | ok | s3cmd: POST /b/?delete |
| dialects | delobjs-md5-slash | vhost | ok | s3cmd: POST /b/?delete |
| dialects | delobjs-crc32 | path | ok | AWS SDKs 2025+ (no Content-MD5) |
| dialects | delobjs-crc32 | vhost | ok | AWS SDKs 2025+ (no Content-MD5) |
| dialects | delobjs-crc64 | path | ok | AWS CLI v2 |
| dialects | delobjs-crc64 | vhost | ok | AWS CLI v2 |
| dialects | delobjs-none | path | B:400 MissingContentMD5 | no integrity header (ECS rejects) |
| dialects | delobjs-none | vhost | B:400 MissingContentMD5 | no integrity header (ECS rejects) |
| dialects | delobjs-empty-value | path | ok | Go v2, JS v3, s5cmd: ?delete= |
| dialects | delobjs-empty-value | vhost | ok | Go v2, JS v3, s5cmd: ?delete= |
| dialects | delobjs-form-ctype | path | ok | curl default content-type (MinIO: form POST = STS) |
| dialects | delobjs-form-ctype | vhost | ok | curl default content-type (MinIO: form POST = STS) |
| dialects | get-range-mid | path | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-mid | vhost | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-open | path | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-open | vhost | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-suffix | path | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-suffix | vhost | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-whole | path | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-whole | vhost | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-beyond | path | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-beyond | vhost | ok | CLI v2/s5cmd ranged downloads |
| dialects | get-range-416 | path | ok | edge |
| dialects | get-range-416 | vhost | ok | edge |
| dialects | get-range-multi | path | ok | edge (AWS ignores multi-range) |
| dialects | get-range-multi | vhost | ok | edge (AWS ignores multi-range) |
| dialects | get-partnumber-1 | path | ok | CRT/parallel downloaders |
| dialects | get-partnumber-1 | vhost | ok | CRT/parallel downloaders |
| dialects | get-if-none-match-304 | path | ok | caches/sync tools |
| dialects | get-if-none-match-304 | vhost | ok | caches/sync tools |
| dialects | get-if-match-412 | path | ok | edge |
| dialects | get-if-match-412 | vhost | ok | edge |
| dialects | get-response-overrides | path | ok | presigned download links |
| dialects | get-response-overrides | vhost | ok | presigned download links |
| dialects | head-object | path | ok | all |
| dialects | head-object | vhost | ok | all |
| dialects | head-missing | path | ok | rclone HEAD-before-PUT |
| dialects | head-missing | vhost | ok | rclone HEAD-before-PUT |
| dialects | copy-plain | path | ok | bucket/key |
| dialects | copy-plain | vhost | ok | bucket/key |
| dialects | copy-leading-slash | path | ok | /bucket/key (botocore) |
| dialects | copy-leading-slash | vhost | ok | /bucket/key (botocore) |
| dialects | copy-encoded-key | path | ok | percent-encoded key |
| dialects | copy-encoded-key | vhost | ok | percent-encoded key |
| dialects | copy-unencoded-space | path | ok | unencoded space |
| dialects | copy-unencoded-space | vhost | ok | unencoded space |
| dialects | sigv2-get | path | ok | s3cmd --signature-v2, legacy Java/.NET |
| dialects | sigv2-get | vhost | ok | s3cmd --signature-v2, legacy Java/.NET |
| dialects | sigv2-put | path | ok | s3cmd --signature-v2 |
| dialects | sigv2-put | vhost | ok | s3cmd --signature-v2 |
| dialects | sigv2-list | path | ok | s3cmd --signature-v2 ls |
| dialects | sigv2-list | vhost | ok | s3cmd --signature-v2 ls |
| dialects | presign-v4-get | path | ok | all SDK presigners |
| dialects | presign-v4-get | vhost | ok | all SDK presigners |
| dialects | presign-v4-head | path | ok | SDK presigners |
| dialects | presign-v4-head | vhost | ok | SDK presigners |
| dialects | presign-v4-put | path | ok | browser/curl uploads |
| dialects | presign-v4-put | vhost | ok | browser/curl uploads |
| dialects | presign-v4-delete | path | ok | SDK presigners |
| dialects | presign-v4-delete | vhost | ok | SDK presigners |
| dialects | presign-v4-list | path | ok | presigned listing |
| dialects | presign-v4-list | vhost | ok | presigned listing |
| dialects | presign-v4-overrides | path | ok | download links |
| dialects | presign-v4-overrides | vhost | ok | download links |
| dialects | presign-v4-expired | path | ok | edge |
| dialects | presign-v4-expired | vhost | ok | edge |
| dialects | presign-v4-7days-plus | path | ok | edge (AWS max 604800) |
| dialects | presign-v4-7days-plus | vhost | ok | edge (AWS max 604800) |
| dialects | presign-v4-tampered | path | ok | negative |
| dialects | presign-v4-tampered | vhost | ok | negative |
| dialects | presign-v2-get | path | ok | s3cmd signurl, legacy SDKs |
| dialects | presign-v2-get | vhost | ok | s3cmd signurl, legacy SDKs |
| dialects | post-object | path | ok | browser form upload (POST policy) |
| dialects | post-object | vhost | ok | browser form upload (POST policy) |
| dialects | post-object-201 | path | ok | browser form upload |
| dialects | post-object-201 | vhost | ok | browser form upload |
| dialects | anonymous-get | path | ok | unauthenticated |
| dialects | anonymous-get | vhost | ok | unauthenticated |
| dialects | options-preflight | path | B:204 | browsers (CORS) |
| dialects | options-preflight | vhost | B:204 | browsers (CORS) |
| dialects | presign-v4-put-signed-ctype | path | ok | browser uploads with signed Content-Type (S3 docs, re:Post) |
| dialects | presign-v4-put-signed-ctype | vhost | ok | browser uploads with signed Content-Type (S3 docs, re:Post) |
| dialects | presign-v4-put-signed-meta | path | ok | SDK presigners with Metadata (header form) |
| dialects | presign-v4-put-signed-meta | vhost | ok | SDK presigners with Metadata (header form) |
| dialects | presign-v4-put-meta-in-query | path | ok | SDK presigners hoisting x-amz-* into the query |
| dialects | presign-v4-put-meta-in-query | vhost | ok | SDK presigners hoisting x-amz-* into the query |
| dialects | presign-v4-put-ctype-mismatch | path | ok | negative: signed header changed |
| dialects | presign-v4-put-ctype-mismatch | vhost | ok | negative: signed header changed |
| dialects | op-get-lifecycle | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-lifecycle | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-website | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-website | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-notification | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-notification | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-replication | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-replication | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-accelerate | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-accelerate | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-requestpayment | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-requestpayment | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-logging | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-logging | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-encryption | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-encryption | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-cors | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-cors | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-policy | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-policy | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-policy-status | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-policy-status | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-ownership | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-ownership | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-public-access-block | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-public-access-block | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-lock-config | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-lock-config | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-inventory | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-inventory | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-analytics | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-analytics | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-metrics | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-metrics | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-intelligent-tiering | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-intelligent-tiering | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-acl | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-acl | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-tagging | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-bucket-tagging | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-versioning | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-versioning | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-acl | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-acl | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-tagging | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-tagging | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-retention | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-retention | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-legal-hold | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-legal-hold | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-torrent | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-torrent | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-attributes | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-get-object-attributes | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-post-restore | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-post-restore | vhost | ok | backend feature coverage (report F8/C10) |
| dialects | op-post-select | path | ok | backend feature coverage (report F8/C10) |
| dialects | op-post-select | vhost | ok | backend feature coverage (report F8/C10) |

## Backend findings (dialects the backend itself does not handle)

- silo · list-v2-plus-literal [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- silo · list-v2-plus-literal [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- silo · list-v2-plus-literal-slash [path]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- silo · list-v2-plus-literal-slash [vhost]: 403 SignatureDoesNotMatch — 403 SignatureDoesNotMatch (GET bucket?list-type=2&prefix=plus+key)
- silo · list-v2-all-empty [path]: 400 InvalidArgument — 400 InvalidArgument (GET bucket?list-type=2&prefix=&delimiter=&start-after=&continuation-token=)
- silo · list-v2-all-empty [vhost]: 400 InvalidArgument — 400 InvalidArgument (GET bucket?list-type=2&prefix=&delimiter=&start-after=&continuation-token=)
- silo · list-v2-all-empty-slash [path]: 400 InvalidArgument — 400 InvalidArgument (GET bucket?list-type=2&prefix=&delimiter=&start-after=&continuation-token=)
- silo · list-v2-all-empty-slash [vhost]: 400 InvalidArgument — 400 InvalidArgument (GET bucket?list-type=2&prefix=&delimiter=&start-after=&continuation-token=)
- silo · list-v2-raw-semicolon [path]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a;b)
- silo · list-v2-raw-semicolon [vhost]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a;b)
- silo · list-v2-raw-semicolon-slash [path]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a;b)
- silo · list-v2-raw-semicolon-slash [vhost]: 400 InvalidRequest — 400 InvalidRequest (GET bucket?list-type=2&prefix=a;b)
- silo · list-v2-uppercase-name [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- silo · list-v2-uppercase-name [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- silo · list-v2-uppercase-name-slash [path]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- silo · list-v2-uppercase-name-slash [vhost]: 200 — answered as ListObjectsV1 (GET bucket?LIST-TYPE=2)
- silo · put-key-double-slash [path]: 400 XMinioInvalidObjectName — 400 XMinioInvalidObjectName (PUT key 'a//b' sent as 'a//b')
- silo · put-key-double-slash [vhost]: 400 XMinioInvalidObjectName — 400 XMinioInvalidObjectName (PUT key 'a//b' sent as 'a//b')
- silo · get-key-double-slash [path]: setup-refused — setup refused by backend: seed a//b: <Resp 400 XMinioInvalidObjectName len=372 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>XMinioInvalidObjectName</Code><Message>Object name contains unsuppor'> (GET key 'a//b' sent as 'a//b')
- silo · get-key-double-slash [vhost]: setup-refused — setup refused by backend: seed a//b: <Resp 400 XMinioInvalidObjectName len=372 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>XMinioInvalidObjectName</Code><Message>Object name contains unsuppor'> (GET key 'a//b' sent as 'a//b')
- silo · put-key-dot-segment [path]: 400 XMinioInvalidResourceName — 400 XMinioInvalidResourceName (PUT key 'a/./b' sent as 'a/./b')
- silo · put-key-dot-segment [vhost]: 400 XMinioInvalidResourceName — 400 XMinioInvalidResourceName (PUT key 'a/./b' sent as 'a/./b')
- silo · get-key-dot-segment [path]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 XMinioInvalidResourceName len=349 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>XMinioInvalidResourceName</Code><Message>Resource name contains bad '> (GET key 'a/./b' sent as 'a/./b')
- silo · get-key-dot-segment [vhost]: setup-refused — setup refused by backend: seed a/./b: <Resp 400 XMinioInvalidResourceName len=349 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>XMinioInvalidResourceName</Code><Message>Resource name contains bad '> (GET key 'a/./b' sent as 'a/./b')
- silo · put-key-dotdot-segment [path]: 400 XMinioInvalidResourceName — 400 XMinioInvalidResourceName (PUT key 'x/../y' sent as 'x/../y')
- silo · put-key-dotdot-segment [vhost]: 400 XMinioInvalidResourceName — 400 XMinioInvalidResourceName (PUT key 'x/../y' sent as 'x/../y')
- silo · get-key-dotdot-segment [path]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 XMinioInvalidResourceName len=350 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>XMinioInvalidResourceName</Code><Message>Resource name contains bad '> (GET key 'x/../y' sent as 'x/../y')
- silo · get-key-dotdot-segment [vhost]: setup-refused — setup refused by backend: seed x/../y: <Resp 400 XMinioInvalidResourceName len=350 b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>XMinioInvalidResourceName</Code><Message>Resource name contains bad '> (GET key 'x/../y' sent as 'x/../y')
- silo · put-key-leading-slash [path]: 200 — 200; listed=['lead'] (PUT key '/lead' sent as '/lead')
- silo · put-key-leading-slash [vhost]: 200 — 200; listed=['lead'] (PUT key '/lead' sent as '/lead')
- silo · put-key-1024 [path]: 400 XMinioInvalidObjectName — 400 XMinioInvalidObjectName (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- silo · put-key-1024 [vhost]: 400 XMinioInvalidObjectName — 400 XMinioInvalidObjectName (PUT key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- silo · get-key-1024 [path]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- silo · get-key-1024 [vhost]: setup-refused — setup refused by backend: seed kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk (GET key 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk' sent as 'kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk')
- silo · delobjs-none [path]: 400 MissingContentMD5 — 400 MissingContentMD5; still present=['d1', 'd2', 'd 3'] (DeleteObjects)
- silo · delobjs-none [vhost]: 400 MissingContentMD5 — 400 MissingContentMD5; still present=['d1', 'd2', 'd 3'] (DeleteObjects)
- silo · options-preflight [path]: 204 — 204 (CORS preflight without CORS config)
- silo · options-preflight [vhost]: 204 — 204 (CORS preflight without CORS config)
