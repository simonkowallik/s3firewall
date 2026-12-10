"""Payload / body-framing modes (the lab's t5 part-2 cases P1-P15) as Cases.

Every x-amz-content-sha256 mode real clients use (tests/lab/results/t5-summary.md, part 1), plus
the negative variants. A transport middlebox must pass all of them byte-exact: aws-chunked
framing, chunk signatures, trailers and decoded-length are inside the payload, and HTTP
Transfer-Encoding framing must reach the backend with the same payload.
"""
import random

from . import rawhttp, sigv4
from .cases import Case

random.seed(5)
DATA = bytes(random.getrandbits(8) for _ in range(70000))  # chunks 65,536 + 4,464


def stored_exact(key="p"):
    def chk(resp, s3d, b, ctx):
        if not (200 <= resp.status < 300):
            return False, resp.short()
        r = s3d.get(b, key)
        return r.status == 200 and r.body == DATA, f"{resp.short()}; stored len={len(r.body)} match={r.body == DATA}"
    return chk


def rejected_nothing_stored(key="p"):
    def chk(resp, s3d, b, ctx):
        st = s3d.head(b, key).status
        return (resp.status >= 400 or resp.error is not None) and st == 404, f"{resp.short()}; HEAD={st}"
    return chk


def stored_exact_or_rejected(key="p"):
    """For lies about the decoded length: either reject, or store exactly the real bytes."""
    def chk(resp, s3d, b, ctx):
        r = s3d.get(b, key)
        if resp.status >= 400 or resp.error:
            return r.status == 404, f"{resp.short()}; GET={r.short()}"
        return r.status == 200 and r.body == DATA, f"{resp.short()}; stored len={len(r.body)}"
    return chk


def streaming(mode, **kw):
    def req(s, b, ctx):
        loc = s.at(b, "p")
        data = rawhttp.build_streaming(s.ep, loc.path, DATA, mode, s.creds, host_hdr=loc.host, **kw)
        if loc.target:
            data = data.replace(f"PUT {loc.path} ".encode(), f"PUT {loc.target} ".encode(), 1)
        return data
    return req


def plain(payload_hash=None, headers=(), te=False, cl_and_te=False, http_trailers=()):
    def req(s, b, ctx):
        if te or cl_and_te:
            wire = sigv4.http_chunked(DATA, 16384, trailers=http_trailers)
            hdrs = list(headers) + [("Transfer-Encoding", "chunked")]
            return s.build_at("PUT", b, "p", headers=hdrs, body=DATA, raw_body=wire,
                              payload_hash=payload_hash, content_length=cl_and_te)
        return s.build_at("PUT", b, "p", headers=headers, body=DATA, payload_hash=payload_hash)
    return req


def cases():
    C = []
    add = C.append
    T = {"payload"}
    add(Case("P1-unsigned-payload", plain(sigv4.UNSIGNED), check=stored_exact(), tags=T,
             source="rclone PutObject, CLI v2 WHEN_REQUIRED, JS v3 WHEN_REQUIRED", desc="UNSIGNED-PAYLOAD, CL"))
    add(Case("P2-hex-sha256", plain(), check=stored_exact(), tags=T,
             source="boto3/CLI v1, s3cmd, s5cmd, Go v2", desc="signed hex SHA-256 body"))
    add(Case("P3-unsigned-trailer-crc32", streaming("unsigned-trailer", trailer_alg="crc32"), check=stored_exact(),
             tags=T, source="JS v3 stream body, Java v2 async UploadPart", desc="STREAMING-UNSIGNED-PAYLOAD-TRAILER, CL"))
    add(Case("P3b-unsigned-trailer-te", streaming("unsigned-trailer", trailer_alg="crc32", te_chunked=True),
             check=stored_exact(), tags=T, source="JS v3 (TE: chunked, no CL)", desc="aws-chunked inside TE chunked"))
    add(Case("P4-unsigned-trailer-crc64", streaming("unsigned-trailer", trailer_alg="crc64nvme"), check=stored_exact(),
             tags=T, source="AWS CLI v2 CRT s3 cp", desc="CRC64NVME trailer"))
    add(Case("P5-wrong-trailer", streaming("unsigned-trailer", trailer_alg="crc32", trailer_value="AAAAAA=="),
             check=rejected_nothing_stored(), tags=T, source="negative", desc="wrong CRC32 in trailer"))
    add(Case("P6-signed-chunks", streaming("signed"), check=stored_exact(), tags=T,
             source="minio-go over HTTP, Java v2 WHEN_REQUIRED", desc="STREAMING-AWS4-HMAC-SHA256-PAYLOAD"))
    add(Case("P6b-signed-chunks-te", streaming("signed", te_chunked=True), check=stored_exact(), tags=T,
             source="crafted", desc="signed chunks inside TE chunked"))
    add(Case("P7-bad-chunk0-sig", streaming("signed", corrupt_chunk=0), check=rejected_nothing_stored(), tags=T,
             source="negative", desc="bad signature on chunk 0"))
    add(Case("P7b-bad-final-chunk-sig", streaming("signed", corrupt_chunk=2), check=rejected_nothing_stored(),
             tags=T, source="negative (Ceph accepted it in the lab)", desc="bad signature on final 0-byte chunk"))
    add(Case("P8-signed-trailer", streaming("signed-trailer", trailer_alg="crc32"), check=stored_exact(), tags=T,
             source="Java v2 sync PutObject default, minio-go TrailingHeaders", desc="signed chunks + signed trailer"))
    add(Case("P9a-decoded-len-plus", streaming("unsigned-trailer", trailer_alg="crc32", decoded_len=len(DATA) + 100),
             check=stored_exact_or_rejected(), tags=T, source="negative", desc="x-amz-decoded-content-length +100"))
    add(Case("P9b-decoded-len-minus", streaming("unsigned-trailer", trailer_alg="crc32", decoded_len=len(DATA) - 100),
             check=stored_exact_or_rejected(), tags=T, source="negative", desc="x-amz-decoded-content-length -100"))
    add(Case("P10-wrong-md5", plain(headers=[("Content-MD5", sigv4.md5_b64(b"x"))]), check=rejected_nothing_stored(),
             tags=T, source="negative", desc="wrong Content-MD5"))
    add(Case("P11-wrong-crc32-header", plain(headers=[("x-amz-checksum-crc32", "AAAAAA==")]),
             check=rejected_nothing_stored(), tags=T, source="negative", desc="wrong x-amz-checksum-crc32"))
    add(Case("P12-plain-te-unsigned", plain(sigv4.UNSIGNED, te=True), check=stored_exact_or_rejected(), tags=T,
             source="curl -T -, generic HTTP stacks", desc="TE: chunked without aws-chunked/decoded length"))
    add(Case("P12b-plain-te-hex", plain(te=True), check=stored_exact_or_rejected(), tags=T,
             source="generic HTTP stacks", desc="TE: chunked, hex payload hash"))
    add(Case("P12c-plain-te-http-trailer", plain(sigv4.UNSIGNED, te=True,
                                                 http_trailers=[("X-Mbtest-Trailer", "t1"), ("X-Mbtest-Trailer2", "t 2")]),
             check=stored_exact_or_rejected(), tags=T, source="generic HTTP stacks (RFC 9112 trailer section)",
             desc="TE: chunked with HTTP-level trailer fields; the trailer section must reach the backend unchanged"))
    add(Case("P13-cl-and-te", plain(sigv4.UNSIGNED, cl_and_te=True), check=stored_exact_or_rejected(),
             tags=set(T) | {"ambiguous"}, source="negative (request smuggling shape)",
             desc="Content-Length AND Transfer-Encoding: the middlebox may forward, normalize (RFC 9112 6.3) "
                  "or reject; the via outcome must be a correct one on its own"))
    # report C6: signed streaming at several chunk sizes (8 KiB is the AWS minimum for non-final chunks;
    # odd sizes, a chunk equal to the whole body, a final chunk of one byte)
    for n in (8192, 8193, 65535, len(DATA), len(DATA) - 1, 17):
        add(Case(f"P16-signed-chunk-{n}", streaming("signed", chunk=n), check=stored_exact_or_rejected(), tags=T,
                 source="SigV4 streaming chunk-size ladder (report C6)", desc=f"signed aws-chunked, {n}-byte chunks"))
        add(Case(f"P16t-unsigned-trailer-chunk-{n}", streaming("unsigned-trailer", trailer_alg="crc32", chunk=n),
                 check=stored_exact_or_rejected(), tags=T, source="SDK default checksum mode (report C6/C7/F12)",
                 desc=f"unsigned aws-chunked + crc32 trailer, {n}-byte chunks"))
    add(Case("P15-small-chunks-unsigned", streaming("unsigned-trailer", trailer_alg="crc32", chunk=1000),
             check=stored_exact_or_rejected(), tags=T, source="edge (only versitygw enforces >= 8 KiB)",
             desc="non-final chunks of 1,000 bytes"))
    add(Case("P15b-small-chunks-signed", streaming("signed", chunk=1000), check=stored_exact_or_rejected(), tags=T,
             source="edge", desc="signed, 1,000-byte chunks"))
    return C
