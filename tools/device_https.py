"""Apply the on-device identity and certificate enrollment flow to Naoken."""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / 'firmware/pwa'


def splice(s, start, end, replacement):
    a = s.index(start)
    b = s.index(end, a + len(start))
    return s[:a] + replacement + s[b:]


def configure(fw, port, replace, write):
    for name in ('identity.inc', 'server.inc', 'live.inc'):
        write(port / name, (SRC / name).read_bytes())
    web = fw / 'src/web'
    ui = fw / 'src/ui'
    write(web / 'local_https.h', (SRC / 'local_https.h').read_bytes())
    write(ui / 'pl_qr.inc', (SRC / 'lcd.inc').read_bytes())
    path = port / 'web_esp32.cpp'
    s = path.read_text(encoding='utf8')
    # Only replace the station mirror. The update AP owns a separate HTTP server.
    s = splice(s, 'extern "C" int hal_mirror_serve(bool on)', '\n#else',
               '#include "identity.inc"\n#include "server.inc"\n')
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

    path = web / 'nk_mirror.c'
    s = '#include "local_https.h"\n' + path.read_text(encoding='utf8')
    s = replace(s, '    if (st && !srv_up) {', '''    const ctrl_status_t *machine=ctrl_status();
    bool idle=machine && machine->act==ACT_NONE && !ctrl_steam_running() &&
              update_status()->st==UPD_IDLE;
    if (st && srv_up && idle && pl_https_expired()) {
        hal_mirror_serve(false); srv_up=false; addr[0]=0; close_all();
    }
    if (st && !srv_up) {
        if (!idle || !pl_https_prepare(dev_id)) return;''')
    s = splice(s, '            if (port == 80) snprintf(addr,', '            hal_log("naoken: mirror server',
               '            snprintf(addr,sizeof addr,"%s",pl_https_host());\n')
    s = replace(s, 'my_ip = ip; my_mask = mask; close_all(); srv_up = false;',
                'my_ip = ip; my_mask = mask; close_all(); addr[0]=0; srv_up = false;')
    s = s.replace('http://%s','https://%s').replace('Path=/;', 'Path=/; Secure;')
    write(path, s)

    path = ui / 'ui_naoken.c'
    s = '#include "../web/local_https.h"\n' + path.read_text(encoding='utf8')
    s = replace(s, '    cur = id;', '''    if (cur==M_APP && id!=M_APP) pl_https_hide_cert();
    cur = id;''')
    s = replace(s, 'static char mi_last[200];', 'static char mi_last[200];\n#include "pl_qr.inc"')
    s = splice(s, '    char url[200]; int left = 0;\n    bool on = nk_mirror_on();', '    /* work log 710',
               '''    bool on=nk_mirror_on();
    if (cur==M_APP) { pl_qr_view(); return; }
''')
    s = splice(s, '    vis(mi_adr, on);', '    vis(mi_acl, on);',
               '''    vis(mi_adr,on);
    if (on) set_text(mi_adr, nk_mirror_addr()[0] ? fmt("https://%s",nk_mirror_addr()) : pl_https_status());
''')
    s = splice(s, '    { lv_obj_t *l = lv_obj_get_child(mi_pair, 0);', '    gb_on(mi_ctl,', '')
    s = replace(s, 'static void mi_qr_open(void) { mi_last[0] = 0;',
                'static void mi_qr_open(void) { pl_cert_page=false; mi_last[0] = 0;')
    s = replace(s, 'static void ev_mi_pair(lv_event_t *e) { (void)e; show(M_MPAIR); }',
                '''static void ev_mi_pair(lv_event_t *e) {
    (void)e;
    if (nk_mirror_on()) { pl_cert_page=true; mi_last[0]=0; show(M_APP); }
}''')
    s = replace(s, '"서버 계정 0", ev_mi_pair', '"인증서", ev_mi_pair')
    s = replace(s, '"QR 코드", ev_mi_add', '"웹 QR", ev_mi_add')
    s = replace(s, 'gp_new(M_APP, ev_mi_back, &dm_check, false, ev_mi_back, &dm_again, ev_mi_pin, NULL)',
                'gp_new(M_APP, ev_mi_back, NULL, false, NULL, NULL, NULL, NULL)')
    s = replace(s, 'mi_state = gt_label(f, 240, 48, 360,', 'mi_state = gt_label(f, 240, 47, 270,')
    s = replace(s, 'lv_obj_set_size(mi_box, 204, 204); lv_obj_align(mi_box, LV_ALIGN_TOP_MID, 0, 98);',
                'lv_obj_set_size(mi_box, 182, 182); lv_obj_align(mi_box, LV_ALIGN_TOP_MID, 0, 70);')
    s = replace(s, 'lv_qrcode_set_size(mi_qr, 188);','lv_qrcode_set_size(mi_qr, 156);')
    s = replace(s, 'mi_url = gt_label(f, 240, 321, 0, D_SUB, "");',
                '''mi_url = gt_label(f, 240, 269, 340, D_SUB, "");
    lv_obj_set_style_text_line_space(mi_url,0,0);''')
    write(path,s)
