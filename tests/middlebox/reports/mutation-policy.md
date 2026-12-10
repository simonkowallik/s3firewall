# Mutation score

backends: silo; tests: tests/test_rules.py

control (no mutation): pass

**score: 8/9 = 89%**; false positives on allowed transformations: 0/0

| mutation | kind | outcome | failing tests | first killers |
|---|---|---|---|---|
| firewall | control | pass | 0 |  |
| fw-presign-put-leak | defect | killed | 8 | test_rule_decision[silo-no-presigned-base-presigned-put-path], test_rule_decision[silo-no-presigned-base-presigned-put-vhost], test_rule_decision[silo-no-presigned-base-presigned-delete-path], test_rule_decision[silo-no-presigned-base-presigned-delete-vhost] |
| fw-anon-header-only | defect | killed | 42 | test_rule_decision[silo-expiry-enforced-base-presigned-expired-path], test_rule_decision[silo-expiry-enforced-base-presigned-expired-vhost], test_rule_decision[silo-expiry-enforced-base-presigned-7d-plus-path], test_rule_decision[silo-expiry-enforced-base-presigned-7d-plus-vhost] |
| fw-multidelete-as-write | defect | killed | 8 | test_rule_bypass[silo-multidelete-later-param], test_rule_bypass[silo-multidelete-delete-equals], test_rule_decision[silo-delete-only-base-delete-objects-path], test_rule_decision[silo-delete-only-base-delete-objects-vhost] |
| fw-ignore-copy-source | defect | killed | 2 | test_rule_bypass[silo-copy-from-unreadable], test_rule_bypass[silo-copy-source-encoded] |
| fw-first-param-only | defect | killed | 41 | test_rule_bypass[silo-multidelete-later-param], test_rule_decision[silo-expiry-enforced-base-presigned-expired-path], test_rule_decision[silo-expiry-enforced-base-presigned-expired-vhost], test_rule_decision[silo-expiry-enforced-base-presigned-7d-plus-path] |
| fw-vhost-bucket-ignored | defect | killed | 111 | test_rule_bypass[silo-vhost-key-looks-like-bucket], test_rule_decision[silo-admin-only-base-head-object-vhost], test_rule_decision[silo-admin-only-base-list-objects-v2-vhost], test_rule_decision[silo-admin-only-base-head-bucket-vhost] |
| fw-path-normalize | defect | survived | 0 |  |
| fw-expiry-extend | defect | killed | 4 | test_rule_decision[silo-expiry-enforced-base-presigned-expired-path], test_rule_decision[silo-expiry-enforced-base-presigned-expired-vhost], test_rule_decision[silo-expiry-enforced-base-header-skewed-path], test_rule_decision[silo-expiry-enforced-base-header-skewed-vhost] |
| fw-method-override | defect | killed | 1 | test_rule_bypass[silo-method-override] |

`fw-path-normalize` survives on silo by design of the backend: silo rejects dot-segment keys, so
`PUT /ro/../rw/x` has no effect there whatever the firewall decides (the bypass test probes this and
skips). ceph-rgw, ceph-rados and garage store the key `../rw/x` in the ro bucket. The full matrix is
too slow on ceph-rgw (dbstore), so the bypass tests run there separately:

```
python tools/mutation.py --policy --docker --backends ceph-rgw --mutants fw-path-normalize --tests "tests/test_rules.py -k bypass"
```

| mutation | kind | outcome | failing tests | first killers |
|---|---|---|---|---|
| firewall | control | pass | 0 |  |
| fw-path-normalize | defect | killed | 1 | test_rule_bypass[ceph-rgw-dot-segment-bucket-escape] |

**Combined policy mutation score: 9/9** (8 on silo, fw-path-normalize on ceph-rgw); control green on both.
