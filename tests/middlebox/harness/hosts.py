"""Name resolution for virtual-hosted addressing with real clients.

Clients resolve <bucket>.s3.mb.test themselves, so every bucket name used with a virtual-hosted client
needs an /etc/hosts entry (no wildcard support there). In the docker lab and in CI the runner is root;
elsewhere point MB_HOSTS_FILE at a writable hosts file used by the clients or run dnsmasq.
"""
import os

HOSTS = os.environ.get("MB_HOSTS_FILE", "/etc/hosts")
ADDR = os.environ.get("MB_VHOST_ADDR", "127.0.0.1")


def ensure(names):
    """Make every name resolve to MB_VHOST_ADDR. Returns False when the hosts file is not writable."""
    try:
        have = open(HOSTS).read()
    except OSError:
        return False
    known = {tok for ln in have.splitlines() if not ln.lstrip().startswith("#") for tok in ln.split()[1:]}
    missing = [n for n in names if n not in known]
    if not missing:
        return True
    try:
        with open(HOSTS, "a") as f:
            f.write(("" if have.endswith("\n") else "\n") + f"{ADDR} {' '.join(missing)}  # mbtest\n")
        return True
    except OSError:
        return False
