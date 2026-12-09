"""Minimal toxiproxy REST client (https://github.com/Shopify/toxiproxy, API v2).

Fault path: middlebox faults listener -> toxiproxy (toxi_listen, 24000+k) -> tapB (20000+k) -> backend.
One proxy per backend, named mb-<backend>. Toxics are per proxy and shared by every connection
through it, so fault tests must not run concurrently with each other (marker `faults`).
"""
import json
import time
import urllib.error
import urllib.request


class Toxi:
    def __init__(self, api="127.0.0.1:8474"):
        self.base = f"http://{api}"
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with self._opener.open(req, timeout=10) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"toxiproxy {method} {path}: {e.code} {e.read()[:200]!r}") from None
        return json.loads(raw) if raw else None

    def alive(self):
        try:
            self._call("GET", "/version")
            return True
        except (OSError, RuntimeError):
            return False

    def ensure(self, name, listen, upstream):
        """Create or re-point proxy `name`; enabled, without toxics."""
        proxies = self._call("GET", "/proxies") or {}
        p = proxies.get(name)
        if p and (p["listen"] != listen or p["upstream"] != upstream):
            self._call("DELETE", f"/proxies/{name}")
            p = None
        if not p:
            self._call("POST", "/proxies", {"name": name, "listen": listen, "upstream": upstream, "enabled": True})
        self.clear(name)
        self.enable(name, True)
        return name

    def clear(self, name):
        for t in self._call("GET", f"/proxies/{name}/toxics") or []:
            self._call("DELETE", f"/proxies/{name}/toxics/{t['name']}")

    def enable(self, name, on=True):
        p = self._call("GET", f"/proxies/{name}")
        self._call("POST", f"/proxies/{name}", {"listen": p["listen"], "upstream": p["upstream"], "enabled": on})

    def bounce(self, name, pause=0.3):
        """Disable then enable: closes every open connection through the proxy (stale pooled
        connections on the middlebox side), then accepts new ones again."""
        self.enable(name, False)
        time.sleep(pause)
        self.enable(name, True)

    def toxic(self, name, kind, stream="downstream", toxicity=1.0, **attributes):
        """Add a toxic. stream: downstream = backend->middlebox (responses), upstream = requests."""
        tname = f"{kind}-{stream}-{int(time.time() * 1000) % 10**8}"
        self._call("POST", f"/proxies/{name}/toxics", {"name": tname, "type": kind, "stream": stream,
                                                        "toxicity": toxicity, "attributes": attributes})
        return tname

    def remove(self, name, toxic):
        self._call("DELETE", f"/proxies/{name}/toxics/{toxic}")
