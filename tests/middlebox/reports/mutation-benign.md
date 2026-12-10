# Mutation score

backends: silo,echo; tests: tests/test_00_topology.py tests/test_http_framing.py tests/test_concurrency.py tests/test_payload_modes.py tests/test_dialects.py tests/test_parse_differential.py tests/test_faults.py

control (no mutation): pass

**score: 0/0 = 0%**; false positives on allowed transformations: 0/3

| mutation | kind | outcome | failing tests | first killers |
|---|---|---|---|---|
| none | control | pass | 0 |  |
| add-xff | benign | accepted | 0 |  |
| lowercase-headers | benign | accepted | 0 |  |
| rechunk | benign | accepted | 0 |  |
