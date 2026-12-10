"""Real S3 clients as test drivers (tier-1 client matrix).

Every client configuration maps the same small set of operations onto its own argv:

    put          single-request upload of a small file
    upload       multipart upload (7 MiB file, 5 MiB parts where the client lets us choose)
    get          download to a file
    head         HeadObject
    list         ListObjects (keys under the bucket)
    copy         server-side CopyObject
    delete-many  multi-object delete (DeleteObjects) where the client has one
    delete       DeleteObject
    presign-get  presigned GET URL (fetched by the harness, not the client)

run(op, ctx) returns a Result with the client's own view (ok, status, code, extra). Oracles live in
tests/test_client_matrix.py: direct-vs-via outcome, post-state read back with the raw harness, and the
wire diff of every request the client sent (client-side tap) against what reached the backend.

Tools come from clients/install.sh ($MB_TOOLS/bin, default clients/.tools/bin).
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.environ.get("MB_TOOLS", os.path.join(HERE, "..", "clients", ".tools"))
BIN = os.path.join(TOOLS, "bin")
OPS = ("put", "upload", "get", "head", "list", "copy", "presign-get", "delete-many", "delete")
VHOST_DOMAIN = "s3.mb.test"


class Result:
    def __init__(self, ok, status=0, code="", extra=None, rc=0, out="", err="", argv=None, took=0.0):
        self.ok, self.status, self.code, self.extra = ok, status, code, extra or {}
        self.rc, self.out, self.err, self.argv, self.took = rc, out, err, argv or [], took

    def summary(self):
        return {"ok": self.ok, "status": self.status, "code": self.code, "rc": self.rc,
                "extra": {k: v for k, v in self.extra.items() if k not in ("url", "error")},
                "err": (self.extra.get("error") or self.err or "")[-300:]}


class Ctx:
    """Where and how one client invocation talks: endpoint (host, port), identity, bucket, files."""

    def __init__(self, host, port, creds, region, bucket, key="", src_key="", keys=(), file="", out="",
                 workdir="", tls=False, ca=None, default_retries=False):
        self.host, self.port, self.creds, self.region = host, port, creds, region
        # the matrix limits retries so one request is one attempt; True keeps each client's own
        # retry defaults (tests/test_throttle.py measures them)
        self.default_retries = default_retries
        self.bucket, self.key, self.src_key, self.keys = bucket, key, src_key, list(keys)
        self.file, self.out, self.workdir, self.tls = file, out, workdir, tls
        self.ca = ca

    def url(self, vhost=False):
        host = VHOST_DOMAIN if vhost else self.host
        return f"{'https' if self.tls else 'http'}://{host}:{self.port}"


def _env(extra=None):
    env = {k: v for k, v in os.environ.items() if not k.upper().endswith("_PROXY") and not k.startswith("AWS_")}
    env["NO_PROXY"] = env["no_proxy"] = "*"
    # The runner's own ~/.aws/config must not leak into client defaults (a host setting such as
    # s3.payload_signing_enabled=false silently changes every AWS SDK's wire mode). Each client
    # configuration that needs a config file passes its own AWS_CONFIG_FILE.
    env["AWS_CONFIG_FILE"] = env["AWS_SHARED_CREDENTIALS_FILE"] = os.devnull
    env["AWS_EC2_METADATA_DISABLED"] = "true"
    env.update(extra or {})
    return env


def _java_truststore(ca):
    """JKS truststore holding the lab CA (Java ignores PEM bundles), created once next to it."""
    jks = os.path.splitext(ca)[0] + ".jks"
    if not os.path.exists(jks):
        subprocess.run(["keytool", "-importcert", "-noprompt", "-alias", "mbtest-lab-ca", "-file", ca,
                        "-keystore", jks, "-storepass", "changeit"], capture_output=True, check=True)
    return jks


def tls_env(ctx, family):
    """Environment that makes a client trust the lab CA when it talks TLS (decision Q8). Each
    client verifies the middlebox certificate; nothing runs with verification disabled."""
    if not ctx.tls or not ctx.ca:
        return {}
    if family in ("boto3", "awscli"):
        return {"AWS_CA_BUNDLE": ctx.ca}
    if family in ("aws-sdk-go-v2", "minio-go", "rclone", "s5cmd", "mc"):
        return {"SSL_CERT_FILE": ctx.ca}          # Go reads SSL_CERT_FILE on Linux
    if family == "aws-sdk-js-v3":
        return {"NODE_EXTRA_CA_CERTS": ctx.ca}
    if family.startswith("aws-sdk-java"):
        return {"JAVA_TOOL_OPTIONS": f"-Djavax.net.ssl.trustStore={_java_truststore(ctx.ca)} "
                                     "-Djavax.net.ssl.trustStorePassword=changeit"}
    return {}


def _run(argv, env=None, timeout=300, cwd=None):
    t = time.time()
    try:
        p = subprocess.run(argv, capture_output=True, text=True, env=_env(env), timeout=timeout, cwd=cwd)
        return p.returncode, p.stdout, p.stderr, time.time() - t
    except subprocess.TimeoutExpired as e:
        return 124, e.stdout or "", f"timeout after {timeout}s", time.time() - t
    except OSError as e:
        return 127, "", repr(e), time.time() - t


class Client:
    name = "?"
    family = "?"
    tier = 1
    tool = None                     # binary in $MB_TOOLS/bin that must exist
    addr = "path"
    expect = {}                     # wire expectations checked on the client-side tap (see test module)
    unsupported = ()

    def __init__(self, name=None, **kw):
        if name:
            self.name = name
        for k, v in kw.items():
            setattr(self, k, v)

    def available(self):
        return self.tool is None or os.access(os.path.join(BIN, self.tool), os.X_OK)

    def supports(self, op):
        return op not in self.unsupported

    def run(self, op, ctx):
        raise NotImplementedError

    def __repr__(self):
        return f"<Client {self.name}>"


# ------------------------------------------------------------------ SDK adapters (shared JSON contract)
class Adapter(Client):
    sdk = None
    args = ()

    def run(self, op, ctx):
        argv = [os.path.join(BIN, self.tool)]
        if self.sdk:
            argv += ["--sdk", self.sdk]
        argv += ["--op", op, "--endpoint", ctx.url(self.addr == "virtual"), "--region", ctx.region,
                 "--access", ctx.creds[0], "--secret", ctx.creds[1], "--bucket", ctx.bucket,
                 "--addr", self.addr, "--part-size", str(5 * 1024 * 1024)] + list(self.args)
        if ctx.default_retries and self.tool.startswith("s3op-py"):
            argv += ["--retries", "default"]
        for flag, val in (("--key", ctx.key), ("--src-key", ctx.src_key), ("--keys", ",".join(ctx.keys)),
                          ("--file", ctx.file), ("--out", ctx.out)):
            if val:
                argv += [flag, val]
        rc, out, err, took = _run(argv, tls_env(ctx, self.family))
        line = next((ln for ln in reversed(out.splitlines()) if ln.startswith("{")), None)
        if line is None:
            return Result(False, rc=rc, out=out, err=err, argv=argv, took=took)
        d = json.loads(line)
        return Result(bool(d.get("ok")), d.get("status", 0), d.get("code", ""), d.get("extra"), rc, out, err, argv, took)


# ------------------------------------------------------------------ AWS CLI v1 / v2
class AwsCli(Client):
    family = "awscli"
    crt = False
    unsigned = False
    checksum = "default"

    def _config(self, ctx):
        path = os.path.join(ctx.workdir, f"aws-{self.name}.cfg")
        lines = ["[default]", f"region = {ctx.region}", "s3 =",
                 f"  addressing_style = {'virtual' if self.addr == 'virtual' else 'path'}",
                 "  multipart_threshold = 5MB", "  multipart_chunksize = 5MB"]
        if self.crt:
            lines.append("  preferred_transfer_client = crt")
        if self.unsigned:   # Q13: deployments that disable payload signing (UNSIGNED-PAYLOAD over HTTP)
            lines.append("  payload_signing_enabled = false")
        if self.checksum == "required":
            lines += ["request_checksum_calculation = when_required", "response_checksum_validation = when_required"]
        open(path, "w").write("\n".join(lines) + "\n")
        return path

    def run(self, op, ctx):
        aws = os.path.join(BIN, self.tool)
        env = {"AWS_CONFIG_FILE": self._config(ctx), "AWS_SHARED_CREDENTIALS_FILE": os.devnull,
               "AWS_ACCESS_KEY_ID": ctx.creds[0], "AWS_SECRET_ACCESS_KEY": ctx.creds[1],
               "AWS_PAGER": ""}
        if not ctx.default_retries:
            env.update({"AWS_MAX_ATTEMPTS": "1", "AWS_RETRY_MODE": "standard"})
        ep = ["--endpoint-url", ctx.url(self.addr == "virtual")]   # no --no-cli-pager: v1 rejects it; AWS_PAGER="" is set in env
        s3u = f"s3://{ctx.bucket}/{ctx.key}"
        if op in ("put", "upload"):
            argv = [aws, "s3", "cp", ctx.file, s3u, "--only-show-errors"]
        elif op == "get":
            argv = [aws, "s3", "cp", s3u, ctx.out, "--only-show-errors"]
        elif op == "head":
            argv = [aws, "s3api", "head-object", "--bucket", ctx.bucket, "--key", ctx.key]
        elif op == "list":
            argv = [aws, "s3api", "list-objects-v2", "--bucket", ctx.bucket, "--output", "json"]
        elif op == "copy":
            argv = [aws, "s3", "cp", f"s3://{ctx.bucket}/{ctx.src_key}", s3u, "--only-show-errors"]
        elif op == "delete-many":
            argv = [aws, "s3api", "delete-objects", "--bucket", ctx.bucket, "--delete",
                    json.dumps({"Objects": [{"Key": k} for k in ctx.keys]}), "--output", "json"]
        elif op == "delete":
            argv = [aws, "s3", "rm", s3u, "--only-show-errors"]
        elif op == "presign-get":
            argv = [aws, "s3", "presign", s3u, "--expires-in", "300"]
        else:
            return Result(False, code="UnsupportedOp")
        env.update(tls_env(ctx, self.family))
        rc, out, err, took = _run(argv + ep, env)
        extra = {}
        if rc == 0 and op == "list":
            extra["keys"] = [c["Key"] for c in (json.loads(out or "{}").get("Contents") or [])]
        if rc == 0 and op == "head":
            d = json.loads(out)
            extra = {"len": d.get("ContentLength"), "etag": d.get("ETag")}
        if rc == 0 and op == "presign-get":
            extra["url"] = out.strip()
        if rc == 0 and op == "delete-many":
            d = json.loads(out or "{}")
            extra = {"deleted": len(d.get("Deleted") or []), "errors": len(d.get("Errors") or [])}
            rc = 1 if extra["errors"] else 0
        return _cli_result(rc, out, err, argv, took, extra)


def _cli_result(rc, out, err, argv, took, extra):
    m = re.search(r"\((\w+)\)|An error occurred \((\w+)\)|<Code>(\w+)</Code>|ERROR: S3 error: (\d+) \((\w+)\)", err or "")
    code = next((g for g in (m.groups() if m else ()) if g and not g.isdigit()), "") if m else ""
    st = re.search(r"\b([45]\d\d)\b", err or "")
    return Result(rc == 0, 200 if rc == 0 else (int(st.group(1)) if st else 0), code, extra, rc, out, err, argv, took)


# ------------------------------------------------------------------ s3cmd
class S3cmd(Client):
    family = "s3cmd"
    tool = "s3cmd"
    sigv2 = False
    expect_100 = True

    def _config(self, ctx):
        path = os.path.join(ctx.workdir, f"s3cmd-{self.name}.cfg")
        hb = f"%(bucket)s.{VHOST_DOMAIN}:{ctx.port}" if self.addr == "virtual" else f"{ctx.host}:{ctx.port}"
        base = f"{VHOST_DOMAIN}:{ctx.port}" if self.addr == "virtual" else f"{ctx.host}:{ctx.port}"
        open(path, "w").write("\n".join([
            "[default]", f"access_key = {ctx.creds[0]}", f"secret_key = {ctx.creds[1]}",
            f"host_base = {base}", f"host_bucket = {hb}", f"bucket_location = {ctx.region}",
            f"use_https = {'True' if ctx.tls else 'False'}",
            f"check_ssl_certificate = {'True' if ctx.tls and ctx.ca else 'False'}",
            f"ca_certs_file = {ctx.ca if ctx.tls and ctx.ca else ''}",
            # s3cmd dialect: signurl emits http:// URLs unless told otherwise, even over https
            f"signurl_use_https = {'True' if ctx.tls else 'False'}",
            f"signature_v2 = {'True' if self.sigv2 else 'False'}",
            f"use_http_expect = {'True' if self.expect_100 else 'False'}",
            "multipart_chunk_size_mb = 5", "proxy_host = ", "proxy_port = 0", "progress_meter = False",
            "" if ctx.default_retries else "max_retries = 1", ""]))
        return path

    def run(self, op, ctx):
        argv = [os.path.join(BIN, "s3cmd"), "-c", self._config(ctx)]
        s3u = f"s3://{ctx.bucket}/{ctx.key}"
        if op in ("put", "upload"):
            argv += ["put", ctx.file, s3u]
        elif op == "get":
            argv += ["get", "--force", s3u, ctx.out]
        elif op == "head":
            argv += ["info", s3u]
        elif op == "list":
            argv += ["ls", "--recursive", f"s3://{ctx.bucket}/"]
        elif op == "copy":
            argv += ["cp", f"s3://{ctx.bucket}/{ctx.src_key}", s3u]
        elif op == "delete-many":      # s3cmd uses multi-object delete for --recursive deletes
            argv += ["del", "--recursive", "--force", f"s3://{ctx.bucket}/{os.path.commonprefix(ctx.keys)}"]
        elif op == "delete":
            argv += ["del", s3u]
        elif op == "presign-get":
            argv += ["signurl", s3u, "+300"]
        else:
            return Result(False, code="UnsupportedOp")
        rc, out, err, took = _run(argv)
        extra = {}
        if rc == 0 and op == "list":
            extra["keys"] = [ln.split(f"s3://{ctx.bucket}/", 1)[1] for ln in out.splitlines() if f"s3://{ctx.bucket}/" in ln]
        if rc == 0 and op == "presign-get":
            extra["url"] = out.strip().splitlines()[-1]
        return _cli_result(rc, out, err, argv, took, extra)


# ------------------------------------------------------------------ rclone
class Rclone(Client):
    family = "rclone"
    tool = "rclone"
    unsupported = ("presign-get",)

    def run(self, op, ctx):
        env = {"RCLONE_CONFIG": os.devnull, "RCLONE_CONFIG_MB_TYPE": "s3", "RCLONE_CONFIG_MB_PROVIDER": "Other",
               "RCLONE_CONFIG_MB_ACCESS_KEY_ID": ctx.creds[0], "RCLONE_CONFIG_MB_SECRET_ACCESS_KEY": ctx.creds[1],
               "RCLONE_CONFIG_MB_ENDPOINT": ctx.url(self.addr == "virtual"), "RCLONE_CONFIG_MB_REGION": ctx.region,
               "RCLONE_CONFIG_MB_FORCE_PATH_STYLE": "false" if self.addr == "virtual" else "true"}
        r = [os.path.join(BIN, "rclone")] + ([] if ctx.default_retries else ["--retries", "1", "--low-level-retries", "1"]) + [
             "--s3-no-check-bucket", "--s3-upload-cutoff", "5M", "--s3-chunk-size", "5M"]
        rem = f"mb:{ctx.bucket}/{ctx.key}"
        if op in ("put", "upload"):
            argv = r + ["copyto", ctx.file, rem]
        elif op == "get":
            argv = r + ["copyto", rem, ctx.out]
        elif op == "head":
            argv = r + ["lsjson", "--stat", rem]
        elif op == "list":
            argv = r + ["lsf", "-R", "--files-only", f"mb:{ctx.bucket}"]
        elif op == "copy":
            argv = r + ["copyto", f"mb:{ctx.bucket}/{ctx.src_key}", rem]
        elif op == "delete-many":
            argv = r + ["delete", f"mb:{ctx.bucket}"] + sum((["--include", "/" + k] for k in ctx.keys), [])
        elif op == "delete":
            argv = r + ["deletefile", rem]
        else:
            return Result(False, code="UnsupportedOp")
        env.update(tls_env(ctx, self.family))
        rc, out, err, took = _run(argv, env)
        extra = {}
        if rc == 0 and op == "list":
            extra["keys"] = [ln for ln in out.splitlines() if ln]
        if rc == 0 and op == "head":
            extra["len"] = json.loads(out).get("Size")
        return _cli_result(rc, out, err, argv, took, extra)


# ------------------------------------------------------------------ s5cmd
class S5cmd(Client):
    family = "s5cmd"
    tool = "s5cmd"

    def run(self, op, ctx):
        env = {"AWS_ACCESS_KEY_ID": ctx.creds[0], "AWS_SECRET_ACCESS_KEY": ctx.creds[1], "AWS_REGION": ctx.region,
               "AWS_SHARED_CREDENTIALS_FILE": os.devnull, "AWS_CONFIG_FILE": os.devnull}
        r = [os.path.join(BIN, "s5cmd"), "--endpoint-url", ctx.url(False), "-r", "0"]
        s3u = f"s3://{ctx.bucket}/{ctx.key}"
        if op in ("put", "upload"):
            argv = r + ["cp", "-p", "5", ctx.file, s3u] if op == "upload" else r + ["cp", ctx.file, s3u]
        elif op == "get":
            argv = r + ["cp", s3u, ctx.out]
        elif op == "head":
            argv = r + ["head", s3u]
        elif op == "list":
            argv = r + ["--json", "ls", f"s3://{ctx.bucket}/*"]
        elif op == "copy":
            argv = r + ["cp", f"s3://{ctx.bucket}/{ctx.src_key}", s3u]
        elif op == "delete-many":
            argv = r + ["rm"] + [f"s3://{ctx.bucket}/{k}" for k in ctx.keys]
        elif op == "delete":
            argv = r + ["rm", s3u]
        elif op == "presign-get":
            argv = r + ["presign", "--expire", "5m", s3u]
        else:
            return Result(False, code="UnsupportedOp")
        env.update(tls_env(ctx, self.family))
        rc, out, err, took = _run(argv, env)
        extra = {}
        if rc == 0 and op == "list":
            extra["keys"] = [json.loads(ln)["key"].split(f"s3://{ctx.bucket}/", 1)[-1] for ln in out.splitlines() if ln.startswith("{")]
        if rc == 0 and op == "presign-get":
            extra["url"] = out.strip()
        if rc == 0 and "ERROR" in err:
            rc = 1
        return _cli_result(rc, out, err, argv, took, extra)


# ------------------------------------------------------------------ mc (MinIO client)
class Mc(Client):
    family = "mc"
    tool = "mc"

    def run(self, op, ctx):
        scheme = "https" if ctx.tls else "http"
        env = {"MC_HOST_mb": f"{scheme}://{ctx.creds[0]}:{ctx.creds[1]}@{ctx.host}:{ctx.port}", "MC_REGION": ctx.region}
        r = [os.path.join(BIN, "mc"), "--config-dir", os.path.join(ctx.workdir, "mc"), "--json"]   # verifies TLS (SSL_CERT_FILE)
        rem = f"mb/{ctx.bucket}/{ctx.key}"
        if op in ("put", "upload"):
            argv = r + ["cp", ctx.file, rem]
        elif op == "get":
            argv = r + ["cp", rem, ctx.out]
        elif op == "head":
            argv = r + ["stat", rem]
        elif op == "list":
            argv = r + ["ls", "--recursive", f"mb/{ctx.bucket}"]
        elif op == "copy":
            argv = r + ["cp", f"mb/{ctx.bucket}/{ctx.src_key}", rem]
        elif op == "delete-many":
            argv = r + ["rm"] + [f"mb/{ctx.bucket}/{k}" for k in ctx.keys]
        elif op == "delete":
            argv = r + ["rm", rem]
        elif op == "presign-get":
            argv = r + ["share", "download", "--expire", "5m", rem]
        else:
            return Result(False, code="UnsupportedOp")
        env.update(tls_env(ctx, self.family))
        rc, out, err, took = _run(argv, env)
        extra = {}
        docs = [json.loads(ln) for ln in out.splitlines() if ln.startswith("{")]
        if any(d.get("status") == "error" for d in docs):
            rc = rc or 1
            err = err + json.dumps([d.get("error") for d in docs if d.get("status") == "error"])[:500]
        if rc == 0 and op == "list":
            extra["keys"] = [d["key"] for d in docs if d.get("type") == "file"]
        if rc == 0 and op == "presign-get":
            extra["url"] = next((d.get("share") for d in docs if d.get("share")), "")
        if rc == 0 and op == "head":
            extra["len"] = next((d.get("size") for d in docs if "size" in d), None)
        return _cli_result(rc, out, err, argv, took, extra)


# ------------------------------------------------------------------ the catalog
def catalog():
    """Tier-1 client configurations. `expect` documents the wire mode the configuration must exercise
    (checked on the client-side tap, so a client upgrade that silently changes its mode is noticed)."""
    A = Adapter
    return [
        # boto3
        A("boto3", family="boto3", tool="s3op-py", expect={"put_sha": "hex"}),
        A("boto3-required", family="boto3", tool="s3op-py", args=["--checksum", "required"], expect={"put_sha": "hex"}),
        A("boto3-virtual", family="boto3", tool="s3op-py", addr="virtual", expect={"vhost": True}),
        A("boto3-unsigned", family="boto3", tool="s3op-py", args=["--payload-signing", "off"],
          expect={"put_sha": "UNSIGNED-PAYLOAD"}),
        A("boto3-sigv2", family="boto3", tool="s3op-py", args=["--sig", "v2"], expect={"auth": "AWS "},
          unsupported=("presign-get",)),
        # aws-sdk-go-v2 and minio-go
        A("go-v2", family="aws-sdk-go-v2", tool="s3op-go", sdk="aws"),
        A("go-v2-virtual", family="aws-sdk-go-v2", tool="s3op-go", sdk="aws", addr="virtual", expect={"vhost": True}),
        A("go-v2-required", family="aws-sdk-go-v2", tool="s3op-go", sdk="aws", args=["--checksum", "required"]),
        A("minio-go", family="minio-go", tool="s3op-go", sdk="minio", expect={"put_sha": "STREAMING-AWS4-HMAC-SHA256-PAYLOAD"}),
        A("minio-go-trailer", family="minio-go", tool="s3op-go", sdk="minio", args=["--trailing"],
          expect={"put_sha": "STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER"}),
        A("minio-go-sigv2", family="minio-go", tool="s3op-go", sdk="minio", args=["--sig", "v2"], expect={"auth": "AWS "}),
        # aws-sdk-js-v3
        A("js-v3-stream", family="aws-sdk-js-v3", tool="s3op-js", args=["--body", "stream"],
          expect={"put_sha": "STREAMING-UNSIGNED-PAYLOAD-TRAILER", "put_te": True}),
        A("js-v3-buffer", family="aws-sdk-js-v3", tool="s3op-js", args=["--body", "buffer"]),
        A("js-v3-required", family="aws-sdk-js-v3", tool="s3op-js", args=["--body", "buffer", "--checksum", "required"]),
        A("js-v3-virtual", family="aws-sdk-js-v3", tool="s3op-js", addr="virtual", args=["--body", "buffer"], expect={"vhost": True}),
        # aws-sdk-java v2 / v1
        A("java-v2", family="aws-sdk-java-v2", tool="s3op-java", sdk="v2",
          expect={"put_sha": "STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER"}),
        A("java-v2-required", family="aws-sdk-java-v2", tool="s3op-java", sdk="v2", args=["--checksum", "required"],
          expect={"put_sha": "STREAMING-AWS4-HMAC-SHA256-PAYLOAD"}),
        A("java-v2-async", family="aws-sdk-java-v2", tool="s3op-java", sdk="v2async",
          unsupported=("head", "list", "copy", "delete-many", "delete", "presign-get")),
        A("java-v1", family="aws-sdk-java-v1", tool="s3op-java", sdk="v1", unsupported=("presign-get",)),
        # CLIs
        AwsCli("awscli1", tool="aws1"),
        AwsCli("awscli2", tool="aws2"),
        AwsCli("awscli2-crt", tool="aws2", crt=True, expect={"upload_sha": "STREAMING-UNSIGNED-PAYLOAD-TRAILER"}),
        AwsCli("awscli2-virtual", tool="aws2", addr="virtual", expect={"vhost": True}),
        AwsCli("awscli1-unsigned", tool="aws1", unsigned=True, expect={"put_sha": "UNSIGNED-PAYLOAD"}),
        AwsCli("awscli2-unsigned", tool="aws2", unsigned=True,   # v2 then streams an unsigned checksum trailer
               expect={"put_sha": "STREAMING-UNSIGNED-PAYLOAD-TRAILER"}),
        S3cmd("s3cmd", expect={"get_slash": False}),
        S3cmd("s3cmd-virtual", addr="virtual", expect={"vhost": True}),
        S3cmd("s3cmd-sigv2", sigv2=True, expect={"auth": "AWS "}),
        S3cmd("s3cmd-noexpect", expect_100=False),
        Rclone("rclone", expect={"put_sha": "UNSIGNED-PAYLOAD"}),
        # legacy SDKs: last releases before the default-checksum change (report F12 / C9)
        A("boto3-legacy", family="boto3", tool="s3op-py-legacy", tier=1, expect={"put_sha": "hex"}),
        A("go-v2-legacy", family="aws-sdk-go-v2", tool="s3op-go-legacy", sdk="aws"),
        A("js-v3-legacy", family="aws-sdk-js-v3", tool="s3op-js-legacy", args=["--body", "buffer"]),
        A("java-v2-legacy", family="aws-sdk-java-v2", tool="s3op-java-legacy", sdk="v2",
          expect={"put_sha": "STREAMING-AWS4-HMAC-SHA256-PAYLOAD"}),
        AwsCli("awscli1-legacy", tool="aws1-legacy"),
        AwsCli("awscli2-legacy", tool="aws2-legacy"),
        S5cmd("s5cmd"),
        Mc("mc"),
    ]


def by_name():
    return {c.name: c for c in catalog()}


def versions():
    """Client versions for the report header (best effort)."""
    out = {}
    for name, argv in (("aws1", ["aws1", "--version"]), ("aws2", ["aws2", "--version"]),
                       ("s3cmd", ["s3cmd", "--version"]), ("rclone", ["rclone", "version"]),
                       ("s5cmd", ["s5cmd", "version"]), ("mc", ["mc", "--version"]), ("warp", ["warp", "--version"])):
        p = os.path.join(BIN, argv[0])
        if os.access(p, os.X_OK):
            rc, o, e, _ = _run([p] + argv[1:], timeout=30)
            out[name] = ((o or e).strip().splitlines() or [""])[0][:120]
    return out


def workdir():
    return tempfile.mkdtemp(prefix="mbclients-")


def cleanup(d):
    shutil.rmtree(d, ignore_errors=True)
