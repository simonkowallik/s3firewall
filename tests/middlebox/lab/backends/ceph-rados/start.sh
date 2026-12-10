#!/bin/bash
# Single-container RADOS-backed Ceph RGW for the lab (maintainer decision Q5): one mon, one mgr,
# one OSD (bluestore on a sparse file, aio), radosgw on 127.0.0.1:7490 with rgw_dns_name s3.mb.test,
# and a second radosgw (client.rgw2) on 127.0.0.1:7491: two gateway nodes of one cluster, for the
# read/write split-routing tests (backend ceph-rados-b, decision 22).
# Standard manual deployment with cephx keyrings (radosgw refuses auth=none). S3 users are seeded
# by lab/seed.sh. Started by lab/docker-compose.yml (service ceph-rados, profile full).
set -euo pipefail
D=/var/lib/ceph; FSID=$(cat /proc/sys/kernel/random/uuid)
start_rgw2() {      # second gateway node; idempotent, also for clusters bootstrapped before it existed
  grep -q '^\[client.rgw2\]' /etc/ceph/ceph.conf || cat >> /etc/ceph/ceph.conf <<CONF2
[client.rgw2]
keyring = /etc/ceph/ceph.client.rgw2.keyring
rgw frontends = beast endpoint=127.0.0.1:7491
rgw dns name = s3.mb.test
rgw enable apis = s3, s3website, admin
log file = /var/log/ceph/rgw2.log
CONF2
  [ -s /etc/ceph/ceph.client.rgw2.keyring ] || ceph auth get-or-create client.rgw2 mon 'allow rw' osd 'allow rwx' \
    mgr 'allow rw' -o /etc/ceph/ceph.client.rgw2.keyring
  radosgw -n client.rgw2          # daemonizes
}
if [ -f $D/.bootstrapped ]; then          # container restart: start the existing cluster
  ceph-mon -i a
  for _ in $(seq 30); do ceph -s >/dev/null 2>&1 && break; sleep 1; done
  ceph-mgr -i x
  ceph-osd -i 0
  for _ in $(seq 60); do ceph osd stat 2>/dev/null | grep -q "1 up" && break; sleep 1; done
  start_rgw2
  exec radosgw -f -n client.rgw
fi
mkdir -p /etc/ceph $D/mon/ceph-a $D/osd/ceph-0 $D/mgr/ceph-x $D/radosgw /var/run/ceph /var/log/ceph
cat > /etc/ceph/ceph.conf <<CONF
[global]
fsid = $FSID
mon host = 127.0.0.1:6790
mon initial members = a
osd pool default size = 1
osd pool default min size = 1
osd pool default pg num = 8
osd pool default pgp num = 8
osd crush chooseleaf type = 0
mon allow pool size one = true
mon warn on pool no redundancy = false
mon data avail warn = 5
mon data avail crit = 1
mon max pg per osd = 1000
osd objectstore = bluestore
bluestore block create = true
bluestore block size = 8589934592
osd max object name len = 460
osd max object namespace len = 64
ms bind ipv6 = false
[mon.a]
mon data = $D/mon/ceph-a
public addr = 127.0.0.1:6790
[osd.0]
osd data = $D/osd/ceph-0
keyring = $D/osd/ceph-0/keyring
[mgr.x]
mgr data = $D/mgr/ceph-x
keyring = $D/mgr/ceph-x/keyring
[client.rgw]
keyring = /etc/ceph/ceph.client.rgw.keyring
rgw frontends = beast endpoint=127.0.0.1:7490
rgw dns name = s3.mb.test
rgw enable apis = s3, s3website, admin
log file = /var/log/ceph/rgw.log
CONF
ceph-authtool --create-keyring /tmp/mon.keyring --gen-key -n mon. --cap mon 'allow *' >/dev/null
ceph-authtool --create-keyring /etc/ceph/ceph.client.admin.keyring --gen-key -n client.admin \
  --cap mon 'allow *' --cap osd 'allow *' --cap mgr 'allow *' --cap mds 'allow *' >/dev/null
ceph-authtool /tmp/mon.keyring --import-keyring /etc/ceph/ceph.client.admin.keyring >/dev/null
monmaptool --create --add a 127.0.0.1:6790 --fsid "$FSID" /tmp/monmap >/dev/null
ceph-mon --mkfs -i a --monmap /tmp/monmap --keyring /tmp/mon.keyring >/dev/null
ceph-mon -i a
for _ in $(seq 30); do ceph -s >/dev/null 2>&1 && break; sleep 1; done
# pool defaults must be in the cluster configuration database: RGW creates its pools through the
# mon, which ignores the [global] values above for that (ERANGE: too many PGs on one OSD)
for kv in "osd_pool_default_size 1" "osd_pool_default_min_size 1" "mon_allow_pool_size_one true" \
          "mon_max_pg_per_osd 1000" "osd_pool_default_pg_num 8" "osd_pool_default_pgp_num 8" \
          "osd_pool_default_pg_autoscale_mode off" "mon_warn_on_pool_no_redundancy false"; do
  ceph config set global $kv
done
ceph auth get-or-create mgr.x mon 'allow profile mgr' osd 'allow *' mds 'allow *' -o $D/mgr/ceph-x/keyring
ceph-mgr -i x
OSD_UUID=$(cat /proc/sys/kernel/random/uuid)
ceph osd new "$OSD_UUID" 0 >/dev/null
ceph auth get-or-create osd.0 mon 'allow profile osd' mgr 'allow profile osd' osd 'allow *' -o $D/osd/ceph-0/keyring
ceph-osd -i 0 --mkfs --osd-uuid "$OSD_UUID" >/dev/null 2>&1
ceph-osd -i 0
for _ in $(seq 60); do ceph osd stat 2>/dev/null | grep -q "1 up" && break; sleep 1; done
ceph auth get-or-create client.rgw mon 'allow rw' osd 'allow rwx' mgr 'allow rw' -o /etc/ceph/ceph.client.rgw.keyring
touch $D/.bootstrapped
start_rgw2
exec radosgw -f -n client.rgw
