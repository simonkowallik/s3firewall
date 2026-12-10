"""s3op-py: boto3 adapter. Same contract as the Go/JS/Java adapters: one JSON line on stdout,
{"ok": bool, "status": int, "code": str, "extra": {...}}, exit 0 on ok.

--checksum required sets request/response checksum calculation to WHEN_REQUIRED (pre-2025 wire mode),
--sig v2 uses the legacy "s3" signer, --addr virtual uses virtual-hosted addressing.
"""
import argparse
import hashlib
import json
import sys

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.config import Config
from botocore.exceptions import ClientError


def main():
    p = argparse.ArgumentParser()
    for n in ("op", "endpoint", "access", "secret", "bucket", "key", "src-key", "keys", "file", "out", "range",
              "prefix", "delimiter", "sdk"):
        p.add_argument("--" + n)
    p.add_argument("--region", default="us-east-1")
    p.add_argument("--addr", default="path")
    p.add_argument("--checksum", default="default")
    p.add_argument("--sig", default="v4")
    p.add_argument("--payload-signing", default="default", choices=["default", "off"])
    p.add_argument("--part-size", type=int, default=8 * 1024 * 1024)
    p.add_argument("--expires", type=int, default=300)
    p.add_argument("--v1", action="store_true")
    p.add_argument("--insecure", action="store_true")
    p.add_argument("--retries", default="one", choices=["one", "default"],
                   help="one: at most one retry (matrix); default: botocore's configured defaults")
    a = p.parse_args()

    kw = {"s3": {"addressing_style": "path" if a.addr == "path" else "virtual",
                 **({"payload_signing_enabled": False} if a.payload_signing == "off" else {})},
          "proxies": {}}
    if a.retries == "one":          # botocore: max_attempts counts retries, so this is 2 attempts in total
        kw["retries"] = {"max_attempts": 1, "mode": "standard"}
    if a.sig == "v2":
        kw["signature_version"] = "s3"
    if a.checksum == "required":
        kw["request_checksum_calculation"] = "when_required"
        kw["response_checksum_validation"] = "when_required"
    c = boto3.client("s3", endpoint_url=a.endpoint, region_name=a.region, aws_access_key_id=a.access,
                     aws_secret_access_key=a.secret, config=Config(**kw),
                     verify=False if a.insecure else None)   # None: honour AWS_CA_BUNDLE
    B, K = a.bucket, a.key

    def run():
        op = a.op
        if op == "list-buckets":
            return {"buckets": [b["Name"] for b in c.list_buckets().get("Buckets", [])]}
        if op == "create-bucket":
            c.create_bucket(Bucket=B)
        elif op == "head-bucket":
            c.head_bucket(Bucket=B)
        elif op == "put":
            with open(a.file, "rb") as f:
                c.put_object(Bucket=B, Key=K, Body=f)
        elif op == "upload":
            c.upload_file(a.file, B, K, Config=TransferConfig(multipart_threshold=a.part_size,
                                                                multipart_chunksize=a.part_size))
        elif op == "get":
            o = c.get_object(Bucket=B, Key=K, **({"Range": a.range} if a.range else {}))
            d = o["Body"].read()
            if a.out:
                open(a.out, "wb").write(d)
            return {"len": len(d), "sha256": hashlib.sha256(d).hexdigest(), "etag": o.get("ETag")}
        elif op == "head":
            o = c.head_object(Bucket=B, Key=K)
            return {"len": o["ContentLength"], "etag": o.get("ETag")}
        elif op == "list":
            keys, prefixes = [], []
            extra = {k: v for k, v in (("Prefix", a.prefix), ("Delimiter", a.delimiter)) if v}
            if a.v1:
                o = c.list_objects(Bucket=B, **extra)
                keys = [x["Key"] for x in o.get("Contents", [])]
                prefixes = [x["Prefix"] for x in o.get("CommonPrefixes", [])]
            else:
                for page in c.get_paginator("list_objects_v2").paginate(Bucket=B, **extra):
                    keys += [x["Key"] for x in page.get("Contents", [])]
                    prefixes += [x["Prefix"] for x in page.get("CommonPrefixes", [])]
            return {"keys": keys, "prefixes": prefixes}
        elif op == "copy":
            c.copy_object(Bucket=B, Key=K, CopySource={"Bucket": B, "Key": a.src_key})
        elif op == "delete":
            c.delete_object(Bucket=B, Key=K)
        elif op == "delete-many":
            o = c.delete_objects(Bucket=B, Delete={"Objects": [{"Key": k} for k in a.keys.split(",")]})
            if o.get("Errors"):
                raise RuntimeError(f"DeleteObjects errors: {o['Errors'][:3]}")
            return {"deleted": len(o.get("Deleted", [])), "errors": 0}
        elif op == "delete-bucket":
            c.delete_bucket(Bucket=B)
        elif op in ("presign-get", "presign-put"):
            m = "get_object" if op == "presign-get" else "put_object"
            return {"url": c.generate_presigned_url(m, Params={"Bucket": B, "Key": K}, ExpiresIn=a.expires)}
        else:
            return None
        return {}

    try:
        extra = run()
        if extra is None:
            res = {"ok": False, "status": 0, "code": "UnsupportedOp", "extra": {"op": a.op}}
        else:
            res = {"ok": True, "status": 0 if a.op.startswith("presign") else 200, "code": "", "extra": extra}
    except ClientError as e:
        res = {"ok": False, "status": e.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0),
               "code": e.response.get("Error", {}).get("Code", ""), "extra": {"error": str(e)}}
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "status": 0, "code": "", "extra": {"error": repr(e)}}
    print(json.dumps(res))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
