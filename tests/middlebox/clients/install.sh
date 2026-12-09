#!/usr/bin/env bash
# Install every pinned S3 client for the middlebox suite into $MB_TOOLS (default clients/.tools).
# Versions and download checksums come from ../versions.lock. Idempotent: finished parts are skipped.
#   clients/install.sh            # everything
#   clients/install.sh py go      # only some parts: py awscli2 rclone s5cmd warp mc go js java
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
T="${MB_TOOLS:-$HERE/.tools}"
mkdir -p "$T/bin" "$T/dl"
set -a; . <(grep -E '^[A-Z0-9_]+=' "$ROOT/versions.lock"); set +a
ARCH="$(uname -m)"
PARTS=("$@"); [ ${#PARTS[@]} -eq 0 ] && PARTS=(py awscli2 rclone s5cmd warp mc go js java)
want() { local p; for p in "${PARTS[@]}"; do [ "$p" = "$1" ] && return 0; done; return 1; }
log() { printf '== %s\n' "$*" >&2; }

fetch() {  # fetch URL FILE [SHA256-VAR]
  local url="$1" out="$T/dl/$2" var="${3:-}"
  if [ ! -s "$out" ]; then
    curl -fsSL --retry 3 -o "$out.part" "$url"
    mv "$out.part" "$out"
  fi
  if [ -n "$var" ] && [ -n "${!var:-}" ]; then
    echo "${!var}  $out" | sha256sum -c --quiet - || { echo "checksum mismatch: $out" >&2; rm -f "$out"; exit 1; }
  elif [ -n "$var" ]; then
    echo "note: no $var in versions.lock; sha256 $(sha256sum "$out" | cut -d' ' -f1)" >&2
  fi
  echo "$out"
}

if want py; then
  log "python venv: boto3 $BOTO3, awscli v1 $AWSCLI1, s3cmd $S3CMD"
  [ -x "$T/venv/bin/python" ] || python3 -m venv "$T/venv"
  "$T/venv/bin/pip" install -q "boto3==$BOTO3" "awscli==$AWSCLI1" "s3cmd==$S3CMD"
  ln -sf "$T/venv/bin/aws" "$T/bin/aws1"
  ln -sf "$T/venv/bin/s3cmd" "$T/bin/s3cmd"
  cat > "$T/bin/s3op-py" <<EOS
#!/bin/sh
exec "$T/venv/bin/python" "$HERE/adapters/python/s3op.py" "\$@"
EOS
  chmod +x "$T/bin/s3op-py"
fi

if want awscli2 && [ ! -x "$T/bin/aws2" ]; then
  log "awscli v2 $AWSCLI2"
  z="$(fetch "https://awscli.amazonaws.com/awscli-exe-linux-${ARCH}-${AWSCLI2}.zip" "awscli2.zip" SHA256_AWSCLI2_${ARCH})"
  d="$(mktemp -d)"; (cd "$d" && unzip -q "$z" && ./aws/install -i "$T/awscli2" -b "$d/bin" >/dev/null)
  ln -sf "$T/awscli2/v2/current/bin/aws" "$T/bin/aws2"; rm -rf "$d"
fi

if want rclone && [ ! -x "$T/bin/rclone" ]; then
  log "rclone $RCLONE"
  a=amd64; [ "$ARCH" = aarch64 ] && a=arm64
  z="$(fetch "https://github.com/rclone/rclone/releases/download/v$RCLONE/rclone-v$RCLONE-linux-$a.zip" "rclone.zip" SHA256_RCLONE_${ARCH})"
  d="$(mktemp -d)"; (cd "$d" && unzip -q "$z") && cp "$d"/rclone-*/rclone "$T/bin/" && rm -rf "$d"
fi

if want s5cmd && [ ! -x "$T/bin/s5cmd" ]; then
  log "s5cmd $S5CMD"
  a=64bit; [ "$ARCH" = aarch64 ] && a=arm64
  z="$(fetch "https://github.com/peak/s5cmd/releases/download/v$S5CMD/s5cmd_${S5CMD}_Linux-$a.tar.gz" "s5cmd.tgz" SHA256_S5CMD_${ARCH})"
  tar -xzf "$z" -C "$T/bin" s5cmd
fi

if want warp && [ ! -x "$T/bin/warp" ]; then
  log "warp $WARP"
  a=x86_64; [ "$ARCH" = aarch64 ] && a=arm64
  z="$(fetch "https://github.com/minio/warp/releases/download/v$WARP/warp_Linux_$a.tar.gz" "warp.tgz" SHA256_WARP_${ARCH})"
  tar -xzf "$z" -C "$T/bin" warp
fi

if want mc && [ ! -x "$T/bin/mc" ]; then
  # dl.min.io no longer serves mc builds; extract the binary from the pinned image.
  log "mc from $MC_IMAGE"
  if command -v docker >/dev/null && docker info >/dev/null 2>&1; then
    docker image inspect "$MC_IMAGE" >/dev/null 2>&1 || docker pull -q "$MC_IMAGE" >/dev/null
    cid="$(docker create "$MC_IMAGE")"; docker cp "$cid:/usr/bin/mc" "$T/bin/mc"; docker rm "$cid" >/dev/null
  else
    echo "skip mc: docker not available" >&2
  fi
fi

if want go && [ ! -x "$T/bin/s3op-go" ]; then
  log "go adapter (aws-sdk-go-v2 $AWS_SDK_GO_V2_S3, minio-go $MINIO_GO)"
  (cd "$HERE/adapters/go" && GOFLAGS=-mod=mod go build -trimpath -o "$T/bin/s3op-go" .)
fi

if want js && [ ! -x "$T/bin/s3op-js" ]; then
  log "js adapter (aws-sdk-js-v3 $AWS_SDK_JS_S3)"
  (cd "$HERE/adapters/js" && npm ci --no-audit --no-fund --silent)
  printf '#!/bin/sh\nexec node "%s/adapters/js/s3op.mjs" "$@"\n' "$HERE" > "$T/bin/s3op-js"; chmod +x "$T/bin/s3op-js"
fi

if want java && [ ! -x "$T/bin/s3op-java" ]; then
  log "java adapter (aws-sdk-java-v2 $AWS_SDK_JAVA_V2, v1 $AWS_SDK_JAVA_V1)"
  (cd "$HERE/adapters/java" && mvn -q -B package -DskipTests)
  printf '#!/bin/sh\nexec java -jar "%s/adapters/java/target/s3op.jar" "$@"\n' "$HERE" > "$T/bin/s3op-java"; chmod +x "$T/bin/s3op-java"
fi

log "installed in $T/bin:"; ls "$T/bin" >&2
