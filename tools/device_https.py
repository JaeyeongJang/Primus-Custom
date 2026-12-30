"""Apply the on-device identity and certificate enrollment flow to Naoken."""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / 'firmware/pwa'


def splice(s, start, end, replacement):
    a = s.index(start)
    b = s.index(end, a + len(start))
    return s[:a] + replacement + s[b:]


def configure(fw, port, replace, write):
    for name in ('identity.inc', 'server.inc', 'live.inc', 'stream.inc'):
        write(port / name, (SRC / name).read_bytes())
    web = fw / 'src/web'
    write(web / 'local_https.h', (SRC / 'local_https.h').read_bytes())
    path = port / 'web_esp32.cpp'
    s = path.read_text(encoding='utf8')
    # Only replace the station mirror. The update AP owns a separate HTTP server.
    s = splice(s, 'extern "C" int hal_mirror_serve(bool on)', '\n#else',
               '#include "identity.inc"\n#include "stream.inc"\n#include "server.inc"\n')
    # A rejected asset used to leave Safari with an empty document. Preserve
    # the original subnet gate and status, and never echo request data.
    s = replace(s, 'if (!fw_mirror_asset(mrq.path, mrq.client_ip, &gz, &gn, &ct)) { httpd_resp_set_status(r, "404 Not Found"); return httpd_resp_send(r, "", 0); }',
                """if (!fw_mirror_asset(mrq.path, mrq.client_ip, &gz, &gn, &ct)) {
            httpd_resp_set_status(r, "404 Not Found");
            httpd_resp_set_type(r, "text/plain; charset=utf-8");
            httpd_resp_set_hdr(r, "Cache-Control", "no-store");
            return httpd_resp_sendstr(r, "프리머스 웹 화면을 열 수 없습니다. 머신과 같은 Wi-Fi에서 웹 연결을 확인한 뒤 웹 QR을 다시 열어 주세요.");
        }""")
    # Stop must not wait indefinitely for a handler blocked on the LCD mutex.
    s = replace(s, 'static esp_err_t mirror_any(httpd_req_t *r)',
                '#include <lwip/sockets.h>\n#include "live.inc"\nstatic esp_err_t mirror_any(httpd_req_t *r)')
    s = replace(s, '    fw_mresp_t rs; memset(&rs, 0, sizeof rs);',
                '    uint32_t waiting=0, acquired=0;\n    fw_mresp_t rs; memset(&rs, 0, sizeof rs);')
    s = replace(s, 'nkp_lock(); fw_mirror_take_post(&mrq, &mpb)',
                'if (!mx || xSemaphoreTakeRecursive(mx,pdMS_TO_TICKS(250))!=pdTRUE) return ESP_FAIL; fw_mirror_take_post(&mrq, &mpb)')
    s = replace(s, 'nkp_lock(); fw_mirror_take(&mrq); nkp_unlock();', """
        uint32_t started=millis();
        if (!mx || xSemaphoreTakeRecursive(mx,pdMS_TO_TICKS(250))!=pdTRUE) {
            if (strcmp(mrq.path,"/live")) return ESP_FAIL;
            // A complete response keeps the TLS connection reusable. Never
            // replay a control, login or other state-changing request.
            httpd_resp_set_status(r,"503 Service Unavailable");
            httpd_resp_set_hdr(r,"Cache-Control","no-store");
            httpd_resp_set_hdr(r,"X-Primus-Busy","lcd");
            return httpd_resp_send(r,"",0);
        }
        acquired=millis();
        waiting=acquired-started;
        fw_mirror_take(&mrq); nkp_unlock();
    """)
    s = replace(s, '    return httpd_resp_send(r, mout ? mout : "", (ssize_t)n);', """
    if (r->method==HTTP_GET && mout && rs.status==200 && !rs.set_cookie[0] &&
        !rs.location[0] && !strcmp(rs.ctype,"application/json") &&
        (!strcmp(mrq.path,"/live") || !strcmp(mrq.path,"/shot") ||
         !strcmp(mrq.path,"/info") || !strcmp(mrq.path,"/brew") ||
         !strcmp(mrq.path,"/prof") || !strcmp(mrq.path,"/history")))
        return pl_json_reply(r,mout,n,waiting,millis()-acquired);
    return httpd_resp_send(r, mout ? mout : "", (ssize_t)n);""")
    s = replace(s, '            if (k == HTTPD_SOCK_ERR_TIMEOUT) continue;',
                '            if (k == HTTPD_SOCK_ERR_TIMEOUT) return ESP_FAIL;')
    write(path, s)
