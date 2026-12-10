"""Byte-exact HTTP/1.1 client for S3 testing.

Requests are built once as bytes (so the identical bytes can be sent direct and through the
middlebox, and compared against what the backend-side tap recorded) and sent over a raw socket,
optionally TLS. The response reader is a small HTTP/1.1 parser that keeps interim 1xx responses,
handles HEAD/204/304, chunked and close-delimited bodies, and can read several pipelined
responses from one connection.
"""
import hashlib
import socket
import ssl
import time

from . import sigv4


class Endpoint:
    """One S3 listener: host, port, TLS settings, and the Host header clients use for it."""

    def __init__(self, host, port, region="us-east-1", tls=False, ca=None, sni=None, host_header=None,
                 name=""):
        self.host, self.port, self.region = host, int(port), region
        self.tls, self.ca, self.sni = tls, ca, sni
        self.host_header = host_header or (f"{host}:{port}" if not (tls and int(port) == 443) and
                                           not (not tls and int(port) == 80) else host)
        self.name = name

    @property
    def url(self):
        return f"{'https' if self.tls else 'http'}://{self.host}:{self.port}"

    def __repr__(self):
        return f"<Endpoint {self.name} {self.url} Host={self.host_header}>"

    source = None    # optional local source address (e.g. 127.0.0.2 for source-network firewall rules)

    def connect(self, timeout=30):
        s = socket.create_connection((self.host, self.port), timeout=timeout,
                                     source_address=(self.source, 0) if self.source else None)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        if self.tls:
            ctx = ssl.create_default_context(cafile=self.ca) if self.ca else ssl.create_default_context()
            if not self.ca:
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
            s = ctx.wrap_socket(s, server_hostname=self.sni or self.host)
        return s


class Resp:
    def __init__(self, status=0, reason="", headers=None, body=b"", interim=None, error=None, raw_head=b""):
        self.status, self.reason = status, reason
        self.headers = headers or []
        self.body = body
        self.interim = interim or []       # list of (status, headers) of 1xx responses
        self.error = error                 # transport error text, if any
        self.raw_head = raw_head
        self.sent = b""                    # request bytes that produced this response
        self.elapsed = 0.0

    def header(self, n):
        for k, v in self.headers:
            if k.lower() == n.lower():
                return v
        return None

    def headers_all(self, n):
        return [v for k, v in self.headers if k.lower() == n.lower()]

    def code(self):
        b = self.body[:65536].decode("utf-8", "replace")
        i = b.find("<Code>")
        return b[i + 6:b.find("</Code>", i)] if i >= 0 else None

    def short(self):
        if self.error:
            return f"ERR {self.error[:80]}"
        c = self.code()
        return f"{self.status}" + (f" {c}" if c else "")

    @property
    def ok(self):
        return 200 <= self.status < 300

    def body_sha(self):
        return hashlib.sha256(self.body).hexdigest()

    def __repr__(self):
        return f"<Resp {self.short()} len={len(self.body)} {self.body[:120]!r}>"


class TransportError(Exception):
    pass


class _Reader:
    def __init__(self, sock):
        self.s = sock
        self.buf = b""
        self.eof = False

    def _fill(self):
        if self.eof:
            return False
        try:
            d = self.s.recv(262144)
        except socket.timeout:
            raise
        except (ConnectionError, OSError, ssl.SSLError) as e:
            self.eof = True
            raise TransportError(repr(e))
        if not d:
            self.eof = True
            return False
        self.buf += d
        return True

    def readline(self):
        while b"\r\n" not in self.buf:
            if not self._fill():
                raise TransportError("eof in line")
        i = self.buf.index(b"\r\n")
        line, self.buf = self.buf[:i], self.buf[i + 2:]
        return line

    def read(self, n):
        while len(self.buf) < n:
            if not self._fill():
                raise TransportError(f"eof after {len(self.buf)}/{n} body bytes")
        d, self.buf = self.buf[:n], self.buf[n:]
        return d

    def read_all(self):
        while self._fill():
            pass
        d, self.buf = self.buf, b""
        return d


def _read_head(r):
    start = r.readline()
    raw = start + b"\r\n"
    hdrs = []
    while True:
        ln = r.readline()
        raw += ln + b"\r\n"
        if ln == b"":
            break
        n, _, v = ln.decode("latin1").partition(":")
        hdrs.append((n, v.strip()))
    parts = start.decode("latin1").split(" ", 2)
    if len(parts) < 2 or not parts[0].startswith("HTTP/"):
        raise TransportError(f"bad status line {start[:80]!r}")
    return int(parts[1]), (parts[2] if len(parts) > 2 else ""), hdrs, raw


def read_response(r, method="GET", keep_interim=True):
    """Read one final response (collecting 1xx) from a _Reader."""
    interim = []
    while True:
        status, reason, hdrs, raw = _read_head(r)
        if 100 <= status < 200 and status != 101:
            interim.append((status, hdrs))
            continue
        break
    hl = {}
    for n, v in hdrs:
        hl.setdefault(n.lower(), v)
    if method == "HEAD" or status in (204, 304):
        body = b""
    elif "chunked" in hl.get("transfer-encoding", "").lower():
        body = b""
        while True:
            size = int(r.readline().split(b";")[0].strip() or b"0", 16)
            if size == 0:
                while r.readline() != b"":
                    pass
                break
            body += r.read(size)
            r.read(2)
    elif "content-length" in hl:
        body = r.read(int(hl["content-length"].split(",")[0]))
    else:
        body = r.read_all()
    return Resp(status, reason, hdrs, body, interim, raw_head=raw)


def send(ep, data, timeout=60, method=None):
    """Send request bytes on a fresh connection and read one response. Never raises."""
    method = method or data.split(b" ", 1)[0].decode()
    t0 = time.time()
    try:
        s = ep.connect(timeout=timeout)
    except OSError as e:
        r = Resp(error=f"connect: {e!r}")
        r.sent = data
        return r
    try:
        s.sendall(data)
        r = read_response(_Reader(s), method)
    except (TransportError, OSError, ssl.SSLError, ValueError) as e:
        r = Resp(error=repr(e))
    finally:
        s.close()
    r.sent = data
    r.elapsed = time.time() - t0
    return r


def send_multi(ep, data, methods, timeout=10):
    """Send bytes (possibly several pipelined requests) and read up to len(methods) responses."""
    out = []
    try:
        s = ep.connect(timeout=timeout)
    except OSError as e:
        return [Resp(error=f"connect: {e!r}")]
    try:
        s.sendall(data)
        rd = _Reader(s)
        for m in methods:
            try:
                out.append(read_response(rd, m))
            except (TransportError, OSError, socket.timeout, ValueError) as e:
                out.append(Resp(error=repr(e)))
                break
    finally:
        s.close()
    return out


class Conn:
    """A persistent (keep-alive) connection: send request bytes, read the response, repeat."""

    def __init__(self, ep, timeout=60):
        self.ep = ep
        self.s = ep.connect(timeout=timeout)
        self.rd = _Reader(self.s)

    def request(self, data, method=None):
        method = method or data.split(b" ", 1)[0].decode()
        try:
            self.s.sendall(data)
            r = read_response(self.rd, method)
        except (TransportError, OSError, ValueError) as e:
            r = Resp(error=repr(e))
        r.sent = data
        return r

    def is_closed_by_peer(self, wait=0.2):
        import select
        r, _, _ = select.select([self.s], [], [], wait)
        if not r:
            return False
        try:
            return self.s.recv(1, socket.MSG_PEEK) == b""
        except OSError:
            return True

    def close(self):
        try:
            self.s.close()
        except OSError:
            pass


# ------------------------------------------------------------------ S3 request building
def build(ep, method, path, query="", headers=(), body=b"", creds=None, sign=True, signed=None,
          unsigned_headers=(), payload_hash=None, amzdate=None, host_hdr=None, region=None,
          raw_body=None, content_length=True, http_version="HTTP/1.1", connection="close", sigv2=False,
          target=None, sigv2_resource=None, canonical_path=None, sigv4a=None):
    """Build a signed S3 request as bytes. sigv4a: a region set (e.g. "*" or "us-east-1") signs
    with SigV4a (ECDSA P-256, X-Amz-Region-Set) instead of SigV4. path/query are sent byte-exact.

    headers: extra headers, signed by default if they are x-amz-*, content-md5 or content-type.
    unsigned_headers: added after signing and not in SignedHeaders.
    raw_body: bytes put on the wire instead of body (body still drives the payload hash).
    target: request-target to put on the request line instead of path?query (e.g. absolute-form
            "http://host/b/k"); the signature still covers path/query.
    sigv2_resource: SigV2 CanonicalizedResource path (virtual-hosted requests sign /bucket/key).
    canonical_path: SigV4 canonical URI to sign instead of the SDK-style canonical_uri(path)
            (for crafted requests that sign a different reading of the path)."""
    region = region or ep.region
    host_hdr = host_hdr or ep.host_header
    amzdate = amzdate or sigv4.amz_now()
    if isinstance(body, str):
        body = body.encode()
    hdrs = [("Host", host_hdr)]
    if sigv2:
        hdrs.append(("Date", sigv4.http_date()))
    elif sign:
        payload_hash = payload_hash or sigv4.sha256_hex(body)
        hdrs += [("x-amz-date", amzdate), ("x-amz-content-sha256", payload_hash)]
        if sigv4a:
            hdrs.append(("X-Amz-Region-Set", sigv4a))
    hdrs += list(headers)
    wire_body = raw_body if raw_body is not None else body
    if content_length and (wire_body or method in ("PUT", "POST")):
        hdrs.append(("Content-Length", str(len(wire_body))))
    if sign and creds:
        if sigv2:
            sig = sigv4.sign_v2(method, sigv2_resource or path, query, hdrs, creds)
            hdrs.append(("Authorization", f"AWS {creds[0]}:{sig}"))
        else:
            if signed is None:
                signed = [n.lower() for n, _ in hdrs if n.lower() in ("host", "content-md5", "content-type")
                          or n.lower().startswith("x-amz-")]
            if sigv4a:
                auth = sigv4.sign_headers_v4a(method, path, query, hdrs, signed, creds, payload_hash, amzdate,
                                              canonical_path=canonical_path)
            else:
                auth = sigv4.sign_headers(method, path, query, hdrs, signed, creds, region, payload_hash, amzdate,
                                          canonical_path=canonical_path)
            hdrs.append(("Authorization", auth))
    hdrs += list(unsigned_headers)
    if connection:
        hdrs.append(("Connection", connection))
    target = target or (path + ("?" + query if query else ""))
    head = f"{method} {target} {http_version}\r\n" + "".join(f"{n}: {v}\r\n" for n, v in hdrs) + "\r\n"
    return head.encode("utf-8", "surrogateescape") + wire_body


def build_streaming(ep, path, data, mode, creds, chunk=65536, trailer_alg=None, trailer_value=None,
                    corrupt_chunk=None, decoded_len=None, extra_headers=(), te_chunked=False,
                    connection="close", host_hdr=None, query=""):
    """Build an aws-chunked PutObject/UploadPart. mode: unsigned-trailer | signed | signed-trailer."""
    region = ep.region
    amzdate = sigv4.amz_now()
    sha = {"unsigned-trailer": sigv4.STREAMING_UNSIGNED_TRAILER, "signed": sigv4.STREAMING_SIGNED,
           "signed-trailer": sigv4.STREAMING_SIGNED_TRAILER}[mode]
    hdrs = [("Host", host_hdr or ep.host_header), ("x-amz-date", amzdate), ("x-amz-content-sha256", sha),
            ("Content-Encoding", "aws-chunked"),
            ("x-amz-decoded-content-length", str(decoded_len if decoded_len is not None else len(data)))]
    if trailer_alg:
        hdrs += [("x-amz-trailer", f"x-amz-checksum-{trailer_alg}"),
                 ("x-amz-sdk-checksum-algorithm", trailer_alg.upper())]
    hdrs += list(extra_headers)
    signed = [n.lower() for n, _ in hdrs if n.lower() in ("host", "content-encoding") or n.lower().startswith("x-amz-")]
    auth = sigv4.sign_headers("PUT", path, query, hdrs, signed, creds, region, sha, amzdate)
    seed = auth.rsplit("Signature=", 1)[1]
    body = sigv4.aws_chunked(data, amzdate, region, creds, seed, mode, chunk, trailer_alg, trailer_value,
                             corrupt_chunk)
    if te_chunked:
        wire = sigv4.http_chunked(body, 32768)
        hdrs.append(("Transfer-Encoding", "chunked"))
    else:
        wire = body
        hdrs.append(("Content-Length", str(len(body))))
    hdrs.append(("Authorization", auth))
    if connection:
        hdrs.append(("Connection", connection))
    target = path + ("?" + query if query else "")
    head = f"PUT {target} HTTP/1.1\r\n" + "".join(f"{n}: {v}\r\n" for n, v in hdrs) + "\r\n"
    return head.encode() + wire


class _TLSObjSock:
    """recv()-style adapter over an ssl.SSLObject driven by MemoryBIOs (for _Reader)."""

    def __init__(self, sock, obj, inc, out):
        self.sock, self.obj, self.inc, self.out = sock, obj, inc, out

    def flush(self):
        d = self.out.read()
        if d:
            self.sock.sendall(d)

    def recv(self, n):
        while True:
            try:
                return self.obj.read(n)
            except ssl.SSLWantReadError:
                self.flush()
                d = self.sock.recv(65536)
                if not d:
                    return b""
                self.inc.write(d)
            except ssl.SSLZeroReturnError:
                return b""


def tls_close_notify_request(ep, data, version=None, timeout=15, method="GET"):
    """TLS analogue of a TCP half-close: send the request, then a TLS close_notify (no TCP FIN),
    then keep reading the response. Returns a Resp (error set if the response did not arrive)."""
    ctx = ssl.create_default_context(cafile=ep.ca) if ep.ca else ssl.create_default_context()
    if not ep.ca:
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    if version is not None:
        ctx.minimum_version = ctx.maximum_version = version
    inc, out = ssl.MemoryBIO(), ssl.MemoryBIO()
    obj = ctx.wrap_bio(inc, out, server_hostname=ep.sni or ep.host)
    sock = socket.create_connection((ep.host, ep.port), timeout=timeout)
    a = _TLSObjSock(sock, obj, inc, out)
    try:
        while True:
            try:
                obj.do_handshake()
                break
            except ssl.SSLWantReadError:
                a.flush()
                d = sock.recv(65536)
                if not d:
                    raise TransportError("eof during handshake")
                inc.write(d)
        a.flush()
        obj.write(data)
        a.flush()
        try:
            obj.unwrap()                  # sends close_notify; the peer's close_notify is not awaited
        except ssl.SSLWantReadError:
            pass
        a.flush()
        r = read_response(_Reader(a), method)
    except (TransportError, OSError, ssl.SSLError, ValueError) as e:
        r = Resp(error=repr(e))
    finally:
        sock.close()
    r.sent = data
    return r
