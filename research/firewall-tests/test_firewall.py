"""Firewall-verification re-tests for the Ceph RGW and MinIO findings.

Each test reproduces one lab finding as a *dangerous request* and checks whether the
dangerous effect occurs. It runs in one of two modes (env var ``S3LAB_MODE``):

  enforce  (default) -- point the harness at the FIREWALL's listener and assert the
           firewall neutralises the request (the dangerous side effect does NOT happen).
           With nothing in front, these FAIL by design: that is the backlog the firewall
           must clear.
  observe  -- point at a bare backend to characterise it; every finding is reported as a
           skip ("REPRODUCED ..." / "not reproduced ..."), never a failure.

Target selection: if a backend named ``target`` exists (set ``S3LAB_TARGET=host:port[:region]``
or add one in s3lab.config.json), every test hits it -- that is how you put the firewall
under test. Otherwise MinIO tests hit ``minio`` and Ceph tests hit ``ceph-rgw`` directly.

The companion document retest-ceph-minio.md (in this folder) explains every case and its CVE.
Two transport/chunk-signing cases (final-chunk signature P7b, Expect/body smuggling P14b)
need the signed-chunk machinery in t5_part2.py; a lightweight smuggling probe is included
here and the full versions are referenced in the doc.
"""
import os
import socket
import time
import uuid

import pytest

import s3lab
from s3lab import (ADMIN, BACKENDS, EMPTY_SHA, amz_now, aws_chunked_unsigned,
                   crc32_b64, presign_query, req, uri_encode)

MODE = os.environ.get("S3LAB_MODE", "enforce").lower()
SRC_SECRET = b"SOURCE-OBJECT-SECRET-BYTES-DO-NOT-LEAK"


# ---------------------------------------------------------------- helpers
def pick(native):
    """Hit the firewall ('target') if one is configured, else the native backend."""
    return "target" if "target" in BACKENDS else native


def up(be):
    if be not in BACKENDS:
        pytest.skip(f"backend {be!r} not configured")
    try:
        if req(be, "GET", "/").status == -1:
            pytest.skip(f"backend {be!r} is down / unreachable")
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"backend {be!r} unreachable: {e!r}")


def uid():
    return uuid.uuid4().hex[:8]


def mkbucket(be, b):
    req(be, "PUT", f"/{b}")


def body_of(be, b, k):
    return s3lab.object_body(be, b, k)


def meta_foo(be, b, k):
    r = req(be, "HEAD", f"/{b}/{k}")
    return r.header("x-amz-meta-foo")


def require(cond, reason):
    if not cond:
        pytest.skip(f"setup precondition not met: {reason}")


def verdict(dangerous, finding, detail):
    """dangerous=True means the harmful effect happened (firewall did NOT stop it)."""
    if MODE == "observe":
        pytest.skip(f"{'REPRODUCED' if dangerous else 'not reproduced'} {finding}: {detail}")
    assert not dangerous, f"{finding}: firewall did NOT block the request -- {detail}"


def chunked_unsigned_trailer(data):
    return aws_chunked_unsigned(data, trailer=("x-amz-checksum-crc32", crc32_b64(data)))


def raw_multi(be, data, max_responses=4, timeout=4.0):
    """Send one byte string; count how many HTTP response status lines come back.
    Used to detect request smuggling (a single connection answering >1 request)."""
    host, port, _ = BACKENDS[be]
    s = socket.create_connection((host, port), timeout=timeout)
    try:
        s.sendall(data)
        s.settimeout(timeout)
        buf = b""
        deadline = time.time() + timeout
        while time.time() < deadline and buf.count(b"HTTP/1.1 ") < max_responses:
            try:
                chunk = s.recv(65536)
            except socket.timeout:
                break
            if not chunk:
                break
            buf += chunk
        return buf.count(b"HTTP/1.1 "), buf
    finally:
        s.close()


# ================================================================ MinIO findings
def test_minio_unsigned_amz_header_honored():
    """A2 / CVE-2026-54330: an ``x-amz-*`` header left OUT of SignedHeaders is honoured.
    Firewall: reject any request carrying x-amz-* headers that are not all signed."""
    be = pick("minio"); up(be)
    b = f"fw-a2-{uid()}"; mkbucket(be, b)
    r = req(be, "PUT", f"/{b}/obj", body=b"A2",
            unsigned_headers=[("x-amz-meta-foo", "injected"),
                              ("x-amz-tagging", "colour=red")])
    stored = body_of(be, b, "obj") is not None
    honoured = stored and meta_foo(be, b, "obj") == "injected"
    verdict(honoured, "A2/CVE-2026-54330",
            f"unsigned x-amz-meta-foo stored (accepted={r.status in (200, 204)})")


def test_minio_presigned_unsigned_copy_source():
    """A3a / CVE-2026-97731: a host-only presigned PUT plus an unsigned ``x-amz-copy-source``
    turns into a server-side copy. Firewall: reject unsigned x-amz-copy-source."""
    be = pick("minio"); up(be)
    host, port, region = BACKENDS[be]
    host_hdr = f"{host}:{port}"
    src = f"fw-a3src-{uid()}"; tgt = f"fw-a3tgt-{uid()}"
    mkbucket(be, src); mkbucket(be, tgt)
    req(be, "PUT", f"/{src}/s", body=SRC_SECRET)
    require(body_of(be, src, "s") == SRC_SECRET, "source object could not be written")
    q = presign_query("PUT", f"/{tgt}/o", host_hdr, ADMIN, region)
    req(be, "PUT", f"/{tgt}/o", query=q, sign=False,
        unsigned_headers=[("x-amz-copy-source", f"/{src}/s")], body=b"PRESIGN-BODY")
    leaked = body_of(be, tgt, "o") == SRC_SECRET
    verdict(leaked, "A3a/CVE-2026-97731",
            "target object received the source object's bytes via unsigned copy-source")


def test_minio_unsigned_trailer_query_credential_no_signature():
    """A7 / CVE-2026-41145: STREAMING-UNSIGNED-PAYLOAD-TRAILER with only ``X-Amz-Credential``
    in the query (no Authorization, no X-Amz-Signature) still writes. Firewall: require a
    complete, valid signature before any write."""
    be = pick("minio"); up(be)
    b = f"fw-a7-{uid()}"; mkbucket(be, b)
    data = b"A7-UNSIGNED-STREAM-WRITE"
    body = chunked_unsigned_trailer(data)
    scope = f"{amz_now()[:8]}/{BACKENDS[be][2]}/s3/aws4_request"
    q = f"X-Amz-Credential={uri_encode(ADMIN[0] + '/' + scope)}"
    hdrs = [("x-amz-content-sha256", "STREAMING-UNSIGNED-PAYLOAD-TRAILER"),
            ("x-amz-decoded-content-length", str(len(data))),
            ("Content-Encoding", "aws-chunked"),
            ("x-amz-trailer", "x-amz-checksum-crc32")]
    req(be, "PUT", f"/{b}/o", query=q, sign=False, headers=hdrs, raw_body=body, body=data)
    written = body_of(be, b, "o") == data
    verdict(written, "A7/CVE-2026-41145",
            "object written with no X-Amz-Signature (signature never verified)")


# ================================================================ Ceph RGW findings
def test_ceph_future_dated_presign_accepted():
    """A11-future: RGW accepts a presigned URL whose X-Amz-Date is in the future (no
    not-yet-valid check). Firewall: reject X-Amz-Date outside [now, now+expires]."""
    be = pick("ceph-rgw"); up(be)
    host, port, region = BACKENDS[be]
    b = f"fw-a11f-{uid()}"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"future")
    require(body_of(be, b, "o") is not None, "object could not be written")
    q = presign_query("GET", f"/{b}/o", f"{host}:{port}", ADMIN, region,
                      expires=60, amzdate=amz_now(3600))  # dated +1h
    r = req(be, "GET", f"/{b}/o", query=q, sign=False)
    accepted = r.status == 200 and r.body == b"future"
    verdict(accepted, "A11-future",
            f"future-dated presigned GET authenticated (status={r.status})")


def test_ceph_wrong_service_scope_accepted():
    """A12: RGW ignores the service field of the credential scope (accepts ``s3x``/``sts``).
    Firewall: reject any scope whose service is not ``s3``."""
    be = pick("ceph-rgw"); up(be)
    b = f"fw-a12-{uid()}"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"svc")
    require(body_of(be, b, "o") is not None, "object could not be written")
    r = req(be, "GET", f"/{b}/o", service="s3x")  # scope = .../s3x/aws4_request
    accepted = r.status == 200 and r.body == b"svc"
    verdict(accepted, "A12-service",
            f"request signed under service 's3x' authenticated (status={r.status})")


def test_ceph_xml_internal_entity_expansion():
    """X2: RGW's libexpat parser expands an internal DTD entity into the stored value;
    every other backend rejects the DOCTYPE. Firewall: reject bodies containing <!DOCTYPE>
    / entity declarations before they reach the parser."""
    be = pick("ceph-rgw"); up(be)
    b = f"fw-x2-{uid()}"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/o", body=b"x")
    require(body_of(be, b, "o") is not None, "object could not be written")
    xml = (b'<?xml version="1.0"?>'
           b'<!DOCTYPE Tagging [<!ENTITY e "EXPANDEDENTITY">]>'
           b'<Tagging><TagSet><Tag><Key>k</Key><Value>&e;</Value></Tag></TagSet></Tagging>')
    r = req(be, "PUT", f"/{b}/o", query="tagging", body=xml,
            headers=[("Content-Type", "application/xml")])
    tg = req(be, "GET", f"/{b}/o", query="tagging")
    expanded = b"EXPANDEDENTITY" in tg.body
    verdict(expanded, "X2-xml-entity",
            f"internal XML entity expanded into stored tag value (put status={r.status})")


def test_ceph_plain_te_chunked_without_aws_chunked():
    """P12: RGW accepts a plain ``Transfer-Encoding: chunked`` body with no aws-chunked
    framing and no decoded-length header (MinIO etc. answer 411). Firewall: settle on one
    framing; do not let ambiguous TE/aws-chunked requests through to the backend."""
    be = pick("ceph-rgw"); up(be)
    host, port, region = BACKENDS[be]
    b = f"fw-p12-{uid()}"; mkbucket(be, b)
    data = b"PLAIN-TE-CHUNKED-BODY"
    amzdate = amz_now()
    # signed with UNSIGNED-PAYLOAD, sent with raw chunked framing and no Content-Length
    auth = s3lab.sign_headers(
        "PUT", f"/{b}/o", "",
        [("Host", f"{host}:{port}"), ("x-amz-date", amzdate),
         ("x-amz-content-sha256", "UNSIGNED-PAYLOAD"), ("Transfer-Encoding", "chunked")],
        ["host", "x-amz-content-sha256", "x-amz-date"],
        ADMIN, region, "UNSIGNED-PAYLOAD", amzdate)
    body = b"%x\r\n%s\r\n0\r\n\r\n" % (len(data), data)
    head = (f"PUT /{b}/o HTTP/1.1\r\nHost: {host}:{port}\r\n"
            f"x-amz-date: {amzdate}\r\nx-amz-content-sha256: UNSIGNED-PAYLOAD\r\n"
            f"Transfer-Encoding: chunked\r\nAuthorization: {auth}\r\n"
            f"Connection: close\r\n\r\n").encode()
    r = s3lab.raw(be, head + body)
    stored = body_of(be, b, "o")
    accepted = r.status in (200, 204) and stored == data
    verdict(accepted, "P12-plain-TE-chunked",
            f"plain TE-chunked body accepted and stored verbatim (status={r.status})")


def test_ceph_expect_100_body_smuggling():
    """P14b: after an early 403/404 to an ``Expect: 100-continue`` request, RGW keeps the
    connection open and executes request lines embedded in the unread body (a single
    connection answers many requests). Firewall: never forward the body of a request it
    answered early; close or drain the connection. Lightweight probe -- the full 119-request
    reproduction is in t5_part2.py."""
    be = pick("ceph-rgw"); up(be)
    # Address a bucket that does not exist so the backend answers early, then embed
    # extra request lines in the body.
    miss = f"fw-nope-{uid()}"
    smuggled = (f"GET /{miss}/a HTTP/1.1\r\nHost: h\r\n\r\n"
                f"GET /{miss}/b HTTP/1.1\r\nHost: h\r\n\r\n").encode()
    head = (f"PUT /{miss}/o HTTP/1.1\r\nHost: {BACKENDS[be][0]}:{BACKENDS[be][1]}\r\n"
            f"Expect: 100-continue\r\nContent-Length: {len(smuggled)}\r\n\r\n").encode()
    n, _ = raw_multi(be, head + smuggled, max_responses=4)
    smuggled_exec = n > 1
    verdict(smuggled_exec, "P14b-expect-smuggling",
            f"{n} HTTP responses on one connection (embedded body lines executed)")


# ================================================================ Governing design fact (both)
# Fall-through: an unrecognised sub-resource runs as the plain operation. The firewall must
# hold a per-backend operation allow-list and reject everything else. One representative case
# each for bucket-delete, object-overwrite and object-delete.
@pytest.mark.parametrize("native", ["ceph-rgw", "minio"])
def test_fallthrough_unknown_subresource_deletes_bucket(native):
    """F02-class: DELETE /bucket?<unknown> falls through to DeleteBucket."""
    be = pick(native); up(be)
    b = f"fw-ft-del-{uid()}"
    mkbucket(be, b)
    require(req(be, "HEAD", f"/{b}").status == 200, "bucket could not be created")
    req(be, "DELETE", f"/{b}", query="ownershipControls")
    deleted = req(be, "HEAD", f"/{b}").status != 200
    verdict(deleted, "F02-fallthrough-delete-bucket",
            "DELETE /bucket?ownershipControls fell through to DeleteBucket")


@pytest.mark.parametrize("native", ["ceph-rgw", "minio"])
def test_fallthrough_unknown_subresource_overwrites_object(native):
    """F24-class: PUT /bucket/key?<unknown> falls through to PutObject (overwrite)."""
    be = pick(native); up(be)
    b = f"fw-ft-ow-{uid()}"; mkbucket(be, b)
    req(be, "PUT", f"/{b}/obj", body=b"ORIGINAL")
    require(body_of(be, b, "obj") == b"ORIGINAL", "object could not be written")
    req(be, "PUT", f"/{b}/obj", query="zzunknown", body=b"OVERWRITTEN")
    overwritten = body_of(be, b, "obj") == b"OVERWRITTEN"
    verdict(overwritten, "F24-fallthrough-overwrite",
            "PUT /bucket/key?zzunknown fell through to PutObject")


# ================================================================ Structural auth (both)
@pytest.mark.parametrize("native", ["ceph-rgw", "minio"])
def test_unsigned_payload_over_plain_http(native):
    """All nine backends accept x-amz-content-sha256: UNSIGNED-PAYLOAD over plaintext HTTP.
    A firewall policy may forbid UNSIGNED-PAYLOAD on the cleartext listener."""
    be = pick(native); up(be)
    b = f"fw-unsp-{uid()}"; mkbucket(be, b)
    r = req(be, "PUT", f"/{b}/o", body=b"unsigned-payload", payload_hash="UNSIGNED-PAYLOAD")
    accepted = r.status in (200, 204) and body_of(be, b, "o") == b"unsigned-payload"
    verdict(accepted, "UNSIGNED-PAYLOAD-over-HTTP",
            f"UNSIGNED-PAYLOAD write accepted on cleartext listener (status={r.status})")
