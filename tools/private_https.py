"""Opt-in, single-owner HTTPS mirror for the ESP32-S3 Arduino/IDF 4.4 port."""
from pathlib import Path
import json
import ssl


def configure(fw, port, cert_dir, replace, write):
    cert, key = (Path(cert_dir) / n for n in ('server.pem', 'server.key'))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key, password='')
    pem = cert.read_text('ascii').strip()+'\n'
    secret = key.read_text('ascii').strip()+'\n'
    if not pem.startswith('-----BEGIN CERTIFICATE-----') or not secret.startswith(('-----BEGIN PRIVATE KEY-----','-----BEGIN EC PRIVATE KEY-----')):
        raise ValueError('Use device-specific PEM certificate and unencrypted EC key')
    # SSL fields have different names on IDF 5. This project pins Arduino 2.x.
    server = port / 'web_esp32.cpp'
    before, marker, mirror = server.read_text().partition('extern "C" int hal_mirror_serve(bool on)')
    assert marker
    before += '#include <esp_https_server.h>\n'
    before += 'static const char local_cert[] = '+json.dumps(pem)+';\n'
    before += 'static const char local_key[] = '+json.dumps(secret)+';\n'
    mirror = replace(mirror, 'httpd_stop(msrv)', 'httpd_ssl_stop(msrv)')
    mirror = replace(mirror, 'httpd_config_t c = HTTPD_DEFAULT_CONFIG();', '''httpd_ssl_config_t tls = HTTPD_SSL_CONFIG_DEFAULT();
    tls.cacert_pem = (const uint8_t *)local_cert;
    tls.cacert_len = sizeof(local_cert);
    tls.prvtkey_pem = (const uint8_t *)local_key;
    tls.prvtkey_len = sizeof(local_key);
    httpd_config_t &c = tls.httpd;''')
    mirror = replace(mirror, 'c.stack_size = 6144;', 'c.stack_size = 12288;')
    mirror = replace(mirror, 'c.max_open_sockets = 4;', 'c.max_open_sockets = 2;')
    mirror = replace(mirror, 'httpd_start(&msrv, &c)', 'httpd_ssl_start(&msrv, &tls)')
    mirror = mirror.replace('return 80;', 'return 443;').replace('server on port 80','server on port 443')
    write(server, before + marker + mirror)
    path = fw / 'src/web/nk_mirror.c'
    s = replace(path.read_text(), 'if (port == 80)', 'if (port == 443)')
    s = s.replace('http://%s', 'https://%s').replace('Path=/;', 'Path=/; Secure;')
    assert 'https://%s/a/check.html' in s and '"https://%s", addr' in s
    write(path, s)
