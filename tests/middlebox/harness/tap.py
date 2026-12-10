#!/usr/bin/env python3
"""Recording TCP tap for HTTP/1.1, plus the "null" middlebox.

Derived from tests/lab/t5_proxy.py. Bytes are forwarded unchanged in both directions. Each
connection's two streams are also parsed passively, and every request/response pair is
recorded: request line, headers verbatim (order and case kept), body length and SHA-256 (raw as
framed, and de-chunked payload), chunk/trailer details, interim 1xx responses and timestamps.

One process serves many listeners. Records are kept in memory (bounded) and served by a small
control API, so tests can ask "what did the backend actually receive?":

    GET  /records?after=SEQ[&listener=NAME][&contains=SUBSTR]   -> {"last": N, "records": [...]}
    POST /listen?name=NAME&to=HOST:PORT[&bind=HOST:PORT]         -> start a recording listener (port 0 = free)
    POST /unlisten?name=NAME
    GET  /mark                                                  -> {"last": N}
    GET  /stats[?listener=NAME]                                 -> per-listener connection/request counts
    POST /upstream?listener=NAME&to=HOST:PORT                   -> retarget a listener
    POST /reset                                                 -> clear records and counters

usage:
    tap.py --control 127.0.0.1:29999 --listen NAME=BIND_HOST:PORT=UP_HOST:PORT [--listen ...]
    tap.py --no-record --listen ...          # pure byte forwarder (the "null" middlebox)
"""
import argparse
import asyncio
import collections
import hashlib
import itertools
import json
import os
import sys
import time
import urllib.parse

PREFIX = 2048
MAX_RECORDS = 200000
CONN_IDS = itertools.count(1)
SEQ = itertools.count(1)


class MsgParser:
    """Incremental passive HTTP/1.1 message parser. feed(bytes) -> list of finished messages."""

    def __init__(self, is_response, method_queue=None):
        self.buf = b""
        self.is_response = is_response
        self.mq = method_queue
        self.state = "head"
        self.cur = None
        self.remaining = 0
        self.head_cb = None
        self.broken = False

    def _new(self, start, hdrs):
        return {"start": start, "headers": hdrs, "t_head": time.time(), "body_prefix": b"",
                "body_len": 0, "payload_len": 0, "framing": None, "_raw": hashlib.sha256(),
                "_payload": hashlib.sha256(), "chunk_sizes": [], "trailers": []}

    def feed(self, data):
        if self.broken:
            return []
        self.buf += data
        out = []
        while True:
            if self.state == "head":
                i = self.buf.find(b"\r\n\r\n")
                if i < 0:
                    if len(self.buf) > 1 << 20:
                        raise ValueError("header block > 1 MiB")
                    break
                head = self.buf[:i].decode("latin1")
                self.buf = self.buf[i + 4:]
                lines = head.split("\r\n")
                hdrs = []
                for ln in lines[1:]:
                    n, _, v = ln.partition(":")
                    hdrs.append([n, v.strip(" \t")])
                self.cur = self._new(lines[0], hdrs)
                if not self.is_response and self.head_cb:
                    self.head_cb(self.cur)
                hl = {}
                for n, v in hdrs:
                    hl.setdefault(n.lower(), v)
                te = hl.get("transfer-encoding", "").lower()
                if self.is_response:
                    code = int(lines[0].split()[1])
                    if 100 <= code < 200:
                        self.cur["framing"] = "interim"
                        out.append(self._seal(self.cur))
                        self.cur = None
                        continue
                    meth = self.mq[0] if self.mq else "GET"
                    if meth == "HEAD" or code in (204, 304):
                        self.cur["framing"] = "none"
                        self._finish(out)
                        continue
                if "chunked" in te:
                    self.cur["framing"] = "chunked"
                    self.state = "chunk-size"
                elif "content-length" in hl:
                    self.cur["framing"] = "cl"
                    self.remaining = int(hl["content-length"].split(",")[0])
                    if self.remaining == 0:
                        self._finish(out)
                        continue
                    self.state = "body"
                elif self.is_response:
                    self.cur["framing"] = "close"
                    self.state = "until-close"
                else:
                    self.cur["framing"] = "none"
                    self._finish(out)
                    continue
            elif self.state == "body":
                if not self.buf:
                    break
                take = self.buf[:self.remaining]
                self.buf = self.buf[len(take):]
                self._body(take, payload=True)
                self.remaining -= len(take)
                if self.remaining == 0:
                    self._finish(out)
            elif self.state == "until-close":
                if not self.buf:
                    break
                self._body(self.buf, payload=True)
                self.buf = b""
            elif self.state == "chunk-size":
                i = self.buf.find(b"\r\n")
                if i < 0:
                    break
                line = self.buf[:i + 2]
                self.buf = self.buf[i + 2:]
                self._body(line, payload=False)
                size = int(line.split(b";")[0].strip() or b"0", 16)
                if len(self.cur["chunk_sizes"]) < 64:
                    self.cur["chunk_sizes"].append(size)
                self.cur["chunk_count"] = self.cur.get("chunk_count", 0) + 1
                if size == 0:
                    self.state = "trailer"
                else:
                    self.remaining = size
                    self.state = "chunk-data"
            elif self.state == "chunk-data":
                if not self.buf:
                    break
                take = self.buf[:self.remaining]
                self.buf = self.buf[len(take):]
                self._body(take, payload=True)
                self.remaining -= len(take)
                if self.remaining == 0:
                    self.state = "chunk-crlf"
            elif self.state == "chunk-crlf":
                if len(self.buf) < 2:
                    break
                self._body(self.buf[:2], payload=False)
                self.buf = self.buf[2:]
                self.state = "chunk-size"
            elif self.state == "trailer":
                i = self.buf.find(b"\r\n")
                if i < 0:
                    break
                line = self.buf[:i + 2]
                self.buf = self.buf[i + 2:]
                self._body(line, payload=False)
                if line == b"\r\n":
                    self._finish(out)
                else:
                    self.cur["trailers"].append(line[:-2].decode("latin1"))
        return out

    def _body(self, b, payload):
        c = self.cur
        if c["body_len"] == 0:
            c["t_body"] = time.time()
        if len(c["body_prefix"]) < PREFIX:
            c["body_prefix"] += b[:PREFIX - len(c["body_prefix"])]
        c["body_len"] += len(b)
        c["_raw"].update(b)
        if payload:
            c["payload_len"] += len(b)
            c["_payload"].update(b)

    @staticmethod
    def _seal(c):
        c["body_sha256"] = c.pop("_raw").hexdigest()
        c["payload_sha256"] = c.pop("_payload").hexdigest()
        c["t_done"] = time.time()
        return c

    def _finish(self, out):
        out.append(self._seal(self.cur))
        self.cur = None
        self.state = "head"
        if self.is_response and self.mq:
            self.mq.pop(0)

    def flush(self):
        if self.cur is not None:
            c = self._seal(self.cur)
            c["incomplete"] = True
            self.cur = None
            return [c]
        return []


def jsonable(m):
    if m is None:
        return None
    m = {k: v for k, v in m.items() if not k.startswith("_")}
    if "body_prefix" in m:
        m["body_prefix"] = m["body_prefix"].decode("latin1")
    return m


class Store:
    def __init__(self):
        self.records = collections.deque(maxlen=MAX_RECORDS)
        self.stats = collections.defaultdict(lambda: {"conns": 0, "requests": 0, "open": 0})

    def add(self, rec):
        rec["seq"] = next(SEQ)
        self.records.append(rec)

    def last(self):
        return self.records[-1]["seq"] if self.records else 0


STORE = Store()


SUITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Listener:
    def __init__(self, name, bind, upstream, record=True, tls=None):
        self.name, self.bind, self.upstream, self.record = name, bind, upstream, record
        # tls: {"cert", "key", "ca"} paths relative to the suite root. The listener terminates the
        # client's TLS with cert/key and re-originates TLS to the upstream, verified with ca; the
        # records hold the plaintext HTTP in between (client matrix over TLS, decision Q8).
        self.tls = tls
        self.server_ctx = self.client_ctx = None
        if tls:
            import ssl
            path = lambda x: x if os.path.isabs(x) else os.path.join(SUITE, x)  # noqa: E731
            self.server_ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
            self.server_ctx.load_cert_chain(path(tls["cert"]), path(tls["key"]))
            self.client_ctx = ssl.create_default_context(cafile=path(tls["ca"]))


class Conn:
    def __init__(self, lst, peer):
        self.id = next(CONN_IDS)
        self.lst = lst
        self.peer = peer
        self.methods = []
        self.reqs = []
        self.reqp = MsgParser(False)
        self.respp = MsgParser(True, self.methods)
        self.reqp.head_cb = self.on_head
        self.n = 0

    def _log(self, rec):
        rec.update(listener=self.lst.name, conn=self.id, conn_req=rec.get("conn_req"), peer=self.peer)
        STORE.add(rec)

    def on_head(self, m):
        self.n += 1
        m["conn_req"] = self.n
        STORE.stats[self.lst.name]["requests"] += 1
        self.methods.append(m["start"].split(" ", 1)[0])
        self.reqs.append(m)

    def on_req(self, msgs):
        for m in msgs:
            m["complete"] = True
        self._emit()

    def _emit(self):
        while self.reqs and self.reqs[0].get("complete") and "_resp" in self.reqs[0]:
            r = self.reqs.pop(0)
            resp = r.pop("_resp")
            self._log({"request": jsonable(r), "response": jsonable(resp), "conn_req": r.get("conn_req")})

    def on_resp(self, msgs):
        for m in msgs:
            target = next((r for r in self.reqs if "_resp" not in r), None)
            if target is None:
                self._log({"orphan_response": jsonable(m)})
                continue
            if m["framing"] == "interim":
                target.setdefault("interim", []).append({"status": m["start"], "t": m["t_head"]})
                continue
            m["final_before_body_done"] = not target.get("complete", False)
            target["_resp"] = m
        self._emit()

    async def run(self, cr, cw):
        uh, _, up = self.lst.upstream.rpartition(":")
        try:
            if self.lst.client_ctx is not None:
                br, bw = await asyncio.open_connection(uh, int(up), ssl=self.lst.client_ctx, server_hostname=uh)
            else:
                br, bw = await asyncio.open_connection(uh, int(up))
        except OSError as e:
            if self.lst.record:
                self._log({"upstream_error": repr(e)})
            cw.close()
            return
        st = STORE.stats[self.lst.name]
        st["conns"] += 1
        st["open"] += 1
        rec = self.lst.record

        async def pump(src, dst, parser, cb):
            try:
                while True:
                    d = await src.read(262144)
                    if not d:
                        break
                    dst.write(d)
                    await dst.drain()
                    if rec and not parser.broken:
                        try:
                            cb(parser.feed(d))
                        except Exception as e:  # never break forwarding because of the recorder
                            self._log({"parse_error": repr(e), "side": "response" if parser.is_response else "request"})
                            parser.broken = True
            except (ConnectionError, OSError):
                pass
            finally:
                try:
                    dst.write_eof()
                except Exception:
                    pass

        await asyncio.gather(pump(cr, bw, self.reqp, self.on_req), pump(br, cw, self.respp, self.on_resp))
        st["open"] -= 1
        if rec:
            self.on_resp(self.respp.flush())
            for m in self.reqp.flush():
                m["complete"] = False
            for r in self.reqs:
                resp = r.pop("_resp", None)
                self._log({"request": jsonable(r), "response": jsonable(resp), "conn_req": r.get("conn_req"),
                           "no_response": resp is None})
        for w in (cw, bw):
            try:
                w.close()
            except Exception:
                pass


# ------------------------------------------------------------------ control API
async def control(cr, cw, listeners):
    try:
        line = (await cr.readline()).decode("latin1")
        while (await cr.readline()) not in (b"\r\n", b"\n", b""):
            pass
        method, target, _ = line.split(" ", 2)
        u = urllib.parse.urlsplit(target)
        q = dict(urllib.parse.parse_qsl(u.query))
        code, body = 200, {}
        if u.path == "/records":
            after = int(q.get("after", 0))
            name = q.get("listener")
            sub = q.get("contains")
            recs = []
            for r in STORE.records:
                if r["seq"] <= after or (name and r["listener"] != name):
                    continue
                if sub and sub not in json.dumps(r.get("request") or {}):
                    continue
                recs.append(r)
            body = {"last": STORE.last(), "records": recs}
        elif u.path == "/mark":
            body = {"last": STORE.last()}
        elif u.path == "/stats":
            body = {k: dict(v) for k, v in STORE.stats.items() if not q.get("listener") or k == q["listener"]}
        elif u.path == "/upstream" and method == "POST":
            lst = listeners.get(q.get("listener"))
            if not lst:
                code, body = 404, {"error": "no such listener"}
            else:
                lst.upstream = q["to"]
                body = {"listener": lst.name, "upstream": lst.upstream}
        elif u.path == "/listen" and method == "POST":
            # dynamic recording listener, e.g. a per-run client-side tap in front of one middlebox
            name, to = q.get("name"), q.get("to")
            if not name or not to:
                code, body = 400, {"error": "name and to are required"}
            elif name in listeners:
                lst = listeners[name]
                lst.upstream = to
                body = {"listener": name, "bind": lst.bind, "upstream": to, "existing": True}
            else:
                tls = ({"cert": q.get("cert", "lab/tls/out/server.crt"), "key": q.get("key", "lab/tls/out/server.key"),
                        "ca": q.get("ca", "lab/tls/out/ca.crt")} if q.get("tls") == "1" else None)
                lst = Listener(name, q.get("bind", "127.0.0.1:0"), to, tls=tls)
                listeners[name] = lst
                await start_listener(lst)
                body = {"listener": name, "bind": lst.bind, "upstream": to}
        elif u.path == "/unlisten" and method == "POST":
            lst = listeners.pop(q.get("name", ""), None)
            srv = SERVERS.pop(q.get("name", ""), None)
            if srv:
                srv.close()
            body = {"removed": bool(lst)}
        elif u.path == "/listeners":
            body = {n: {"bind": l.bind, "upstream": l.upstream} for n, l in listeners.items()}
        elif u.path == "/reset" and method == "POST":
            STORE.records.clear()
            STORE.stats.clear()
        else:
            code, body = 404, {"error": "not found"}
        data = json.dumps(body).encode()
        cw.write(f"HTTP/1.1 {code} X\r\nContent-Type: application/json\r\nContent-Length: {len(data)}\r\n"
                 f"Connection: close\r\n\r\n".encode() + data)
        await cw.drain()
    except Exception as e:  # noqa: BLE001
        try:
            cw.write(f"HTTP/1.1 500 X\r\nConnection: close\r\nContent-Length: {len(repr(e))}\r\n\r\n{e!r}".encode())
        except Exception:
            pass
    finally:
        cw.close()


SERVERS = {}


async def start_listener(lst):
    """Start serving a Listener; returns the bound port (bind port 0 picks a free one)."""
    bh, _, bp = lst.bind.rpartition(":")

    async def handle(cr, cw, lst=lst):
        peer = cw.get_extra_info("peername")
        await Conn(lst, f"{peer[0]}:{peer[1]}" if peer else "").run(cr, cw)

    srv = await asyncio.start_server(handle, bh, int(bp), limit=1 << 20, ssl=lst.server_ctx)
    SERVERS[lst.name] = srv
    port = srv.sockets[0].getsockname()[1]
    lst.bind = f"{bh}:{port}"
    print(f"listen {lst.name} {lst.bind} -> {lst.upstream}", flush=True)
    return port


async def main(args):
    listeners = {}
    servers = []
    for spec in args.listen:
        name, bind, up = spec.split("=", 2)
        lst = Listener(name, bind, up, record=not args.no_record)
        listeners[name] = lst
        await start_listener(lst)
        servers.append(SERVERS[name])
    if args.control:
        ch, _, cp = args.control.rpartition(":")
        servers.append(await asyncio.start_server(lambda r, w: control(r, w, listeners), ch, int(cp)))
        print(f"control {args.control}", flush=True)
    await asyncio.gather(*(s.serve_forever() for s in servers))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", action="append", default=[], help="NAME=BIND_HOST:PORT=UP_HOST:PORT")
    ap.add_argument("--control", default=None, help="HOST:PORT for the control API")
    ap.add_argument("--no-record", action="store_true", help="forward only (null middlebox)")
    a = ap.parse_args()
    if not a.listen:
        ap.error("at least one --listen")
    try:
        asyncio.run(main(a))
    except KeyboardInterrupt:
        sys.exit(0)
