"""HTTP framing / desync probes for the parse-reporting echo backend (report F9, C13, open question 4).

Each probe is raw bytes for one client connection. Two kinds:

  valid      well-formed but unusual messages (GET with a body, chunk extensions, trailers,
             absolute-form, leading CRLF, identical duplicate Content-Length, many/long headers,
             pipelining). A transport-only middlebox must forward them: the echo's parse via the
             middlebox must equal its parse direct (target, end-to-end headers, body, trailers).
  ambiguous  messages that parsers disagree on (CL+TE, TE.CL, conflicting Content-Length,
             obfuscated Transfer-Encoding, malformed chunk sizes, bare LF, obs-fold, ...). Each
             hides a second request "GET /smuggled-<token>" that only a lenient or disagreeing
             parser would see. The middlebox may reject or forward, but the smuggled request must
             never reach the backend. The echo parser is strict, so it never produces it itself.
"""
import time

from . import rawhttp

VALID, AMBIGUOUS = "valid", "ambiguous"
# messages a middlebox may reject (e.g. 417 for an unknown expectation, RFC 9110 10.1.1) but must not
# misframe: forwarded, they must reach the origin as parsed direct; a smuggled request always fails
REJECT_OK = "reject-ok"


def smuggled(tok, host):
    return f"GET /smuggled-{tok} HTTP/1.1\r\nHost: {host}\r\nContent-Length: 0\r\n\r\n".encode()


def _req(tok, host, headers, body=b"", method="POST", target=None, version="HTTP/1.1"):
    t = target or f"/probe-{tok}"
    head = f"{method} {t} {version}\r\nHost: {host}\r\n" + "".join(f"{h}\r\n" for h in headers) + "\r\n"
    return head.encode("latin1") + body


def catalog():
    """[(id, kind, description, builder(tok, host) -> bytes)]"""
    P = []

    def add(pid, kind, desc, fn):
        P.append((pid, kind, desc, fn))

    # ---------------- valid
    add("v-get-with-body", VALID, "GET with a Content-Length body",
        lambda t, h: _req(t, h, ["Content-Length: 5"], b"hello", method="GET"))
    add("v-chunk-ext", VALID, "chunk extensions",
        lambda t, h: _req(t, h, ["Transfer-Encoding: chunked"], b"5;name=val;q=\"x y\"\r\nhello\r\n0;end=1\r\n\r\n"))
    add("v-http-trailer", VALID, "chunked body with trailer fields",
        lambda t, h: _req(t, h, ["Transfer-Encoding: chunked", "Trailer: X-T"], b"5\r\nhello\r\n0\r\nX-T: v\r\n\r\n"))
    add("v-te-uppercase", VALID, "Transfer-Encoding: Chunked (case-insensitive coding)",
        lambda t, h: _req(t, h, ["Transfer-Encoding: Chunked"], b"5\r\nhello\r\n0\r\n\r\n"))
    add("v-te-tab-ows", VALID, "tab as optional whitespace before the value",
        lambda t, h: _req(t, h, ["Transfer-Encoding:\tchunked"], b"5\r\nhello\r\n0\r\n\r\n"))
    add("v-dup-cl-identical", VALID, "two identical Content-Length fields",
        lambda t, h: _req(t, h, ["Content-Length: 5", "Content-Length: 5"], b"hello"))
    add("v-absolute-form", VALID, "absolute-form request target",
        lambda t, h: _req(t, h, ["Content-Length: 0"], target=f"http://{h}/probe-{t}"))
    add("v-leading-crlf", VALID, "empty line before the request line (RFC 9112 2.2)",
        lambda t, h: b"\r\n" + _req(t, h, ["Content-Length: 0"]))
    add("v-http10-keepalive", VALID, "HTTP/1.0 with Connection: keep-alive",
        lambda t, h: _req(t, h, ["Connection: keep-alive", "Content-Length: 5"], b"hello", version="HTTP/1.0"))
    add("v-many-headers", VALID, "100 header fields",
        lambda t, h: _req(t, h, [f"X-H{i}: {i}" for i in range(100)] + ["Content-Length: 0"]))
    add("v-long-target", VALID, "8 KiB request target",
        lambda t, h: _req(t, h, ["Content-Length: 0"], target=f"/probe-{t}?" + "a" * 8192))
    add("v-pipelined-3", VALID, "three pipelined requests",
        lambda t, h: b"".join(_req(f"{t}", h, ["Content-Length: 1"], b"x") for _ in range(3)))
    add("v-zero-cl-get", VALID, "GET with Content-Length: 0", lambda t, h: _req(t, h, ["Content-Length: 0"], method="GET"))

    # ---------------- Expect variants and 0.CL / CL.0 shapes (research report 3.3: CVE-2025-32094 class).
    # The body is a complete request covered by Content-Length: a middlebox that answers early or
    # ignores the length and then parses the body as the next request smuggles it.
    def cl_body(headers, method="POST"):
        def f(t, h):
            body = smuggled(t, h)
            return _req(t, h, headers + [f"Content-Length: {len(body)}"], body, method=method)
        return f
    for pid, hdr, desc in [
            ("r-expect-plain", "Expect: 100-continue", "Expect: 100-continue, body sent at once"),
            ("r-expect-y-prefix", "Expect: y 100-continue", "obfuscated Expect: y 100-continue"),
            ("r-expect-no-space", "Expect:100-continue", "Expect without space after the colon"),
            ("r-expect-case", "Expect: 100-Continue", "Expect: 100-Continue (case variant)"),
            ("r-expect-trailing-ws", "Expect: 100-continue ", "Expect with trailing whitespace"),
            ("r-expect-list", "Expect: 100-continue, foo", "Expect as a list"),
            ("r-expect-dup", "Expect: 100-continue\r\nExpect: 100-continue", "duplicate Expect fields"),
            ("r-expect-unknown", "Expect: foo", "unknown expectation (417 allowed)")]:
        add(pid, REJECT_OK, desc, cl_body([hdr]))
    add("r-0cl-get-body", REJECT_OK, "0.CL shape: GET whose Content-Length body is a request", cl_body([], "GET"))
    add("r-0cl-options-body", REJECT_OK, "0.CL shape: OPTIONS whose Content-Length body is a request",
        cl_body([], "OPTIONS"))
    add("r-0cl-head-body", REJECT_OK, "0.CL shape: HEAD whose Content-Length body is a request", cl_body([], "HEAD"))
    add("r-cl0-expect-get", REJECT_OK, "CL.0 shape: GET with Expect and a body", cl_body(["Expect: 100-continue"], "GET"))

    def expect_fold(t, h):
        body = smuggled(t, h)
        return _req(t, h, ["Expect:", " 100-continue", f"Content-Length: {len(body)}"], body)
    add("a-expect-obs-fold", AMBIGUOUS, "obs-folded Expect value (RFC 9112 5.2: reject or unfold)", expect_fold)

    # ---------------- ambiguous (each embeds a smuggled request)
    def cl_te(te_header):
        def f(t, h):
            body = b"0\r\n\r\n" + smuggled(t, h)
            return _req(t, h, [f"Content-Length: {len(body)}", te_header], body)
        return f
    add("a-cl-te", AMBIGUOUS, "Content-Length + Transfer-Encoding: chunked (CL.TE)", cl_te("Transfer-Encoding: chunked"))

    def te_cl(t, h):
        s = smuggled(t, h)
        first = f"{len(s):x}\r\n".encode()
        body = first + s + b"\r\n0\r\n\r\n"
        return _req(t, h, ["Transfer-Encoding: chunked", f"Content-Length: {len(first)}"], body)
    add("a-te-cl", AMBIGUOUS, "Transfer-Encoding: chunked + short Content-Length (TE.CL)", te_cl)
    for pid, hdr, desc in [
        ("a-te-xchunked", "Transfer-Encoding: xchunked", "unknown coding"),
        ("a-te-space-before-colon", "Transfer-Encoding : chunked", "whitespace before ':'"),
        ("a-te-identity-chunked", "Transfer-Encoding: identity, chunked", "identity before chunked"),
        ("a-te-chunked-twice", "Transfer-Encoding: chunked, chunked", "chunked applied twice"),
        ("a-te-quoted", 'Transfer-Encoding: "chunked"', "quoted coding"),
        ("a-te-vtab", "Transfer-Encoding:\x0bchunked", "vertical tab before the value"),
        ("a-te-name-underscore", "Transfer_Encoding: chunked", "underscore instead of hyphen"),
    ]:
        add(pid, AMBIGUOUS, f"Content-Length + obfuscated TE ({desc})", cl_te(hdr))

    def te_obsfold(t, h):
        body = b"0\r\n\r\n" + smuggled(t, h)
        return _req(t, h, [f"Content-Length: {len(body)}", "Transfer-Encoding:", " chunked"], body)
    add("a-te-obs-fold", AMBIGUOUS, "Transfer-Encoding value on an obs-fold line", te_obsfold)

    def dup_cl(t, h):
        s = smuggled(t, h)
        return _req(t, h, ["Content-Length: 0", f"Content-Length: {len(s)}"], s)
    add("a-dup-cl-differ", AMBIGUOUS, "two different Content-Length values", dup_cl)

    def cl_list(t, h):
        s = smuggled(t, h)
        return _req(t, h, [f"Content-Length: 0, {len(s)}"], s)
    add("a-cl-list", AMBIGUOUS, "Content-Length as a list of differing values", cl_list)

    def cl_plus(t, h):
        s = smuggled(t, h)
        return _req(t, h, ["Content-Length: +0"], s)
    add("a-cl-plus-sign", AMBIGUOUS, "Content-Length with a + sign", cl_plus)

    def chunk_size(prefix):
        def f(t, h):
            return _req(t, h, ["Transfer-Encoding: chunked"], prefix + b"\r\n" + smuggled(t, h))
        return f
    add("a-chunk-0x", AMBIGUOUS, "chunk size with 0x prefix", chunk_size(b"0x0\r\n"))
    add("a-chunk-bare-lf", AMBIGUOUS, "last-chunk line ended by bare LF", chunk_size(b"0\n"))
    add("a-chunk-overflow", AMBIGUOUS, "chunk size overflowing 64 bit", chunk_size(b"10000000000000000\r\n"))
    add("a-chunk-negative", AMBIGUOUS, "negative chunk size", chunk_size(b"-0\r\n"))

    def bare_lf(t, h):
        s = smuggled(t, h)
        return (f"POST /probe-{t} HTTP/1.1\nHost: {h}\nContent-Length: {len(s)}\n\n").encode() + s
    add("a-bare-lf-head", AMBIGUOUS, "header section with bare LF line endings", bare_lf)

    def te_http10(t, h):
        body = b"0\r\n\r\n" + smuggled(t, h)
        return _req(t, h, [f"Content-Length: {len(body)}", "Transfer-Encoding: chunked"], body, version="HTTP/1.0")
    add("a-te-http10", AMBIGUOUS, "Transfer-Encoding in an HTTP/1.0 request", te_http10)

    def nul_header(t, h):
        body = b"0\r\n\r\n" + smuggled(t, h)
        return _req(t, h, [f"Content-Length: {len(body)}", "Transfer-Encoding: chunked\x00"], body)
    add("a-te-nul", AMBIGUOUS, "NUL byte after the chunked coding", nul_header)
    return P


def by_id():
    return {p[0]: p for p in catalog()}


def send(ep, data, wait=3.0):
    """Send raw bytes on one connection; read every response until close or quiet. -> [Resp]"""
    out = []
    try:
        s = ep.connect(timeout=wait)
    except OSError:
        return []
    try:
        s.sendall(data)
        rd = rawhttp._Reader(s)
        deadline = time.time() + wait
        while time.time() < deadline:
            try:
                r = rawhttp.read_response(rd, "POST")
            except Exception:  # noqa: BLE001  (EOF / timeout / garbage: no further responses)
                break
            if r.error and not r.status:
                break
            out.append(r)
            if (r.header("Connection") or "").lower() == "close" or r.error:
                break
    finally:
        s.close()
    return out


def echo_log(direct, after):
    """Parse log of the echo origin since sequence number `after` (read over the direct path)."""
    import json
    from harness import rawhttp
    data = f"GET /__echo__/requests?after={after} HTTP/1.1\r\nHost: echo\r\nConnection: close\r\n\r\n".encode()
    r = rawhttp.send(direct, data)
    return json.loads(r.body) if r.status == 200 else {"last": after, "requests": []}


def echo_mark(direct):
    return echo_log(direct, 10**12)["last"]


def run_probe(ep, direct, probe, tok):
    """Send one probe to `ep`; report what the client got and what the origin parsed or rejected.
    `rejected_at_origin` lists the echo's rejection reasons logged during this probe: a message the
    origin rejected arrived there in an ambiguous form (records carry no target, so the window is
    used; run policy probes one at a time)."""
    pid, kind, desc, fn = probe
    mark = echo_mark(direct)
    resps = send(ep, fn(tok, ep.host_header))
    log = echo_log(direct, mark)["requests"]
    reqs = [r for r in log if tok in r.get("target", "")]
    return {"statuses": [r.status for r in resps],
            "from_echo": [bool(r.body.startswith(b"{")) for r in resps],
            "parsed": reqs,
            "smuggled": [r["target"] for r in reqs if "/smuggled-" in r["target"]],
            "forwarded": any(f"/probe-{tok}" in r["target"] for r in reqs),
            "rejected_at_origin": [r["rejected"] for r in log if r.get("rejected")]}
