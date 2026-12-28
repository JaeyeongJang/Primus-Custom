"""Apply the on-device identity and certificate enrollment flow to Naoken."""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / 'firmware/pwa'


def splice(s, start, end, replacement):
    a = s.index(start)
    b = s.index(end, a + len(start))
    return s[:a] + replacement + s[b:]


def configure(fw, port, replace, write):
    for name in ('identity.inc', 'server.inc'):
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
    # Stop must not wait indefinitely for a handler blocked on the LCD mutex.
    for call in ('fw_mirror_take_post(&mrq, &mpb)', 'fw_mirror_take(&mrq)'):
        s = replace(s, 'nkp_lock(); ' + call,
                    'if (!mx || xSemaphoreTakeRecursive(mx,pdMS_TO_TICKS(250))!=pdTRUE) return ESP_FAIL; ' + call)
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
