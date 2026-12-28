"""Validate TLS source generation in isolation. No toolchain, device or firmware build."""
import shutil
import sys
import tempfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'tools'),str(root/'pwa')]
from certificate import issue
from firmware import PORT, FW, replace, write
from private_https import configure
from pwa import assets

with tempfile.TemporaryDirectory() as temp:
    tmp=Path(temp)
    cert=tmp/'tls'
    issue('192.168.4.22',cert)
    assert sorted(p.name for p in cert.iterdir())==['server.key','server.pem','trust.crt']
    (tmp/'src/web').mkdir(parents=True)
    shutil.copy(PORT/'web_esp32.cpp',tmp)
    shutil.copy(FW/'src/web/nk_mirror.c',tmp/'src/web')
    configure(tmp,tmp,cert,replace,write)
    src=(tmp/'web_esp32.cpp').read_text()
    assert 'httpd_ssl_start(&msrv, &tls)' in src and 'httpd_ssl_stop(msrv)' in src
    assert 'httpd_start(&srv, &c)' in src and 'httpd_stop(srv)' in src
    assert 'httpd_ssl_start' not in (PORT/'web_esp32.cpp').read_text()
    mirror=(tmp/'src/web/nk_mirror.c').read_text()
    assert 'http://%s' not in mirror and 'https://%s/a/check.html' in mirror
    assert 'nkm=%s; Path=/; Secure;' in mirror and 'nkw=%s; Path=/; Secure;' in mirror
    for name,value in assets().items():
        assert (FW/'web'/name).read_bytes()==value
        assert "'/a/"+name+"'" in (FW/'tools/embed_web.py').read_text()
        assert b'PRIVATE KEY' not in value
print('PASS private TLS source, unversioned QR, cookies, unchanged update AP and packaged PWA')
