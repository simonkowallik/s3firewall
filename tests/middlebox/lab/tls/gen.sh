#!/usr/bin/env bash
# Lab CA and middlebox server certificate for the TLS client leg (test_tls.py, MB_IMPL=haproxy-tls).
# Writes lab/tls/out/{ca.crt,ca.key,server.crt,server.key} and lab/middlebox/haproxy/tls/server.pem.
# Names: s3.mb.test, *.s3.mb.test (virtual-hosted buckets), localhost, 127.0.0.1. Idempotent.
set -eu
D=$(cd "$(dirname "$0")" && pwd); O="$D/out"; H="$D/../middlebox/haproxy/tls"
mkdir -p "$O" "$H"
if [ ! -s "$O/ca.crt" ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=mbtest lab CA" \
    -keyout "$O/ca.key" -out "$O/ca.crt" -addext "basicConstraints=critical,CA:TRUE" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" 2>/dev/null
fi
if [ ! -s "$O/server.crt" ]; then
  openssl req -newkey rsa:2048 -nodes -subj "/CN=s3.mb.test" -keyout "$O/server.key" -out "$O/server.csr" 2>/dev/null
  printf 'subjectAltName=DNS:s3.mb.test,DNS:*.s3.mb.test,DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n' > "$O/ext.cnf"
  openssl x509 -req -in "$O/server.csr" -CA "$O/ca.crt" -CAkey "$O/ca.key" -CAcreateserial -days 825 \
    -extfile "$O/ext.cnf" -out "$O/server.crt" 2>/dev/null
fi
cat "$O/server.crt" "$O/server.key" > "$H/server.pem"
chmod 644 "$H/server.pem"
echo "CA: $O/ca.crt  haproxy: $H/server.pem"
