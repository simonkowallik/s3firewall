"""TLS client leg (TLS offload): client -TLS-> middlebox -plain-> tapB -> backend.

Runs when the configured middlebox listener is TLS (MB_IMPL=haproxy-tls in the lab, or a config
file with via_tls/ca for an external middlebox). Every other module also runs unchanged against
a TLS listener; this one checks what is specific to TLS:
  - TLS 1.2 and 1.3 handshakes with the lab CA, for the service name, a virtual-hosted bucket
    name (SNI) and the IP;
  - SigV4 signatures survive TLS offload (Host and bytes reach the backend unchanged);
  - (the payload modes SDKs choose over HTTPS are covered by test_payload_modes, which runs over
    the TLS listener unchanged);
  - plaintext HTTP sent to the TLS port is never forwarded.
"""
import socket
import ssl

import pytest

from harness import rawhttp

pytestmark = [pytest.mark.core]
VHOST_DOMAIN = "s3.mb.test"


@pytest.fixture
def tls_via(via, backend):
    if not backend.via_tls:
        pytest.skip("middlebox listener is not TLS (use MB_IMPL=haproxy-tls)")
    return via


def _ctx(ca, version):
    c = ssl.create_default_context(cafile=ca)
    c.minimum_version = c.maximum_version = version
    return c


@pytest.mark.parametrize("version", [ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3], ids=["tls12", "tls13"])
@pytest.mark.parametrize("sni", ["ip", "service", "vhost-bucket"])
def test_handshake(tls_via, backend, version, sni, s3v, bucket):
    name = {"ip": tls_via.host, "service": VHOST_DOMAIN, "vhost-bucket": f"{bucket}.{VHOST_DOMAIN}"}[sni]
    raw = socket.create_connection((tls_via.host, tls_via.port), timeout=10)
    s = _ctx(backend.ca, version).wrap_socket(raw, server_hostname=name)
    assert s.version() == {ssl.TLSVersion.TLSv1_2: "TLSv1.2", ssl.TLSVersion.TLSv1_3: "TLSv1.3"}[version]
    data = s3v.build_at("HEAD", bucket)
    s.sendall(data)
    r = rawhttp.read_response(rawhttp._Reader(s), "HEAD")
    s.close()
    assert r.status == 200, r.short()


def test_signed_put_get_through_offload(tls_via, s3v, s3d, bucket, wire, tap):
    """Hex-signed PUT and a GET over TLS; the backend leg carries the client's exact bytes."""
    data = b"tls-offload-" * 500
    for style in ("path", "vhost"):
        s3 = s3v.with_style(style)
        mark = tap.mark()
        sent = s3.build_at("PUT", bucket, f"k-{style}", body=data)
        r = rawhttp.send(tls_via, sent)
        assert r.status == 200, r.short()
        assert wire(sent, r, mark) == [], f"{style}: request changed by TLS offload"
        assert s3d.get(bucket, f"k-{style}").body == data
        g = s3.req_at("GET", bucket, f"k-{style}")
        assert g.status == 200 and g.body == data, g.short()


def test_plaintext_to_tls_port_not_forwarded(tls_via, s3v, bucket, tap, backend):
    """A plaintext request sent to the TLS port must not reach the backend."""
    mark = tap.mark()
    ep = rawhttp.Endpoint(tls_via.host, tls_via.port, tls=False)
    sent = s3v.build_at("GET", bucket, "plain-probe-" + bucket)
    r = rawhttp.send(ep, sent, timeout=5)
    assert r.status != 200, r.short()
    assert not tap.wait_for(mark, backend.tapb, contains="plain-probe-" + bucket, timeout=1.0)
