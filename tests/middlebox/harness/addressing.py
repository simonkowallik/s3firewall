"""Bucket addressing forms ("every way S3 can be addressed").

A style maps (endpoint, bucket, key) to the Host header, the path that is signed, and the
request-target written on the request line. Backends are configured with the lab domain
(default s3.mb.test, see lab/docker-compose.yml), so virtual-hosted requests can be sent to
the endpoint's IP with Host: <bucket>.s3.mb.test. No DNS is needed for raw requests; real clients
need resolution (see harness/hosts.py).

Styles:
  path            Host: <endpoint host:port>        /<bucket>/<key>      (IP-literal, path-style)
  path-domain     Host: s3.mb.test:<port>           /<bucket>/<key>
  path-noport     Host: s3.mb.test                  /<bucket>/<key>      (port omitted from Host)
  vhost           Host: <bucket>.s3.mb.test:<port>  /<key>
  vhost-noport    Host: <bucket>.s3.mb.test         /<key>
  vhost-dot       Host: <bucket>.s3.mb.test.:<port> /<key>               (absolute FQDN, trailing dot)
  vhost-upper     Host: <BUCKET>.S3.MB.TEST:<port>  /<key>               (host is case-insensitive)
  path-absolute   absolute-form target http://s3.mb.test:<port>/<bucket>/<key>, Host: same authority
  vhost-absolute  absolute-form target http://<bucket>.s3.mb.test:<port>/<key>

SigV4 signs the Host value as sent and the path (not the absolute-form target). SigV2 signs
/<bucket>/<key> regardless of the style.
"""
import urllib.parse

STYLES = ["path", "path-domain", "path-noport", "vhost", "vhost-noport", "vhost-dot", "vhost-upper",
          "path-absolute", "vhost-absolute"]
CORE_STYLES = ["path", "vhost"]
VHOST_STYLES = {s for s in STYLES if s.startswith("vhost")}


def qkey(k):
    return urllib.parse.quote(k, safe="/-_.~")


class Loc:
    def __init__(self, host, path, target=None, v2_resource=None):
        self.host, self.path, self.target, self.v2_resource = host, path, target, v2_resource

    def kw(self, query=""):
        t = None
        if self.target:
            t = self.target + ("?" + query if query else "")
        return {"host_hdr": self.host, "target": t, "sigv2_resource": self.v2_resource}


def locate(ep, style, bucket=None, key=None, domain="s3.mb.test", raw_key=False, bucket_slash=False):
    """Return a Loc. bucket=None addresses the service root (ListBuckets).

    key is percent-encoded unless raw_key=True (then it is sent byte-exact).
    bucket_slash=True writes bucket-level paths with a trailing slash (/bucket/ as s3cmd, minio-go
    and JS v3 send them); virtual-hosted bucket paths are always "/"."""
    k = "" if key is None else (key if raw_key else qkey(key))
    port = ep.port
    hp = f"{domain}:{port}"
    bpath = (f"/{bucket}/" if bucket_slash else f"/{bucket}") if bucket else "/"
    full = f"/{bucket}/{k}" if (bucket and key is not None) else bpath
    v2 = full
    if style == "path":
        return Loc(ep.host_header, full, v2_resource=v2)
    if style == "path-domain":
        return Loc(hp, full, v2_resource=v2)
    if style == "path-noport":
        return Loc(domain, full, v2_resource=v2)
    if style == "path-absolute":
        return Loc(hp, full, target=f"http://{hp}{full}", v2_resource=v2)
    if not bucket:  # service-level request: virtual-hosted styles fall back to the bare domain
        return Loc(hp, "/", v2_resource="/")
    vpath = "/" + k if key is not None else "/"
    v2 = f"/{bucket}/" + (k if key is not None else "")
    if style == "vhost":
        return Loc(f"{bucket}.{hp}", vpath, v2_resource=v2)
    if style == "vhost-noport":
        return Loc(f"{bucket}.{domain}", vpath, v2_resource=v2)
    if style == "vhost-dot":
        return Loc(f"{bucket}.{domain}.:{port}", vpath, v2_resource=v2)
    if style == "vhost-upper":
        return Loc(f"{bucket}.{domain}".upper() + f":{port}", vpath, v2_resource=v2)
    if style == "vhost-absolute":
        return Loc(f"{bucket}.{hp}", vpath, target=f"http://{bucket}.{hp}{vpath}", v2_resource=v2)
    raise ValueError(style)
