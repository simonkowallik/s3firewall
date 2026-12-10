# Client retries under throttling (research report 3.2, gap 9)

`tests/test_throttle.py` against the throttling reference (`MUTANT=throttle`, lab/middlebox/mutant/mutant.py)
in front of silo, 2026-12-10. The mutant answers **every second request** on the listener (the 1st,
3rd, ...) with the throttle response instead of forwarding it. Every client runs with **its own
default retry configuration** (`Ctx.default_retries`; the client matrix itself limits retries).

Cell: `ok|FAIL requests/throttled seconds`. requests = what the client sent for the operation (client-side
tap, including preliminary requests such as HEAD before PUT, or s3cmd's and mc's bucket probes);
throttled = how many of them got the throttle response. `ok 2/1` is one throttled attempt and one
successful retry. A `FAIL n/0` in head after a failed put is a follow-on failure (the object is
missing), not a throttle effect. n/a: the adapter does not implement the operation (java-v2-async
does transfers only).

Operations: put (1.5 KB object), head, list (ListObjectsV2), delete.

## 503 SlowDown (S3 XML, no retry hint)

| client | put | head | list | delete |
|---|---|---|---|---|
| boto3 | ok 2/1 1.3s | ok 2/1 0.4s | ok 2/1 0.5s | ok 2/1 1.1s |
| boto3-required | ok 2/1 1.0s | ok 2/1 0.4s | ok 2/1 1.2s | ok 2/1 0.8s |
| boto3-unsigned | ok 2/1 0.6s | ok 2/1 0.4s | ok 2/1 0.7s | ok 2/1 1.4s |
| go-v2 | ok 2/1 0.6s | ok 2/1 0.1s | ok 2/1 1.0s | ok 2/1 0.1s |
| go-v2-required | ok 2/1 0.1s | ok 2/1 0.1s | ok 2/1 0.5s | ok 2/1 0.4s |
| minio-go | ok 2/1 0.0s | ok 2/1 0.0s | ok 2/1 0.0s | ok 2/1 0.0s |
| minio-go-trailer | FAIL 2/1 0.1s | FAIL 2/1 0.2s | ok 2/1 0.2s | ok 2/1 0.1s |
| js-v3-stream | FAIL 1/1 0.5s | FAIL 1/0 0.2s | ok 2/1 0.6s | ok 2/1 0.8s |
| js-v3-buffer | ok 2/1 0.5s | ok 2/1 0.2s | ok 2/1 0.3s | ok 2/1 0.2s |
| js-v3-required | ok 2/1 0.5s | ok 2/1 0.2s | ok 2/1 0.3s | ok 2/1 0.4s |
| java-v2 | ok 2/1 2.7s | ok 2/1 1.3s | ok 2/1 1.6s | ok 2/1 1.3s |
| java-v2-required | ok 2/1 1.5s | ok 2/1 1.2s | ok 2/1 1.6s | ok 2/1 1.4s |
| java-v2-async | ok 2/1 4.1s | n/a | n/a | n/a |
| java-v1 | ok 2/1 2.1s | ok 2/1 1.7s | ok 2/1 1.6s | ok 2/1 1.6s |
| awscli1 | ok 2/1 1.4s | ok 2/1 0.8s | ok 2/1 1.3s | ok 2/1 1.6s |
| awscli2 | ok 2/1 1.0s | ok 2/1 0.9s | ok 2/1 1.2s | ok 2/1 1.3s |
| awscli2-crt | ok 2/1 1.1s | ok 2/1 0.8s | ok 2/1 1.1s | ok 2/1 1.0s |
| awscli1-unsigned | ok 2/1 1.2s | ok 2/1 0.8s | ok 2/1 1.3s | ok 2/1 0.6s |
| awscli2-unsigned | ok 2/1 1.0s | ok 2/1 1.0s | ok 2/1 1.5s | ok 2/1 1.2s |
| s3cmd | ok 2/1 3.2s | ok 8/4 12.2s | ok 2/1 3.2s | ok 2/1 3.2s |
| s3cmd-noexpect | ok 2/1 3.2s | ok 8/4 12.2s | ok 2/1 3.2s | ok 2/1 3.2s |
| rclone | ok 6/3 2.4s | ok 4/2 1.4s | ok 2/1 0.5s | ok 6/3 2.3s |
| boto3-legacy | ok 2/1 0.4s | ok 2/1 0.6s | ok 2/1 1.1s | ok 2/1 1.1s |
| go-v2-legacy | ok 2/1 1.5s | ok 2/1 0.5s | ok 2/1 1.3s | ok 2/1 0.2s |
| js-v3-legacy | ok 2/1 0.4s | ok 2/1 0.2s | ok 2/1 0.8s | ok 2/1 0.4s |
| java-v2-legacy | ok 2/1 1.6s | ok 2/1 1.1s | ok 2/1 1.4s | ok 2/1 1.2s |
| awscli1-legacy | ok 2/1 1.1s | ok 2/1 0.6s | ok 2/1 1.0s | ok 2/1 1.5s |
| awscli2-legacy | ok 2/1 1.8s | ok 2/1 1.7s | ok 2/1 1.4s | ok 2/1 1.2s |
| s5cmd | FAIL 1/1 0.2s | FAIL 1/0 0.0s | FAIL 1/1 0.0s | ok 1/0 0.0s |
| mc | ok 8/4 0.4s | ok 4/2 0.4s | ok 4/2 0.2s | ok 4/2 0.4s |

## 503 SlowDown + `x-amz-retry-after: 100` (milliseconds)

| client | put | head | list | delete |
|---|---|---|---|---|
| boto3 | ok 2/1 0.9s | ok 2/1 0.5s | ok 2/1 0.8s | ok 2/1 0.8s |
| boto3-required | ok 2/1 1.1s | ok 2/1 0.5s | ok 2/1 1.4s | ok 2/1 1.3s |
| boto3-unsigned | ok 2/1 0.8s | ok 2/1 0.5s | ok 2/1 0.6s | ok 2/1 1.4s |
| go-v2 | ok 2/1 0.5s | ok 2/1 0.1s | ok 2/1 0.2s | ok 2/1 0.3s |
| go-v2-required | ok 2/1 0.5s | ok 2/1 0.1s | ok 2/1 0.1s | ok 2/1 0.7s |
| minio-go | ok 2/1 0.1s | ok 2/1 0.0s | ok 2/1 0.0s | ok 2/1 0.1s |
| minio-go-trailer | FAIL 2/1 0.1s | FAIL 2/1 0.2s | ok 2/1 0.2s | ok 2/1 0.2s |
| js-v3-stream | FAIL 1/1 0.2s | FAIL 1/0 0.2s | ok 2/1 0.6s | ok 2/1 0.9s |
| js-v3-buffer | ok 2/1 0.9s | ok 2/1 0.3s | ok 2/1 0.5s | ok 2/1 1.1s |
| js-v3-required | ok 2/1 1.1s | ok 2/1 0.3s | ok 2/1 0.6s | ok 2/1 0.7s |
| java-v2 | ok 2/1 2.1s | ok 2/1 1.3s | ok 2/1 1.7s | ok 2/1 1.8s |
| java-v2-required | ok 2/1 1.9s | ok 2/1 1.4s | ok 2/1 1.7s | ok 2/1 1.6s |
| java-v2-async | ok 2/1 4.1s | n/a | n/a | n/a |
| java-v1 | ok 2/1 1.7s | ok 2/1 1.6s | ok 2/1 1.5s | ok 2/1 1.4s |
| awscli1 | ok 2/1 0.7s | ok 2/1 0.6s | ok 2/1 0.7s | ok 2/1 1.1s |
| awscli2 | ok 2/1 1.4s | ok 2/1 1.1s | ok 2/1 1.8s | ok 2/1 1.1s |
| awscli2-crt | ok 2/1 1.4s | ok 2/1 1.0s | ok 2/1 1.7s | ok 2/1 1.6s |
| awscli1-unsigned | ok 2/1 1.6s | ok 2/1 0.9s | ok 2/1 0.9s | ok 2/1 1.1s |
| awscli2-unsigned | ok 2/1 1.6s | ok 2/1 1.1s | ok 2/1 1.4s | ok 2/1 1.3s |
| s3cmd | ok 2/1 3.2s | ok 8/4 12.2s | ok 2/1 3.2s | ok 2/1 3.2s |
| s3cmd-noexpect | ok 2/1 3.2s | ok 8/4 12.2s | ok 2/1 3.2s | ok 2/1 3.2s |
| rclone | ok 6/3 0.7s | ok 4/2 2.6s | ok 2/1 1.3s | ok 6/3 4.4s |
| boto3-legacy | ok 2/1 1.3s | ok 2/1 0.9s | ok 2/1 0.8s | ok 2/1 1.0s |
| go-v2-legacy | ok 2/1 0.5s | ok 2/1 1.0s | ok 2/1 1.6s | ok 2/1 0.5s |
| js-v3-legacy | ok 2/1 0.5s | ok 2/1 0.3s | ok 2/1 1.1s | ok 2/1 1.1s |
| java-v2-legacy | ok 2/1 1.4s | ok 2/1 1.1s | ok 2/1 1.6s | ok 2/1 1.5s |
| awscli1-legacy | ok 2/1 1.1s | ok 2/1 0.8s | ok 2/1 1.1s | ok 2/1 1.5s |
| awscli2-legacy | ok 2/1 1.4s | ok 2/1 1.2s | ok 2/1 0.9s | ok 2/1 1.5s |
| s5cmd | FAIL 1/1 0.0s | FAIL 1/0 0.0s | FAIL 1/1 0.0s | ok 1/0 0.0s |
| mc | ok 8/4 0.4s | ok 4/2 0.4s | ok 4/2 0.4s | ok 4/2 0.4s |

## 429 Too Many Requests + `Retry-After: 1` (text body, as the F5 lab's limiter)

| client | put | head | list | delete |
|---|---|---|---|---|
| boto3 | ok 2/1 0.9s | ok 2/1 1.0s | ok 2/1 0.7s | ok 2/1 0.8s |
| boto3-required | ok 2/1 0.8s | ok 2/1 1.3s | ok 2/1 1.3s | ok 2/1 0.9s |
| boto3-unsigned | ok 2/1 1.3s | ok 2/1 0.6s | ok 2/1 0.6s | ok 2/1 1.3s |
| go-v2 | ok 2/1 0.8s | ok 2/1 0.2s | ok 2/1 0.2s | ok 2/1 0.6s |
| go-v2-required | ok 2/1 0.5s | ok 2/1 0.6s | ok 2/1 0.1s | ok 2/1 1.0s |
| minio-go | ok 2/1 0.1s | ok 2/1 0.1s | ok 2/1 0.2s | ok 2/1 0.1s |
| minio-go-trailer | FAIL 2/1 0.1s | FAIL 2/1 0.1s | ok 2/1 0.1s | ok 2/1 0.1s |
| js-v3-stream | FAIL 1/1 0.2s | FAIL 1/0 0.2s | ok 2/1 1.2s | ok 2/1 1.2s |
| js-v3-buffer | ok 2/1 1.2s | ok 2/1 1.2s | ok 2/1 1.2s | ok 2/1 1.2s |
| js-v3-required | ok 2/1 1.2s | ok 2/1 1.2s | ok 2/1 1.2s | ok 2/1 1.2s |
| java-v2 | ok 2/1 2.3s | ok 2/1 2.2s | ok 2/1 2.1s | ok 2/1 2.1s |
| java-v2-required | ok 2/1 2.3s | ok 2/1 2.2s | ok 2/1 2.2s | ok 2/1 2.2s |
| java-v2-async | ok 2/1 3.6s | n/a | n/a | n/a |
| java-v1 | ok 2/1 1.4s | ok 2/1 1.7s | ok 2/1 1.5s | ok 2/1 1.7s |
| awscli1 | ok 2/1 1.3s | ok 2/1 1.3s | ok 2/1 0.9s | ok 2/1 1.4s |
| awscli2 | FAIL 1/1 1.1s | FAIL 1/0 1.0s | ok 2/1 1.9s | FAIL 1/1 1.0s |
| awscli2-crt | ok 1/0 0.9s | ok 2/1 1.4s | ok 2/1 1.4s | FAIL 1/1 1.0s |
| awscli1-unsigned | ok 1/0 0.5s | ok 2/1 1.0s | ok 2/1 1.4s | ok 2/1 1.3s |
| awscli2-unsigned | FAIL 1/1 1.1s | FAIL 1/0 1.0s | ok 2/1 1.8s | FAIL 1/1 1.1s |
| s3cmd | ok 1/0 0.2s | ok 8/4 12.2s | ok 2/1 3.2s | ok 2/1 3.2s |
| s3cmd-noexpect | ok 2/1 3.3s | ok 8/4 12.2s | ok 2/1 3.2s | ok 2/1 3.2s |
| rclone | ok 6/3 0.1s | ok 4/2 0.1s | ok 2/1 0.1s | ok 6/3 0.1s |
| boto3-legacy | ok 2/1 0.7s | ok 2/1 0.8s | ok 2/1 0.5s | ok 2/1 0.7s |
| go-v2-legacy | FAIL 1/1 0.0s | FAIL 1/0 0.0s | FAIL 1/1 0.0s | ok 1/0 0.0s |
| js-v3-legacy | ok 2/1 1.3s | ok 2/1 1.2s | ok 2/1 1.2s | ok 2/1 1.2s |
| java-v2-legacy | ok 2/1 2.1s | ok 2/1 1.9s | ok 2/1 2.1s | ok 2/1 2.2s |
| awscli1-legacy | ok 2/1 1.4s | ok 2/1 0.6s | ok 2/1 1.2s | ok 2/1 1.0s |
| awscli2-legacy | FAIL 1/1 0.8s | FAIL 1/0 0.9s | FAIL 1/1 1.0s | ok 1/0 1.0s |
| s5cmd | FAIL 1/1 0.0s | FAIL 1/0 0.0s | FAIL 1/1 0.0s | ok 1/0 0.0s |
| mc | ok 8/4 0.5s | ok 4/2 0.2s | ok 4/2 0.3s | ok 4/2 0.2s |

## Observations

- **503 SlowDown is retried by every SDK and CLI tested except where the body cannot be replayed or the
  tool does not retry**: js-v3-stream PUT (streamed body: one attempt, fails), minio-go-trailer PUT
  (retried, still fails: the trailer-checksum streaming upload is not replayed correctly), s5cmd
  (put and list fail after the first throttled attempt). The same three fail with all three styles.
- **429 + Retry-After is not retried consistently**: AWS CLI v2 (classic and payload-unsigned) failed
  put and delete after a single 429 but retried the listing; AWS CLI v2 legacy (2.22.35) and
  aws-sdk-go-v2 legacy (s3 v1.72.3) failed every operation that got a 429 (put, list; head failed as a
  follow-on); awscli2-crt failed one of four. boto3, AWS CLI v1, current Go v2, JS v3 (buffered) and
  Java v2/v1 retried every 429.
- `x-amz-retry-after` made no visible difference in this setup (every retry succeeded anyway).
- s3cmd waits about 3 s per retry (12 s for a HEAD it retries four times); mc and rclone send extra
  requests per operation and retry each.

Conclusion for s3firewall's own limiter (QUESTIONS.md 22): **503 with an S3 XML `<Code>SlowDown</Code>`
is retried by more clients than 429** in this matrix; 429 breaks AWS CLI v2 and older Go v2 clients.

Re-run:

```bash
MUTANT=throttle THROTTLE_STYLE=slowdown docker compose -f lab/docker-compose.yml --profile mutant up -d --force-recreate mb-mutant
MB_IMPL=mutant MB_THROTTLE=slowdown MB_BACKENDS=silo pytest -m throttle
```
