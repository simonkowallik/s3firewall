"""S3 request classification and firewall rule evaluation (maintainer decisions 18-22).

Shared by the test oracle (tests/test_rules.py) and the reference firewall
(lab/middlebox/mutant/mutant.py, MUTANT=firewall), so the suite and the reference agree on one
contract: rules/taxonomy.json (operation -> level/action) and rules/scenarios/*.json (rules).
Standard library only: the reference firewall runs in a plain python image.

    info = classify(raw_request_bytes, vhost_domains=("s3.mb.test",))
    decision = evaluate(load_scenario("read-only"), info, listener="mm-silo", client_ip="127.0.0.1")
    decision.allow, decision.reason

Classification reads the request the way an S3 server does: path decoded once, no dot-segment or
double-slash normalization, subresource names matched exactly (case-sensitive), bucket from the
virtual-hosted Host when the Host is <bucket>.<domain>, otherwise from the first path segment.
"""
import base64
import calendar
import fnmatch
import ipaddress
import json
import os
import re
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
RULES_DIR = os.path.join(os.path.dirname(HERE), "rules")
VHOST_DOMAINS = ("s3.mb.test",)
PRESIGN_MAX = 604800
SKEW_MAX = 900


# ------------------------------------------------------------------ parsing
class Request:
    """A parsed HTTP request (enough of it for classification)."""

    def __init__(self, method, target, version, headers, body):
        self.method, self.target, self.version = method, target, version
        self.headers, self.body = headers, body

    def header(self, name):
        n = name.lower()
        return next((v for k, v in self.headers if k.lower() == n), None)


def _dechunk(body):
    out, i = b"", 0
    while i < len(body):
        j = body.find(b"\r\n", i)
        if j < 0:
            break
        size = int(body[i:j].split(b";")[0].strip() or b"0", 16)
        i = j + 2
        if size == 0:
            break
        out += body[i:i + size]
        i += size + 2
    return out


def _aws_dechunk(body):
    out, i = b"", 0
    while i < len(body):
        j = body.find(b"\r\n", i)
        if j < 0:
            break
        try:
            size = int(body[i:j].split(b";")[0].strip() or b"0", 16)
        except ValueError:
            break
        i = j + 2
        if size == 0:
            break
        out += body[i:i + size]
        i += size + 2
    return out


def parse_request(data):
    """Raw request bytes -> Request (body de-chunked; aws-chunked decoded)."""
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.decode("latin1").split("\r\n")
    while lines and not lines[0]:
        lines.pop(0)
    parts = lines[0].split(" ")
    method, target = parts[0], parts[1] if len(parts) > 1 else "/"
    version = parts[2] if len(parts) > 2 else "HTTP/1.0"
    headers = []
    for ln in lines[1:]:
        k, _, v = ln.partition(":")
        headers.append((k.strip(), v.strip(" \t")))
    req = Request(method, target, version, headers, body)
    if "chunked" in (req.header("transfer-encoding") or "").lower():
        body = _dechunk(body)
    if "aws-chunked" in (req.header("content-encoding") or "").lower():
        body = _aws_dechunk(body)
    req.body = body
    return req


def _query(raw):
    """Raw query -> list of (decoded key, decoded value or None)."""
    out = []
    for part in raw.split("&") if raw else []:
        if not part:
            continue
        k, eq, v = part.partition("=")
        out.append((urllib.parse.unquote_plus(k), urllib.parse.unquote_plus(v) if eq else None))
    return out


def _form_fields(req):
    """multipart/form-data -> {field: value} (text fields only, file content skipped)."""
    ct = req.header("content-type") or ""
    m = re.search(r'boundary="?([^";]+)"?', ct)
    if not m:
        return {}
    fields = {}
    for part in req.body.split(b"--" + m.group(1).encode()):
        head, _, val = part.partition(b"\r\n\r\n")
        nm = re.search(rb'name="([^"]+)"', head)
        if not nm or b"filename=" in head:
            continue
        fields[nm.group(1).decode("latin1").lower()] = val.rsplit(b"\r\n", 1)[0].decode("utf-8", "replace")
    return fields


# ------------------------------------------------------------------ taxonomy
_TAX = None


def taxonomy():
    global _TAX
    if _TAX is None:
        raw = json.load(open(os.path.join(RULES_DIR, "taxonomy.json")))
        ops = []
        for e in raw["operations"]:
            if e["op"] == "ADMIN_SUBRESOURCES":
                subs = raw["admin_bucket_subresources" if e["target"] == "bucket" else "admin_object_subresources"]
                for s in subs:
                    for method, action in (("GET", "read"), ("PUT", "write"), ("DELETE", "delete")):
                        ops.append({"op": f"{method.title()}{'Object' if e['target'] == 'object' else 'Bucket'}"
                                          f"{s[0].upper() + s[1:]}",
                                    "match": {"method": [method], "target": e["target"], "sub": [s]},
                                    "level": "admin", "action": action})
                continue
            ops.append(e)
        _TAX = ops
    return _TAX


class Info(dict):
    """Classification result; a dict so it serializes into findings."""
    __getattr__ = dict.get


def _auth(req, query, form):
    """-> (auth kind, identity, expiry info)."""
    q = {k: v for k, v in query}
    ql = {k.lower(): v for k, v in query}
    a = req.header("authorization") or ""
    exp = {}
    if a.startswith("AWS4-HMAC-SHA256"):
        m = re.search(r"Credential=([^/,\s]+)", a)
        exp = {"date": req.header("x-amz-date") or req.header("date")}
        return "header-v4", m.group(1) if m else None, exp
    if a.startswith("AWS4-ECDSA-P256-SHA256"):
        m = re.search(r"Credential=([^/,\s]+)", a)
        exp = {"date": req.header("x-amz-date")}
        return "sigv4a", m.group(1) if m else None, exp
    if a.startswith("AWS "):
        return "header-v2", a[4:].split(":", 1)[0], {"date": req.header("x-amz-date") or req.header("date")}
    alg = ql.get("x-amz-algorithm") or ""
    if alg and ("x-amz-signature" in ql or "x-amz-credential" in ql):
        cred = ql.get("x-amz-credential") or ""
        exp = {"date": ql.get("x-amz-date"), "expires": ql.get("x-amz-expires")}
        return ("presigned-v4a" if "ECDSA" in alg else "presigned-v4"), cred.split("/", 1)[0] or None, exp
    if "AWSAccessKeyId" in q and "Signature" in q:
        return "presigned-v2", q.get("AWSAccessKeyId"), {"expires_epoch": q.get("Expires")}
    if form and "policy" in form and ("x-amz-signature" in form or "signature" in form):
        ident = (form.get("x-amz-credential") or "").split("/", 1)[0] or form.get("awsaccesskeyid")
        exp_at = None
        try:
            exp_at = json.loads(base64.b64decode(form["policy"])).get("expiration")
        except (ValueError, TypeError):
            pass
        return "post-policy", ident, {"policy_expiration": exp_at}
    return "anonymous", None, {}


def _bucket_key(req, vhost_domains):
    """-> (bucket, key, path) per S3 addressing rules. key None for a bucket target."""
    target = req.target
    host = (req.header("host") or "").lower()
    if target.startswith(("http://", "https://")):
        u = urllib.parse.urlsplit(target)
        host, target = u.netloc.lower(), u.path + ("?" + u.query if u.query else "")
    raw_path, _, raw_query = target.partition("?")
    hostname = host.rsplit(":", 1)[0] if not host.startswith("[") else host
    bucket = None
    for d in vhost_domains:
        if hostname.endswith("." + d):
            bucket = hostname[: -len(d) - 1]
            break
    path = urllib.parse.unquote(raw_path)
    if bucket is not None:
        key = path[1:] if path.startswith("/") else path
        return bucket, (key or None), raw_query
    seg = path[1:] if path.startswith("/") else path
    if not seg:
        return None, None, raw_query
    b, slash, k = seg.partition("/")
    return b, (k if slash and k else None), raw_query


def classify(data, vhost_domains=VHOST_DOMAINS):
    """Raw request bytes (or a Request) -> Info(op, level, action, auth, identity, bucket, key, ...)."""
    req = data if isinstance(data, Request) else parse_request(data)
    bucket, key, raw_query = _bucket_key(req, vhost_domains)
    query = _query(raw_query)
    qkeys = {k for k, _ in query}
    target = "service" if bucket is None else ("bucket" if key is None else "object")
    ct = (req.header("content-type") or "").lower()
    form = _form_fields(req) if ct.startswith("multipart/form-data") else {}
    auth, identity, exp = _auth(req, query, form)
    info = Info(method=req.method, target=target, bucket=bucket, key=key, auth=auth, identity=identity,
                expiry=exp, op="Unknown", level={"service": "bucket", "bucket": "bucket", "object": "object"}[target],
                action={"GET": "read", "HEAD": "read", "OPTIONS": "read", "DELETE": "delete"}.get(req.method, "write"),
                disputed=None, copy_source=None, keys=None, version=req.version)
    for e in taxonomy():
        m = e["match"]
        if req.method not in m.get("method", [req.method]):
            continue
        if "target" in m and m["target"] != target:
            continue
        if any(s not in qkeys for s in m.get("sub", [])):
            continue
        if m.get("header") and req.header(m["header"]) is None:
            continue
        if m.get("content_type") and not ct.startswith(m["content_type"]):
            continue
        info.update(op=e["op"], level=e["level"], action=e["action"], disputed=e.get("disputed"))
        if e.get("copy_source"):
            src = urllib.parse.unquote(req.header("x-amz-copy-source").split("?", 1)[0]).lstrip("/")
            sb, _, sk = src.partition("/")
            info["copy_source"] = {"bucket": sb, "key": sk}
        if e.get("body_keys"):
            body = req.body.decode("utf-8", "replace")
            info["keys"] = [_xml_unescape(k) for k in re.findall(r"<Key>(.*?)</Key>", body, re.S)]
        if e.get("form_key"):
            k = form.get("key")
            info["key"] = k
            if form.get("bucket"):
                info["form_bucket"] = form["bucket"]
        break
    return info


def _xml_unescape(s):
    return (s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
            .replace("&apos;", "'").replace("&amp;", "&"))


# ------------------------------------------------------------------ rules
def load_scenario(name_or_path):
    p = name_or_path if os.path.sep in name_or_path or name_or_path.endswith(".json") else \
        os.path.join(RULES_DIR, "scenarios", f"{name_or_path}.json")
    return json.load(open(p))


def scenarios():
    d = os.path.join(RULES_DIR, "scenarios")
    return sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json"))


class Decision:
    def __init__(self, allow, reason, rule=None):
        self.allow, self.reason, self.rule = allow, reason, rule

    def __repr__(self):
        return f"<{'allow' if self.allow else 'deny'} {self.reason}>"


def _glob_any(pats, value):
    return value is not None and any(fnmatch.fnmatchcase(value, p) for p in pats)


def _match(m, *, listener, client_ip, identity, auth, bucket, key, level, action, op):
    if "listeners" in m and listener not in m["listeners"]:
        return False
    if "identities" in m and identity not in m["identities"]:
        return False
    if "source_cidrs" in m:
        try:
            ip = ipaddress.ip_address(client_ip)
        except ValueError:
            return False
        if not any(ip in ipaddress.ip_network(c) for c in m["source_cidrs"]):
            return False
    if "auth" in m and auth not in m["auth"]:
        return False
    if "buckets" in m and not _glob_any(m["buckets"], bucket):
        return False
    if "key_prefixes" in m and not (key is not None and any(key.startswith(p) for p in m["key_prefixes"])):
        return False
    if "levels" in m and level not in m["levels"]:
        return False
    if "actions" in m and action not in m["actions"]:
        return False
    if "ops" in m and op not in m["ops"]:
        return False
    return True


def _first_match(sc, **kw):
    for r in sc.get("rules", []):
        if _match(r.get("match", {}), **kw):
            return r["effect"] == "allow", r.get("id", "?")
    return sc.get("default", "deny") == "allow", "default"


def _ts(s):
    try:
        return calendar.timegm(time.strptime(s, "%Y%m%dT%H%M%SZ"))
    except (TypeError, ValueError):
        return None


def expiry_problem(info, now=None):
    """Reject-only expiry check (decision 20): returns a reason or None. Never extends validity."""
    now = now or time.time()
    e = info.expiry or {}
    if info.auth in ("presigned-v4", "presigned-v4a"):
        start, ex = _ts(e.get("date")), e.get("expires")
        try:
            ex_i = int(ex)
        except (TypeError, ValueError):
            return f"X-Amz-Expires not an integer: {ex!r}"
        if not 1 <= ex_i <= PRESIGN_MAX:
            return f"X-Amz-Expires out of range: {ex_i}"
        if start is None:
            return "X-Amz-Date missing or malformed"
        if now > start + ex_i:
            return "presigned URL expired"
        if start - now > SKEW_MAX:
            return "X-Amz-Date in the future"
    elif info.auth == "presigned-v2":
        try:
            if now > int(e.get("expires_epoch")):
                return "presigned (v2) URL expired"
        except (TypeError, ValueError):
            return "Expires not an integer"
    elif info.auth == "post-policy":
        pe = e.get("policy_expiration")
        if pe:
            try:
                t = calendar.timegm(time.strptime(pe.split(".")[0].rstrip("Z"), "%Y-%m-%dT%H:%M:%S"))
                if now > t:
                    return "POST policy expired"
            except ValueError:
                return "POST policy expiration malformed"
    elif info.auth in ("header-v4", "sigv4a"):
        t = _ts(e.get("date"))
        if t is not None and abs(now - t) > SKEW_MAX:
            return "request time too skewed"
    return None


def evaluate(sc, info, listener=None, client_ip=None, now=None):
    """Scenario + classified request -> Decision. Options are checked before the rules:
    anonymous deny, presigned deny, expiry (reject-only). Copy sources, every multi-delete key and
    the POST-policy form key are checked as their own object operations."""
    opt = sc.get("options", {})
    if opt.get("anonymous", "allow") == "deny" and info.auth == "anonymous" and info.op != "Preflight":
        return Decision(False, "anonymous requests denied")
    if opt.get("presigned", "allow") == "deny" and info.auth in ("presigned-v4", "presigned-v4a", "presigned-v2",
                                                                 "post-policy"):
        return Decision(False, f"{info.auth} denied")
    if opt.get("enforce_expiry", "off") == "on":
        p = expiry_problem(info, now)
        if p:
            return Decision(False, p)
    base = dict(listener=listener, client_ip=client_ip, identity=info.identity, auth=info.auth)
    targets = [(info.bucket, info.key, info.level, info.action, info.op)]
    if info.op == "DeleteObjects":
        targets = [(info.bucket, k, "object", "delete", "DeleteObject") for k in (info["keys"] or [None])]
    if info.op == "PostObject" and info.get("form_bucket") and info["form_bucket"] != info.bucket:
        return Decision(False, "POST form bucket differs from the addressed bucket")
    for b, k, lv, ac, op in targets:
        ok, rid = _first_match(sc, bucket=b, key=k, level=lv, action=ac, op=op, **base)
        if not ok:
            return Decision(False, f"{op} on {b}/{k} denied by rule {rid}", rid)
    if info.copy_source:
        cs = info.copy_source
        ok, rid = _first_match(sc, bucket=cs["bucket"], key=cs["key"], level="object", action="read",
                               op="GetObject", **base)
        if not ok:
            return Decision(False, f"copy source {cs['bucket']}/{cs['key']} not readable (rule {rid})", rid)
    return Decision(True, "allowed")
