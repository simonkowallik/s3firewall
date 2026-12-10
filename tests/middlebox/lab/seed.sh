#!/usr/bin/env bash
# One-time seeding after `docker compose up`: wait for backends, create the second identity
# ("alt") where the backend supports it, and bootstrap Garage. Idempotent; skips absent backends.
set -u
AK=AKADMIN0000000000001;  SK=secretadmin000000000000000000000000000001
ALT_AK=AKREADWRITE00000001; ALT_SK=secretrw0000000000000000000000000000000001
# the re-signing reference middlebox's own identity (MUTANT=resign): same account/permissions as admin
MB_AK=AKMIDDLEBOX000000001; MB_SK=secretmb0000000000000000000000000000000001
running() { docker ps --format '{{.Names}}' | grep -qx "$1"; }
wait_http() { for _ in $(seq "${2:-90}"); do
    c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "$1" || true); [ "$c" != "000" ] && return 0; sleep 1; done
  echo "timeout waiting for $1" >&2; return 1; }

for p in 9010:mb-silo 7480:mb-ceph-rgw 7490:mb-ceph-rados 7491:mb-ceph-rados 3900:mb-garage 8333:mb-seaweedfs 9100:mb-rustfs 7070:mb-versitygw \
         8000:mb-cloudserver 8080:mb-s3proxy 8081:mb-s3proxy-path 9000:mb-minio 29999:mb-taps; do
  running "${p#*:}" && { wait_http "http://127.0.0.1:${p%%:*}/" && echo "up: ${p#*:}"; }
done

if running mb-ceph-rgw; then
  # note: `radosgw-admin user list` spins forever on the dbstore backend; use create/info only
  x="timeout 30 docker exec mb-ceph-rgw radosgw-admin --no-mon-config"
  $x user create --uid=admin --display-name=admin --access-key=$AK --secret-key=$SK >/dev/null 2>&1 || true
  $x user create --uid=alt --display-name=alt --access-key=$ALT_AK --secret-key=$ALT_SK >/dev/null 2>&1 || true
  # the dbstore backend does not honour a second key or a subuser for the middlebox identity:
  # resign mode against ceph-rgw uses RESIGN_AS=client (see README)
  echo "ceph-rgw: users admin, alt"
fi

if running mb-ceph-rados; then
  x="timeout 60 docker exec mb-ceph-rados radosgw-admin"
  $x user create --uid=admin --display-name=admin --access-key=$AK --secret-key=$SK >/dev/null 2>&1 || true
  $x user create --uid=alt --display-name=alt --access-key=$ALT_AK --secret-key=$ALT_SK >/dev/null 2>&1 || true
  $x key create --uid=admin --key-type=s3 --access-key=$MB_AK --secret-key=$MB_SK >/dev/null 2>&1 || true
  echo "ceph-rados: users admin, alt; middlebox key on admin"
fi

for pair in mb-silo:9010 mb-minio:9000; do
  c=${pair%%:*}; port=${pair#*:}
  running "$c" || continue
  docker run --rm --network host --entrypoint /bin/sh "${MC_IMAGE:-pgsty/mc:RELEASE.2026-12-07T07-00-00Z}" -c \
    "mc alias set t http://127.0.0.1:$port $AK $SK >/dev/null && mc admin user add t $ALT_AK $ALT_SK >/dev/null && \
     mc admin policy attach t readwrite --user $ALT_AK >/dev/null 2>&1; \
     mc admin user add t $MB_AK $MB_SK >/dev/null && mc admin policy attach t readwrite --user $MB_AK >/dev/null 2>&1; true" \
    && echo "$c: users alt, middlebox" || echo "$c: alt not created (mc unavailable)"
done

if running mb-garage; then
  g="docker exec mb-garage /garage"
  nid=$($g node id -q 2>/dev/null | cut -d@ -f1)
  if [ -n "$nid" ]; then
    $g layout assign -z dc1 -c 1G "$nid" >/dev/null 2>&1 || true
    $g layout apply --version 1 >/dev/null 2>&1 || true
  fi
  $g key import --yes -n admin "$AK" "$SK" >/dev/null 2>&1 || $g key import --yes -a "$AK" -s "$SK" -n admin >/dev/null 2>&1 || true
  $g key allow --create-bucket "$AK" >/dev/null 2>&1 || true
  echo "garage: layout + key (verify with: docker exec mb-garage /garage key list)"
fi
