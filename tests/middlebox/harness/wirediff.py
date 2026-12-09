"""Wire-transparency oracle for a transport-only middlebox.

Compares a request as the client sent it with the same request as the backend received it (from
the backend-side tap), and likewise for the response. A transport-only middlebox may change only
hop-by-hop matters:

  allowed  : hop-by-hop headers (Connection, Keep-Alive, Proxy-Connection, TE, Upgrade, Trailer,
             Proxy-*, and headers named in Connection), header-name case, the order of headers with
             distinct names, re-chunking of HTTP Transfer-Encoding: chunked (payload unchanged),
             and added headers from the allow-list (Via, X-Forwarded-*, ...; never x-amz-*).
  forbidden: any change to the request line (method, target bytes, version), Host, values or order
             of duplicate headers, any x-amz-* / Authorization / Content-* / Expect header,
             the payload bytes, HTTP trailers, framing type (CL <-> chunked) unless allow_reframe.
"""
import hashlib

HOP = {"connection", "keep-alive", "proxy-connection", "te", "upgrade", "trailer", "proxy-authenticate",
       "proxy-authorization"}


def parse_message(data, is_response=False, method="GET"):
    """Parse request/response bytes into the same shape as a tap record."""
    i = data.find(b"\r\n\r\n")
    head, rest = data[:i].decode("latin1"), data[i + 4:]
    lines = head.split("\r\n")
    hdrs = []
    for ln in lines[1:]:
        n, _, v = ln.partition(":")
        hdrs.append([n, v.strip(" \t")])
    hl = {n.lower(): v for n, v in reversed(hdrs)}
    rec = {"start": lines[0], "headers": hdrs, "trailers": []}
    if "chunked" in hl.get("transfer-encoding", "").lower():
        rec["framing"] = "chunked"
        payload, pos = b"", 0
        while True:
            j = rest.index(b"\r\n", pos)
            size = int(rest[pos:j].split(b";")[0].strip() or b"0", 16)
            pos = j + 2
            if size == 0:
                while True:
                    j = rest.index(b"\r\n", pos)
                    if j == pos:
                        pos += 2
                        break
                    rec["trailers"].append(rest[pos:j].decode("latin1"))
                    pos = j + 2
                break
            payload += rest[pos:pos + size]
            pos += size + 2
        raw = rest[:pos]
    elif "content-length" in hl:
        rec["framing"] = "cl"
        n = int(hl["content-length"])
        raw = payload = rest[:n]
    else:
        rec["framing"] = "none" if not is_response else "close"
        raw = payload = b"" if not is_response else rest
    rec["body_len"], rec["payload_len"] = len(raw), len(payload)
    rec["body_sha256"] = hashlib.sha256(raw).hexdigest()
    rec["payload_sha256"] = hashlib.sha256(payload).hexdigest()
    return rec


def _hop_names(hdrs):
    names = set(HOP)
    for n, v in hdrs:
        if n.lower() == "connection":
            names |= {t.strip().lower() for t in v.split(",") if t.strip()}
        if n.lower().startswith("proxy-"):
            names.add(n.lower())
    return names


def _group(hdrs, drop):
    g = {}
    for n, v in hdrs:
        ln = n.lower()
        if ln in drop:
            continue
        g.setdefault(ln, []).append(v.strip(" \t"))
    return g


def diff_headers(sent, recv, allow_added=(), allow_reframe=False):
    """Return a list of human-readable differences between two header lists."""
    drop = _hop_names(sent) | _hop_names(recv)
    if allow_reframe:
        drop |= {"transfer-encoding", "content-length"}
    if any(n.lower() == "transfer-encoding" for n, _ in sent):
        # RFC 9112 6.3: a message with both is framed by Transfer-Encoding, and an intermediary
        # MUST remove Content-Length before forwarding it. Dropping it is allowed; changing or
        # adding it is not. (If the client signed Content-Length, the differential oracle sees
        # the backend reject the signature.)
        if not any(n.lower() == "content-length" for n, _ in recv):
            drop |= {"content-length"}
    gs, gr = _group(sent, drop), _group(recv, drop)
    out = []
    for n in sorted(set(gs) | set(gr)):
        a, b = gs.get(n), gr.get(n)
        if a == b:
            continue
        if a is None:
            if n in allow_added and not n.startswith("x-amz-"):
                continue
            out.append(f"header added: {n}: {b}")
        elif b is None:
            out.append(f"header removed: {n}: {a}")
        elif sorted(a) == sorted(b):
            out.append(f"duplicate header reordered: {n}: {a} -> {b}")
        elif len(a) > 1 and len(b) == 1 and b[0].replace(" ", "") == ",".join(a).replace(" ", ""):
            out.append(f"duplicate headers merged: {n}: {a} -> {b}")
        else:
            out.append(f"header changed: {n}: {a} -> {b}")
    return out


def _trailers(rec):
    """Trailer fields with case-folded names (field names are case-insensitive, RFC 9110 5.1)."""
    out = []
    for t in rec.get("trailers") or []:
        n, _, v = t.partition(":")
        out.append(n.lower() + ":" + v.strip(" \t"))
    return out


def diff_message(sent, recv, allow_added=(), allow_reframe=False, check_start=True):
    """sent/recv: tap-shaped records. Returns a list of differences (empty = transparent)."""
    out = []
    if recv is None:
        return ["message not seen on the far side"]
    if check_start:
        a, b = sent["start"].rsplit(" ", 1), recv["start"].rsplit(" ", 1)
        if a[0] != b[0]:  # method + request-target must be byte-identical; the version is hop-by-hop
            out.append(f"request line changed: {sent['start']!r} -> {recv['start']!r}")
    out += diff_headers(sent["headers"], recv["headers"], allow_added, allow_reframe)
    fs, fr = sent.get("framing"), recv.get("framing")
    if fs != fr and not allow_reframe and not ({fs, fr} <= {"none", "cl"} and sent.get("payload_len", 0) == 0):
        out.append(f"framing changed: {fs} -> {fr}")
    if sent.get("payload_sha256") != recv.get("payload_sha256"):
        out.append(f"payload changed: len {sent.get('payload_len')} -> {recv.get('payload_len')}")
    if _trailers(sent) != _trailers(recv):
        out.append(f"trailers changed: {sent.get('trailers')} -> {recv.get('trailers')}")
    if recv.get("incomplete"):
        out.append("message incomplete on the far side")
    return out


def resp_record(resp):
    """Turn a rawhttp.Resp (client view, body already de-chunked) into a tap-shaped record."""
    te = (resp.header("Transfer-Encoding") or "").lower()
    return {"start": resp.raw_head.split(b"\r\n", 1)[0].decode("latin1") if resp.raw_head else f"HTTP/1.1 {resp.status}",
            "headers": [list(h) for h in resp.headers],
            "framing": "chunked" if "chunked" in te else ("cl" if resp.header("Content-Length") is not None else "none"),
            "payload_len": len(resp.body), "payload_sha256": hashlib.sha256(resp.body).hexdigest(),
            "trailers": []}


def diff_response(client_resp, tap_resp, allow_added=("via",), allow_reframe=False):
    """Client-side response (rawhttp.Resp) vs the response the backend sent (tap record)."""
    if tap_resp is None:
        return ["backend response not recorded"]
    c = resp_record(client_resp)
    out = []
    cs, ts = c["start"].split(" ", 2), tap_resp["start"].split(" ", 2)
    if cs[1:2] != ts[1:2]:
        out.append(f"status changed: {tap_resp['start']!r} -> {c['start']!r}")
    out += diff_headers(tap_resp["headers"], c["headers"], allow_added, allow_reframe)
    if tap_resp.get("framing") in ("cl", "chunked", "close") and c["payload_sha256"] != tap_resp.get("payload_sha256"):
        out.append(f"response payload changed: len {tap_resp.get('payload_len')} -> {c['payload_len']}")
    if tap_resp.get("incomplete"):
        out.append("backend response incomplete")
    return out


def _hget(hdrs, name):
    return next((v for n, v in hdrs if n.lower() == name), "")


def request_key(req):
    """Identity of one request across the two taps: request line + signature material + payload."""
    h = req.get("headers") or []
    return (req.get("start", "").rsplit(" ", 1)[0], _hget(h, "authorization"), _hget(h, "x-amz-date"),
            req.get("payload_sha256"))


def pair(client_recs, backend_recs):
    """Pair client-side tap records with backend-side tap records of the same request.
    Returns (pairs, unmatched_client_records)."""
    pool = {}
    for r in backend_recs:
        if r.get("request"):
            pool.setdefault(request_key(r["request"]), []).append(r)
    pairs, missing = [], []
    for c in client_recs:
        if not c.get("request"):
            continue
        lst = pool.get(request_key(c["request"]))
        if lst:
            pairs.append((c, lst.pop(0)))
        else:
            missing.append(c)
    return pairs, missing


def diff_recorded_response(backend_resp, client_resp, allow_added=("via",), allow_reframe=False):
    """Backend-side recorded response vs client-side recorded response (both tap records)."""
    if backend_resp is None or client_resp is None:
        return [] if backend_resp is None and client_resp is None else ["response missing on one side"]
    out = []
    bs, cs = backend_resp["start"].split(" ", 2), client_resp["start"].split(" ", 2)
    if bs[1:2] != cs[1:2]:
        out.append(f"status changed: {backend_resp['start']!r} -> {client_resp['start']!r}")
    out += diff_headers(backend_resp["headers"], client_resp["headers"], allow_added, allow_reframe)
    if backend_resp.get("payload_sha256") != client_resp.get("payload_sha256") and not client_resp.get("incomplete"):
        out.append(f"response payload changed: len {backend_resp.get('payload_len')} -> {client_resp.get('payload_len')}")
    return out


def wire_mode(req):
    """Summary of how a client framed one request (for the client wire-mode table)."""
    h = req.get("headers") or []
    host = _hget(h, "host")
    return {"op": req.get("start", "").split(" ", 1)[0], "sha": _hget(h, "x-amz-content-sha256")[:80] or None,
            "te": "chunked" in _hget(h, "transfer-encoding").lower(), "cl": bool(_hget(h, "content-length")),
            "expect": _hget(h, "expect") or None, "md5": bool(_hget(h, "content-md5")),
            "checksum": sorted({n.lower() for n, _ in h if n.lower().startswith("x-amz-checksum-")}) or None,
            "auth": (_hget(h, "authorization").split(" ", 1)[0] or ("presigned" if "X-Amz-Signature" in req.get("start", "") or "Signature=" in req.get("start", "") else None)),
            "host": host, "ua": _hget(h, "user-agent")[:80] or None, "trailers": req.get("trailers") or None,
            "interim": [i.get("status", "")[9:12] for i in req.get("interim") or []] or None}
