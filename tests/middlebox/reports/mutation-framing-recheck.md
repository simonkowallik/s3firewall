# Mutation score

backends: silo,echo; tests: tests/test_00_topology.py tests/test_http_framing.py tests/test_concurrency.py tests/test_payload_modes.py tests/test_dialects.py tests/test_parse_differential.py tests/test_faults.py

control (no mutation): pass

**score: 4/4 = 100%**; false positives on allowed transformations: 0/0

| mutation | kind | outcome | failing tests | first killers |
|---|---|---|---|---|
| none | control | pass | 0 |  |
| lenient-framing | defect | killed | 2 | test_probe[echo-a-cl-te], test_probe[echo-a-te-vtab] |
| reframe | defect | killed | 13 | test_probe[echo-v-http-trailer], test_payload[silo-P3b-unsigned-trailer-te-path], test_payload[silo-P3b-unsigned-trailer-te-vhost], test_payload[silo-P6b-signed-chunks-te-path] |
| drop-trailers | defect | killed | 3 | test_probe[echo-v-http-trailer], test_payload[silo-P12c-plain-te-http-trailer-path], test_payload[silo-P12c-plain-te-http-trailer-vhost] |
| truncate-response | defect | killed | 5 | test_large_get_integrity[silo-70000], test_faults_path_baseline[silo], test_latency[silo], test_bandwidth_limited_download[silo] |
