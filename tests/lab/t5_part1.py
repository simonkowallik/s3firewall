"""T5 part 1: drive real clients through the logging proxy (t5_proxy.py) against MinIO and Ceph RGW.
usage: t5_part1.py [client ...]   (default all). Writes t5logs/<client>-<backend>-<mode>.jsonl (proxy log)
and t5logs/<client>-<backend>-<mode>.out (client output)."""
import os, sys, subprocess, time, random, string, json, socket, shutil

LAB = os.path.dirname(os.path.abspath(__file__))
SP = os.path.dirname(LAB)
VENV = f"{SP}/venv/bin"
TOOLS = f"{SP}/tools/bin"
LOGS = f"{LAB}/t5logs"
DATA = f"{LAB}/t5data"
os.makedirs(LOGS, exist_ok=True)
os.makedirs(DATA, exist_ok=True)
SMALL, LARGE = f"{DATA}/small.bin", f"{DATA}/large.bin"
if not os.path.exists(LARGE):
    open(SMALL, "wb").write(os.urandom(1024))
    open(LARGE, "wb").write(os.urandom(20 * 1024 * 1024))
AK, SK = "AKADMIN0000000000001", "secretadmin000000000000000000000000000001"
BACKENDS = {"minio": 9000, "ceph-rgw": 7480}
RUN = "".join(random.choice(string.ascii_lowercase) for _ in range(4))
TMP = f"{SP}/t5tmp"
os.makedirs(TMP, exist_ok=True)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def base_env(mode):
    e = dict(os.environ)
    for k in list(e):
        if k.startswith("AWS_"):
            del e[k]
    e.update(AWS_ACCESS_KEY_ID=AK, AWS_SECRET_ACCESS_KEY=SK, AWS_DEFAULT_REGION="us-east-1", AWS_REGION="us-east-1",
             AWS_CONFIG_FILE=f"{TMP}/none", AWS_SHARED_CREDENTIALS_FILE=f"{TMP}/none", HOME=TMP)
    if mode == "required":
        e.update(AWS_REQUEST_CHECKSUM_CALCULATION="WHEN_REQUIRED", AWS_RESPONSE_CHECKSUM_VALIDATION="WHEN_REQUIRED")
    return e


def aws_cli(binary):
    def ops(port, b, mode, be):
        ep = ["--endpoint-url", f"http://localhost:{port}"]
        a = [binary] + ep
        return [
            ("create", a + ["s3", "mb", f"s3://{b}"]),
            ("put-small", a + ["s3", "cp", SMALL, f"s3://{b}/small"]),
            ("put-large", a + ["s3", "cp", LARGE, f"s3://{b}/large"]),
            ("get", a + ["s3", "cp", f"s3://{b}/large", f"{TMP}/dl.bin"]),
            ("get-range", a + ["s3api", "get-object", "--bucket", b, "--key", "small", "--range", "bytes=10-19", f"{TMP}/rg.bin"]),
            ("list", a + ["s3", "ls", f"s3://{b}"]),
            ("delete", a + ["s3", "rm", f"s3://{b}/small"]),
            ("put-x1", a + ["s3api", "put-object", "--bucket", b, "--key", "x1", "--body", SMALL]),
            ("multi-delete", a + ["s3api", "delete-objects", "--bucket", b, "--delete", '{"Objects":[{"Key":"large"},{"Key":"x1"}]}']),
            ("delete-bucket", a + ["s3", "rb", f"s3://{b}"]),
        ]
    return ops


def boto_ops(port, b, mode, be):
    return [("boto3", [f"{VENV}/python", f"{LAB}/t5clients/boto_ops.py", str(port), b, mode, SMALL, LARGE])]


def s3cmd_ops(port, b, mode, be):
    cfg = f"{TMP}/s3cmd-{port}.cfg"
    open(cfg, "w").write(f"[default]\naccess_key={AK}\nsecret_key={SK}\nhost_base=localhost:{port}\nhost_bucket=localhost:{port}\n"
                         f"use_https=False\nbucket_location=us-east-1\n")
    a = [f"{VENV}/s3cmd", "-c", cfg]
    return [
        ("create", a + ["mb", f"s3://{b}"]),
        ("put-small", a + ["put", SMALL, f"s3://{b}/small"]),
        ("put-large", a + ["put", LARGE, f"s3://{b}/large"]),
        ("get", a + ["get", "--force", f"s3://{b}/large", f"{TMP}/dl.bin"]),
        ("list", a + ["ls", f"s3://{b}"]),
        ("delete", a + ["del", f"s3://{b}/small"]),
        ("put-x1", a + ["put", SMALL, f"s3://{b}/x1"]),
        ("multi-delete", a + ["del", "--recursive", "--force", f"s3://{b}/"]),
        ("delete-bucket", a + ["rb", f"s3://{b}"]),
    ]


def rclone_ops(port, b, mode, be):
    prov = {"minio": "Minio", "ceph-rgw": "Ceph"}[be]
    extra = ",use_data_integrity_protections=true" if mode == "integrity" else ""
    r = f":s3,provider={prov},access_key_id={AK},secret_access_key={SK},endpoint='http://localhost:{port}',region=us-east-1{extra}:"
    a = [f"{TOOLS}/rclone", "--config", f"{TMP}/rclone.conf", "--retries", "1", "--low-level-retries", "1"]
    return [
        ("create", a + ["mkdir", f"{r}{b}"]),
        ("put-small", a + ["copyto", SMALL, f"{r}{b}/small"]),
        ("put-large", a + ["copyto", LARGE, f"{r}{b}/large"]),
        ("put-large-mp", a + ["copyto", "--s3-upload-cutoff", "5M", LARGE, f"{r}{b}/largemp"]),
        ("get", a + ["copyto", f"{r}{b}/large", f"{TMP}/dl.bin"]),
        ("get-range", a + ["cat", "--offset", "10", "--count", "10", f"{r}{b}/small"]),
        ("list", a + ["lsf", f"{r}{b}"]),
        ("delete", a + ["deletefile", f"{r}{b}/small"]),
        ("multi-delete", a + ["delete", f"{r}{b}"]),
        ("delete-bucket", a + ["rmdir", f"{r}{b}"]),
    ]


def s5cmd_ops(port, b, mode, be):
    a = [f"{TOOLS}/s5cmd", "--endpoint-url", f"http://localhost:{port}", "--retry-count", "1"]
    return [
        ("create", a + ["mb", f"s3://{b}"]),
        ("put-small", a + ["cp", SMALL, f"s3://{b}/small"]),
        ("put-large", a + ["cp", LARGE, f"s3://{b}/large"]),
        ("get", a + ["cp", f"s3://{b}/large", f"{TMP}/dl.bin"]),
        ("list", a + ["ls", f"s3://{b}"]),
        ("delete", a + ["rm", f"s3://{b}/small"]),
        ("put-x1", a + ["cp", SMALL, f"s3://{b}/x1"]),
        ("multi-delete", a + ["rm", f"s3://{b}/large", f"s3://{b}/x1"]),
        ("delete-bucket", a + ["rb", f"s3://{b}"]),
    ]


def go_ops(impl):
    def ops(port, b, mode, be):
        return [(impl, [f"{LAB}/t5clients/goclient/t5client", impl, str(port), b, mode, "ops", SMALL, LARGE])]
    return ops


def js_ops(port, b, mode, be):
    return [("jsv3", ["node", f"{LAB}/t5clients/jsclient/t5.mjs", str(port), b, mode, "ops", SMALL, LARGE])]


def java_ops(port, b, mode, be):
    d = f"{LAB}/t5clients/javaclient"
    return [("javav2", ["java", "-cp", f"{d}/lib/*:{d}", "T5", str(port), b, mode, "ops", SMALL, LARGE])]


CLIENTS = {
    "boto3": (boto_ops, ["default", "required"]),
    "awscli1": (aws_cli(f"{VENV}/aws"), ["default", "required"]),
    "awscli2": (aws_cli(f"{TOOLS}/aws"), ["default", "required"]),
    "s3cmd": (s3cmd_ops, ["default"]),
    "rclone": (rclone_ops, ["default", "integrity"]),
    "s5cmd": (s5cmd_ops, ["default"]),
    "miniogo": (go_ops("miniogo"), ["default", "trailer"]),
    "awsgo2": (go_ops("awsgo2"), ["default", "required"]),
    "jsv3": (js_ops, ["default", "required"]),
    "javav2": (java_ops, ["default", "required"]),
}


def run_one(client, be, mode):
    port = free_port()
    tag = f"{client}-{be}-{mode}"
    plog = f"{LOGS}/{tag}.jsonl"
    if os.path.exists(plog):
        os.remove(plog)
    px = subprocess.Popen([f"{VENV}/python", f"{LAB}/t5_proxy.py", str(port), str(BACKENDS[be]), plog],
                          stdout=subprocess.DEVNULL, stderr=open(f"{LOGS}/{tag}.proxy.err", "w"))
    time.sleep(0.5)
    b = f"t5-{client}-{be.split('-')[0]}-{mode[:3]}-{RUN}".lower()
    fn, _ = CLIENTS[client]
    env = base_env(mode)
    results = []
    with open(f"{LOGS}/{tag}.out", "w") as of:
        for op, argv in fn(port, b, mode, be):
            t0 = time.time()
            try:
                p = subprocess.run(argv, env=env, capture_output=True, timeout=300, cwd=TMP)
                rc, so, se = p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace")
            except subprocess.TimeoutExpired:
                rc, so, se = "timeout", "", ""
            of.write(f"### {op} rc={rc} t={time.time()-t0:.1f}s\n{' '.join(argv)}\n--stdout--\n{so[-3000:]}\n--stderr--\n{se[-3000:]}\n")
            if op in ("boto3", "miniogo", "awsgo2", "jsv3", "javav2"):
                for line in so.splitlines():
                    try:
                        d = json.loads(line)
                        results.append({"op": d["op"], "ok": d["ok"] == "True" or d["ok"] == "true", "err": d.get("err"), "extra": d.get("extra")})
                    except Exception:
                        pass
                if not results:
                    results.append({"op": "all", "ok": False, "err": se[-500:]})
            else:
                results.append({"op": op, "ok": rc == 0, "err": None if rc == 0 else (se or so)[-400:]})
    time.sleep(0.5)
    px.terminate()
    px.wait()
    json.dump({"client": client, "backend": be, "mode": mode, "bucket": b, "results": results},
              open(f"{LOGS}/{tag}.result.json", "w"))
    print(tag, " ".join(f"{r['op']}:{'ok' if r['ok'] else 'FAIL'}" for r in results), flush=True)


def probes():
    """Default-addressing probes for SDKs that are said to default to virtual-hosted style."""
    port = free_port()
    plog = f"{LOGS}/probe-addressing.jsonl"
    if os.path.exists(plog):
        os.remove(plog)
    px = subprocess.Popen([f"{VENV}/python", f"{LAB}/t5_proxy.py", str(port), "9000", plog], stdout=subprocess.DEVNULL)
    time.sleep(0.5)
    env = base_env("default")
    d = f"{LAB}/t5clients"
    cmds = {
        "awsgo2": [f"{d}/goclient/t5client", "awsgo2", str(port), "t5-probe", "default", "probe", SMALL, LARGE],
        "miniogo": [f"{d}/goclient/t5client", "miniogo", str(port), "t5-probe", "default", "probe", SMALL, LARGE],
        "jsv3": ["node", f"{d}/jsclient/t5.mjs", str(port), "t5-probe", "default", "probe", SMALL, LARGE],
        "javav2": ["java", "-cp", f"{d}/javaclient/lib/*:{d}/javaclient", "T5", str(port), "t5-probe", "default", "probe", SMALL, LARGE],
        "boto3": [f"{VENV}/python", f"{d}/boto_ops.py", str(port), "t5-probe", "default", SMALL, LARGE, "probe"],
        "awscli2": [f"{TOOLS}/aws", "--endpoint-url", f"http://localhost:{port}", "s3", "ls", "s3://t5-probe"],
        "awscli1": [f"{VENV}/aws", "--endpoint-url", f"http://localhost:{port}", "s3", "ls", "s3://t5-probe"],
    }
    for name, argv in cmds.items():
        p = subprocess.run(argv, env=env, capture_output=True, timeout=120, cwd=TMP)
        print("probe", name, p.returncode, p.stdout.decode()[-300:].strip(), p.stderr.decode()[-200:].strip())
    time.sleep(0.5)
    px.terminate()


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["probe"]:
        probes()
        sys.exit()
    for c in (args or list(CLIENTS)):
        for be in BACKENDS:
            for mode in CLIENTS[c][1]:
                run_one(c, be, mode)
