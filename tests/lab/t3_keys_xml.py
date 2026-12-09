"""T3: object key / path / addressing handling (Part 1) and XML/JSON body parsing (Part 2).

Verifies claims in:
  ../../research/findings/01-addressing.md  sections 1.3, 1.4, 4, 6, 7
  ../../research/firewall-tests/findings/04-payloads.md    sections 2, 5, 6
  ../../research/firewall-tests/findings/07-attack-surface.md section 2.9 (FW-D rows)

For each key case: PUT raw path, ListObjectsV2(encoding-type=url) to read stored key bytes, GET by raw path.
For each XML case: use a tagging/versioning/delete/object-tagging vehicle, then read the applied result back.
Every request is byte-exact via s3lab.req (independent SigV4 signer over the raw path).
"""
import sys, os, json, random, string, hashlib, base64, re, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s3lab import *

OUT = sys.argv[1] if len(sys.argv) > 1 else "results/t3.jsonl"
ONLY = sys.argv[2:] or list(BACKENDS)
RUN = "".join(random.choice(string.ascii_lowercase) for _ in range(5))
DATA = b"T3-KEYTEST-BODY"
NS = 'xmlns="http://s3.amazonaws.com/doc/2006-03-01/"'
n = [0]


def bname(tag):
    n[0] += 1
    s = f"t3-{RUN}-{n[0]:03d}-{tag}".lower()
    s = re.sub(r"[^a-z0-9.-]", "-", s)
    return s[:63].rstrip("-.")


def md5h(body):
    return base64.b64encode(hashlib.md5(body).digest()).decode()


def mkbucket(be, tag="b"):
    b = bname(tag)
    req(be, "PUT", f"/{b}")
    return b, bucket_exists(be, b)


# ---- list-key extraction (raw bytes between <Key>..</Key> in a list body) ----
KEY_RE = re.compile(rb"<Key>(.*?)</Key>", re.S)


def list_keys(be, bucket):
    r = req(be, "GET", f"/{bucket}", query="list-type=2&encoding-type=url")
    if r.status != 200:
        # fall back to v1 list for backends that dislike list-type=2 here
        r2 = req(be, "GET", f"/{bucket}", query="encoding-type=url")
        if r2.status == 200:
            r = r2
    keys = [m.decode("latin-1") for m in KEY_RE.findall(r.body)]
    return r.status, keys


def key_cycle(be, bucket, put_path, get_path=None, body=DATA):
    """PUT /bucket/put_path ; LIST ; GET /bucket/(get_path or put_path)."""
    pr = req(be, "PUT", f"/{bucket}/{put_path}", body=body)
    lst_status, keys = list_keys(be, bucket)
    gp = get_path if get_path is not None else put_path
    gr = req(be, "GET", f"/{bucket}/{gp}")
    return dict(put=pr.short(), list_status=lst_status, stored_keys=keys,
                get=gr.short(), get_match=(gr.status == 200 and gr.body == body))


# ======================= PART 1: keys / paths / addressing =======================
def part1(be):
    res = {}

    def rec(cid, d):
        res[cid] = d
        rowrecord(be, "P1", cid, d)

    b, ok = mkbucket(be, "keys")
    if not ok:
        rec("K00", dict(note="BUCKET-SETUP-FAIL"))
        return res

    # Each sub-case uses its own fresh bucket where the stored-key listing must be clean.
    def freshcycle(cid, put_path, get_path=None, body=DATA):
        bb, ook = mkbucket(be, cid.lower())
        if not ook:
            return dict(note="bucket-setup-fail")
        return key_cycle(be, bb, put_path, get_path, body)

    rec("K1", freshcycle("K1", "a//b"))
    rec("K2", freshcycle("K2", "a/./b"))
    rec("K3", freshcycle("K3", "a/../b"))
    # K4: climb above root -> /bucket/../x  (path crafted manually)
    bb, ook = mkbucket(be, "k4")
    if ook:
        pr = req(be, "PUT", f"/{bb}/../x", body=DATA)
        ls, keys = list_keys(be, bb)
        # also check whether object 'x' landed at service root or elsewhere
        gr = req(be, "GET", f"/{bb}/../x")
        rec("K4", dict(put=pr.short(), list_status=ls, stored_keys=keys, get=gr.short(),
                       get_match=(gr.status == 200 and gr.body == DATA)))
    rec("K5", freshcycle("K5", "a/"))
    # K6: leading extra slash  PUT /bucket//a
    bb, ook = mkbucket(be, "k6")
    if ook:
        pr = req(be, "PUT", f"/{bb}//a", body=DATA)
        ls, keys = list_keys(be, bb)
        gr = req(be, "GET", f"/{bb}//a")
        rec("K6", dict(put=pr.short(), list_status=ls, stored_keys=keys, get=gr.short(),
                       get_match=(gr.status == 200 and gr.body == DATA)))
    rec("K7", freshcycle("K7", "a+b"))             # literal plus
    rec("K8", freshcycle("K8", "a%2Bb"))           # encoded plus
    rec("K9", freshcycle("K9", "a%20b"))           # encoded space
    # K10 lowercase %2f vs uppercase %2F : put with %2f, read back, GET both cases
    bb, ook = mkbucket(be, "k10")
    if ook:
        pr = req(be, "PUT", f"/{bb}/a%2fb", body=DATA)
        ls, keys = list_keys(be, bb)
        g_lower = req(be, "GET", f"/{bb}/a%2fb")
        g_upper = req(be, "GET", f"/{bb}/a%2Fb")
        g_slash = req(be, "GET", f"/{bb}/a/b")
        rec("K10", dict(put=pr.short(), list_status=ls, stored_keys=keys,
                        get_lower=g_lower.short(), get_upper=g_upper.short(), get_slash=g_slash.short(),
                        lower_match=(g_lower.status == 200 and g_lower.body == DATA),
                        slash_match=(g_slash.status == 200 and g_slash.body == DATA)))
    rec("K11", freshcycle("K11", "a%252Fb"))       # double-encoded slash
    rec("K12", freshcycle("K12", "a%00b"))         # NUL
    rec("K13", freshcycle("K13", "a%FFb"))         # invalid UTF-8
    rec("K14", freshcycle("K14", "a%C0%AFb"))      # overlong UTF-8 for '/'
    # K15 backslash a\b and %5C
    bb, ook = mkbucket(be, "k15")
    if ook:
        pr1 = req(be, "PUT", f"/{bb}/a\\b", body=DATA)
        pr2 = req(be, "PUT", f"/{bb}/a%5Cb", body=b"ENC5C")
        ls, keys = list_keys(be, bb)
        g1 = req(be, "GET", f"/{bb}/a\\b")
        g2 = req(be, "GET", f"/{bb}/a%5Cb")
        rec("K15", dict(put_raw=pr1.short(), put_enc=pr2.short(), list_status=ls, stored_keys=keys,
                        get_raw=g1.short(), get_enc=g2.short()))
    rec("K16", freshcycle("K16", "a;b"))           # semicolon in path
    # K17 1024 vs 1025 byte keys
    bb, ook = mkbucket(be, "k17")
    if ook:
        k1024 = "a" * 1024
        k1025 = "b" * 1025
        p1 = req(be, "PUT", f"/{bb}/{k1024}", body=DATA)
        p2 = req(be, "PUT", f"/{bb}/{k1025}", body=DATA)
        ls, keys = list_keys(be, bb)
        rec("K17", dict(put_1024=p1.short(), put_1025=p2.short(), list_status=ls,
                        stored_lens=sorted(len(k) for k in keys)))
    # K18 '?' as %3F and '#' as %23
    bb, ook = mkbucket(be, "k18")
    if ook:
        pq = req(be, "PUT", f"/{bb}/a%3Fb", body=DATA)
        ph = req(be, "PUT", f"/{bb}/a%23b", body=b"HASH")
        ls, keys = list_keys(be, bb)
        gq = req(be, "GET", f"/{bb}/a%3Fb")
        gh = req(be, "GET", f"/{bb}/a%23b")
        rec("K18", dict(put_q=pq.short(), put_h=ph.short(), list_status=ls, stored_keys=keys,
                        get_q=gq.short(), get_h=gh.short()))
    # K19 NFC vs NFD (é) -- percent-encode UTF-8 bytes like an SDK
    bb, ook = mkbucket(be, "k19")
    if ook:
        nfc = "caf" + unicodedata.normalize("NFC", "é")   # café  C3A9
        nfd = unicodedata.normalize("NFD", "café")         # cafe + combining  65 CC81
        pe = lambda s: "".join("%%%02X" % x for x in s.encode())
        pr = req(be, "PUT", f"/{bb}/{pe(nfc)}", body=DATA)
        ls, keys = list_keys(be, bb)
        g_nfc = req(be, "GET", f"/{bb}/{pe(nfc)}")
        g_nfd = req(be, "GET", f"/{bb}/{pe(nfd)}")
        rec("K19", dict(put=pr.short(), list_status=ls, stored_keys=keys,
                        get_nfc=g_nfc.short(), get_nfd=g_nfd.short(),
                        nfd_matches_nfc=(g_nfd.status == 200 and g_nfd.body == DATA)))
    # K20 bucket-name case /Bucket vs /bucket
    low = bname("k20")
    req(be, "PUT", f"/{low}")
    if bucket_exists(be, low):
        put(be, low, "obj", DATA)
        up = low[:3] + low[3:].upper() if False else low.upper()
        # construct an uppercased bucket segment but keep run id lowercase-safe: just upper whole
        upper = low.upper()
        g_up = req(be, "GET", f"/{upper}/obj")
        p_up = req(be, "PUT", f"/{upper}")   # does uppercase create a distinct bucket?
        up_exists = bucket_exists(be, upper)
        rec("K20", dict(lower_created=True, get_upper=g_up.short(),
                        get_upper_match=(g_up.status == 200 and g_up.body == DATA),
                        put_upper=p_up.short(), upper_is_distinct_bucket=up_exists and upper != low))
    # K21 /bucket vs /bucket/ for ListObjects
    bb, ook = mkbucket(be, "k21")
    if ook:
        put(be, bb, "o1", DATA)
        r_nos = req(be, "GET", f"/{bb}", query="list-type=2")
        r_sl = req(be, "GET", f"/{bb}/", query="list-type=2")
        rec("K21", dict(no_slash=r_nos.short(), trailing_slash=r_sl.short(),
                        no_slash_root=_root(r_nos), slash_root=_root(r_sl)))
    # K22 duplicate prefix=a&prefix=b on ListObjectsV2 (which wins?)
    bb, ook = mkbucket(be, "k22")
    if ook:
        put(be, bb, "aaa", DATA)
        put(be, bb, "bbb", DATA)
        r = req(be, "GET", f"/{bb}", query="list-type=2&prefix=a&prefix=b")
        _, keys = (200, KEY_RE.findall(r.body))
        rec("K22", dict(status=r.short(), returned_keys=[k.decode("latin-1") for k in keys],
                        prefix_echo=_tag(r.body, "Prefix")))
    # K23 ';' as query separator (list-type=2;prefix=a)
    bb, ook = mkbucket(be, "k23")
    if ook:
        put(be, bb, "aaa", DATA)
        put(be, bb, "zzz", DATA)
        r = req(be, "GET", f"/{bb}", query="list-type=2;prefix=a")
        keys = [k.decode("latin-1") for k in KEY_RE.findall(r.body)]
        rec("K23", dict(status=r.short(), returned_keys=keys, root=_root(r)))
    # K24 absolute-form request target
    bb, ook = mkbucket(be, "k24")
    if ook:
        put(be, bb, "obj", DATA)
        host, port, _ = BACKENDS[be]
        # path is the absolute-form URI; signer signs it verbatim as canonical URI
        r = req(be, "GET", f"http://other.example/{bb}/obj")
        rec("K24", dict(status=r.short(), match=(r.status == 200 and r.body == DATA)))
    # K25 virtual-hosted style host
    bb, ook = mkbucket(be, "k25")
    if ook:
        put(be, bb, "vkey", DATA)
        host, port, _ = BACKENDS[be]
        if be == "garage":
            vhost = f"{bb}.s3.garage.localhost"
        else:
            vhost = f"{bb}.localhost:{port}"
        r = req(be, "GET", "/vkey", host_hdr=vhost)
        # vhost success => bucket from host, key 'vkey' => 200 with DATA
        rec("K25", dict(vhost=vhost, status=r.short(), code=r.code(),
                        vhosted=(r.status == 200 and r.body == DATA)))
    # K26 Host header with trailing dot / uppercase
    bb, ook = mkbucket(be, "k26")
    if ook:
        put(be, bb, "obj", DATA)
        host, port, _ = BACKENDS[be]
        r_dot = req(be, "GET", f"/{bb}/obj", host_hdr=f"{host}:{port}.")
        r_upper = req(be, "GET", f"/{bb}/obj", host_hdr=f"{host.upper()}:{port}")
        rec("K26", dict(trailing_dot=r_dot.short(), dot_match=(r_dot.status == 200 and r_dot.body == DATA),
                        upper=r_upper.short()))
    # K27 two Host headers
    bb, ook = mkbucket(be, "k27")
    if ook:
        put(be, bb, "obj", DATA)
        host, port, _ = BACKENDS[be]
        # second Host via extra signed header -> canonical joins with comma
        r = req(be, "GET", f"/{bb}/obj", headers=[("Host", "second.example")])
        rec("K27", dict(status=r.short(), code=r.code()))
    return res


def _root(resp):
    b = resp.body
    m = re.search(rb"<([A-Za-z0-9_:]+)[ >/]", b[b.find(b"?>") + 2:] if b[:5] == b"<?xml" else b)
    return m.group(1).decode() if m else ""


def _tag(body, name):
    m = re.search(("<%s>(.*?)</%s>" % (name, name)).encode(), body, re.S)
    return m.group(1).decode("latin-1") if m else None


# ======================= PART 2: XML / JSON bodies =======================
TAG_OK = ('<Tagging %s><TagSet><Tag><Key>k</Key><Value>v</Value></Tag></TagSet></Tagging>' % NS).encode()


def put_bucket_tagging(be, bucket, body):
    return req(be, "PUT", f"/{bucket}", query="tagging", body=body,
               headers=[("Content-MD5", md5h(body)), ("Content-Type", "application/xml")])


def get_bucket_tagging(be, bucket):
    r = req(be, "GET", f"/{bucket}", query="tagging")
    return r


def tagset_pairs(resp):
    if resp.status != 200:
        return None
    body = resp.body
    pairs = []
    for tag in re.findall(rb"<Tag>(.*?)</Tag>", body, re.S):
        k = _tag(tag, "Key")
        v = _tag(tag, "Value")
        pairs.append((k, v))
    return pairs


def put_versioning(be, bucket, body):
    return req(be, "PUT", f"/{bucket}", query="versioning", body=body,
               headers=[("Content-MD5", md5h(body)), ("Content-Type", "application/xml")])


def get_versioning_status(be, bucket):
    r = req(be, "GET", f"/{bucket}", query="versioning")
    return _tag(r.body, "Status"), r.short()


def part2(be):
    res = {}

    def rec(cid, d):
        res[cid] = d
        rowrecord(be, "P2", cid, d)

    # tagging vehicle bucket
    tb, ok = mkbucket(be, "xtag")
    tag_supported = False
    if ok:
        r = put_bucket_tagging(be, tb, TAG_OK)
        rb = get_bucket_tagging(be, tb)
        tag_supported = r.status in (200, 204) and tagset_pairs(rb) == [("k", "v")]
        rec("X1", dict(vehicle="PutBucketTagging", put=r.short(), readback=tagset_pairs(rb),
                       supported=tag_supported))

    def tag_case(cid, body, note="", vehicle_bucket=None):
        if not tag_supported:
            rec(cid, dict(note="tagging-vehicle-unsupported"))
            return
        bb = vehicle_bucket or mkbucket(be, cid.lower())[0]
        r = put_bucket_tagging(be, bb, body)
        rb = get_bucket_tagging(be, bb)
        rec(cid, dict(put=r.short(), code=r.code(), readback=tagset_pairs(rb), note=note))

    # X2 DOCTYPE + internal entity expanded into a value
    x2 = ('<!DOCTYPE Tagging [<!ENTITY x "EXPANDEDENTITY">]>'
          '<Tagging %s><TagSet><Tag><Key>k</Key><Value>&x;</Value></Tag></TagSet></Tagging>' % NS).encode()
    tag_case("X2", x2, "internal entity -> value EXPANDEDENTITY?")
    # X3 external entity (XXE) file:///etc/hostname
    x3 = ('<!DOCTYPE Tagging [<!ENTITY xxe SYSTEM "file:///etc/hostname">]>'
          '<Tagging %s><TagSet><Tag><Key>k</Key><Value>&xxe;</Value></Tag></TagSet></Tagging>' % NS).encode()
    tag_case("X3", x3, "external entity -> file contents in value?")
    # X4 billion laughs, small (3 levels x 10)
    x4 = ('<!DOCTYPE Tagging [<!ENTITY a "0123456789"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">'
          '<!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]>'
          '<Tagging %s><TagSet><Tag><Key>k</Key><Value>&c;</Value></Tag></TagSet></Tagging>' % NS).encode()
    tag_case("X4", x4, "nested entity expansion -> value len 1000?")
    # X5 missing default namespace
    tag_case("X5", b'<Tagging><TagSet><Tag><Key>k5</Key><Value>v5</Value></Tag></TagSet></Tagging>',
             "no xmlns")
    # X6 wrong namespace
    tag_case("X6", b'<Tagging xmlns="http://wrong.example/ns"><TagSet><Tag><Key>k6</Key><Value>v6</Value></Tag></TagSet></Tagging>',
             "wrong xmlns")
    # X7 namespace prefix on elements
    tag_case("X7", b'<s3:Tagging xmlns:s3="http://s3.amazonaws.com/doc/2006-03-01/"><s3:TagSet><s3:Tag><s3:Key>k7</s3:Key><s3:Value>v7</s3:Value></s3:Tag></s3:TagSet></s3:Tagging>',
             "prefixed elements")
    # X9 unknown element added
    tag_case("X9", ('<Tagging %s><TagSet><Tag><Key>k9</Key><Value>v9</Value></Tag></TagSet><Bogus>zzz</Bogus></Tagging>' % NS).encode(),
             "unknown element")
    # X12 comment splitting a value
    tag_case("X12", ('<Tagging %s><TagSet><Tag><Key>a<!--x-->b</Key><Value>v</Value></Tag></TagSet></Tagging>' % NS).encode(),
             "comment in key -> ab or a b?")
    # X13 CDATA value
    tag_case("X13", ('<Tagging %s><TagSet><Tag><Key>k13</Key><Value><![CDATA[cd<val>]]></Value></Tag></TagSet></Tagging>' % NS).encode(),
             "CDATA value")
    # X15 trailing garbage after root element
    tag_case("X15", TAG_OK + b"TRAILING-GARBAGE-NOT-XML", "trailing garbage")
    # X11 BOM + UTF-8
    tag_case("X11", b"\xef\xbb\xbf" + TAG_OK, "UTF-8 BOM prefix")
    # X10 UTF-16 encoded body with encoding declaration
    x10 = ('<?xml version="1.0" encoding="UTF-16"?>'
           '<Tagging %s><TagSet><Tag><Key>k10</Key><Value>v10</Value></Tag></TagSet></Tagging>' % NS).encode("utf-16")
    tag_case("X10", x10, "UTF-16 body")
    # X17 oversized body (2 MB tagging: one tag with a 2MB value)
    big = ('<Tagging %s><TagSet><Tag><Key>k</Key><Value>%s</Value></Tag></TagSet></Tagging>'
           % (NS, "A" * (2 * 1024 * 1024))).encode()
    tag_case("X17", big, "2MB body")
    # X18 wrong root element for the operation (send Versioning body to tagging route)
    tag_case("X18", ('<VersioningConfiguration %s><Status>Enabled</Status></VersioningConfiguration>' % NS).encode(),
             "wrong root for tagging")

    # ---- versioning vehicle for X8 (duplicate Status) and X19 (whitespace enum) ----
    vb, vok = mkbucket(be, "xver")
    ver_supported = False
    if vok:
        r = put_versioning(be, vb, ('<VersioningConfiguration %s><Status>Enabled</Status></VersioningConfiguration>' % NS).encode())
        st, _ = get_versioning_status(be, vb)
        ver_supported = r.status in (200, 204) and st == "Enabled"
    # X8 duplicate single-valued element: Enabled then Suspended -> which wins
    if ver_supported:
        b8 = mkbucket(be, "x8")[0]
        body8 = ('<VersioningConfiguration %s><Status>Enabled</Status><Status>Suspended</Status></VersioningConfiguration>' % NS).encode()
        r = put_versioning(be, b8, body8)
        st, gs = get_versioning_status(be, b8)
        rec("X8", dict(vehicle="PutBucketVersioning", put=r.short(), code=r.code(), applied_status=st, get=gs))
        # X19 whitespace around enum
        b19 = mkbucket(be, "x19")[0]
        body19 = ('<VersioningConfiguration %s><Status> Enabled </Status></VersioningConfiguration>' % NS).encode()
        r = put_versioning(be, b19, body19)
        st, gs = get_versioning_status(be, b19)
        rec("X19", dict(put=r.short(), code=r.code(), applied_status=repr(st)))
    else:
        rec("X8", dict(note="versioning-vehicle-unsupported"))
        rec("X19", dict(note="versioning-vehicle-unsupported"))

    # ---- DeleteObjects vehicle: X14 numeric char ref, X16 1001 keys ----
    db, dok = mkbucket(be, "xdel")
    del_supported = False
    if dok:
        put(be, db, "a/b", DATA)       # key that '&#47;' would name
        put(be, db, "plain", DATA)
        body = ('<Delete %s><Object><Key>plain</Key></Object></Delete>' % NS).encode()
        r = req(be, "POST", f"/{db}", query="delete", body=body,
                headers=[("Content-MD5", md5h(body)), ("Content-Type", "application/xml")])
        del_supported = r.status in (200,) and b"<Deleted" in r.body
        rec("X1-del", dict(vehicle="DeleteObjects", put=r.short(), supported=del_supported,
                           body_snip=r.body[:120].decode("latin-1")))
    # X14 numeric character reference &#47; -> should name key 'a/b'
    if del_supported:
        db2 = mkbucket(be, "x14")[0]
        put(be, db2, "a/b", DATA)
        put(be, db2, "aXb", DATA)
        body = ('<Delete %s><Object><Key>a&#47;b</Key></Object></Delete>' % NS).encode()
        r = req(be, "POST", f"/{db2}", query="delete", body=body,
                headers=[("Content-MD5", md5h(body)), ("Content-Type", "application/xml")])
        gone_ab = req(be, "GET", f"/{db2}/a/b").status != 200
        rec("X14", dict(put=r.short(), resp=r.body[:160].decode("latin-1"),
                        deleted_a_slash_b=gone_ab))
        # X16 1001 keys
        db3 = mkbucket(be, "x16")[0]
        objs = "".join("<Object><Key>k%d</Key></Object>" % i for i in range(1001))
        body = ('<Delete %s>%s</Delete>' % (NS, objs)).encode()
        r = req(be, "POST", f"/{db3}", query="delete", body=body,
                headers=[("Content-MD5", md5h(body)), ("Content-Type", "application/xml")])
        rec("X16", dict(put=r.short(), code=r.code(), note="1001 keys"))
    else:
        rec("X14", dict(note="deleteobjects-vehicle-unsupported"))
        rec("X16", dict(note="deleteobjects-vehicle-unsupported"))

    # ---- X20 PutBucketPolicy JSON with duplicate keys ----
    pb, pok = mkbucket(be, "xpol")
    if pok:
        policy = ('{"Version":"2012-10-17","Version":"BOGUS",'
                  '"Statement":[{"Effect":"Allow","Principal":"*","Action":"s3:GetObject",'
                  '"Resource":"arn:aws:s3:::%s/*"}]}' % pb).encode()
        r = req(be, "PUT", f"/{pb}", query="policy", body=policy,
                headers=[("Content-MD5", md5h(policy)), ("Content-Type", "application/json")])
        gr = req(be, "GET", f"/{pb}", query="policy")
        ver = None
        m = re.search(rb'"Version"\s*:\s*"([^"]*)"', gr.body)
        if m:
            ver = m.group(1).decode()
        rec("X20", dict(put=r.short(), code=r.code(), get=gr.short(),
                        stored_version=ver, note="dup Version key: 2012-10-17 then BOGUS"))
    return res


# ----------------------------- driver -----------------------------
def rowrecord(be, part, cid, d):
    entry = dict(backend=be, part=part, case=cid)
    entry.update(d)
    record(OUT, entry)
    short = {k: v for k, v in d.items() if k in ("put", "get", "status", "code", "note", "supported",
                                                 "vhosted", "applied_status", "deleted_a_slash_b")}
    print(f"{be:12} {part} {cid:7} {json.dumps(short)[:150]}")


if __name__ == "__main__":
    os.makedirs("results", exist_ok=True)
    for be in ONLY:
        if req(be, "GET", "/").status == -1:
            print(be, "DOWN"); continue
        print(f"==== {be} ====")
        try:
            part1(be)
        except Exception as e:
            record(OUT, dict(backend=be, part="P1", case="ERR", err=repr(e)))
            print(be, "P1 ERR", repr(e))
        try:
            part2(be)
        except Exception as e:
            record(OUT, dict(backend=be, part="P2", case="ERR", err=repr(e)))
            print(be, "P2 ERR", repr(e))
