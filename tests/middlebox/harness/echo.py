#!/usr/bin/env python3
"""Parse-reporting echo backend (HTTP Garden style; research report F9 / checklist C13).

Not an S3 server. It answers every request with a JSON description of how it parsed it, so a test
can see exactly what a middlebox forwarded and how a strict RFC 9112 origin interpreted it:

    {"seq", "conn", "conn_req", "method", "target", "version", "headers": [[name, value], ...],
     "framing": "none|cl|chunked", "body_len", "body_sha256", "body_prefix", "trailers": [...],
     "expect_100_sent": bool}

The parser is strict on purpose. A strict origin never parses a smuggled request by itself, so if
one shows up behind a middlebox, the middlebox created it. It rejects with 400 and closes:
bare LF, whitespace before ':', obs-fold, invalid header names, Content-Length together with
Transfer-Encoding, differing duplicate Content-Length values, non-numeric lengths, a
Transfer-Encoding other than a final "chunked", malformed chunk sizes and HTTP/1.0 with chunking.

Control (same port): GET /__echo__/requests?after=SEQ -> {"last": N, "requests": [...]}
                     GET /__echo__/mark               -> {"last": N}

    python harness/echo.py --listen 127.0.0.1:9900
"""
import argparse
import asyncio
import collections
import hashlib
import itertools
import json
import re
import sys
import urllib.parse

TOKEN = re.compile(rb"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$")
LOG = collections.deque(maxlen=50000)
SEQ = itertools.count(1)
CONNS = itertools.count(1)
MAX_HEAD = 256 * 1024


class Bad(Exception):
    def __init__(self, why, status=400):
        super().__init__(why)
        self.why, self.status = why, status


async def read_line(r):
    line = await r.readuntil(b"\n")
    if not line.endswith(b"\r\n"):
        raise Bad("bare LF line ending")
    return line[:-2]


async def read_head(r):
    first = await read_line(r)
    while first == b"":                      # RFC 9112 2.2: ignore at least one empty line before a request
        first = await read_line(r)
    parts = first.split(b" ")
    if len(parts) != 3 or not parts[2].startswith(b"HTTP/1."):
        raise Bad(f"malformed request line {first[:80]!r}")
    if parts[2] not in (b"HTTP/1.0", b"HTTP/1.1"):
        raise Bad("unsupported version", 505)
    headers, size = [], len(first)
    while True:
        line = await read_line(r)
        size += len(line)
        if size > MAX_HEAD:
            raise Bad("header section too large", 431)
        if line == b"":
            break
        if line[:1] in (b" ", b"\t"):
            raise Bad("obs-fold")
        name, sep, value = line.partition(b":")
        if not sep:
            raise Bad(f"header without colon {line[:60]!r}")
        if not TOKEN.match(name):
            raise Bad(f"invalid header name {name[:60]!r} (whitespace before ':'?)")
        if b"\x00" in value or b"\r" in value:
            raise Bad("NUL or CR in header value")
        headers.append([name.decode("latin1"), value.strip(b" \t").decode("latin1")])
    return parts[0].decode("latin1"), parts[1].decode("latin1"), parts[2].decode("latin1"), headers


def framing(version, headers):
    cls = [v for n, v in headers if n.lower() == "content-length"]
    tes = [v for n, v in headers if n.lower() == "transfer-encoding"]
    if cls and tes:
        raise Bad("Content-Length together with Transfer-Encoding")
    if tes:
        if version == "HTTP/1.0":
            raise Bad("Transfer-Encoding in HTTP/1.0")
        codings = [c.strip().lower() for v in tes for c in v.split(",")]
        if not codings or codings[-1] != "chunked" or codings.count("chunked") != 1 or any(c != "chunked" for c in codings):
            raise Bad(f"unsupported transfer coding {tes}", 501)
        return "chunked", None
    if cls:
        vals = {v.strip() for v in ",".join(cls).split(",")}
        if len(vals) != 1 or not next(iter(vals)).isdigit():
            raise Bad(f"invalid or conflicting Content-Length {cls}")
        return "cl", int(next(iter(vals)))
    return "none", 0


async def read_chunked(r):
    body, trailers = b"", []
    while True:
        line = await read_line(r)
        size_s = line.split(b";", 1)[0]
        if not re.fullmatch(rb"[0-9A-Fa-f]{1,16}", size_s):
            raise Bad(f"malformed chunk size {line[:40]!r}")
        size = int(size_s, 16)
        if size == 0:
            while True:
                t = await read_line(r)
                if t == b"":
                    return body, trailers
                trailers.append(t.decode("latin1"))
        data = await r.readexactly(size)
        if await r.readexactly(2) != b"\r\n":
            raise Bad("chunk data not followed by CRLF")
        body += data


def respond(w, status, obj, close=False):
    data = json.dumps(obj).encode()
    reason = {200: "OK", 400: "Bad Request", 431: "Request Header Fields Too Large", 501: "Not Implemented",
              505: "HTTP Version Not Supported"}.get(status, "X")
    w.write(f"HTTP/1.1 {status} {reason}\r\nContent-Type: application/json\r\nContent-Length: {len(data)}\r\n"
            f"{'Connection: close' if close else 'Connection: keep-alive'}\r\n\r\n".encode() + data)


async def handle(r, w):
    conn = next(CONNS)
    n = 0
    try:
        while True:
            try:
                method, target, version, headers = await read_head(r)
            except asyncio.IncompleteReadError:
                break
            n += 1
            if target.startswith("/__echo__/"):
                q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(target).query))
                after = int(q.get("after", 0))
                last = LOG[-1]["seq"] if LOG else 0
                respond(w, 200, {"last": last, "requests": [x for x in LOG if x["seq"] > after]}
                        if target.startswith("/__echo__/requests") else {"last": last})
                await w.drain()
                continue
            fr, length = framing(version, headers)
            expect = next((v for k, v in headers if k.lower() == "expect"), "").lower() == "100-continue"
            sent100 = False
            if expect and fr != "none" and version == "HTTP/1.1":
                w.write(b"HTTP/1.1 100 Continue\r\n\r\n")
                await w.drain()
                sent100 = True
            trailers = []
            if fr == "chunked":
                body, trailers = await read_chunked(r)
            else:
                body = await r.readexactly(length) if length else b""
            rec = {"seq": next(SEQ), "conn": conn, "conn_req": n, "method": method, "target": target,
                   "version": version, "headers": headers, "framing": fr, "body_len": len(body),
                   "body_sha256": hashlib.sha256(body).hexdigest(), "body_prefix": body[:200].decode("latin1"),
                   "trailers": trailers, "expect_100_sent": sent100}
            LOG.append(rec)
            close = version == "HTTP/1.0" or any(k.lower() == "connection" and "close" in v.lower() for k, v in headers)
            respond(w, 200, rec, close=close)
            await w.drain()
            if close:
                break
    except Bad as e:
        LOG.append({"seq": next(SEQ), "conn": conn, "conn_req": n + 1, "rejected": e.why, "status": e.status})
        try:
            respond(w, e.status, {"error": e.why}, close=True)
            await w.drain()
        except ConnectionError:
            pass
    except (ConnectionError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ValueError):
        pass
    finally:
        w.close()


async def main(a):
    host, _, port = a.listen.rpartition(":")
    srv = await asyncio.start_server(handle, host, int(port), limit=MAX_HEAD)
    print(f"echo backend on {a.listen}", flush=True)
    await srv.serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", default="127.0.0.1:9900")
    try:
        asyncio.run(main(ap.parse_args()))
    except KeyboardInterrupt:
        sys.exit(0)
