#!/usr/bin/env bash
# Bring up the S3 lab backends for firewall re-testing.
#
# Two groups:
#   container  — docker compose up of the image-pullable backends (docker-compose.yml)
#                plus their one-time seeding (Ceph RGW users, Garage layout/key).
#   binary     — backends distributed as a release binary and downloaded here
#                (MinIO CE, versitygw). s3proxy can also run from its jar; see notes.
#
# Every recipe here mirrors an invocation the lab verified. Commands that are
# version-sensitive (Garage layout/key import) are marked — check them against your
# backend version. Credentials match s3lab's defaults (s3lab.config.example.json),
# so after setup you can copy that file to s3lab.config.json and run pytest.
#
# Usage:
#   ./setup_backends.sh                 # container group: compose up + seed
#   ./setup_backends.sh binaries        # download + run MinIO CE and versitygw
#   ./setup_backends.sh all             # both
#   ./setup_backends.sh down            # docker compose down -v
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB_DIR="${LAB_DIR:-$HERE/run}"            # data/bin/logs for the binary backends
AK="AKADMIN0000000000001"
SK="secretadmin000000000000000000000000000001"
RO_AK="AKREADONLY000000001";  RO_SK="secretro0000000000000000000000000000000001"
RW_AK="AKREADWRITE00000001";  RW_SK="secretrw0000000000000000000000000000000001"
MINIO_TAG="${MINIO_TAG:-RELEASE.2025-10-15T17-29-55Z}"   # frozen CE tag the lab targeted
VERSITY_VER="${VERSITY_VER:-v1.12.0}"

log() { printf '\n== %s ==\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }
compose() { if docker compose version >/dev/null 2>&1; then docker compose "$@"; else docker-compose "$@"; fi; }

wait_http() { # url, seconds
  local url="$1" n="${2:-60}"
  for _ in $(seq "$n"); do
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "$url" 2>/dev/null || echo 000)
    [ "$code" != "000" ] && { echo "  up: $url ($code)"; return 0; }
    sleep 1
  done
  echo "  TIMEOUT waiting for $url" >&2; return 1
}

# ---------------------------------------------------------------- container group
compose_up() {
  have docker || { echo "docker not found" >&2; return 1; }
  log "docker compose up"
  compose -f "$HERE/docker-compose.yml" up -d
  wait_http http://127.0.0.1:7480/      ceph-rgw    || true
  wait_http http://127.0.0.1:9010/minio/health/live silo || true
  wait_http http://127.0.0.1:8333/      seaweedfs   || true
  wait_http http://127.0.0.1:9100/      rustfs      || true
  wait_http http://127.0.0.1:8000/      cloudserver || true
  wait_http http://127.0.0.1:8080/      s3proxy     || true
  wait_http http://127.0.0.1:3900/      garage      || true
}

seed_ceph_users() {
  log "Ceph RGW users (admin/ro/rw)"
  local x="docker exec s3lab-ceph-rgw radosgw-admin --no-mon-config"
  $x user create --uid=admin --display-name=admin --access-key="$AK"    --secret-key="$SK"    >/dev/null 2>&1 \
    && echo "  admin created" || echo "  admin exists / skipped"
  $x user create --uid=ro    --display-name=ro    --access-key="$RO_AK" --secret-key="$RO_SK" >/dev/null 2>&1 || true
  $x user create --uid=rw    --display-name=rw    --access-key="$RW_AK" --secret-key="$RW_SK" >/dev/null 2>&1 || true
  # RGW grants full S3 to any valid user by default; ro/rw policy scoping is done with
  # bucket policies / IAM if you want to exercise the policy-enforcement findings.
}

garage_bootstrap() {
  # VERSION-SENSITIVE: layout + key import flags differ across Garage releases. Verify
  # against your version (`garage --help`). A fresh single node needs a layout before use.
  log "Garage layout + key import (verify flags for your version)"
  local g="docker exec s3lab-garage /garage"
  local nid; nid=$($g node id -q 2>/dev/null | cut -d@ -f1)
  if [ -n "$nid" ]; then
    $g layout assign -z dc1 -c 1G "$nid" >/dev/null 2>&1 || true
    $g layout apply --version 1          >/dev/null 2>&1 || true
  fi
  $g key import --yes -a "$AK" -s "$SK" -n admin >/dev/null 2>&1 \
    && echo "  admin key imported" || echo "  key import skipped (check 'garage key import' syntax for your version)"
}

# ---------------------------------------------------------------- binary group
seed_minio_family() { # alias endpoint
  have mc || { echo "  mc (minio client) not found — root user still works; skipping ro/rw" ; return 0; }
  mc alias set "$1" "$2" "$AK" "$SK" >/dev/null 2>&1 || return 0
  mc admin user add "$1" "$RO_AK" "$RO_SK" >/dev/null 2>&1 && mc admin policy attach "$1" readonly  --user "$RO_AK" >/dev/null 2>&1 || true
  mc admin user add "$1" "$RW_AK" "$RW_SK" >/dev/null 2>&1 && mc admin policy attach "$1" readwrite  --user "$RW_AK" >/dev/null 2>&1 || true
}

install_minio_ce() {
  log "MinIO CE binary"
  echo "  The frozen CE tag $MINIO_TAG has NO official image and is best built from source:"
  echo "    git clone https://github.com/minio/minio && cd minio && git checkout $MINIO_TAG && make build"
  echo "  For a quick (version-drifting) binary instead:"
  echo "    curl -fsSLo $LAB_DIR/bin/minio https://dl.min.io/server/minio/release/linux-amd64/minio && chmod +x $LAB_DIR/bin/minio"
  echo "  Then run:  MINIO_ROOT_USER=$AK MINIO_ROOT_PASSWORD=$SK \\"
  echo "             $LAB_DIR/bin/minio server --address 127.0.0.1:9000 $LAB_DIR/data/minio"
}

install_versitygw() {
  log "versitygw $VERSITY_VER binary"
  mkdir -p "$LAB_DIR/bin" "$LAB_DIR/data/versity"
  local tgz="$LAB_DIR/versitygw.tgz"
  local url="https://github.com/versity/versitygw/releases/download/${VERSITY_VER}/versitygw_${VERSITY_VER}_Linux_x86_64.tar.gz"
  if curl -fsSLo "$tgz" "$url"; then
    tar -xzf "$tgz" -C "$LAB_DIR/bin" && echo "  extracted to $LAB_DIR/bin"
    echo "  Run:  $LAB_DIR/bin/versitygw --access $AK --secret $SK --port :7070 posix $LAB_DIR/data/versity"
  else
    echo "  download failed ($url) — fetch the release for your OS/arch from github.com/versity/versitygw/releases" >&2
  fi
}

case "${1:-container}" in
  container) compose_up && seed_ceph_users && garage_bootstrap ;;
  binaries)  mkdir -p "$LAB_DIR/bin" "$LAB_DIR/data/minio"; install_minio_ce; install_versitygw ;;
  all)       compose_up && seed_ceph_users && garage_bootstrap; mkdir -p "$LAB_DIR/bin" "$LAB_DIR/data/minio"; install_minio_ce; install_versitygw ;;
  down)      compose -f "$HERE/docker-compose.yml" down -v ;;
  *) echo "usage: $0 [container|binaries|all|down]"; exit 2 ;;
esac

cat <<EOF

Next:
  1. cp ../s3lab.config.example.json ../s3lab.config.json   # adjust hosts/ports if not loopback
  2. pip install -r ../requirements.txt
  3. S3LAB_MODE=observe pytest ..    # characterize the bare backends (findings appear as skips)
  4. Put the firewall in front, then:
       S3LAB_TARGET=<fw-host>:<fw-port>:us-east-1 S3LAB_MODE=enforce pytest ..
EOF
