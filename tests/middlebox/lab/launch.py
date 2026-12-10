#!/usr/bin/env python3
"""Start the lab's tap process or the null middlebox with the listener set derived from
harness/config.py (one listener per backend, port scheme documented there).

    launch.py taps   # tapB-<backend> 20000+k -> backend, tapC-<backend> 25000+k -> middlebox, control 29999
    launch.py null   # null middlebox: 21000+k -> tapB, 26000+k -> toxiproxy 24000+k

Environment for `taps`:
    MB_IMPL          middlebox tapC forwards to (null|haproxy|mutant); default null
    MB_VIA_HOST      host of an external middlebox (with MB_VIA_BASE); overrides MB_IMPL
    MB_VIA_BASE      first port of an external middlebox's per-backend listeners (port = base + k)
    BIND             listen address (default 127.0.0.1; use 0.0.0.0 if an external middlebox must
                     reach the tapB listeners)
"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from harness.config import IMPL_BASE, LAB_BACKENDS, SPLIT_NODES  # noqa: E402

bind = os.environ.get("BIND", "127.0.0.1")
mode = sys.argv[1] if len(sys.argv) > 1 else "taps"
args = [sys.executable, "-u", os.path.join(HERE, "harness", "tap.py")]

if mode == "taps":
    via_host = os.environ.get("MB_VIA_HOST", "127.0.0.1")
    via_base = int(os.environ.get("MB_VIA_BASE") or IMPL_BASE[os.environ.get("MB_IMPL", "null")][0])
    for name, (k, port, _, _) in LAB_BACKENDS.items():
        args += ["--listen", f"tapb-{name}={bind}:{20000 + k}=127.0.0.1:{port}"]
        args += ["--listen", f"tapc-{name}={bind}:{25000 + k}={via_host}:{via_base + k}"]
    args += ["--control", f"{bind}:29999"]
elif mode == "null":
    for name, (k, _, _, _) in LAB_BACKENDS.items():
        args += ["--listen", f"mb-{name}={bind}:{21000 + k}=127.0.0.1:{20000 + k}"]
        args += ["--listen", f"mbf-{name}={bind}:{26000 + k}=127.0.0.1:{24000 + k}"]
    args += ["--no-record"]
elif mode == "mutant":
    args = [sys.executable, "-u", os.path.join(HERE, "lab", "middlebox", "mutant", "mutant.py"),
            "--mutate", os.environ.get("MUTANT", "none")]
    base, fbase = IMPL_BASE["mutant"]
    for name, (k, _, _, _) in LAB_BACKENDS.items():
        args += ["--listen", f"mm-{name}={bind}:{base + k}=127.0.0.1:{20000 + k}"]
        args += ["--listen", f"mmf-{name}={bind}:{fbase + k}=127.0.0.1:{24000 + k}"]
    split = dict(x.split(":", 1) for x in os.environ.get("SPLIT_NODES", "").split(",") if ":" in x) or SPLIT_NODES
    for name, node_b in split.items():            # MUTANT=split: reads to the second node's tapB
        args += ["--read-upstream", f"mm-{name}=127.0.0.1:{20000 + LAB_BACKENDS[node_b][0]}"]
    args += ["--fw-control", f"{bind}:23999"]        # scenario API of the reference firewall (MUTANT=firewall)
else:
    sys.exit(f"unknown mode {mode}")

os.execv(args[0], args)
