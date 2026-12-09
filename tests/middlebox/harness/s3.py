"""Small S3 helper on top of rawhttp: one endpoint + one identity, plain operations used by
fixtures and oracles (bucket lifecycle, put/get/list, recursive cleanup)."""
import re
import urllib.parse
import xml.etree.ElementTree as ET

from . import addressing, rawhttp

NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"


def q(s):
    return urllib.parse.quote(s, safe="/-_.~")


def xml_find_all(body, tag):
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return []
    return [e for e in root.iter() if e.tag.rsplit("}", 1)[-1] == tag]


def xml_text(el, tag):
    for c in el:
        if c.tag.rsplit("}", 1)[-1] == tag:
            return c.text
    return None


class S3:
    """One endpoint + identity + addressing style (harness/addressing.py)."""

    def __init__(self, ep, creds, style="path", domain="s3.mb.test"):
        self.ep, self.creds, self.style, self.domain = ep, creds, style, domain

    def with_style(self, style):
        return S3(self.ep, self.creds, style, self.domain)

    def at(self, b=None, k=None, raw_key=False, bucket_slash=False):
        return addressing.locate(self.ep, self.style, b, k, self.domain, raw_key, bucket_slash)

    # raw path (byte-exact, path-style unless host_hdr/target given)
    def build(self, method, path, query="", headers=(), body=b"", **kw):
        return rawhttp.build(self.ep, method, path, query, headers, body, creds=self.creds, **kw)

    def req(self, method, path, query="", headers=(), body=b"", timeout=120, **kw):
        data = self.build(method, path, query, headers, body, **kw)
        return rawhttp.send(self.ep, data, timeout=timeout, method=method)

    # addressed by (bucket, key) in this client's style
    def build_at(self, method, b=None, k=None, query="", headers=(), body=b"", raw_key=False,
                 bucket_slash=False, **kw):
        loc = self.at(b, k, raw_key, bucket_slash)
        args = loc.kw(query)
        args.update(kw)
        return rawhttp.build(self.ep, method, loc.path, query, headers, body, creds=self.creds, **args)

    def req_at(self, method, b=None, k=None, query="", headers=(), body=b"", timeout=120, **kw):
        data = self.build_at(method, b, k, query, headers, body, **kw)
        return rawhttp.send(self.ep, data, timeout=timeout, method=method)

    def presign(self, method, b, k=None, expires=3600, extra_query="", v2=False, amzdate=None,
                signed_headers=()):
        """Return (host_hdr, request-target) of a pre-signed URL in this style. signed_headers:
        [(name, value)] signed into the URL besides Host (the request must then send them)."""
        from . import sigv4
        loc = self.at(b, k)
        if v2:
            q = sigv4.presign_v2_query(method, loc.v2_resource, self.creds, expires, extra_query)
        else:
            q = sigv4.presign_query(method, loc.path, loc.host, self.creds, self.ep.region, expires,
                                    amzdate=amzdate, extra_query=extra_query,
                                    signed_extra=[n.lower() for n, _ in signed_headers],
                                    extra_headers=list(signed_headers))
        return loc.host, (loc.target or loc.path) + "?" + q

    # -- buckets
    def create_bucket(self, b, headers=()):
        return self.req_at("PUT", b, headers=headers)

    def head_bucket(self, b):
        return self.req_at("HEAD", b)

    def delete_bucket(self, b):
        return self.req_at("DELETE", b)

    # -- objects
    def put(self, b, k, data=b"", headers=()):
        return self.req_at("PUT", b, k, headers=headers, body=data)

    def get(self, b, k, headers=(), query=""):
        return self.req_at("GET", b, k, query=query, headers=headers)

    def head(self, b, k, headers=()):
        return self.req_at("HEAD", b, k, headers=headers)

    def delete(self, b, k, query=""):
        return self.req_at("DELETE", b, k, query=query)

    def list_keys(self, b, prefix=""):
        keys, token = [], None
        while True:
            qs = "list-type=2&encoding-type=url" + (f"&prefix={q(prefix)}" if prefix else "")
            if token:
                qs += "&continuation-token=" + urllib.parse.quote(token, safe="")
            r = self.req_at("GET", b, query=qs)
            if r.status != 200:
                return None
            keys += [urllib.parse.unquote_plus(e.text or "") for e in xml_find_all(r.body, "Key")]
            t = xml_find_all(r.body, "NextContinuationToken")
            if not t or not t[0].text:
                return keys
            token = t[0].text

    def empty_bucket(self, b):
        """Delete object versions, delete markers, current objects and open multipart uploads."""
        for _ in range(20):
            r = self.req_at("GET", b, query="versions")
            items = []
            if r.status == 200:
                for tag in ("Version", "DeleteMarker"):
                    for e in xml_find_all(r.body, tag):
                        items.append((xml_text(e, "Key"), xml_text(e, "VersionId")))
            if not items:
                break
            for k, v in items:
                self.req_at("DELETE", b, k, query=f"versionId={urllib.parse.quote(v or 'null', safe='')}")
        for k in self.list_keys(b) or []:
            self.delete(b, k)
        r = self.req_at("GET", b, query="uploads")
        if r.status == 200:
            for e in xml_find_all(r.body, "Upload"):
                self.req_at("DELETE", b, xml_text(e, "Key"),
                         query="uploadId=" + urllib.parse.quote(xml_text(e, "UploadId"), safe=""))

    def nuke_bucket(self, b):
        self.empty_bucket(b)
        return self.delete_bucket(b)

    # -- multipart
    def mpu_create(self, b, k, headers=()):
        r = self.req_at("POST", b, k, query="uploads", headers=headers)
        m = re.search(rb"<UploadId>([^<]+)</UploadId>", r.body)
        return (m.group(1).decode() if m else None), r

    def mpu_part(self, b, k, uid, n, data, headers=()):
        return self.req_at("PUT", b, k, query=f"partNumber={n}&uploadId={urllib.parse.quote(uid, safe='')}",
                        headers=headers, body=data)

    def mpu_complete(self, b, k, uid, etags):
        body = "<CompleteMultipartUpload>" + "".join(
            f"<Part><PartNumber>{n}</PartNumber><ETag>{e}</ETag></Part>" for n, e in etags) + \
            "</CompleteMultipartUpload>"
        return self.req_at("POST", b, k, query=f"uploadId={urllib.parse.quote(uid, safe='')}",
                        body=body.encode(), headers=[("Content-Type", "application/xml")])

    def put_multipart(self, b, k, data, part_size):
        uid, r = self.mpu_create(b, k)
        if not uid:
            return r
        etags = []
        for i in range(0, max(len(data), 1), part_size):
            n = i // part_size + 1
            pr = self.mpu_part(b, k, uid, n, data[i:i + part_size])
            if pr.status != 200:
                return pr
            etags.append((n, pr.header("ETag")))
        return self.mpu_complete(b, k, uid, etags)
