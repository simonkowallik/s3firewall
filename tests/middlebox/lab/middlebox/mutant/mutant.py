#!/usr/bin/env python3
"""Mutant middlebox: an HTTP/1.1 forwarding proxy with one switchable transport defect.

It exists to validate the test suite itself (tools/mutation.py): every mutation is a plausible bug
of a transport-optimizing S3 middlebox and must be detected ("killed") by at least one test.

    mutant.py --listen NAME=BIND:PORT=UP:PORT [...] --mutate NAME[,NAME]      (or MUTANT=NAME)

Mutations:
  none              correct forwarding (control)
  normalize-path    collapse '//' and '/./' and decode %2F in the request path
  decode-path       percent-decode the whole request path (re-encoding only spaces)
  merge-dup-headers join duplicate request headers into one comma-separated line
  rewrite-host      replace Host with the upstream address
  add-amz-header    add an x-amz-meta-* request header
  drop-header       drop Content-MD5 and x-amz-checksum-* request headers
  strip-expect      remove Expect: 100-continue and send the body at once
  drop-100          swallow 100 Continue from the backend (client must time out its wait)
  reframe           turn a Transfer-Encoding: chunked request body into Content-Length
  drop-trailers     keep chunking but drop HTTP trailers of request bodies
  gzip-response     gzip response bodies (Content-Encoding: gzip)
  truncate-response close the client connection half-way through response bodies > 64 KiB
  cross-wire        sometimes serve a GET a cached response that belonged to another connection
  status-rewrite    turn backend 5xx/503 into 500 and 304 into 200 (with an empty body)
  lenient-framing   on Content-Length + Transfer-Encoding drop Content-Length and keep the connection
                    open (RFC 9112 6.1 requires closing it): the classic CL.TE desync
  add-xff           BENIGN: add X-Forwarded-For (allowed by the wire rules; must NOT be killed)
  lowercase-headers BENIGN: lower-case all request header names (allowed; must NOT be killed)
  rechunk           BENIGN: re-chunk HTTP chunked request bodies into 1 KiB chunks, payload and
                    trailers unchanged (allowed; must NOT be killed)

Modes (not defects):
  firewall          reference firewall: rules/scenarios (MB_RULES, control API --fw-control)
  resign            reference re-signing middlebox (RESIGN_AS=own|client)
  throttle          answer every THROTTLE_EVERY-th request (1st, 1+N-th, ...) per listener with a throttle
                    response instead of forwarding it. THROTTLE_STYLE: slowdown (503 S3 XML SlowDown),
                    slowdown-retry-after (plus x-amz-retry-after: THROTTLE_RETRY_MS), 429 (Too Many
                    Requests + Retry-After: 1). Measures client retry behaviour (research report 3.2)
  split             reference read/write split router: requests the taxonomy classifies as reads go to
                    the listener's --read-upstream (a second node of the cluster), all others to its
                    upstream; one backend connection at a time, reopened when the node changes
"""
import argparse
import asyncio
import gzip
import json
import os
import re
import sys
import urllib.parse

MUT = set()
READ_UP = {}          # listener name -> read node (MUTANT=split)
SUITE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# ------------------------------------------------------------------ reference firewall (MUTANT=firewall)
# Rule scenarios: rules/scenarios/*.json, classification: harness/s3ops.py (decisions 18-22).
# Faulty variants (policy mutation score) are added as further MUTANT names, e.g. firewall,fw-presign-put-leak.
FW = {"scenario": os.environ.get("MB_RULES", "allow-all")}
FW_FAULTS = ("fw-presign-put-leak", "fw-anon-header-only", "fw-multidelete-as-write", "fw-ignore-copy-source",
             "fw-first-param-only", "fw-vhost-bucket-ignored", "fw-path-normalize", "fw-expiry-extend",
             "fw-method-override")


def _s3ops():
    if SUITE not in sys.path:
        sys.path.insert(0, SUITE)
    from harness import s3ops
    return s3ops


async def read_body(cr, te, cl):
    """-> (raw bytes, de-chunked payload, trailers) of a request body per its framing."""
    if "chunked" in te:
        return await read_chunked(cr)
    if cl is not None:
        data = await cr.readexactly(int(cl))
        return data, data, []
    return b"", b"", []


def fw_needs_body(req):
    """Operations whose decision depends on the body: multi-object delete (keys), POST-policy (key field)."""
    method, target, _ = req.start.split(" ", 2)
    q = target.partition("?")[2]
    return method == "POST" and (any(p.split("=")[0] == "delete" for p in q.split("&"))
                                 or (req.get("content-type") or "").lower().startswith("multipart/form-data"))


def fw_decide(req, body, client_ip, listener):
    """-> s3ops.Decision for this request under the current scenario (with injected faults)."""
    import posixpath
    s3ops = _s3ops()
    method, target, ver = req.start.split(" ", 2)
    cls_start = req.start
    if "fw-method-override" in MUT and req.get("x-http-method-override"):
        cls_start = f"{req.get('x-http-method-override').upper()} {target} {ver}"
    if "fw-first-param-only" in MUT and "?" in target:
        p, _, q = target.partition("?")
        cls_start = f"{cls_start.split(' ', 1)[0]} {p}?{q.split('&')[0]} {ver}"
    if "fw-path-normalize" in MUT:
        p, sep, q = cls_start.split(" ", 2)[1].partition("?")
        norm = posixpath.normpath(urllib.parse.unquote(p).replace("//", "/")) or "/"
        cls_start = f"{cls_start.split(' ', 1)[0]} {urllib.parse.quote(norm)}{sep}{q} {ver}"
    head = (cls_start + "\r\n" + "".join(f"{k}: {v}\r\n" for k, v in req.headers) + "\r\n").encode("latin1")
    domains = () if "fw-vhost-bucket-ignored" in MUT else s3ops.VHOST_DOMAINS
    info = s3ops.classify(head + (body or b""), vhost_domains=domains)
    sc = s3ops.load_scenario(FW["scenario"])
    if "fw-anon-header-only" in MUT and req.get("authorization") is None:
        info["auth"] = "anonymous"
    if "fw-presign-put-leak" in MUT and info.auth == "presigned-v4" and method in ("PUT", "DELETE"):
        info["auth"] = "header-v4"            # the F5 lab iRule only checks GET/POST/HEAD
    if "fw-multidelete-as-write" in MUT and info.op == "DeleteObjects":
        info.update(op="PostObject", action="write", keys=None)
    if "fw-ignore-copy-source" in MUT:
        info["copy_source"] = None
    if "fw-expiry-extend" in MUT and sc.get("options", {}).get("enforce_expiry") == "on":
        sc = dict(sc, options=dict(sc["options"], enforce_expiry="off"))
        d = s3ops.evaluate(sc, info, listener=listener, client_ip=client_ip)
        if d.allow and info.auth.startswith("presigned"):
            p = s3ops.expiry_problem(info)
            if p and "out of range" in p:      # range check kept, expiry time ignored
                return s3ops.Decision(False, p)
        return d
    return s3ops.evaluate(sc, info, listener=listener, client_ip=client_ip)


def fw_deny_response(reason, close, head=False):
    """S3 XML 403. A response to HEAD carries the headers only (a body would desync keep-alive)."""
    x = (f'<?xml version="1.0" encoding="UTF-8"?><Error><Code>AccessDenied</Code>'
         f'<Message>Access Denied ({reason})</Message><RequestId>FIREWALL</RequestId></Error>').encode()
    return (f"HTTP/1.1 403 Forbidden\r\nContent-Type: application/xml\r\nContent-Length: {len(x)}\r\n"
            f"x-mbtest-firewall: deny\r\n{'Connection: close' + chr(13) + chr(10) if close else ''}\r\n").encode() + \
        (b"" if head else x)


async def fw_control(cr, cw):
    """POST /scenario?name=NAME switches the scenario (reference firewall only); GET /scenario."""
    try:
        line = (await cr.readuntil(b"\r\n")).decode("latin1")
        while (await cr.readuntil(b"\r\n")) != b"\r\n":
            pass
        method, target = line.split(" ")[:2]
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(target).query)
        if method == "POST" and q.get("name"):
            _s3ops().load_scenario(q["name"][0])           # fails on an unknown scenario
            FW["scenario"] = q["name"][0]
        body = json.dumps({"scenario": FW["scenario"], "faults": sorted(MUT & set(FW_FAULTS))}).encode()
        cw.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: "
                 + str(len(body)).encode() + b"\r\n\r\n" + body)
    except Exception as e:  # noqa: BLE001
        msg = repr(e).encode()
        cw.write(b"HTTP/1.1 400 X\r\nConnection: close\r\nContent-Length: " + str(len(msg)).encode() + b"\r\n\r\n" + msg)
    await cw.drain()
    cw.close()


class Reject(Exception):
    def __init__(self, status, code, msg=""):
        super().__init__(code)
        self.status, self.code, self.msg = status, code, msg


def _aws_chunks(stream):
    """aws-chunked stream -> ([(data, chunk-signature or None)], trailer lines)."""
    chunks, trailers, i = [], [], 0
    while True:
        j = stream.index(b"\r\n", i)
        head = stream[i:j].decode("latin1")
        size_s, _, ext = head.partition(";")
        if not re.fullmatch(r"[0-9A-Fa-f]{1,16}", size_s.strip()):
            raise Reject(400, "InvalidRequest", "bad aws-chunked chunk size")
        size = int(size_s.strip(), 16)
        sig = ext.split("chunk-signature=", 1)[1].strip() if "chunk-signature=" in ext else None
        i = j + 2
        if size == 0:
            chunks.append((b"", sig))
            while i < len(stream):
                j = stream.index(b"\r\n", i) if b"\r\n" in stream[i:] else len(stream)
                line = stream[i:j]
                i = j + 2
                if not line:
                    break
                trailers.append(line)
            return chunks, trailers
        chunks.append((stream[i:i + size], sig))
        i += size + 2


def resign(req, te, body_raw, payload, trailers):
    """Reference re-signing middlebox (maintainer decision Q1). It authenticates the client first,
    because a re-signer that does not would turn forged or tampered requests into valid ones:
    header signature (lab identities), payload hash, aws-chunked chunk/trailer signatures and the
    decoded length are verified; then the request is re-signed with the middlebox's own identity
    (MB_IDENTITY). aws-chunked bodies are sent de-chunked as UNSIGNED-PAYLOAD (trailer checksum moved to
    a header); other bodies keep their framing. Presigned and SigV2 requests pass unchanged.
    Raises Reject on an authentication failure. Returns the body bytes to send."""
    if SUITE not in sys.path:
        sys.path.insert(0, SUITE)
    import hashlib
    import hmac
    from harness import sigv4
    from harness.config import ALT, MB_IDENTITY, RW
    method, target, _ = req.start.split(" ", 2)
    path, _, query = target.partition("?")
    auth = req.get("authorization") or ""
    if not auth.startswith("AWS4-HMAC-SHA256") or "X-Amz-Signature=" in query:
        return body_raw if body_raw is not None else b""
    m = re.search(r"Credential=([^/]+)/(\d{8})/([^/]+)/([^/]+)/aws4_request,\s*SignedHeaders=([^,]+),\s*"
                  r"Signature=([0-9a-f]{64})", auth)
    if not m:
        raise Reject(400, "AuthorizationHeaderMalformed")
    ak, date, region, service, signed_s, sig = m.groups()
    creds = {RW[0]: RW, ALT[0]: ALT}.get(ak)
    if creds is None:
        raise Reject(403, "InvalidAccessKeyId")
    signed = signed_s.split(";")
    sha = req.get("x-amz-content-sha256") or "UNSIGNED-PAYLOAD"
    amzdate = req.get("x-amz-date") or ""
    # header values arrive as latin-1 decoded bytes; sign the UTF-8 text the client signed
    utf8 = [(k, v.encode("latin1").decode("utf-8", "replace")) for k, v in req.headers]
    want = sigv4.sign_headers(method, path, query, utf8, signed, creds, region, sha, amzdate, service=service)
    if not hmac.compare_digest(want.rsplit("Signature=", 1)[1], sig):
        raise Reject(403, "SignatureDoesNotMatch")
    body = payload if "chunked" in te else (body_raw or b"")
    if re.fullmatch(r"[0-9a-f]{64}", sha) and hashlib.sha256(body).hexdigest() != sha:
        raise Reject(400, "XAmzContentSHA256Mismatch")
    out_body, out_sha = body_raw if body_raw is not None else b"", sha
    if sha.startswith("STREAMING-"):
        chunks, trailers = _aws_chunks(body)
        if sha.startswith("STREAMING-AWS4-HMAC-SHA256-PAYLOAD"):
            key = sigv4.signing_key(creds[1], date, region, service)
            scope, prev = f"{date}/{region}/{service}/aws4_request", sig
            for data, csig in chunks:
                sts = "\n".join(["AWS4-HMAC-SHA256-PAYLOAD", amzdate, scope, prev, sigv4.EMPTY_SHA,
                                 sigv4.sha256_hex(data)])
                exp = hmac.new(key, sts.encode(), hashlib.sha256).hexdigest()
                if not csig or not hmac.compare_digest(exp, csig):
                    raise Reject(403, "SignatureDoesNotMatch", "chunk signature")
                prev = exp
            if sha.endswith("-TRAILER"):
                tl = [t for t in trailers if not t.lower().startswith(b"x-amz-trailer-signature:")]
                tsig = next((t.split(b":", 1)[1].strip().decode() for t in trailers
                             if t.lower().startswith(b"x-amz-trailer-signature:")), "")
                text = "".join(t.decode("latin1") + "\n" for t in tl)
                sts = "\n".join(["AWS4-HMAC-SHA256-TRAILER", amzdate, scope, prev, sigv4.sha256_hex(text.encode())])
                if not hmac.compare_digest(hmac.new(key, sts.encode(), hashlib.sha256).hexdigest(), tsig):
                    raise Reject(403, "SignatureDoesNotMatch", "trailer signature")
        data = b"".join(c for c, _ in chunks)
        declared = req.get("x-amz-decoded-content-length")
        if declared is not None and int(declared) != len(data):
            raise Reject(400, "IncompleteBody" if int(declared) > len(data) else "ExcessData")
        # x-amz-sdk-checksum-algorithm stays: backends (Ceph) validate/store the moved checksum header only with it
        for h in ("x-amz-decoded-content-length", "x-amz-trailer", "transfer-encoding"):
            req.drop(h)
        if (req.get("content-encoding") or "").lower() == "aws-chunked":
            req.drop("content-encoding")
        for t in trailers:
            k, _, v = t.decode("latin1").partition(":")
            if k.lower().startswith("x-amz-checksum-"):
                req.headers.append([k.strip(), v.strip()])
                signed.append(k.strip().lower())
        req.drop("content-length")
        req.headers.append(["Content-Length", str(len(data))])
        out_body, out_sha = data, "UNSIGNED-PAYLOAD"
    newdate = sigv4.amz_now()
    req.drop("authorization", "x-amz-date", "x-amz-content-sha256")
    req.headers += [["x-amz-date", newdate], ["x-amz-content-sha256", out_sha]]
    drop = {"x-amz-decoded-content-length", "x-amz-trailer", "content-encoding"}
    signed = sorted({h for h in signed if h not in drop or req.get(h) is not None}
                    | {"host", "x-amz-date", "x-amz-content-sha256"})
    utf8 = [(k, v.encode("latin1").decode("utf-8", "replace")) for k, v in req.headers]
    # RESIGN_AS=own (default): the middlebox's own identity; RESIGN_AS=client: the client's own key
    # (a middlebox that holds customer keys; also for backends that cannot seed a second key, e.g.
    # Ceph dbstore)
    ident = creds if os.environ.get("RESIGN_AS", "own") == "client" else MB_IDENTITY
    req.headers.append(["Authorization", sigv4.sign_headers(method, path, query, utf8, signed, ident,
                                                            region, out_sha, newdate, service=service)])
    return out_body


CACHE = {"last_get": None, "count": 0}


class Msg:
    def __init__(self, start, headers):
        self.start, self.headers = start, headers   # headers: list of [name, value]

    def get(self, name):
        n = name.lower()
        return next((v for k, v in self.headers if k.lower() == n), None)

    def drop(self, *names):
        ns = {n.lower() for n in names}
        self.headers = [h for h in self.headers if h[0].lower() not in ns]

    def head_bytes(self):
        return (self.start + "\r\n" + "".join(f"{k}: {v}\r\n" for k, v in self.headers) + "\r\n").encode("latin1")


async def read_head(r):
    first = await r.readuntil(b"\r\n")
    while first == b"\r\n":            # RFC 9112 2.2: ignore empty lines before the start line
        first = await r.readuntil(b"\r\n")
    data = first
    while True:
        ln = await r.readuntil(b"\r\n")
        data += ln
        if ln == b"\r\n":
            break
    lines = data[:-4].decode("latin1").split("\r\n")
    hdrs = []
    for ln in lines[1:]:
        k, _, v = ln.partition(":")
        hdrs.append([k, v.strip(" \t")])
    return Msg(lines[0], hdrs)


async def read_chunked(r):
    """Returns (raw_bytes, payload, trailers)."""
    raw, payload, trailers = b"", b"", []
    while True:
        line = await r.readuntil(b"\r\n")
        raw += line
        tok = line[:-2].split(b";")[0].strip(b" \t")
        if not re.fullmatch(rb"[0-9A-Fa-f]{1,16}", tok):   # RFC 9112 7.1: chunk-size = 1*HEXDIG
            raise ValueError(f"invalid chunk size {tok[:20]!r}")
        size = int(tok, 16)
        if size == 0:
            while True:
                t = await r.readuntil(b"\r\n")
                raw += t
                if t == b"\r\n":
                    return raw, payload, trailers
                trailers.append(t[:-2])
        chunk = await r.readexactly(size + 2)
        raw += chunk
        payload += chunk[:-2]


def mutate_request(m, up):
    method, target, ver = m.start.split(" ", 2)
    if "normalize-path" in MUT or "decode-path" in MUT:
        path, sep, query = target.partition("?")
        if "normalize-path" in MUT:
            path = re.sub(r"%2[fF]", "/", path)
            path = re.sub(r"/{2,}", "/", path).replace("/./", "/")
        else:
            path = urllib.parse.unquote(path).replace(" ", "%20")
        target = path + sep + query
    m.start = f"{method} {target} {ver}"
    if "merge-dup-headers" in MUT:
        merged, order = {}, []
        for k, v in m.headers:
            lk = k.lower()
            if lk in merged:
                merged[lk][1] += "," + v
            else:
                merged[lk] = [k, v]
                order.append(lk)
        m.headers = [merged[k] for k in order]
    if "rewrite-host" in MUT:
        m.drop("host")
        m.headers.insert(0, ["Host", up])
    if "add-amz-header" in MUT:
        m.headers.append(["x-amz-meta-mutant", "1"])
    if "lenient-framing" in MUT and m.get("content-length") is not None and m.get("transfer-encoding"):
        m.drop("content-length")
    if "add-xff" in MUT:
        m.headers.append(["X-Forwarded-For", "192.0.2.1"])
    if "lowercase-headers" in MUT:
        m.headers = [[k.lower(), v] for k, v in m.headers]
    if "drop-header" in MUT:
        m.headers = [h for h in m.headers if h[0].lower() != "content-md5" and not h[0].lower().startswith("x-amz-checksum-")]
    return method


async def pipe_response(br, cw, method, conn_id):
    """Relay one response (and interim responses). Returns (keep_alive, status)."""
    while True:
        resp = await read_head(br)
        status = int(resp.start.split(" ")[1])
        if 100 <= status < 200:
            if not ("drop-100" in MUT and status == 100):
                cw.write(resp.head_bytes())
                await cw.drain()
            if status == 100:
                return None, 100          # caller sends the body, then calls again
            continue
        break
    te = (resp.get("transfer-encoding") or "").lower()
    body, raw = b"", b""
    if method == "HEAD" or status in (204, 304):
        pass
    elif "chunked" in te:
        raw, body, _ = await read_chunked(br)
    elif resp.get("content-length") is not None:
        body = raw = await br.readexactly(int(resp.get("content-length")))
    else:
        body = raw = await br.read()
    keep = (resp.get("connection") or "").lower() != "close" and (resp.get("content-length") is not None or "chunked" in te
                                                                   or method == "HEAD" or status in (204, 304))
    if "status-rewrite" in MUT and (status >= 500 or status == 304):
        resp.start = re.sub(r" \d{3} .*$", " 500 Internal Server Error" if status >= 500 else " 200 OK", resp.start)
    if "cross-wire" in MUT and method == "GET" and status == 200:
        CACHE["count"] += 1
        last = CACHE["last_get"]
        CACHE["last_get"] = (conn_id, resp, raw)
        if last and last[0] != conn_id and CACHE["count"] % 7 == 0:
            resp, raw = last[1], last[2]
    if "gzip-response" in MUT and body and "chunked" not in te:
        raw = gzip.compress(body)
        resp.drop("content-length", "content-encoding")
        resp.headers += [["Content-Encoding", "gzip"], ["Content-Length", str(len(raw))]]
    cw.write(resp.head_bytes())
    if "truncate-response" in MUT and len(raw) > 65536:
        cw.write(raw[: len(raw) // 2])
        await cw.drain()
        return False, status
    cw.write(raw)
    await cw.drain()
    return keep, status


THROTTLE = {"every": int(os.environ.get("THROTTLE_EVERY", "2")), "style": os.environ.get("THROTTLE_STYLE", "slowdown"),
            "retry_ms": os.environ.get("THROTTLE_RETRY_MS", "100")}


def throttle_response(close, head=False):
    st = THROTTLE["style"]
    if st == "429":
        x = b"Too Many Requests\n"
        h = "HTTP/1.1 429 Too Many Requests\r\nContent-Type: text/plain\r\nRetry-After: 1\r\n"
    else:
        x = (b'<?xml version="1.0" encoding="UTF-8"?><Error><Code>SlowDown</Code>'
             b'<Message>Please reduce your request rate.</Message><RequestId>THROTTLE</RequestId></Error>')
        h = "HTTP/1.1 503 Slow Down\r\nContent-Type: application/xml\r\n"
        if st == "slowdown-retry-after":
            h += f"x-amz-retry-after: {THROTTLE['retry_ms']}\r\n"
    h += f"Content-Length: {len(x)}\r\nx-mbtest-throttle: {st}\r\n" + ("Connection: close\r\n" if close else "")
    return (h + "\r\n").encode() + (b"" if head else x)


def split_target(req, upstream, read_upstream):
    """MUTANT=split: the node for this request (reads -> read_upstream)."""
    if not read_upstream:
        return upstream
    head = (req.start + "\r\n" + "".join(f"{k}: {v}\r\n" for k, v in req.headers) + "\r\n").encode("latin1")
    return read_upstream if _s3ops().classify(head).action == "read" else upstream


class Proxy:
    def __init__(self, name, upstream, read_upstream=None):
        self.name, self.upstream, self.read_upstream = name, upstream, read_upstream
        self.ids = 0
        self.count = 0                              # requests seen (MUTANT=throttle)

    async def handle(self, cr, cw):
        self.ids += 1
        conn_id = (self.name, self.ids)
        br = bw = None
        cur = None                                  # node of the open backend connection
        try:
            while True:
                try:
                    req = await read_head(cr)
                except (asyncio.IncompleteReadError, ConnectionError):
                    break
                prebody = None
                if "firewall" in MUT:
                    te0 = (req.get("transfer-encoding") or "").lower()
                    cl0 = req.get("content-length")
                    exp0 = (req.get("expect") or "").lower() == "100-continue"
                    if fw_needs_body(req):        # decision needs the body: answer Expect ourselves
                        if exp0:
                            cw.write(b"HTTP/1.1 100 Continue\r\n\r\n")
                            await cw.drain()
                            req.drop("expect")
                        prebody = await read_body(cr, te0, cl0)
                    peer = cw.get_extra_info("peername")
                    d = fw_decide(req, prebody[0] if prebody else b"", peer[0] if peer else None, self.name)
                    if not d.allow:
                        if prebody is None and exp0:          # body never sent: close, no desync
                            cw.write(fw_deny_response(d.reason, close=True, head=req.start.startswith("HEAD ")))
                            await cw.drain()
                            break
                        if prebody is None:
                            await read_body(cr, te0, cl0)     # drain, keep the connection usable
                        cw.write(fw_deny_response(d.reason, close=False, head=req.start.startswith("HEAD ")))
                        await cw.drain()
                        continue
                if "throttle" in MUT:
                    self.count += 1
                    if (self.count - 1) % max(THROTTLE["every"], 1) == 0:
                        te0 = (req.get("transfer-encoding") or "").lower()
                        cl0 = req.get("content-length")
                        exp0 = (req.get("expect") or "").lower() == "100-continue"
                        head = req.start.startswith("HEAD ")
                        if prebody is None and exp0:      # body never sent: answer and close
                            cw.write(throttle_response(True, head))
                            await cw.drain()
                            break
                        if prebody is None:
                            await read_body(cr, te0, cl0)
                        cw.write(throttle_response(False, head))
                        await cw.drain()
                        continue
                up = split_target(req, self.upstream, self.read_upstream) if "split" in MUT else self.upstream
                if br is not None and up != cur:    # split routing: change node
                    bw.close()
                    br = bw = None
                if br is None:
                    uh, _, upp = up.rpartition(":")
                    br, bw = await asyncio.open_connection(uh, int(upp))
                    cur = up
                method = mutate_request(req, self.upstream)
                te = (req.get("transfer-encoding") or "").lower()
                cl = req.get("content-length")
                expect = (req.get("expect") or "").lower() == "100-continue"
                # read the request body from the client (raw bytes, de-chunked view for mutations)
                body_raw, payload, trailers = b"", b"", []
                if prebody is not None:
                    body_raw, payload, trailers = prebody
                elif "chunked" in te:
                    if expect and not ("strip-expect" in MUT or "resign" in MUT):
                        body_raw = None           # read after the backend's 100 Continue
                    else:
                        body_raw, payload, trailers = await read_chunked(cr)
                elif cl is not None:
                    if expect and not ("strip-expect" in MUT or "resign" in MUT):
                        body_raw = None
                    else:
                        body_raw = payload = await cr.readexactly(int(cl))
                if "strip-expect" in MUT or "resign" in MUT:
                    req.drop("expect")
                    expect = False

                async def body_bytes(raw, payload, trailers):
                    if "chunked" in te and ("reframe" in MUT):
                        req.drop("transfer-encoding")
                        req.headers.append(["Content-Length", str(len(payload))])
                        return payload
                    if "chunked" in te and ("drop-trailers" in MUT) and trailers:
                        return (b"%x\r\n" % len(payload) + payload + b"\r\n" if payload else b"") + b"0\r\n\r\n"
                    if "chunked" in te and "rechunk" in MUT:
                        out = b"".join(b"%x\r\n" % len(payload[i:i + 1024]) + payload[i:i + 1024] + b"\r\n"
                                       for i in range(0, len(payload), 1024))
                        return out + b"0\r\n" + b"".join(t + b"\r\n" for t in trailers) + b"\r\n"
                    return raw

                if body_raw is None:      # Expect: 100-continue: head first, body after the interim answer
                    bw.write(req.head_bytes())
                    await bw.drain()
                    try:
                        keep, status = await asyncio.wait_for(pipe_response(br, cw, method, conn_id), 3)
                    except asyncio.TimeoutError:
                        keep, status = None, 100
                    if status == 100:
                        if "chunked" in te:
                            body_raw, payload, trailers = await read_chunked(cr)
                        else:
                            body_raw = payload = await cr.readexactly(int(cl))
                        bw.write(await body_bytes(body_raw, payload, trailers))
                        await bw.drain()
                        keep, status = await pipe_response(br, cw, method, conn_id)
                    else:                 # early final answer: the body is never forwarded
                        keep = False
                else:
                    if "resign" in MUT:
                        try:
                            data = resign(req, te, body_raw, payload, trailers)
                        except Reject as e:
                            x = (f'<?xml version="1.0" encoding="UTF-8"?><Error><Code>{e.code}</Code>'
                                 f'<Message>{e.msg or e.code}</Message></Error>').encode()
                            cw.write(f"HTTP/1.1 {e.status} Rejected\r\nContent-Type: application/xml\r\n"
                                     f"Content-Length: {len(x)}\r\nConnection: close\r\n\r\n".encode() + x)
                            await cw.drain()
                            break
                    else:
                        data = await body_bytes(body_raw, payload, trailers)
                    bw.write(req.head_bytes() + data)
                    await bw.drain()
                    keep, status = await pipe_response(br, cw, method, conn_id)
                    while status == 100:  # body already sent; skip to the final response
                        keep, status = await pipe_response(br, cw, method, conn_id)
                if not keep or (req.get("connection") or "").lower() == "close":
                    break
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        except ValueError:                    # malformed framing: reject, never forward a guess
            try:
                cw.write(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                await cw.drain()
            except (ConnectionError, OSError):
                pass
        finally:
            for w in (cw, bw):
                if w is not None:
                    try:
                        w.close()
                    except Exception:  # noqa: BLE001
                        pass


async def main(a):
    servers = []
    for spec in a.listen:
        name, bind, up = spec.split("=", 2)
        p = Proxy(name, up, READ_UP.get(name))
        bh, _, bp = bind.rpartition(":")
        servers.append(await asyncio.start_server(p.handle, bh, int(bp), limit=1 << 20))
        print(f"mutant[{','.join(sorted(MUT))}] {name} {bind} -> {up}", flush=True)
    if a.fw_control and "firewall" in MUT:
        ch, _, cp = a.fw_control.rpartition(":")
        servers.append(await asyncio.start_server(fw_control, ch, int(cp)))
        print(f"firewall scenario {FW['scenario']} (control {a.fw_control})", flush=True)
    await asyncio.gather(*(s.serve_forever() for s in servers))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", action="append", default=[])
    ap.add_argument("--mutate", default=os.environ.get("MUTANT", "none"))
    ap.add_argument("--read-upstream", action="append", default=[], help="NAME=host:port (MUTANT=split)")
    ap.add_argument("--fw-control", default=os.environ.get("FW_CONTROL", ""), help="host:port of the scenario API")
    args = ap.parse_args()
    MUT.update(x for x in args.mutate.split(",") if x and x != "none")
    READ_UP.update(x.split("=", 1) for x in args.read_upstream)
    try:
        asyncio.run(main(args))
    except KeyboardInterrupt:
        sys.exit(0)
