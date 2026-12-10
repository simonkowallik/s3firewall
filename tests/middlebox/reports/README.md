# Example reports

Generated from lab runs, kept as examples of the output; `results/` itself is not versioned.

- `compare-null-to-haproxy-silo.md`: `tools/compare.py` for a middlebox swap (null -> haproxy), full dialect corpus on silo.
- `matrix-haproxy-silo.md`: `tools/report.py` matrix for the haproxy run.
- `matrix-haproxy-6-backends.md`: matrix for garage, seaweedfs, rustfs, versitygw, cloudserver and s3proxy via haproxy (dialects + payload modes).
- `mutation-defects.md`, `mutation-benign.md`, `mutation-framing-recheck.md`: `tools/mutation.py` results (control, 15 defects, 3 benign controls; framing mutants re-checked after the strict chunk parser).
- `s3tests-silo-direct-vs-haproxy.md`: `tools/s3tests.py`, ceph/s3-tests at the pinned commit, silo direct vs haproxy.
- `s3tests-ceph-rgw-subset-direct-vs-haproxy.md`: same on ceph-rgw, subset `-k "100_continue or ifmatch or ifnonmatch or multipart or copy_object or bucket_list"`.
- `mint-silo-direct-vs-haproxy.md`: `tools/mint.py`, storj gateway-mint (14 SDK suites), silo direct vs haproxy.
- `matrix-resign-ceph-rgw.md`: dialect corpus on ceph-rgw against the re-signing reference (`MB_WIRE_MODE=resign`, `RESIGN_AS=client`).
- `matrix-haproxy-ceph-rados-s3proxy-path.md`: the two backends added for decisions Q5/Q10 via haproxy.
- `mutation.md`: latest full mutation run (2026-12-10, all decisions implemented): control pass, 15/15 defects killed, 3/3 benign accepted (re-run after the firewall/split/throttle mutant changes).
- `research-f5-s3-ai-lab.md`: research report on the F5 "S3 Protocol Security Class" lab (f5devcentral/S3--EMEA-AI-Trainings--101-Hands-on-Lab): verified insights, corrections and suite gaps.
