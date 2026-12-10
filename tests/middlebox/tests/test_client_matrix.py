"""Client matrix: real S3 clients (SDKs and CLIs) x backends, direct vs through the middlebox.

For every client configuration (harness/clients.py) and backend, one lifecycle of operations runs
twice: against the backend directly (bucket bd) and through the middlebox with the client-side tap in
front of it (bucket bv). Per operation:

  outcome     the client's own result (ok, status, error code, normalized extra) direct vs via
  post-state  the object state read back over the direct path with the raw harness
  wire        every request the client sent (client-side tap) is paired with the request the backend
              received (backend-side tap) and diffed under the transport-only rules; responses too
  wire mode   how the client framed its requests (payload hash mode, chunking, Expect, addressing),
              recorded for the report and compared with the configuration's documented expectation

Each operation is one cell in the results file: suite=clients, case=<op>, style=<client config>.
Select clients with MB_CLIENTS=boto3,s3cmd,... (default: all installed).
"""
import hashlib
import os
import random
import re
import urllib.parse

import pytest

from harness import clients, hosts, oracle, rawhttp, wirediff

pytestmark = [pytest.mark.clients]

_ALL = clients.catalog()
_SEL = [s for s in os.environ.get("MB_CLIENTS", "").split(",") if s]
CLIENTS = [c for c in _ALL if not _SEL or c.name in _SEL or c.family in _SEL]
VOLATILE_EXTRA = ("etag", "url", "error", "buckets")


def _data(seed, n):
    return random.Random(seed).randbytes(n)


def _norm(res):
    return {"ok": res.ok, "code": res.code if not res.ok else "",
            **{k: v for k, v in res.extra.items() if k not in VOLATILE_EXTRA}}


def _fetch(url, ca=None):
    """GET a presigned URL with the raw harness (the URL's own host and port)."""
    u = urllib.parse.urlsplit(url)
    tls = u.scheme == "https"
    ep = rawhttp.Endpoint(u.hostname if u.hostname not in (clients.VHOST_DOMAIN,) and not u.hostname.endswith(
        "." + clients.VHOST_DOMAIN) else "127.0.0.1", u.port or (443 if tls else 80), host_header=u.netloc,
        tls=tls, ca=ca, sni=u.hostname if tls else None)
    target = u.path + ("?" + u.query if u.query else "")
    data = (f"GET {target} HTTP/1.1\r\nHost: {u.netloc}\r\nConnection: close\r\n\r\n").encode()
    return rawhttp.send(ep, data)


def _post_state(op, s3d, b, ctx, res, files):
    """Check the backend state after one operation, over the direct path."""
    small, big = files
    if op == "put":
        r = s3d.get(b, "small.bin")
        return r.status == 200 and r.body == small, f"read-back {r.status} len={len(r.body)}"
    if op == "upload":
        r = s3d.get(b, "dm/big.bin")
        return r.status == 200 and r.body == big, f"read-back {r.status} len={len(r.body)}"
    if op == "get":
        try:
            got = open(ctx.out, "rb").read()
        except OSError:
            got = b""
        return got == big, f"downloaded len={len(got)} match={got == big}"
    if op == "head":
        n = res.extra.get("len")
        return n in (None, len(small)), f"len={n}"
    if op == "list":
        keys = set(res.extra.get("keys") or [])
        want = {"small.bin", "dm/big.bin"}
        return want <= keys, f"keys={sorted(keys)[:6]}"
    if op == "copy":
        r = s3d.get(b, "dm/copy.bin")
        return r.status == 200 and r.body == small, f"read-back {r.status} len={len(r.body)}"
    if op == "presign-get":
        url = res.extra.get("url") or ""
        if not url:
            return False, "no url"
        r = _fetch(url, ctx.ca)
        return r.status == 200 and r.body == small, f"fetch {r.short()} len={len(r.body)}"
    if op == "delete-many":
        st = [s3d.head(b, k).status for k in ("dm/big.bin", "dm/copy.bin")]
        return st == [404, 404], f"head after delete: {st}"
    if op == "delete":
        st = s3d.head(b, "small.bin").status
        return st == 404, f"head after delete: {st}"
    return True, ""


def _ctx(op, host, port, creds, region, bucket, workdir, files_paths, side, tls=False, ca=None):
    small_p, big_p = files_paths
    c = clients.Ctx(host, port, creds, region, bucket, workdir=workdir, tls=tls, ca=ca)
    if op == "put":
        c.key, c.file = "small.bin", small_p
    elif op == "upload":
        c.key, c.file = "dm/big.bin", big_p
    elif op == "get":
        c.key, c.out = "dm/big.bin", os.path.join(workdir, f"get-{side}.bin")
    elif op in ("head", "presign-get", "delete"):
        c.key = "small.bin"
    elif op == "copy":
        c.key, c.src_key = "dm/copy.bin", "small.bin"
    elif op == "delete-many":
        c.keys = ["dm/big.bin", "dm/copy.bin"]
    return c


def _pair_wait(tap, mark, listener, crecs, timeout=10.0):
    """Pair client-side records with backend-side records; the backend side may lag a little."""
    import time
    deadline = time.time() + timeout
    while True:
        pairs, missing = wirediff.pair(crecs, tap.records(mark, listener)) if crecs else ([], [])
        if not missing or time.time() > deadline:
            return pairs, missing
        time.sleep(0.2)


def _mode_check(client, op, modes, tls=False):
    """Compare the observed wire mode with the configuration's documented expectation. Payload-mode
    expectations are for plain HTTP; SDKs pick other modes over TLS (e.g. unsigned + trailer), so
    over TLS only `expect_tls` (if given) applies to them; addressing and signature checks always do."""
    exp, miss = client.expect, []
    if tls:
        exp = dict({k: v for k, v in exp.items() if k not in ("put_sha", "upload_sha", "put_te")},
                   **getattr(client, "expect_tls", {}))
    puts = [m for m in modes if m["op"] in ("PUT", "POST")]
    if op == "put" and "put_sha" in exp and puts:
        want = exp["put_sha"]
        got = puts[0]["sha"] or ""
        ok = bool(re.fullmatch(r"[0-9a-f]{64}", got)) if want == "hex" else got == want
        if not ok:
            miss.append(f"put payload mode {got!r} != expected {want!r}")
    if op == "put" and exp.get("put_te") and puts and not puts[0]["te"]:
        miss.append("expected Transfer-Encoding: chunked on PUT")
    if op == "upload" and "upload_sha" in exp and puts and not any(m["sha"] == exp["upload_sha"] for m in puts):
        miss.append(f"upload payload modes {sorted({m['sha'] or '' for m in puts})} lack {exp['upload_sha']!r}")
    if "vhost" in exp and modes:
        vh = any(m["host"].startswith(f"{m.get('_bucket', '')}.") for m in modes)
        if not vh:
            miss.append("expected virtual-hosted requests")
    signed = [m for m in modes if m["auth"] not in ("presigned", None)]
    if "auth" in exp and signed and not any(m["auth"] == exp["auth"].strip() for m in signed):
        miss.append(f"expected {exp['auth'].strip()} signatures, got {sorted({m['auth'] for m in signed})}")
    return miss


@pytest.mark.parametrize("client", CLIENTS, ids=[c.name for c in CLIENTS])
def test_client(client, backend, direct, via_tapped, s3d, bucket_factory, tap, cfg, findings):
    if not client.available():
        pytest.skip(f"{client.tool} not installed (run clients/install.sh)")
    if client.addr == "virtual" and "no-vhost" in backend.features:
        pytest.skip(f"{backend.name} has no virtual-hosted addressing")
    if client.name.endswith("sigv2") and "sigv2" not in backend.features:
        pytest.skip(f"{backend.name} has no SigV2")
    bd, bv = bucket_factory("cd"), bucket_factory("cv")
    if client.addr == "virtual":
        if not hosts.ensure([clients.VHOST_DOMAIN, f"{bd}.{clients.VHOST_DOMAIN}", f"{bv}.{clients.VHOST_DOMAIN}"]):
            pytest.skip("cannot add vhost names to the hosts file (set MB_HOSTS_FILE or run as root)")
    wd = clients.workdir()
    seed = int(hashlib.sha256(client.name.encode()).hexdigest()[:8], 16)
    files = (_data(seed, 1200), _data(seed + 1, 7 * 1024 * 1024 + 123))
    paths = (os.path.join(wd, "small.bin"), os.path.join(wd, "big.bin"))
    for p, d in zip(paths, files):
        open(p, "wb").write(d)
    vh, vp = via_tapped.host, via_tapped.port
    dh = direct.host
    if backend.host_header:     # backend needs a DNS name in Host (e.g. s3proxy): clients use the lab domain
        hosts.ensure([clients.VHOST_DOMAIN])
        dh = vh = clients.VHOST_DOMAIN
    problems, backend_findings = [], []
    try:
        for op in clients.OPS:
            if not client.supports(op):
                continue
            cd = _ctx(op, dh, direct.port, cfg.rw, backend.region, bd, wd, paths, "d")
            rd = client.run(op, cd)
            pd = _post_state(op, s3d, bd, cd, rd, files)

            mark = tap.mark()
            cv = _ctx(op, vh, vp, cfg.rw, backend.region, bv, wd, paths, "v", tls=backend.via_tls, ca=backend.ca)
            rv = client.run(op, cv)
            pv = _post_state(op, s3d, bv, cv, rv, files)

            # wire: pair the client's requests (client-side tap) with what reached the backend
            crecs = [r for r in tap.records(mark, via_tapped.tap_listener) if r.get("request")]
            pairs, missing = _pair_wait(tap, mark, backend.tapb, crecs)
            wire_diffs = [f"{c['request']['start'][:80]}: not seen at the backend" for c in missing
                          if (c.get("response") or {}).get("start", "")[9:12] not in ("100",)]
            for c, b in pairs:
                d = wirediff.diff_message(c["request"], b["request"], cfg.allow_added_headers, cfg.allow_reframe)
                d += wirediff.diff_recorded_response(b.get("response"), c.get("response"),
                                                     ["via"], cfg.allow_reframe)
                wire_diffs += [f"{c['request']['start'][:80]}: {x}" for x in d]
            modes = [dict(wirediff.wire_mode(c["request"]), _bucket=bv) for c in crecs]
            mode_miss = _mode_check(client, op, modes, tls=backend.via_tls)

            ok_d, ok_v = rd.ok and pd[0], rv.ok and pv[0]
            na, nb = _norm(rd), _norm(rv)
            diffs = [] if na == nb else [f"outcome: direct={na} via={nb}"]
            if pd[0] != pv[0]:
                diffs.append(f"post-state: direct={pd} via={pv}")
            verdict = oracle.classify(ok_d, ok_v, not diffs)
            if cfg.wire_mode == "resign":
                wire_info, wire_diffs = wire_diffs, []
            else:
                wire_info = []
            if wire_diffs and verdict in (oracle.PASS, oracle.BACKEND_DEFECT):
                verdict = oracle.MB_DEFECT
            findings({"kind": "case", "suite": "clients", "case": op, "style": client.name,
                      "family": client.family, "backend": backend.name, "source": client.family,
                      "desc": f"{client.name} {op}", "tags": [client.family],
                      "direct": "ok" if ok_d else f"{rd.status or rd.rc} {rd.code}".strip(),
                      "via": "ok" if ok_v else f"{rv.status or rv.rc} {rv.code}".strip(),
                      "ok_direct": ok_d, "ok_via": ok_v, "direct_note": f"{pd[1]} {rd.summary()['err']}"[:300],
                      "via_note": f"{pv[1]} {rv.summary()['err']}"[:300], "diffs": diffs[:10],
                      "wire_diffs": wire_diffs[:10], "wire_info": wire_info[:10], "verdict": verdict,
                      "wire_mode": [{k: v for k, v in m.items() if k != "_bucket"} for m in modes[:8]],
                      "requests": len(crecs), "mode_check": mode_miss, "took": [round(rd.took, 2), round(rv.took, 2)]})
            if verdict in (oracle.MB_DEFECT, oracle.DIVERGENT):
                problems.append(f"{op}: {verdict} direct={rd.summary()} ({pd[1]}) via={rv.summary()} ({pv[1]}) "
                                f"diffs={diffs[:3]} wire={wire_diffs[:5]}")
            elif verdict == oracle.BACKEND_DEFECT:
                backend_findings.append(f"{op}: {rd.summary()['code'] or rd.summary()['err'][:120]} ({pd[1]})")
    finally:
        clients.cleanup(wd)
    if problems:
        pytest.fail("\n".join(problems), pytrace=False)
    if backend_findings:
        pytest.xfail(f"backend/client findings on {backend.name}: " + "; ".join(backend_findings))
