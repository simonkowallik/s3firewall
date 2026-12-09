"""Summarise t5logs/<client>-<backend>-<mode>.jsonl proxy logs into per-operation wire facts.
Appends part-1 records to results/t5.jsonl and prints a condensed table."""
import json, glob, os, re, sys, urllib.parse
from collections import defaultdict, OrderedDict

LAB = os.path.dirname(os.path.abspath(__file__))
OUT = f"{LAB}/results/t5.jsonl"


def classify(method, path, query, h, hostpath_bucket):
    q = urllib.parse.parse_qs(query, keep_blank_values=True)
    host = h.get("host", "")
    vhost = not (host.startswith("localhost") or host.startswith("127."))
    segs = [s for s in path.split("/") if s]
    has_key = (len(segs) >= 1) if vhost else (len(segs) >= 2)
    if "location" in q: return "GetBucketLocation"
    if method == "POST" and "uploads" in q: return "CreateMPU"
    if method == "PUT" and "partNumber" in q: return "UploadPart"
    if method == "POST" and "uploadId" in q: return "CompleteMPU"
    if method == "DELETE" and "uploadId" in q: return "AbortMPU"
    if method == "POST" and "delete" in q: return "DeleteObjects"
    if method == "PUT" and not has_key: return "CreateBucket"
    if method == "PUT" and "x-amz-copy-source" in h: return "CopyObject"
    if method == "PUT": return "PutObject"
    if method == "GET" and not has_key: return "ListObjects" + ("V2" if "list-type" in q else "V1") if (segs or vhost) else "ListBuckets"
    if method == "GET": return "GetObject" + ("(range)" if "range" in h else "") + ("(partNumber)" if "partNumber" in q else "")
    if method == "HEAD": return "HeadObject" if has_key else "HeadBucket"
    if method == "DELETE": return "DeleteObject" if has_key else "DeleteBucket"
    return f"{method}?"


def facts(rec):
    r = rec["request"]
    method, target, _ = (r["start"].split(" ") + ["", ""])[:3]
    path, _, query = target.partition("?")
    h = {}
    for n, v in r["headers"]:
        h.setdefault(n.lower(), v)
    op = classify(method, path, query, h, None)
    host = h.get("host", "")
    f = OrderedDict()
    f["op"] = op
    f["addr"] = "path" if host.startswith("localhost") or host.startswith("127.") else "vhost"
    f["sha256"] = (h.get("x-amz-content-sha256", "-") if not re.fullmatch(r"[0-9a-f]{64}", h.get("x-amz-content-sha256", "")) else
                   ("hex(empty)" if h["x-amz-content-sha256"] == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855" else "hex"))
    f["CE"] = h.get("content-encoding", "-")
    f["TE"] = h.get("transfer-encoding", "-")
    f["CL"] = "Y" if "content-length" in h else "N"
    f["decoded"] = "Y" if "x-amz-decoded-content-length" in h else "N"
    f["trailer"] = h.get("x-amz-trailer", "-")
    ck = sorted(n for n in h if n.startswith("x-amz-checksum-") and n != "x-amz-checksum-mode")
    f["cksum_hdr"] = ",".join(c.replace("x-amz-checksum-", "") for c in ck) or "-"
    f["sdk_alg"] = h.get("x-amz-sdk-checksum-algorithm", "-")
    f["md5"] = "Y" if "content-md5" in h else "N"
    f["cmode"] = h.get("x-amz-checksum-mode", "-")
    f["expect"] = "Y" if h.get("expect", "").lower() == "100-continue" else "N"
    f["x-id"] = (urllib.parse.parse_qs(query).get("x-id") or ["-"])[0]
    f["status"] = rec["response"]["start"].split(" ")[1] if rec.get("response") else "none"
    f["got100"] = "Y" if any("100" in i["status"] for i in r.get("interim", [])) else "N"
    size = h.get("x-amz-decoded-content-length") or h.get("content-length")
    f["size"] = size
    f["body_head"] = r.get("body_prefix", "")[:60]
    f["ua"] = h.get("user-agent", "-")
    f["sigheaders"] = (re.search(r"SignedHeaders=([^,]+)", h.get("authorization", "")) or [None, "-"])[1]
    return f


def main():
    rows = []
    for p in sorted(glob.glob(f"{LAB}/t5logs/*-*-*.jsonl")):
        tag = os.path.basename(p)[:-6]
        if tag.startswith("probe"):
            continue
        res = json.load(open(p[:-6] + ".result.json")) if os.path.exists(p[:-6] + ".result.json") else {}
        client, rest = tag.split("-", 1)
        be = "ceph-rgw" if rest.startswith("ceph-rgw") else rest.split("-")[0]
        mode = rest[len(be) + 1:]
        agg = defaultdict(lambda: defaultdict(set))
        counts = defaultdict(int)
        for line in open(p):
            d = json.loads(line)
            if "request" not in d:
                continue
            f = facts(d)
            counts[f["op"]] += 1
            for k, v in f.items():
                if k not in ("op",):
                    agg[f["op"]][k].add(str(v))
        for op, fs in agg.items():
            e = {"area": "t5", "part": 1, "client": client, "backend": be, "mode": mode, "op": op, "count": counts[op]}
            for k, v in fs.items():
                vv = sorted(v)
                e[k] = vv if len(vv) > 1 else vv[0]
            if op in ("UploadPart",):
                e["part_sizes"] = sorted({int(x) for x in fs["size"] if x and x != "None"}, reverse=True)
            rows.append(e)
        rows.append({"area": "t5", "part": 1, "client": client, "backend": be, "mode": mode, "op": "_client_results",
                     "results": res.get("results")})
    if "--write" in sys.argv:
        with open(OUT, "a") as fh:
            for e in rows:
                fh.write(json.dumps(e) + "\n")
    show = ["addr", "sha256", "CE", "TE", "CL", "decoded", "trailer", "cksum_hdr", "sdk_alg", "md5", "cmode", "expect", "got100", "x-id", "status"]
    for e in rows:
        if e["op"] == "_client_results":
            continue
        if "--all" not in sys.argv and e["op"] not in ("PutObject", "UploadPart", "CreateBucket", "DeleteObjects", "GetObject", "GetObject(range)", "CompleteMPU", "CreateMPU"):
            continue
        print(f'{e["client"]:8} {e["backend"]:8} {e["mode"]:9} {e["op"]:17} n={e["count"]:<3}', " ".join(f"{k}={e[k]}" for k in show), ("parts=" + str(e.get("part_sizes"))) if "part_sizes" in e else "")


if __name__ == "__main__":
    main()
