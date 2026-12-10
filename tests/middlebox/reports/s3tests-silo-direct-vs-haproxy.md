# ceph/s3-tests on silo: direct vs haproxy

{'PASS': 354, 'BACKEND-DEFECT': 373, 'MB-DEFECT': 5, 'DIVERGENT': 0, 'skipped': 0}

results: /home/user/s3firewall/tests/middlebox/results/haproxy-s3tests-20261210-065755-silo.jsonl

## Passed direct, failed via (5)

- test_s3::test_100_continue_error_retry: botocore.exceptions.ClientError: An error occurred () when calling the PutObject operation:
- test_s3::test_put_object_ifmatch_failed: botocore.exceptions.ClientError: An error occurred () when calling the GetObject operation:
- test_s3::test_put_object_ifmatch_nonexisted_failed: assert 400 == 404
- test_s3::test_put_object_ifnonmatch_failed: botocore.exceptions.ClientError: An error occurred () when calling the GetObject operation:
- test_s3::test_put_object_ifnonmatch_overwrite_existed_failed: botocore.exceptions.ClientError: An error occurred () when calling the GetObject operation:
