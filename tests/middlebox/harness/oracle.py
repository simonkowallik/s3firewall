"""Differential oracle (direct vs through the middlebox) and verdict classification."""
import re

VOLATILE_TAGS = ["RequestId", "HostId", "LastModified", "UploadId", "VersionId", "DeleteMarkerVersionId", "NextUploadIdMarker",
                 "UploadIdMarker", "Initiated", "CreationDate", "NextVersionIdMarker", "VersionIdMarker",
                 "ID", "DisplayName", "Resource",
                 # SignatureDoesNotMatch details echo the request's own timestamp, Host:port and
                 # signature, which differ by construction between the two paths; the wire oracle
                 # checks the request bytes themselves
                 "StringToSign", "StringToSignBytes", "CanonicalRequest", "CanonicalRequestBytes",
                 "SignatureProvided", "Expires", "ServerTime", "X-Amz-Expires"]
COMPARE_HEADERS = ["content-length", "content-range", "content-type", "etag", "accept-ranges",
                   "x-amz-mp-parts-count", "x-amz-tagging-count", "cache-control", "content-disposition",
                   "content-encoding", "content-language", "expires", "x-amz-delete-marker",
                   "x-amz-storage-class", "x-amz-object-lock-mode", "x-amz-server-side-encryption"]

PASS, MB_DEFECT, BACKEND_DEFECT, DIVERGENT = "PASS", "MB-DEFECT", "BACKEND-DEFECT", "DIVERGENT"
GATEWAY_ERRORS = (502, 503, 504)


def mask(body, subst=None):
    s = body.decode("utf-8", "replace") if isinstance(body, (bytes, bytearray)) else str(body)
    for a, b in (subst or {}).items():
        s = s.replace(a, b)
    for t in VOLATILE_TAGS:
        s = re.sub(rf"<{t}>[^<]*</{t}>", f"<{t}/>", s)
    s = re.sub(r">\s+<", "><", s.strip())
    # DeleteObjects results come in processing order, which is not defined (RADOS deletes in
    # parallel): compare the <Deleted>/<Error> entries as a set
    if "<DeleteResult" in s:
        items = re.findall(r"<Deleted>.*?</Deleted>|<Error>.*?</Error>", s)
        if items:
            rest = re.sub(r"<Deleted>.*?</Deleted>|<Error>.*?</Error>", "", s)
            s = rest.replace("</DeleteResult>", "".join(sorted(items)) + "</DeleteResult>")
    return s


def is_xml(resp):
    ct = (resp.header("Content-Type") or "").lower()
    return "xml" in ct or resp.body[:5] in (b"<?xml", b"<Erro", b"<List")


def compare(direct, via, subst=None, headers=COMPARE_HEADERS, body=True):
    """Compare two rawhttp.Resp of the same scenario. Returns a list of differences."""
    out = []
    if direct.error and not via.error and via.status in GATEWAY_ERRORS:
        return out   # the backend dropped the connection; the middlebox reported it as a gateway error
    if direct.error or via.error:
        if bool(direct.error) != bool(via.error):
            out.append(f"transport: direct={direct.short()} via={via.short()}")
        return out
    if direct.status != via.status:
        out.append(f"status: direct={direct.short()} via={via.short()}")
        return out
    if direct.code() != via.code():
        out.append(f"error code: direct={direct.code()} via={via.code()}")
    for h in headers:
        a, b = direct.header(h), via.header(h)
        if h == "content-length" and is_xml(direct):
            continue  # XML length differs with masked values (bucket names, ids)
        if a is not None and b is not None and subst:
            for x, y in subst.items():
                a, b = a.replace(x, y), b.replace(x, y)
        if a != b:
            out.append(f"header {h}: direct={a!r} via={b!r}")
    for h in sorted({n.lower() for n, _ in direct.headers + via.headers if n.lower().startswith(("x-amz-meta-", "x-amz-checksum-"))}):
        if direct.header(h) != via.header(h):
            out.append(f"header {h}: direct={direct.header(h)!r} via={via.header(h)!r}")
    if body:
        if is_xml(direct) or is_xml(via):
            if mask(direct.body, subst) != mask(via.body, subst):
                out.append(f"xml body: direct={mask(direct.body, subst)[:300]!r} via={mask(via.body, subst)[:300]!r}")
        elif direct.body != via.body:
            out.append(f"body: direct len={len(direct.body)} via len={len(via.body)}")
    return out


def classify(direct_ok, via_ok, same):
    """direct_ok/via_ok: scenario oracle verdicts on each path; same: differential equivalence."""
    if direct_ok and via_ok and same:
        return PASS
    if direct_ok and not via_ok:
        return MB_DEFECT
    if not direct_ok and not via_ok and same:
        return BACKEND_DEFECT
    if direct_ok and via_ok and not same:
        return DIVERGENT
    return DIVERGENT
