"""T5 logging reverse proxy (asyncio).

Forwards bytes unchanged in both directions between a client and one backend, while passively parsing the
HTTP/1.1 streams to log, per request: request line, all headers verbatim (order and case kept), the first
PREFIX bytes of the raw (still-framed) body, total raw body length, framing, and the response status line(s)
including interim 1xx responses, with timestamps (so 100-continue waiting can be seen).

usage: t5_proxy.py LISTEN_PORT BACKEND_PORT LOGFILE.jsonl
"""
import asyncio, json, sys, time, itertools

PREFIX = 300
CONN_IDS = itertools.count(1)


class MsgParser:
    """Incremental passive HTTP/1.1 message parser. feed(bytes) -> list of events."""

    def __init__(self, is_response, method_queue=None):
        self.buf = b""
        self.is_response = is_response
        self.mq = method_queue  # for responses: list of request methods in order
        self.state = "head"
        self.cur = None
        self.remaining = 0
        self.done = []
        self.head_cb = None

    def feed(self, data):
        self.buf += data
        out = []
        while True:
            if self.state == "head":
                i = self.buf.find(b"\r\n\r\n")
                if i < 0:
                    break
                head = self.buf[:i].decode("latin1")
                self.buf = self.buf[i + 4:]
                lines = head.split("\r\n")
                hdrs = []
                for ln in lines[1:]:
                    n, _, v = ln.partition(":")
                    hdrs.append([n, v.strip()])
                self.cur = {"start": lines[0], "headers": hdrs, "t_head": time.time(), "body_prefix": b"",
                            "body_len": 0, "framing": None}
                if not self.is_response and self.head_cb:
                    self.head_cb(self.cur)
                hl = {n.lower(): v for n, v in hdrs}
                te = hl.get("transfer-encoding", "").lower()
                if self.is_response:
                    code = int(lines[0].split()[1])
                    if 100 <= code < 200:
                        self.cur["framing"] = "interim"
                        out.append(self.cur)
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
                else:
                    if self.is_response:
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
                self._body(take)
                self.remaining -= len(take)
                if self.remaining == 0:
                    self._finish(out)
            elif self.state == "until-close":
                if not self.buf:
                    break
                self._body(self.buf)
                self.buf = b""
            elif self.state == "chunk-size":
                i = self.buf.find(b"\r\n")
                if i < 0:
                    break
                line = self.buf[:i + 2]
                self.buf = self.buf[i + 2:]
                self._body(line)
                self.cur.setdefault("http_chunks", []).append(line[:-2].decode("latin1")[:40])
                size = int(line.split(b";")[0].strip() or b"0", 16)
                if size == 0:
                    self.state = "trailer"
                else:
                    self.remaining = size + 2
                    self.state = "chunk-data"
            elif self.state == "chunk-data":
                if not self.buf:
                    break
                take = self.buf[:self.remaining]
                self.buf = self.buf[len(take):]
                self._body(take)
                self.remaining -= len(take)
                if self.remaining == 0:
                    self.state = "chunk-size"
            elif self.state == "trailer":
                i = self.buf.find(b"\r\n")
                if i < 0:
                    break
                line = self.buf[:i + 2]
                self.buf = self.buf[i + 2:]
                self._body(line)
                if line == b"\r\n":
                    self._finish(out)
                else:
                    self.cur.setdefault("http_trailers", []).append(line[:-2].decode("latin1"))
        return out

    def _body(self, b):
        c = self.cur
        if c["body_len"] == 0:
            c["t_body"] = time.time()
        if len(c["body_prefix"]) < PREFIX:
            c["body_prefix"] += b[:PREFIX - len(c["body_prefix"])]
        c["body_len"] += len(b)

    def _finish(self, out):
        out.append(self.cur)
        self.cur = None
        self.state = "head"
        if self.is_response and self.mq:
            self.mq.pop(0)

    def flush(self):
        if self.cur is not None:
            c = self.cur
            c["incomplete"] = True
            self.cur = None
            return [c]
        return []


def jsonable(m):
    m = dict(m)
    if "body_prefix" in m:
        m["body_prefix"] = m["body_prefix"].decode("latin1")
    m.pop("http_chunks", None) if len(m.get("http_chunks", [])) == 0 else None
    if "http_chunks" in m:
        m["http_chunk_count"] = len(m["http_chunks"])
        m["http_chunks"] = m["http_chunks"][:5]
    return m


class Conn:
    def __init__(self, logf, backend_port):
        self.id = next(CONN_IDS)
        self.logf = logf
        self.bp = backend_port
        self.methods = []
        self.reqs = []  # requests awaiting a final response
        self.reqp = MsgParser(False)
        self.respp = MsgParser(True, self.methods)
        self.reqp.head_cb = self.on_head
        self.seq = 0
        self.pending_interim = {}

    def log(self, rec):
        rec["conn"] = self.id
        self.logf.write(json.dumps(rec) + "\n")
        self.logf.flush()

    def on_head(self, m):
        self.seq += 1
        m["seq"] = self.seq
        self.methods.append(m["start"].split(" ", 1)[0])
        self.reqs.append(m)

    def on_req(self, msgs):
        for m in msgs:
            m["complete"] = True
            m["t_done"] = time.time()
        self._emit()

    def _emit(self):
        while self.reqs and self.reqs[0].get("complete") and "_resp" in self.reqs[0]:
            r = self.reqs.pop(0)
            resp = r.pop("_resp")
            self.log({"request": jsonable(r), "response": jsonable(resp)})

    def on_resp(self, msgs):
        for m in msgs:
            target = next((r for r in self.reqs if "_resp" not in r), None)
            if target is None:
                self.log({"orphan_response": jsonable(m)})
                continue
            if m["framing"] == "interim":
                target.setdefault("interim", []).append({"status": m["start"], "t": m["t_head"]})
                continue
            m["final_before_body_done"] = not target.get("complete", False)
            target["_resp"] = m
        self._emit()

    async def run(self, cr, cw):
        try:
            br, bw = await asyncio.open_connection("127.0.0.1", self.bp)
        except OSError as e:
            cw.close()
            return

        async def pump(src, dst, parser, cb):
            try:
                while True:
                    d = await src.read(65536)
                    if not d:
                        break
                    dst.write(d)
                    await dst.drain()
                    try:
                        cb(parser.feed(d))
                    except Exception as e:  # never break forwarding because of the logger
                        self.log({"parse_error": repr(e)})
                        parser.feed = lambda d: []
            except (ConnectionError, OSError):
                pass
            finally:
                try:
                    dst.write_eof()
                except Exception:
                    pass

        await asyncio.gather(pump(cr, bw, self.reqp, self.on_req), pump(br, cw, self.respp, self.on_resp))
        self.on_resp(self.respp.flush())
        self.reqp.flush()
        for r in self.reqs:
            resp = r.pop("_resp", None)
            self.log({"request": jsonable(r), "response": jsonable(resp) if resp else None})
        cw.close()
        bw.close()


async def main(lport, bport, logpath):
    logf = open(logpath, "a")

    async def handle(cr, cw):
        await Conn(logf, bport).run(cr, cw)

    srv = await asyncio.start_server(handle, "127.0.0.1", lport)
    print("listening", lport, "->", bport, flush=True)
    async with srv:
        await srv.serve_forever()


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]))
