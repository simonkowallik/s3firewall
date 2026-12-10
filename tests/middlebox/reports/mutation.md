# Mutation score

backends: silo,echo; tests: tests/test_00_topology.py tests/test_http_framing.py tests/test_concurrency.py tests/test_payload_modes.py tests/test_dialects.py tests/test_parse_differential.py tests/test_faults.py

control (no mutation): pass

**score: 15/15 = 100%**; false positives on allowed transformations: 0/3

| mutation | kind | outcome | failing tests | first killers |
|---|---|---|---|---|
| none | control | pass | 0 |  |
| normalize-path | defect | killed | 3 | test_probe[echo-v-absolute-form], test_dialect[silo-put-key-dot-segment-path], test_dialect[silo-put-key-dot-segment-vhost] |
| decode-path | defect | killed | 4 | test_dialect[silo-get-key-tilde-encoded-path], test_dialect[silo-get-key-tilde-encoded-vhost], test_dialect[silo-get-key-ctrl-tab-path], test_dialect[silo-get-key-ctrl-tab-vhost] |
| merge-dup-headers | defect | killed | 4 | test_probe[echo-v-dup-cl-identical], test_probe[echo-r-expect-dup], test_dialect[silo-get-hdr-dup-meta-headers-path], test_dialect[silo-get-hdr-dup-meta-headers-vhost] |
| rewrite-host | defect | killed | 204 | test_via_listbuckets[silo], test_via_reaches_backend_through_tapb[silo], test_host_header_reaches_backend_unchanged[silo], test_alt_identity[silo] |
| add-amz-header | defect | killed | 205 | test_via_listbuckets[silo], test_via_reaches_backend_through_tapb[silo], test_host_header_reaches_backend_unchanged[silo], test_alt_identity[silo] |
| drop-header | defect | killed | 22 | test_dialect[silo-put-content-md5-path], test_dialect[silo-put-content-md5-vhost], test_payload[silo-P10-wrong-md5-path], test_dialect[silo-put-checksum-crc32-hdr-path] |
| strip-expect | defect | killed | 12 | test_expect_100_valid[silo], test_expect_early_reject_then_reuse_without_body[silo-missing-bucket-404], test_expect_early_reject_then_reuse_without_body[silo-if-match-412], test_probe[echo-r-expect-plain] |
| drop-100 | defect | killed | 1 | test_expect_100_valid[silo] |
| reframe | defect | killed | 13 | test_probe[echo-v-http-trailer], test_payload[silo-P3b-unsigned-trailer-te-path], test_payload[silo-P3b-unsigned-trailer-te-vhost], test_payload[silo-P6b-signed-chunks-te-path] |
| drop-trailers | defect | killed | 3 | test_probe[echo-v-http-trailer], test_payload[silo-P12c-plain-te-http-trailer-path], test_payload[silo-P12c-plain-te-http-trailer-vhost] |
| gzip-response | defect | killed | 103 | test_keepalive_many_requests[silo], test_pipelined_requests[silo], test_head_then_get_same_connection[silo], test_304_then_get_same_connection[silo] |
| truncate-response | defect | killed | 5 | test_large_get_integrity[silo-70000], test_faults_path_baseline[silo], test_latency[silo], test_bandwidth_limited_download[silo] |
| cross-wire | defect | killed | 7 | test_error_then_reuse[silo], test_no_cross_wiring_multi_identity[silo], test_dialect[silo-listbuckets-path], test_dialect[silo-listbuckets-vhost] |
| status-rewrite | defect | killed | 3 | test_304_then_get_same_connection[silo], test_dialect[silo-get-if-none-match-304-path], test_dialect[silo-get-if-none-match-304-vhost] |
| lenient-framing | defect | killed | 2 | test_probe[echo-a-cl-te], test_probe[echo-a-te-vtab] |
| add-xff | benign | accepted | 0 |  |
| lowercase-headers | benign | accepted | 0 |  |
| rechunk | benign | accepted | 0 |  |
