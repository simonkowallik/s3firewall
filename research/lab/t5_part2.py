"""T5 part 2: backend acceptance of payload modes (P1-P18) on all backends, using the raw harness.
usage: t5_part2.py [backend ...]  -> appends to results/t5.jsonl (area t5, part 2)."""
import sys, os, re, time, socket, select, hashlib, hmac, base64, random, string, zlib, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s3lab import *

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "t5.jsonl")
ONLY = sys.argv[1:] or list(BACKENDS)
RUN = "".join(random.choice(string.ascii_lowercase) for _ in range(4))
random.seed(5)
DATA = bytes(random.getrandbits(8) for _ in range(70000))  # chunks 65536 + 4464

# ---------------- CRC64-NVME ----------------
_POLY64 = 0x9A6C9329AC4BC9B5
_T64 = []
for i in range(256):
    c = i
    for _ in range(8):
        c = (c >> 1) ^ _POLY64 if c & 1 else c >> 1
    _T64.append(c)


def crc64nvme(data):
    crc = 0xFFFFFFFFFFFFFFFF
    for b in data:
        crc = _T64[(crc ^ b) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFFFFFFFFFF


assert crc64nvme(b"123456789") == 0xAE8B14860A799888


def crc64_b64(data):
    return base64.b64encode(crc64nvme(data).to_bytes(8, "big")).decode()


def b64md5(d):
    return base64.b64encode(hashlib.md5(d).digest()).decode()


# ---------------- streaming upload builder ----------------
def streaming_put(be, path, data, mode, chunk=65536, trailer_alg=None, trailer_value=None, corrupt_chunk=None,
                  decoded_len=None, extra_headers=(), te_chunked=False, creds=ADMIN):
    """mode: 'unsigned-trailer' | 'signed' | 'signed-trailer'. Returns (Resp, info)."""
    host, port, region = BACKENDS[be]
    amzdate = amz_now()
    sha = {"unsigned-trailer": "STREAMING-UNSIGNED-PAYLOAD-TRAILER", "signed": "STREAMING-AWS4-HMAC-SHA256-PAYLOAD",
           "signed-trailer": "STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER"}[mode]
    tname = f"x-amz-checksum-{trailer_alg}" if trailer_alg else None
    if trailer_alg and trailer_value is None:
        trailer_value = crc32_b64(data) if trailer_alg == "crc32" else crc64_b64(data)
    hdrs = [("Host", f"{host}:{port}"), ("x-amz-date", amzdate), ("x-amz-content-sha256", sha),
            ("Content-Encoding", "aws-chunked"),
            ("x-amz-decoded-content-length", str(decoded_len if decoded_len is not None else len(data)))]
    if tname:
        hdrs += [("x-amz-trailer", tname), ("x-amz-sdk-checksum-algorithm", trailer_alg.upper())]
    hdrs += list(extra_headers)
    scope = f"{amzdate[:8]}/{region}/s3/aws4_request"
    key = signing_key(creds[1], amzdate[:8], region)
    pieces = [data[i:i + chunk] for i in range(0, len(data), chunk)] + [b""]
    # body needs to be built before Content-Length known; signature does not cover Content-Length here
    signed = [n.lower() for n, _ in hdrs if n.lower() in ("host", "content-encoding") or n.lower().startswith("x-amz-")]
    auth = sign_headers("PUT", path, "", hdrs, signed, creds, region, sha, amzdate)
    seed = auth.rsplit("Signature=", 1)[1]
    body = b""
    prev = seed
    for idx, c in enumerate(pieces):
        if mode == "unsigned-trailer":
            body += f"{len(c):x}\r\n".encode() + c + (b"\r\n" if c else b"")
            continue
        sts = "\n".join(["AWS4-HMAC-SHA256-PAYLOAD", amzdate, scope, prev, EMPTY_SHA, hashlib.sha256(c).hexdigest()])
        sig = hmac.new(key, sts.encode(), hashlib.sha256).hexdigest()
        prev = sig
        wire_sig = sig
        if corrupt_chunk == idx:
            wire_sig = ("0" if sig[0] != "0" else "1") + sig[1:]
        body += f"{len(c):x};chunk-signature={wire_sig}\r\n".encode() + c + (b"\r\n" if c else b"")
    if mode == "signed":
        body += b"\r\n"
    elif mode == "unsigned-trailer":
        body += (f"{tname}:{trailer_value}\r\n".encode() if tname else b"") + b"\r\n"
    else:  # signed-trailer
        tl = f"{tname}:{trailer_value}\n"
        sts = "\n".join(["AWS4-HMAC-SHA256-TRAILER", amzdate, scope, prev, hashlib.sha256(tl.encode()).hexdigest()])
        tsig = hmac.new(key, sts.encode(), hashlib.sha256).hexdigest()
        body += f"{tname}:{trailer_value}\r\nx-amz-trailer-signature:{tsig}\r\n\r\n".encode()
    if te_chunked:
        wire = b""
        for i in range(0, len(body), 32768):
            part = body[i:i + 32768]
            wire += f"{len(part):x}\r\n".encode() + part + b"\r\n"
        wire += b"0\r\n\r\n"
        hdrs.append(("Transfer-Encoding", "chunked"))
    else:
        wire = body
        hdrs.append(("Content-Length", str(len(body))))
    hdrs.append(("Authorization", auth))
    head = f"PUT {path} HTTP/1.1\r\n" + "".join(f"{n}: {v}\r\n" for n, v in hdrs) + "Connection: close\r\n\r\n"
    return raw(be, head.encode() + wire), {"encoded_len": len(body)}


def http_chunk(body, size=16384):
    w = b""
    for i in range(0, len(body), size):
        p = body[i:i + size]
        w += f"{len(p):x}\r\n".encode() + p + b"\r\n"
    return w + b"0\r\n\r\n"


def readback(be, b, k, expect):
    r = req(be, "GET", f"/{b}/{k}", headers=[("x-amz-checksum-mode", "ENABLED")])
    info = {"get_status": r.status}
    if r.status == 200:
        info.update(stored_len=len(r.body), match=r.body == expect,
                    get_content_encoding=r.header("Content-Encoding"),
                    get_checksums={n: v for n, v in r.headers if n.lower().startswith("x-amz-checksum")})
        if not info["match"]:
            info["stored_prefix"] = r.body[:60].decode("latin1")
    return info


# ---------------- Expect: 100-continue ----------------
def expect_probe(be, path, creds, body_len=5000, wait=3.0):
    host, port, region = BACKENDS[be]
    amzdate = amz_now()
    filler = b"GET /t5-desync-probe HTTP/1.1\r\nHost: x\r\n\r\n"
    body = (filler * (body_len // len(filler) + 1))[:body_len]
    sha = hashlib.sha256(body).hexdigest()
    hdrs = [("Host", f"{host}:{port}"), ("x-amz-date", amzdate), ("x-amz-content-sha256", sha),
            ("Content-Length", str(len(body))), ("Expect", "100-continue")]
    auth = sign_headers("PUT", path, "", hdrs, ["host", "x-amz-date", "x-amz-content-sha256"], creds, region, sha, amzdate)
    hdrs.append(("Authorization", auth))
    head = f"PUT {path} HTTP/1.1\r\n" + "".join(f"{n}: {v}\r\n" for n, v in hdrs) + "\r\n"
    s = socket.create_connection((host, port), timeout=10)
    s.sendall(head.encode())
    res = {}
    t0 = time.time()
    first = b""
    while time.time() - t0 < wait:
        r, _, _ = select.select([s], [], [], 0.2)
        if r:
            d = s.recv(65536)
            if not d:
                res["closed_before_body"] = True
                break
            first += d
            if b"\r\n\r\n" in first:
                break
    res["t_first"] = round(time.time() - t0, 2)
    res["first_status"] = first.split(b"\r\n", 1)[0].decode("latin1") if first else "silence"
    # read rest of an early final response
    after = b""
    closed = res.get("closed_before_body", False)
    if first and b" 100 " not in first.split(b"\r\n", 1)[0]:
        t1 = time.time()
        while time.time() - t1 < 2:
            r, _, _ = select.select([s], [], [], 0.2)
            if r:
                d = s.recv(65536)
                if not d:
                    closed = True
                    break
                after += d
        res["closed_after_early_final"] = closed
    # now send the body anyway (as a client that ignores the early answer, or after 100)
    try:
        s.sendall(body)
        rest = b""
        t2 = time.time()
        while time.time() - t2 < 3:
            r, _, _ = select.select([s], [], [], 0.2)
            if r:
                d = s.recv(65536)
                if not d:
                    break
                rest += d
        allresp = first + after + rest
        res["statuses"] = [m.decode() for m in re.findall(rb"HTTP/1\.[01] \d{3}[^\r\n]*", allresp)]
    except OSError as e:
        res["send_body_error"] = repr(e)
        res["statuses"] = [m.decode() for m in re.findall(rb"HTTP/1\.[01] \d{3}[^\r\n]*", first + after)]
    s.close()
    return res


def xml_val(body, tag):
    m = re.search(rf"<{tag}>([^<]*)</{tag}>".encode(), body)
    return m.group(1).decode() if m else None


def mpu(be, b, k, parts):
    r = req(be, "POST", f"/{b}/{k}", "uploads")
    uid = xml_val(r.body, "UploadId")
    if not uid:
        return None, [], r
    etags = []
    for i, p in enumerate(parts, 1):
        q = f"partNumber={i}&uploadId={urllib.parse.quote(uid, safe='')}"
        rr = req(be, "PUT", f"/{b}/{k}", q, body=p)
        etags.append(rr.header("ETag"))
    return uid, etags, r


def complete_xml(etags):
    return ("<CompleteMultipartUpload>" + "".join(f"<Part><PartNumber>{i}</PartNumber><ETag>{e}</ETag></Part>"
                                                  for i, e in enumerate(etags, 1)) + "</CompleteMultipartUpload>").encode()


def complete_raw(be, b, k, uid, xml):
    """Send CompleteMultipartUpload and capture the raw response bytes (to see whitespace padding)."""
    host, port, region = BACKENDS[be]
    q = f"uploadId={urllib.parse.quote(uid, safe='')}"
    amzdate = amz_now()
    sha = hashlib.sha256(xml).hexdigest()
    hdrs = [("Host", f"{host}:{port}"), ("x-amz-date", amzdate), ("x-amz-content-sha256", sha), ("Content-Length", str(len(xml)))]
    auth = sign_headers("POST", f"/{b}/{k}", q, hdrs, ["host", "x-amz-date", "x-amz-content-sha256"], ADMIN, region, sha, amzdate)
    hdrs.append(("Authorization", auth))
    head = f"POST /{b}/{k}?{q} HTTP/1.1\r\n" + "".join(f"{n}: {v}\r\n" for n, v in hdrs) + "Connection: close\r\n\r\n"
    s = socket.create_connection((host, port), timeout=30)
    s.sendall(head.encode() + xml)
    data = b""
    while True:
        try:
            d = s.recv(65536)
        except socket.timeout:
            break
        if not d:
            break
        data += d
    s.close()
    hd, _, body = data.partition(b"\r\n\r\n")
    lines = hd.decode("latin1").split("\r\n")
    hl = {l.split(":", 1)[0].lower(): l.split(":", 1)[1].strip() for l in lines[1:] if ":" in l}
    if "chunked" in hl.get("transfer-encoding", ""):
        dec, rest = b"", body
        while rest:
            sz, _, rest = rest.partition(b"\r\n")
            n = int(sz.split(b";")[0] or b"0", 16)
            if n == 0:
                break
            dec += rest[:n]
            rest = rest[n + 2:]
        body = dec
    return {"status": lines[0], "te": hl.get("transfer-encoding"), "cl": hl.get("content-length"),
            "leading_ws": len(body) - len(body.lstrip()), "body_root": (lambda m: m.group(1).decode() if m else "")(re.search(rb"<([A-Za-z]\w*)", re.sub(rb"^\s*<\?xml[^>]*\?>", b"", body.lstrip()))), "code": xml_val(body, "Code"), "body_head": body.lstrip()[:160].decode("latin1")}


# ---------------- test cases ----------------
def run_backend(be):
    b = f"t5-p-{be.replace('-', '')}-{RUN}"[:63]
    r = req(be, "PUT", f"/{b}")
    if r.status not in (200, 409):
        print(be, "cannot create bucket", r.short())
        return
    res = []

    def rec(test, resp, key=None, expect=DATA, **extra):
        e = {"area": "t5", "part": 2, "backend": be, "test": test, "status": resp.status if resp else None,
             "code": resp.code() if resp else None}
        if resp is not None and resp.status not in (200, 204, 206) and resp.body:
            e["msg"] = (xml_val(resp.body, "Message") or resp.body[:150].decode("latin1"))[:150]
        if key:
            e.update(readback(be, b, key, expect))
        e.update(extra)
        record(OUT, e)
        res.append(e)
        print(be, test, e.get("status"), e.get("code") or "", {k: v for k, v in e.items() if k in ("stored_len", "match", "get_content_encoding", "get_checksums")}, {k: v for k, v in extra.items()}, flush=True)

    # P1 / P2
    rec("P1-unsigned-payload", req(be, "PUT", f"/{b}/p1", body=DATA, payload_hash="UNSIGNED-PAYLOAD"), "p1")
    rec("P2-signed-sha256", req(be, "PUT", f"/{b}/p2", body=DATA), "p2")
    # P3/P4/P5 unsigned trailer
    rec("P3-unsigned-trailer-crc32", streaming_put(be, f"/{b}/p3", DATA, "unsigned-trailer", trailer_alg="crc32")[0], "p3")
    rec("P4-unsigned-trailer-crc64nvme", streaming_put(be, f"/{b}/p4", DATA, "unsigned-trailer", trailer_alg="crc64nvme")[0], "p4")
    rec("P5-unsigned-trailer-wrong-crc32", streaming_put(be, f"/{b}/p5", DATA, "unsigned-trailer", trailer_alg="crc32",
                                                          trailer_value=crc32_b64(b"other"))[0], "p5")
    rec("P3b-unsigned-trailer-crc32-TE-chunked-noCL", streaming_put(be, f"/{b}/p3b", DATA, "unsigned-trailer", trailer_alg="crc32", te_chunked=True)[0], "p3b")
    # P6/P7/P8 signed chunks
    rec("P6-signed-chunks", streaming_put(be, f"/{b}/p6", DATA, "signed")[0], "p6")
    rec("P7-signed-chunks-bad-sig-chunk0", streaming_put(be, f"/{b}/p7", DATA, "signed", corrupt_chunk=0)[0], "p7")
    rec("P7b-signed-chunks-bad-sig-final-chunk", streaming_put(be, f"/{b}/p7b", DATA, "signed", corrupt_chunk=2)[0], "p7b")
    rec("P8-signed-chunks-trailer-crc32", streaming_put(be, f"/{b}/p8", DATA, "signed-trailer", trailer_alg="crc32")[0], "p8")
    rec("P8b-signed-trailer-wrong-crc32", streaming_put(be, f"/{b}/p8b", DATA, "signed-trailer", trailer_alg="crc32",
                                                        trailer_value=crc32_b64(b"other"))[0], "p8b")
    rec("P6b-signed-chunks-TE-chunked-noCL", streaming_put(be, f"/{b}/p6b", DATA, "signed", te_chunked=True)[0], "p6b")
    # P9 decoded length mismatch
    rec("P9a-decoded-len-larger(+100)", streaming_put(be, f"/{b}/p9a", DATA, "unsigned-trailer", trailer_alg="crc32", decoded_len=len(DATA) + 100)[0], "p9a")
    rec("P9b-decoded-len-smaller(-100)", streaming_put(be, f"/{b}/p9b", DATA, "unsigned-trailer", trailer_alg="crc32", decoded_len=len(DATA) - 100)[0], "p9b")
    rec("P9c-signed-decoded-len-smaller(-100)", streaming_put(be, f"/{b}/p9c", DATA, "signed", decoded_len=len(DATA) - 100)[0], "p9c")
    # P10/P11
    rec("P10-content-md5-wrong", req(be, "PUT", f"/{b}/p10", body=DATA, headers=[("Content-MD5", b64md5(b"other"))]), "p10")
    rec("P10b-content-md5-right", req(be, "PUT", f"/{b}/p10b", body=DATA, headers=[("Content-MD5", b64md5(DATA))]), "p10b")
    rec("P11-checksum-crc32-header-wrong", req(be, "PUT", f"/{b}/p11", body=DATA, payload_hash="UNSIGNED-PAYLOAD",
                                               headers=[("x-amz-checksum-crc32", crc32_b64(b"other")), ("x-amz-sdk-checksum-algorithm", "CRC32")]), "p11")
    rec("P11b-checksum-crc32-header-right", req(be, "PUT", f"/{b}/p11b", body=DATA, payload_hash="UNSIGNED-PAYLOAD",
                                                headers=[("x-amz-checksum-crc32", crc32_b64(DATA)), ("x-amz-sdk-checksum-algorithm", "CRC32")]), "p11b")
    # P12 plain HTTP chunked, no aws-chunked, no decoded length
    rec("P12-TE-chunked-plain-unsigned", req(be, "PUT", f"/{b}/p12", payload_hash="UNSIGNED-PAYLOAD", content_length=False,
                                             raw_body=http_chunk(DATA), unsigned_headers=[("Transfer-Encoding", "chunked")]), "p12")
    rec("P12b-TE-chunked-plain-signed-sha", req(be, "PUT", f"/{b}/p12b", payload_hash=hashlib.sha256(DATA).hexdigest(), content_length=False,
                                                raw_body=http_chunk(DATA), unsigned_headers=[("Transfer-Encoding", "chunked")]), "p12b")
    # P13 CL + TE (CL = decoded length, which is shorter than the chunked encoding)
    rec("P13-CL-and-TE", req(be, "PUT", f"/{b}/p13", payload_hash="UNSIGNED-PAYLOAD", content_length=False, raw_body=http_chunk(DATA),
                             unsigned_headers=[("Content-Length", str(len(DATA))), ("Transfer-Encoding", "chunked")]), "p13")
    # P14 Expect: 100-continue
    for name, path, creds in [("valid", f"/{b}/p14", ADMIN), ("bad-signature", f"/{b}/p14x", (ADMIN[0], "wrongsecret")),
                              ("no-bucket", f"/t5-nonexistent-{RUN}/p14", ADMIN)]:
        e = {"area": "t5", "part": 2, "backend": be, "test": f"P14-expect-100-{name}"}
        e.update(expect_probe(be, path, creds))
        record(OUT, e)
        print(be, e["test"], {k: v for k, v in e.items() if k not in ("area", "part", "backend", "test")}, flush=True)
    # P15 small non-final chunks
    rec("P15a-unsigned-trailer-1000B-chunks", streaming_put(be, f"/{b}/p15a", DATA, "unsigned-trailer", chunk=1000, trailer_alg="crc32")[0], "p15a")
    rec("P15b-signed-1000B-chunks", streaming_put(be, f"/{b}/p15b", DATA, "signed", chunk=1000)[0], "p15b")
    # P16 multi-range
    obj = bytes(range(48, 58)) * 10
    req(be, "PUT", f"/{b}/p16", body=obj)
    r = req(be, "GET", f"/{b}/p16", headers=[("Range", "bytes=0-1,4-5")], signed=["host", "x-amz-date", "x-amz-content-sha256", "range"])
    rec("P16-multi-range", r, None, ctype=r.header("Content-Type"), content_range=r.header("Content-Range"),
        resp_len=len(r.body), body_head=r.body[:80].decode("latin1"))
    # P17 partNumber GET
    p1 = os.urandom(5 * 1024 * 1024)
    p2 = os.urandom(1024)
    uid, etags, cr = mpu(be, b, "p17", [p1, p2])
    if uid:
        c = req(be, "POST", f"/{b}/p17", f"uploadId={urllib.parse.quote(uid, safe='')}", body=complete_xml(etags))
        for pn, exp in ((1, p1), (2, p2)):
            r = req(be, "GET", f"/{b}/p17", f"partNumber={pn}")
            rec(f"P17-get-partNumber={pn}", r, None, complete=c.status, resp_len=len(r.body), match=r.body == exp,
                parts_count=r.header("x-amz-mp-parts-count"), content_range=r.header("Content-Range"))
        r = req(be, "GET", f"/{b}/p2", "partNumber=1")
        rec("P17b-get-partNumber=1-on-singlepart", r, None, resp_len=len(r.body), match=r.body == DATA,
            parts_count=r.header("x-amz-mp-parts-count"))
    else:
        rec("P17-get-partNumber", cr, None, note="create MPU failed")
    # P18 complete with wrong ETag, and valid complete (whitespace?)
    uid, etags, cr = mpu(be, b, "p18", [p1, p2])
    if uid:
        bad = complete_raw(be, b, "p18", uid, complete_xml(['"00000000000000000000000000000000"', etags[1]]))
        e = {"area": "t5", "part": 2, "backend": be, "test": "P18-complete-wrong-etag", **bad}
        record(OUT, e); print(be, e["test"], bad, flush=True)
        good = complete_raw(be, b, "p18", uid, complete_xml(etags))
        e = {"area": "t5", "part": 2, "backend": be, "test": "P18b-complete-valid", **good}
        e.update(readback(be, b, "p18", p1 + p2))
        record(OUT, e); print(be, e["test"], good, e.get("match"), flush=True)
    # cleanup objects (keep it tidy, bucket left)
    lr = req(be, "GET", f"/{b}", "list-type=2")
    for k in re.findall(rb"<Key>([^<]+)</Key>", lr.body):
        req(be, "DELETE", f"/{b}/{k.decode()}")
    req(be, "DELETE", f"/{b}")


if __name__ == "__main__":
    for be in ONLY:
        try:
            run_backend(be)
        except Exception as ex:
            import traceback; traceback.print_exc()
            record(OUT, {"area": "t5", "part": 2, "backend": be, "test": "harness-error", "err": repr(ex)})
