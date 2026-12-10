"""Topology and identity configuration.

Precedence: built-in lab defaults < YAML/JSON file ($MB_CONFIG, else ./mbtest.config.yaml) < env.

Built-in lab defaults (see lab/docker-compose.yml, all on the host network, 127.0.0.1):

    backend k      native port  tapB 20000+k   MB 2x000+k (impl)   tapC 25000+k   MB-faults 2y000+k
    null MB      : 21000+k (upstream tapB), faults listener 26000+k (upstream toxiproxy 24000+k)
    haproxy MB   : 22000+k                , faults listener 27000+k
    mutant MB    : 23000+k                , faults listener 28000+k
    tap control  : 29999 (tapB and tapC listeners live in one tap process)
    toxiproxy API: 8474

Environment:
    MB_IMPL=direct|null|haproxy|mutant|external
                                              which middlebox "via" points at (default null);
                                              direct = no middlebox (via = backend through tapB);
                                              external = per-backend listeners (VIPs) from the
                                              config file or MB_VIA_<BACKEND>
    MB_BACKENDS=silo,ceph-rgw                 restrict the backends under test
    MB_VIA_<BACKEND>=host:port                override the middlebox listener for one backend
                                              (BACKEND upper-case, '-' -> '_'); required for external
    MB_VIA_TLS=1, MB_CA=/path/ca.pem          client->middlebox leg uses TLS
    MB_TAP_CONTROL=host:port                  tap control API (default 127.0.0.1:29999)
    MB_RW=AK:SK, MB_ALT=AK:SK                 identities
    MB_WIRE_MODE=passthrough|resign           byte-level wire oracle decides (default) or is info only
"""
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RW = ("AKADMIN0000000000001", "secretadmin000000000000000000000000000001")
ALT = ("AKREADWRITE00000001", "secretrw0000000000000000000000000000000001")
# identity of the re-signing reference middlebox (MUTANT=resign), seeded by lab/seed.sh
MB_IDENTITY = ("AKMIDDLEBOX000000001", "secretmb0000000000000000000000000000000001")

# name: (index k, native port, region, features)
LAB_BACKENDS = {
    "minio":       (0, 9000, "us-east-1", {"versioning", "object-lock", "select", "minio-ext", "sigv2", "alt"}),
    "silo":        (1, 9010, "us-east-1", {"versioning", "object-lock", "select", "minio-ext", "sigv2", "alt"}),
    "ceph-rgw":    (2, 7480, "us-east-1", {"versioning", "object-lock", "sigv2", "alt"}),
    "garage":      (3, 3900, "garage", set()),
    "seaweedfs":   (4, 8333, "us-east-1", {"versioning", "sigv2", "alt"}),
    "rustfs":      (5, 9100, "us-east-1", {"versioning", "sigv2"}),
    "versitygw":   (6, 7070, "us-east-1", {"versioning"}),
    "cloudserver": (7, 8000, "us-east-1", {"versioning", "sigv2"}),
    "s3proxy":     (8, 8080, "us-east-1", {"sigv2"}),
    # not S3: parse-reporting HTTP origin (harness/echo.py) for framing/desync probes (report F9, C13)
    "echo":        (9, 9900, "us-east-1", {"echo"}),
    # Ceph RGW on RADOS (mon+mgr+1 OSD), next to the dbstore RGW above (decision Q5)
    "ceph-rados":  (10, 7490, "us-east-1", {"versioning", "object-lock", "sigv2", "alt"}),
    # s3proxy without a virtual-host domain: path style by IP works (decision Q10)
    "s3proxy-path": (11, 8081, "us-east-1", {"sigv2", "no-vhost"}),
    # second radosgw node of the ceph-rados cluster (same RADOS pools and users): split routing (decision 22)
    "ceph-rados-b": (12, 7491, "us-east-1", {"versioning", "object-lock", "sigv2", "alt", "split-node"}),
}
# read/write split routing in the lab: backend -> its second node (reads go there via MUTANT=split)
SPLIT_NODES = {"ceph-rados": "ceph-rados-b"}
# impl -> (first port of the per-backend "via" listeners, first port of the faults listeners).
# "direct" = no middlebox: via is the backend itself, reached only through the recording tapB
# (a byte-exact forwarder), so the identical suite runs with and without a middlebox.
IMPL_BASE = {"direct": (20000, 24000), "null": (21000, 26000), "haproxy": (22000, 27000),
             "mutant": (23000, 28000),
             # TLS client leg (TLS offload): haproxy 22100+k, lab CA from lab/tls/gen.sh; no faults listener
             "haproxy-tls": (22100, None),
             # reference haproxy with default limits (tune.http.maxhdr 101); "haproxy" is tuned
             "haproxy-default": (22200, None)}
LAB_CA = os.path.join(HERE, "lab", "tls", "out", "ca.crt")
DEFAULT_SMOKE = ["silo", "ceph-rgw"]
# Host header template per backend ({port} = the port the client connects to). s3proxy with a
# virtual-host domain treats any other Host (an IP, "localhost") as a bucket name, so it must be
# addressed by the lab domain even for path-style requests.
LAB_HOST_HEADER = {"s3proxy": "s3.mb.test:{port}"}


class Backend:
    def __init__(self, name, region, direct, via, via_tapped=None, via_faults=None, tapb=None, tapc=None,
                 toxi_listen=None, toxi_upstream=None, features=(), via_tls=False, ca=None, host_header=None):
        self.name, self.region = name, region
        self.direct, self.via, self.via_tapped, self.via_faults = direct, via, via_tapped, via_faults
        self.tapb, self.tapc = tapb, tapc            # tap listener names
        self.toxi_listen, self.toxi_upstream = toxi_listen, toxi_upstream
        self.features = set(features)
        self.via_tls, self.ca = via_tls, ca
        self.host_header = host_header

    def __repr__(self):
        return f"<Backend {self.name} direct={self.direct} via={self.via}>"


class Config:
    def __init__(self):
        self.impl = os.environ.get("MB_IMPL", "null")
        self.rw, self.alt = RW, ALT
        self.tap_control = os.environ.get("MB_TAP_CONTROL", "127.0.0.1:29999")
        self.toxiproxy = os.environ.get("MB_TOXIPROXY", "127.0.0.1:8474")
        self.allow_added_headers = ["via", "x-forwarded-for", "x-forwarded-proto", "x-forwarded-host",
                                    "x-forwarded-port", "x-real-ip", "forwarded"]
        self.allow_reframe = False
        # passthrough: the middlebox forwards the client's own signature, so request/response bytes
        #              must stay identical apart from hop-by-hop matters (the default; transport-only)
        # resign:      the middlebox terminates and re-signs; wire differences are recorded as info
        #              and only outcome/state oracles decide (research report, "Scope assumption")
        self.wire_mode = "passthrough"
        self.backends = {}
        self._lab_defaults()
        self._load_file()
        self._load_env()
        sel = os.environ.get("MB_BACKENDS")
        if sel:
            want = [s.strip() for s in sel.split(",") if s.strip()]
            self.backends = {k: v for k, v in self.backends.items() if k in want}

    def _lab_defaults(self):
        base, fbase = IMPL_BASE.get(self.impl, (None, None))
        for name, (k, port, region, feats) in LAB_BACKENDS.items():
            self.backends[name] = Backend(
                name, region,
                direct=f"127.0.0.1:{port}",
                via=f"127.0.0.1:{base + k}" if base else None,
                via_tapped=f"127.0.0.1:{25000 + k}",
                via_faults=f"127.0.0.1:{fbase + k}" if fbase else None,
                tapb=f"tapb-{name}", tapc=f"tapc-{name}",
                toxi_listen=f"127.0.0.1:{24000 + k}", toxi_upstream=f"127.0.0.1:{20000 + k}",
                features=feats, host_header=LAB_HOST_HEADER.get(name),
                via_tls=self.impl.endswith("-tls"), ca=LAB_CA if self.impl.endswith("-tls") else None)

    def _load_file(self):
        path = os.environ.get("MB_CONFIG") or os.path.join(HERE, "mbtest.config.yaml")
        if not os.path.exists(path):
            return
        with open(path) as f:
            if path.endswith(".json"):
                cfg = json.load(f)
            else:
                import yaml
                cfg = yaml.safe_load(f) or {}
        ids = cfg.get("identities") or {}
        if ids.get("rw"):
            self.rw = tuple(ids["rw"])
        if ids.get("alt"):
            self.alt = tuple(ids["alt"])
        self.tap_control = cfg.get("tap_control", self.tap_control)
        self.toxiproxy = cfg.get("toxiproxy", self.toxiproxy)
        wire = cfg.get("wire") or {}
        self.allow_added_headers = [h.lower() for h in wire.get("allow_added_headers", self.allow_added_headers)]
        self.allow_reframe = bool(wire.get("allow_reframe", self.allow_reframe))
        self.wire_mode = wire.get("mode", self.wire_mode)
        if cfg.get("replace_backends"):
            self.backends = {}
        for name, spec in (cfg.get("backends") or {}).items():
            b = self.backends.get(name) or Backend(name, spec.get("region", "us-east-1"), None, None)
            for attr in ("region", "direct", "via", "via_tapped", "via_faults", "tapb", "tapc", "toxi_listen",
                         "toxi_upstream", "via_tls", "ca", "host_header"):
                if attr in spec:
                    setattr(b, attr, spec[attr])
            if "features" in spec:
                b.features = set(spec["features"])
            self.backends[name] = b

    def _load_env(self):
        self.wire_mode = os.environ.get("MB_WIRE_MODE", self.wire_mode)
        for env, attr in (("MB_RW", "rw"), ("MB_ALT", "alt")):
            v = os.environ.get(env)
            if v and ":" in v:
                setattr(self, attr, tuple(v.split(":", 1)))
        tls = os.environ.get("MB_VIA_TLS") == "1"
        ca = os.environ.get("MB_CA")
        for name, b in self.backends.items():
            v = os.environ.get("MB_VIA_" + name.upper().replace("-", "_"))
            if v:
                b.via = v
            if tls:
                b.via_tls = True
            if ca:
                b.ca = ca


_CFG = None


def get():
    global _CFG
    if _CFG is None:
        _CFG = Config()
    return _CFG
