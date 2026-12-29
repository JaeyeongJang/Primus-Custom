"""Apply the OTA-only transport, LCD approval flow and pre-flash verification to pinned Naoken."""
from pathlib import Path
import base64

SRC = Path(__file__).resolve().parents[1] / 'firmware/ota'


def section(s, start, end, new):
    i = s.index(start)
    return s[:i] + new + s[s.index(end, i+len(start)):]


def update_core(s, replace):
    s = replace(s, '#include "nk_update.h"', '''#include "nk_update.h"
extern bool pl_ota_matches(const char *, size_t, const uint8_t *);
extern bool pl_ota_running(void);''')
    s = section(s, '        nkf_stream_end(&ota_chk, &info);\n        U.problem', '        return;\n    }\n    if (U.st == DFU_DIRECT)',
                (SRC/'verify.inc').read_text())
    s = section(s, '    if (U.st == OTA_ASK_SIGN) {', '    if (U.st == DFU_CONFIRM)', '')
    s = replace(s, '        size_t end = wr + WRITE_CHUNK;', '''        if (!pl_ota_running()) { fail("Update failed","Restart","Machine state changed"); return; }
        size_t end = wr + WRITE_CHUNK;''')
    return s


def apply(fw, port, replace, write):
    ini=fw/'platformio.ini'
    write(ini,replace(ini.read_text(), '    -Wl,--wrap=esp_wifi_init',
                      '    -Wl,--wrap=esp_mbedtls_mem_calloc\n    -Wl,--wrap=esp_wifi_init'))
    for directory in (port, fw/'src/ui', fw/'src/core'):
        write(directory/'pl_channel.h', (SRC/'channel.h').read_bytes())
    for name in ('notify.inc','offer.inc'):
        write(fw/'src/ui'/name, (SRC/name).read_bytes())
    der = base64.b64decode(''.join((SRC/'trusted.pub').read_text().splitlines()[1:-1]), validate=True)
    write(port/'pl_trust.h', 'static const uint8_t pl_public[]={' + ','.join(map(str,der)) + '};\n')
    write(port/'transport.inc', (SRC/'transport.inc').read_bytes())
    path = port/'hal_esp32.cpp'
    s = section(path.read_text(), 'static void http_run(void)', '    http_done = true;', '''#include "transport.inc"
static void http_run(void)
{
    pl_tls_task=xTaskGetCurrentTaskHandle();
    pl_https();
    pl_tls_task=NULL;
''')
    s = replace(s, '    if (http_alive || sta_st != 2 || !url) return false;',
                '''    if (http_alive || sta_st!=2 || !method || strcmp(method,"GET") || headers || body || n ||
        !url || !pl_url(url) || flags!=HAL_HTTP_NET_TASK) return false;''')
    s = replace(s, 'http_task, "http", 8192', 'http_task, "http", 12288')
    write(path,s)
    path = fw/'src/core/nk_update.c'
    write(path, update_core(path.read_text(),replace))
    path = fw/'src/ui/ui_naoken_more.inc'
    s = section(path.read_text(), '/* ------------------------------------------------------------ 펌웨어 업데이트 (Naoken', '#define UP_MAX',
                '#include "pl_channel.h"\n#define UP_LIST_URL PL_LIST\n')
    s = section(s, 'static bool up_mine(', 'static void up_list_values(void);', '#include "offer.inc"\n')
    # The visible rows are vertically centered, so the old fixed origin put the
    # progress bar on top of the target version. Use the list's own geometry.
    s = section(s, '    if (on && cur == M_UPD) {', '    if (on && lv_bar_get_value(up_bar)',
                '''    if (on && cur == M_UPD) {
        gl_rows();
        int y = gl_y0() + gl_cnt() * gl_step() + 24;
        if (lv_obj_get_y(up_bar) != y) lv_obj_align(up_bar, LV_ALIGN_TOP_MID, 0, y);
    }
''')
    s = replace(s, '    up_gauge_values();\n    gp_nb(M_UPD,', '    gp_nb(M_UPD,')
    s = replace(s, '    }\n}\nstatic void update_upd_bg(void)',
                '    }\n    up_gauge_values();\n}\nstatic void update_upd_bg(void)')
    s = replace(s, '    if (!g_prefs.wifi_on) { up_st = 0;', '''    if (up_freed || update_status()->st!=UPD_IDLE) return;
    pl_last_query=hal_millis(); up_n=0; pl_approved=false;
    if (!g_prefs.wifi_on) { up_st = 0;''')
    s = replace(s, 'nk_log("update: list requested");','nk_log("update: %s", PL_LABEL);')
    s = section(s, 'static bool up_asked;', 'static void up_restart_cb', '')
    s = replace(s,' up_asked = false;\n    up_t_install', '\n    up_t_install')
    s = section(s, '    if (up_sel < 0 || up_sel >= up_n || up_st != 2)', '    nk_log("update: install start', '''    if (!pl_approved || up_st!=2 || up_sel!=0 || up_n!=1 || cur!=M_UPD || up_freed) return;
    if (!pl_install_ready() || hal_millis()-pl_asked_at>120000u) {
        pl_approved=false;
        ask("펌웨어 업데이트","가열과 스팀을 끄고\\n패들을 0에 둔 뒤 다시 시도하세요",NULL,NULL);
        return;
    }
    char url[160];
    int len=snprintf(url,sizeof url,PL_ROOT PL_PATH,PL_PARTS(pl_release),PL_PARTS(pl_release));
    if (len<=0 || (size_t)len>=sizeof url) { pl_approved=false;return; }
    prefs_flush();
''')
    s = replace(s, 'static void ev_up_row(lv_event_t *e)\n{', '''static void pl_lcd_approve(void) { pl_approved=true; up_install(); }
static void ev_up_row(lv_event_t *e)
{''')
    s = section(s, '    up_sel = i;\n    /* the install notes', '\n}\nstatic void ev_up_state', '''    if (cur!=M_UPD || !pl_install_ready()) {
        ask("설치 준비","가열과 스팀을 끄고\\n패들 0과 Wi-Fi를 확인하세요",NULL,NULL);
        return;
    }
    up_sel=i; pl_asked_at=hal_millis();
    ask("펌웨어 업데이트",fmt("Primus Local %s\\n설치 후 다시 시작합니다\\n전원을 끄지 마세요",UPL[i].ver),
        LV_SYMBOL_DOWNLOAD,pl_lcd_approve);''')
    s = replace(s, 'fmt("%s · %s", tr("현재"), NK_FW_VERSION), ev_up_back',
                'fmt("%s · Primus Local %s", tr("현재"), PL_RELEASE), ev_up_back')
    s = replace(s,'fmt("%s %s", tr("빌드"), UPL[i].build)', 'fmt("Primus Local %s",UPL[i].ver)')
    s = replace(s,'static void update_upd_bg(void)   /* every tick, any screen: list, download */',
                '#include "notify.inc"\nstatic void update_upd_bg(void)')
    s = replace(s, '    if (up_st == 6 && up_ackw) {', '''    pl_auto(now);
    if (up_st==6 && !pl_ota_running()) {
        update_rx_abort(); up_dead("머신 상태 확인 필요"); return;
    }
    if (up_st == 6 && up_ackw) {''')
    s = replace(s, 'if (!a) { nk_log_error("update: the main board', 'if (a!=1) { nk_log_error("update: the main board')
    s = replace(s, 'up_parse(); up_st = 2; nk_log("update: list %d Naoken files", up_n);',
                'up_parse(); up_st = up_all ? 2 : 4; nk_log("update: offers %d", up_n);')
    s = replace(s, 'if (st != 200 || cl == (size_t)-1 || cl < 1024)', 'if (st != 200 || (cl != (size_t)-1 && cl != pl_length))')
    s = replace(s, '            up_size = cl;', '            up_size = pl_length;')
    s = section(s, '        if (u->st == OTA_ASK_SIGN && !up_asked)', '        if (u->st == UPD_FAILED', '')
    s = replace(s, 'static void sched_tick(void)\n{','static void sched_tick(void)\n{\n    if (up_freed) return;')
    write(path, s)
