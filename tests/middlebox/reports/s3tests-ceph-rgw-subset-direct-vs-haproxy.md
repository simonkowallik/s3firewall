# ceph/s3-tests on ceph-rgw: direct vs haproxy

{'PASS': 97, 'BACKEND-DEFECT': 63, 'MB-DEFECT': 1, 'DIVERGENT': 0, 'skipped': 0}

results: /home/user/s3firewall/tests/middlebox/results/haproxy-s3tests-20261210-070108-ceph-rgw.jsonl

## Passed direct, failed via (1)

- test_s3::test_100_continue_error_retry: botocore.exceptions.ClientError: An error occurred () when calling the PutObject operation:
