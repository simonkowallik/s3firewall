"""Client for the tap control API (harness/tap.py)."""
import json
import time
import urllib.parse
import urllib.request


class TapClient:
    def __init__(self, addr):
        self.base = f"http://{addr}"

    def _get(self, path, **q):
        url = self.base + path + ("?" + urllib.parse.urlencode(q) if q else "")
        with urllib.request.urlopen(url, timeout=10) as r:
            return json.loads(r.read())

    def _post(self, path, **q):
        url = self.base + path + ("?" + urllib.parse.urlencode(q) if q else "")
        rq = urllib.request.Request(url, data=b"", method="POST")
        with urllib.request.urlopen(rq, timeout=10) as r:
            return json.loads(r.read())

    def alive(self):
        try:
            self._get("/mark")
            return True
        except OSError:
            return False

    def mark(self):
        return self._get("/mark")["last"]

    def records(self, after=0, listener=None, contains=None):
        q = {"after": after}
        if listener:
            q["listener"] = listener
        if contains:
            q["contains"] = contains
        return self._get("/records", **q)["records"]

    def wait_for(self, after, listener, contains=None, count=1, timeout=5.0, start=None, host=None):
        """Poll until `count` request records (optionally with this request line and Host value)
        are recorded. Host matters when concurrent runs share a backend-side tap listener: in
        virtual-hosted style the request line does not name the bucket, the Host header does."""
        deadline = time.time() + timeout
        recs = []
        while time.time() < deadline:
            recs = [r for r in self.records(after, listener, contains) if r.get("request")]
            if start is not None:
                recs = [r for r in recs if r["request"]["start"] == start]
            if host is not None:
                recs = [r for r in recs if header(r["request"], "host") == host]
            if len(recs) >= count:
                return recs
            time.sleep(0.05)
        return recs

    def pooling(self, after, listener, contains, expect, timeout=10.0):
        """Backend-side evidence of connection reuse for one test's own requests (identified by a
        unique substring such as its bucket name): {"requests": n, "backend_conns": m}."""
        recs = self.wait_for(after, listener, contains, count=expect, timeout=timeout)
        return {"requests": len(recs), "backend_conns": len({r.get("conn") for r in recs})}

    def stats(self, listener=None):
        return self._get("/stats", **({"listener": listener} if listener else {}))

    def set_upstream(self, listener, to):
        return self._post("/upstream", listener=listener, to=to)

    def listen(self, name, to, bind="127.0.0.1:0", tls=False):
        """Start (or re-point) a recording listener; returns its "host:port". tls=True: the listener
        terminates TLS with the lab certificate and connects to `to` over TLS (lab CA)."""
        kw = {"tls": "1"} if tls else {}
        return self._post("/listen", name=name, to=to, bind=bind, **kw)["bind"]

    def unlisten(self, name):
        return self._post("/unlisten", name=name)

    def listeners(self):
        return self._get("/listeners")


def header(msg, name):
    """First value of header `name` (case-insensitive) in a parsed or recorded message."""
    for h in msg.get("headers") or []:
        if h[0].lower() == name:
            return h[1]
    return None
