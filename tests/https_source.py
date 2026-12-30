"""Validate TLS source generation in isolation. No toolchain, device or firmware build."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'tools'),str(root/'pwa')]
from certificate import issue
import firmware
from firmware import PORT, FW, replace, write
from private_https import configure
from pwa import assets

with tempfile.TemporaryDirectory() as temp:
    tmp=Path(temp)
    cert=tmp/'tls'
    issue('192.168.4.22',cert)
    assert sorted(p.name for p in cert.iterdir())==['server.key','server.pem','trust.crt']
    (tmp/'src/web').mkdir(parents=True)
    # Keep the separate private-IP option covered without modifying the default tree.
    firmware.BASE=tmp/'private'
    firmware.FW=firmware.BASE/'naoken_fw'
    firmware.PORT=firmware.BASE/'fw_common/port_esp32'
    firmware.prepare(device_https=False)
    shutil.copy(firmware.PORT/'web_esp32.cpp',tmp)
    shutil.copy(firmware.FW/'src/web/nk_mirror.c',tmp/'src/web')
    configure(tmp,tmp,cert,replace,write)
    src=(tmp/'web_esp32.cpp').read_text()
    assert 'httpd_ssl_start(&msrv, &tls)' in src and 'httpd_ssl_stop(msrv)' in src
    assert 'httpd_start(&srv, &c)' in src and 'httpd_stop(srv)' in src
    device=(PORT/'web_esp32.cpp').read_text()
    assert '#include "identity.inc"' in device and '#include "server.inc"' in device
    assert 'httpd_start(&srv, &c)' in device and 'httpd_stop(srv)' in device
    assert 'PRIVATE KEY' not in device
    assert (PORT/'live.inc').read_bytes()==(root/'firmware/pwa/live.inc').read_bytes()
    asset=device[device.index('if (!fw_mirror_asset('):device.index('httpd_resp_set_type(r, ct);',device.index('if (!fw_mirror_asset('))]
    assert '404 Not Found' in asset and 'no-store' in asset and 'text/plain; charset=utf-8' in asset
    assert 'httpd_resp_sendstr' in asset and '웹 QR' in asset
    assert 'if (strcmp(mrq.path,"/live")) return ESP_FAIL;' in device
    assert 'r->method==HTTP_GET && mout && rs.status==200 && !rs.set_cookie[0]' in device
    assert 'httpd_resp_set_hdr(r,"X-Primus-Busy","lcd")' in device
    server=(PORT/'server.inc').read_text()
    stream=(PORT/'stream.inc').read_text()
    assert stream == (root/'firmware/pwa/stream.inc').read_text()
    assert '#include "stream.inc"' in device and '#include "stream.inc"' not in src
    assert server.index('msrv,&streamRoute') < server.index('msrv,&getRoute')
    assert 'fw_mirror_take_post' not in stream
    subprocess.run(['c++','-std=c++11','-Wall','-Werror','-I',PORT,'-I',PORT.parent/'src',
                    root/'tests/stream.cpp','-o',tmp/'stream'],check=True)
    subprocess.run([tmp/'stream'],check=True)
    assert 'httpd_ssl_start(&msrv,&tls)' in server and 'httpd_ssl_stop(msrv)' in server
    assert '"/primus.cer",HTTP_GET,sendRoot' in server
    assert 'id->rootLen' in server and 'tls.prvtkey_pem=id->key' in server
    assert 'pl_https_root_id(void)' in server and 'primus::fingerprint' in server
    machine=(FW/'src/web/nk_mirror.c').read_text()
    assert 'https://%s/a/check.html' in machine and 'pl_https_prepare(dev_id)' in machine
    assert 'http://%s' not in machine and 'nkw=%s; Path=/; Secure;' in machine
    assert 'return pl_https_root_id();' in machine and 'PL_DEVICE_HTTPS 1' in machine
    assert '"__Host-plc="' in machine and 'Secure; HttpOnly; SameSite=Strict;' in machine
    lcd=(FW/'src/ui/ui_naoken.c').read_text()
    assert 'pl_https_hide_cert()' in lcd and '"인증서", ev_mi_cert' in lcd
    mirror=(tmp/'src/web/nk_mirror.c').read_text()
    assert 'http://%s' not in mirror and 'https://%s/a/check.html' in mirror
    assert 'nkm=%s; Path=/; Secure;' in mirror and 'nkw=%s; Path=/; Secure;' in mirror
    assert '#define PL_PRIVATE_ISSUER "' in mirror and 'return PL_PRIVATE_ISSUER;' in mirror
    assert 'PRIVATE KEY' not in mirror
    for name,value in assets().items():
        assert b'demoChange' not in value and b'demoDevices' not in value
        assert (FW/'web'/name).read_bytes()==value
        assert "'/a/"+name+"'" in (FW/'tools/embed_web.py').read_text()
        assert b'PRIVATE KEY' not in value
print('PASS device + private TLS source, unversioned QR, cookies, unchanged update AP and packaged PWA')
