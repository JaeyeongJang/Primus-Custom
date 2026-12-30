"""Compose the local-only web server with the pinned native record codecs."""
from pathlib import Path
import re

from embed_primus import embed
from pwa import MIME, assets

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'firmware'
LOCAL = SRC / 'local_web'

# Do not unpack these, even for the private-IP variant. The input archive stays
# immutable. All generated paths live under the disposable diagnostic tree.
RETIRED = frozenset({
    'naoken_fw/src/web/nk_rc.c', 'naoken_fw/src/web/nk_rc.h',
    'naoken_fw/src/core/nk_logkey.c',
    'naoken_fw/src/core/nk_mirrorkey.c', 'naoken_fw/tools/make_mirrorkey.py',
    'naoken_fw/tools/check_web_boot.js',
    'naoken_fw/web/common/nk_core.js', 'naoken_fw/web/common/nk_view.js',
    'naoken_fw/web/common/icon.png', 'naoken_fw/web/mobile/nk.css',
    'naoken_fw/web/tablet/nk.css',
})


def parts(source, replace):
    """Extract only used functions from the SHA-256-pinned firmware source."""
    def block(first, end):
        start = source.index(first)
        return source[start:source.index(end, start + len(first))]

    identity = (block('#define WP_MAGIC', 'typedef struct { char tok') +
                block('static void hexs(', 'static void mp_save(') +
                block('static void wp_new(', 'static void ses_close_uid('))
    identity = replace(identity, 'dev_ok = true; dev_reg = true;', 'dev_ok = true;')
    identity = replace(identity, 'void nk_mirror_pin_new(void);\n', '')
    identity = replace(identity, 'strlen(WP.pin) == 6', "WP.pin[6] == 0 && strspn(WP.pin, \"0123456789\") == 6")
    telemetry = (block('    if (!strcmp(rq->path, "/live")', '            for (int i = 0; i < MP.n; i++)') +
                 block('             Q.rm =', '            Q.ctl_ok =') +
                 block('            const char *why = NULL;\n            /* work log 227', '    if (!strcmp(rq->path, "/prof")'))
    telemetry = replace(telemetry, 'g_prefs.profile <= MK_PROF_TEMP', 'g_prefs.profile < PROFILE_COUNT')
    telemetry = replace(telemetry, 'Q.rm = ui_naoken_remote_shot(); ', '')
    telemetry = splice(telemetry, '            const char *why = NULL;', '            snprintf(Q.nwhy,',
                       '            const char *why = pl_start_reason();\n            Q.rdy = !why;\n')
    # An invalid BLE value must not turn the whole /live response into invalid JSON.
    telemetry = replace(telemetry, 'Q.sw_ok = mk_scale_weight(&Q.sw);',
                        'Q.sw_ok = mk_scale_weight(&Q.sw) && isfinite(Q.sw);')
    # The count is captured with hist_n under the same LCD lock. It includes
    # prewetting and soak only. A stopped shot with no main points has no edge.
    telemetry = replace(telemetry, 'Q.hist_n = s->hist_n;',
                        'Q.hist_n = s->hist_n; Q.pi_n = ctrl_hist_pi_n(); Q.steam_elapsed_s = ctrl_steam_elapsed_s(); '
                        'Q.tare_start = g_prefs.tare_start; Q.zero_wait = ctrl_auto_zero_wait();')
    live = (block('    case R_LIVE:', '        /* §118: scr') +
            r'        put(&b, ",\"slp\":%d,\"mo\":%d,\"pi_n\":%d,\"steam_elapsed_s\":%d,\"tare_start\":%d,\"zero_wait\":%d", Q.slp, Q.mo ? 1 : 0, Q.pi_n, Q.steam_elapsed_s, Q.tare_start, Q.zero_wait);' + '\n' +
            block(r'        put(&b, ",\"scr\":', '    case R_CTL:'))
    anchor = '            Q.pts = shot_pts(rq->query, s, LIVE_PTS);'
    telemetry = replace(telemetry,anchor,anchor+"""
            Q.compact = !strncmp(rq->query,"pack=1&",7) || !strcmp(rq->query,"pack=1");
            char did[12], pos[12];
            if (*qget(rq->query,"wi",pos,sizeof pos)) {
                Q.with_wand = true;
                Q.board_ms=ctrl_board_ms();
                Q.pump_cmd=s->pump_out;
                if(Q.scr==3)pl_brew_snapshot(&Q.brief);
                ctrl_web_aux(&Q.aux);
                Q.ops=Q.ctl_ok?pl_operations():0;
                Q.pairing=bound;
                Q.paused=nk_mirror_paused();
                Q.device_code=registered(se)?nk_mirror_code(se->client):0;
                Q.request_code=requested(se)?nk_mirror_code(se->client):0;
                Q.purge_ds=ctrl_purge_ds();
                if(Q.ctl_ok){
                    ctrl_web_steam_live(se->steam_id);
                    ctrl_web_water_live(se->water_id);
                }
                if(!se->tickets[0].id||Q.uptime-se->tickets[0].issued>=1200u||
                   se->tickets[0].profile!=g_prefs.profile||se->tickets[0].ops!=Q.ops){
                    se->tickets[1]=se->tickets[0];
                    se->tickets[0].id=hal_random_u32()|1u;
                    se->tickets[0].issued=Q.uptime;
                    se->tickets[0].profile=g_prefs.profile;
                    se->tickets[0].ops=Q.ops;
                }
                Q.ticket=se->tickets[0].id;
                qget(rq->query,"wb",did,sizeof did);
                ctrl_wand_read(&Q.wand,strtoul(did,NULL,10),strtoul(pos,NULL,10));
            }
            if (*qget(rq->query,"drive",did,sizeof did)) {
                qget(rq->query,"di",pos,sizeof pos);
                Q.with_drive = true;
                char tail[12];
                ctrl_drive_read(&Q.drive, strtoul(did,NULL,10), strtoul(pos,NULL,10));
                pl_capture_profile();
                Q.tail = *qget(rq->query,"tail",tail,sizeof tail) && strtoul(tail,NULL,10)==Q.drive.id;
            }
""")
    # Derive both encodings from the same pinned writer. Only the fixed
    # prefix is positional. Escaped strings, all point, drive and steam
    # batches and their cursor offsets keep their original precision.
    fixed = live[live.index('        put(&b, "{'):live.index('        if (Q.pts)')]
    key = r'\\"([a-z_]+)\\":'
    fields = re.findall(key, fixed)
    fields.remove('sw')  # numeric and null arms each contain this key
    schema = (SRC/'dashboard/latency.js').read_text(encoding='utf8')
    if len(set(fields)) != len(fields) or "const columns='"+' '.join(fields)+"'.split(' ')" not in schema:
        raise ValueError('WSS v1 schema diverged from LCD live fields')
    compact = re.sub(key, '', fixed).replace('put(&b, "{%', r'put(&b, "{\"v\":[%', 1)
    live = replace(live, fixed, '        if (Q.compact) {\n'+compact+
                   '        put(&b, "]");\n        } else {\n'+fixed+'        }\n')
    live = replace(live,'if (Q.pts) put_pts(&b);','if (Q.pts && (!Q.compact || Q.n)) put_pts(&b);\n        if (Q.with_drive) pl_write_drive(&b);\n        if (Q.with_wand) pl_write_wand(&b);')
    writer = block('typedef struct { char *o; size_t cap, n; } wb_t;', 'static void msg_page(')
    writer = without_lines(writer, 'if (g_prefs.profile == MK_PROF_TEMP', 'bool tmp = i == MK_PROF_TEMP')
    writer = replace(writer, 'if (!tmp && (i >= PROFILE_COUNT || k >= n))', 'if (i >= PROFILE_COUNT || k >= n)')
    writer = splice(writer, '    if (tmp) {   /* 463:', '    else if (i >= MK_BUILTIN)')
    writer = replace(writer, '    else if (i >= MK_BUILTIN)', '    if (i >= MK_BUILTIN)')
    writer = replace(writer,
                     'static mk_steps_t *st; if (!st) st = (mk_steps_t *)hal_psram_alloc(sizeof *st);',
                     'mk_steps_t *st = pl_steps(i);')
    writer = replace(writer, 'mk_prof_get_steps(i, st);',
                     r'put(&b, ",\"rev\":\"%08lx\"", (unsigned long)pl_espresso_rev(i, st));'
                     r' if (st->linear) put(&b, ",\"linear\":1");')
    points = block('static bool shot_pts(', 'void fw_mirror_take(')
    sample = '        Q.spk[i] = s->hist_spk[j];'
    points = replace(points, sample, sample + """
        Q.smart[i] = ctrl_smart_sample(j);
        if (Q.smart[i].stage) Q.has_smart = true;""")
    # Both /shot and the /live tail use this snapshot, outside the LCD lock.
    end = '    put(b, "]");\n}\nstatic void put_pts('
    writer = replace(writer, end, r"""    put(b, "]");
    if (Q.n) {
        put(b, ",\"sensors\":[");
        for (int i = 0; i < Q.n; ++i) {
            const pl_smart_sample_t *s = &Q.smart[i];
            put(b, "%s[%u,%u,%u,%d]", i ? "," : "", s->hw, s->gp, s->st, s->scale10);
        }
        put(b, "]");
    }
    if (Q.has_smart) {
        put(b, ",\"smart\":[");
        for (int i = 0; i < Q.n; ++i) {
            pl_smart_sample_t s = Q.smart[i];
            put(b, "%s[%u,%u,%u]", i ? "," : "", s.pump, s.cap10, s.stage);
        }
        put(b, "]");
    }
}
static void put_pts(""")
    return {
        'identity': identity,
        'query': block('static const char *qget(', 'static const char *qacct('),
        'points': points,
        'pin': block('    if (!strcmp(rq->path, "/pin"))', '    if (!strcmp(rq->path, "/logout"))'),
        'telemetry': telemetry,
        'writer': writer,
        'live': live,
    }


def server_source(source, replace, device_https):
    text = (LOCAL / 'server.c').read_text(encoding='utf8')
    for name in ['clients.inc', 'client_store.inc', 'session.inc', 'fields.inc', 'profile_fields.inc', 'post.inc', 'drive.inc', 'response.inc', 'commands.inc']:
        path = (SRC if name == 'commands.inc' else LOCAL) / name
        text = replace(text, f'#include "{name}"', path.read_text(encoding='utf8').rstrip())
    for name, snippet in parts(source, replace).items():
        text = replace(text, f'#include "native/{name}.inc"', snippet.rstrip())
    if device_https:
        text = '#define PL_DEVICE_HTTPS 1\n' + text
    return text


def install_assets(fw, replace, write):
    files = {'/a/' + name: mime for name, mime in MIME.items()}
    pages = assets()
    if set(pages) != set(MIME):
        raise ValueError('Unexpected PWA assets')
    for name, contents in pages.items():
        write(fw / 'web' / name, contents)
    script = (ROOT / 'tools/embed_primus.py').read_text(encoding='utf8')
    write(fw / 'tools/embed_web.py', replace(script, 'FILES = {}', f'FILES = {files!r}'))
    # Host-only builds may not invoke the PlatformIO pre-build hook.
    embed(fw, files)
    header = fw / 'src/web/nk_web_assets.h'
    write(header, without_lines(header.read_text(), 'extern const char nk_web_ver'))


def without_lines(text, *tokens):
    for token in tokens:
        lines = [line for line in text.splitlines(keepends=True) if token in line]
        if len(lines) != 1:
            raise ValueError(f'Expected one line with {token!r}')
        text = text.replace(lines[0], '')
    return text


def splice(text, first, end, replacement=''):
    start = text.index(first)
    return text[:start] + replacement + text[text.index(end, start + len(first)):]


def local_slots(name, raw):
    """Drop the RAM-only Internet profile, preserving the on-disk structs and indices."""
    text = raw.decode('utf8')

    def line(token, value):
        nonlocal text
        old, = (row for row in text.splitlines() if token in row)
        text = text.replace(old, value)

    if name == 'profiles.c':
        text = splice(text, '/* ---- work log 462: the temporary profile', 'void mk_prof_set_pi(')
        text = without_lines(text, 'static bool T_on;', 'static int T_prev;',
                             '*pi = g_profiles[MK_PROF_TEMP].pi;', 'g_profiles[MK_PROF_TEMP].pi = *pi;')
        line('sizeof(profile_t) * (PROFILE_COUNT + 1)', '        size_t sz = sizeof(profile_t) * PROFILE_COUNT;')
    elif name == 'profiles.h':
        text = splice(text, '/* work log 462 [', 'float mk_pmax_default(')
        line('void mk_hist_clear(void)', '''void mk_hist_clear(void);
void pl_history_stage(const float *, int, const uint8_t *);
void pl_history_refresh(void);
void pl_history_flush(void);
void pl_history_delete(int);
void pl_history_clear(void);''')
    elif name == 'prefs.c':
        text = without_lines(text, 'int g_br_tmp_prev = -1;')
        line('p->profile == MK_PROF_TEMP', '    if (p->profile >= PROFILE_COUNT) p->profile = 0;')
        line('p->br_preset == 3', '    if (p->br_preset > 2) p->br_preset = 0;')
        line('prefs_t w = g_prefs;', '    prefs_t w = g_prefs;')
        line('w.profile == MK_PROF_TEMP', '    if (w.profile >= PROFILE_COUNT) w.profile = 0;')
        line('if (w.br_preset > 2)', '    if (w.br_preset > 2) w.br_preset = 0;')
    elif name == 'prefs.h':
        text = without_lines(text, 'extern int g_br_tmp_prev;')
        line('uint8_t br_preset;', '    uint8_t br_preset;      /* 브루잉 프리셋 0..2 (brew-presets) */')
    else:
        raise ValueError(name)
    return text.encode('utf8')


def install_lcd(fw, replace, write, device_https):
    app = fw / 'src/app/nk_app.c'
    code = without_lines(app.read_text(), '#include "../web/nk_rc.h"', 'nk_rc_tick();')
    write(app, replace(code, 'on/off and paired accounts', 'web on/off'))
    ui = fw / 'src/ui'
    more = ui / 'ui_naoken_more.inc'
    code = replace(more.read_text(), 'nk_mirror_suspend(); nk_rc_stop();', 'nk_mirror_suspend();')
    details = without_lines(code, 'nk_rc_stop();')
    path = ui / 'ui_naoken.c'
    code = without_lines(path.read_text(), '#include "../web/nk_rc.h"', 'case M_MPAIR: mp_values();',
                         'case M_MPAIR: show(M_MIRROR);', '"mirror_ext_on"', '"mirror_ext_off"')
    code = splice(code, '    if (!strcmp(name, "mirror_pairs"))', '    if (!strcmp(name, "svc_x"))')
    code = replace(code, 'build_mpair, ', '')
    code = replace(code, 'case M_MIRROR: case M_MPAIR:', 'case M_MIRROR:')
    connection = (SRC / 'pwa/connection.inc').read_text(encoding='utf8')
    code = splice(code, '/* ' + '-' * 60 + ' 웹 연결 (was', 'uint32_t ui_naoken_confirm_ms;', connection + '\n')
    # Both QR codes have fixed black/white canvases. Move the manual update
    # code too, avoiding a second buffer and the LVGL 9.6 canvas teardown.
    start = code.index('    d_code = lv_qrcode_create(d_qr);')
    init = code[start:code.index('    d_text = gt_label(f,', start)]
    once = replace(init, '    lv_obj_center(d_code);\n', '')
    code = replace(code, init, '''    if (d_code) lv_obj_set_parent(d_code, d_qr);
    else {
''' + ''.join('    ' + line for line in once.splitlines(keepends=True)) + '''    }
    lv_obj_center(d_code);
''')
    write(ui / 'pl_qr.inc', (SRC / 'pwa/lcd.inc').read_bytes())
    if device_https:
        code = '#define PL_DEVICE_HTTPS 1\n#include "../web/local_https.h"\n' + code
        code = replace(code, '    cur = id;', '    if (cur==M_APP && id!=M_APP) pl_https_hide_cert();\n    cur = id;')
    code, details = local_profiles(ui, code, details, replace, write)
    write(more, details)
    write(path, code)


def configure(fw, port, replace, write, device_https, native):
    path = fw / 'src/web/nk_mirror.c'
    write(path, server_source(native, replace, device_https))
    write(path.with_suffix('.h'), (LOCAL / 'nk_mirror.h').read_bytes())
    for name in ('monitor.inc', 'format.inc'):
        write(path.parent / name, (SRC / name).read_bytes())
    install_lcd(fw, replace, write, device_https)
    install_assets(fw, replace, write)
    path = port / 'web_esp32.cpp'
    code = replace(path.read_text(), 'httpd_resp_set_hdr(r, "Cache-Control", "max-age=86400");',
                   'httpd_resp_set_hdr(r, "Cache-Control", png ? "private, max-age=86400" : strstr(ct,"font/") ? "private, max-age=0" : "no-store");')
    write(port / 'pl_routing.inc', (LOCAL / 'routing.inc').read_bytes())
    marker = 'static esp_err_t mirror_any(httpd_req_t *r)'
    code = replace(code, marker, '#include "pl_routing.inc"\n' + marker)
    marker = '    memcpy(mrq.path, u, pl);'
    code = replace(code, marker, marker + """
    const char *touch=(r->method==HTTP_GET||r->method==HTTP_HEAD) ? pl_touch_icon(mrq.path) : nullptr;
    if (r->method==HTTP_HEAD && !touch) {
        httpd_resp_set_status(r,"404 Not Found");
        return httpd_resp_send(r,"",0);
    }
    if (touch) snprintf(mrq.path,sizeof mrq.path,"%s",touch);
    if (r->method == HTTP_GET && !q) {
        if (!strcmp(mrq.path, "/") && pl_old_session_fetch(r))
            strcpy(mrq.path, "/session/v0");
        else if (!strcmp(mrq.path, "/a/") || !strcmp(mrq.path, "/a"))
            strcpy(mrq.path, "/");
    }""")
    code = replace(code, 'if (r->method == HTTP_GET && !strncmp(mrq.path, "/a/", 3))',
                   'if (touch || (r->method == HTTP_GET && !strncmp(mrq.path, "/a/", 3)))')
    code = replace(code, 'httpd_resp_set_hdr(r, "Content-Encoding", "gzip");', r'''const bool png=!strcmp(ct,"image/png");
        if (r->method==HTTP_HEAD) {
            char hdr[192];
            int n=snprintf(hdr,sizeof hdr,"HTTP/1.1 200 OK\r\nContent-Type: image/png\r\nContent-Length: %u\r\n"
                "Cache-Control: private, max-age=86400\r\n\r\n",(unsigned)gn);
            return png && n>0 && n<(int)sizeof hdr && httpd_send(r,hdr,n)==n ? ESP_OK : ESP_FAIL;
        }
        if (!png) httpd_resp_set_hdr(r,"Content-Encoding","gzip");''')
    write(path, code)


def local_profiles(ui, c, more, replace, write):
    """Retain native editor validation, replace the actuator dispatcher with data-only APIs."""
    from textwrap import dedent, indent

    def validation(text, start, end):
        a = text.index(start)
        return indent(dedent(text[a:text.index(end, a)]).strip(), '    ')

    profile = validation(c, '        if (q->has_st && mk_prof_fixed(i))', '        if (dry) return NULL;')
    profile = without_lines(profile, 'if (q->has_tg)')
    profile = profile.replace('!tmp && ', '')
    # Let the transfer wrapper notice any corrections without maintaining a
    # second set of limits or changing rounding for legacy editor requests.
    profile = replace(profile, '#define SNAP(', '#define PL_ROUND(')
    brewing = validation(more, '        if (!q || q->n < 1 || q->n > BR_POURS)', '        if (!dry && tmp)')
    source = (LOCAL / 'profiles.inc').read_text(encoding='utf8')
    for name, body in [('espresso', profile), ('brewing', brewing)]:
        source = replace(source, f'#include "native/{name}_validate.inc"', body)
    write(ui / 'pl_profiles.inc', source + '\n' + (SRC / 'actions.inc').read_text(encoding='utf8'))
    header = ui / 'ui_naoken.h'
    text = splice(header.read_text(), '/* §118 web mirroring remote control', 'bool ui_naoken_net_busy(',
                  (LOCAL / 'profile_api.h').read_text(encoding='utf8'))
    text = splice(text, 'const char *ui_naoken_sched_set(', 'extern uint32_t ui_naoken_confirm_ms;')
    text = without_lines(text, 'bool ui_naoken_upd_open(')
    write(header, text)
    # The LCD keeps its actual manual goal in g_prefs. Remove a former web
    # override which only changed that manual value and never the chosen profile.
    c = splice(c, '/* 145: tap the target weight', '/* work log 463')
    c = without_lines(c, 'static float p_tw_ovr[', 'p_tw_ovr[e_prof] = 0;', 'ev_p_goal(NULL)',
                      'static bool rm_on(void);', 'rm_tick(s);', '"remote_mark"')
    c = c.replace('p_tw_ovr[i] = 0; ', '').replace(' p_tw_ovr[i] = 0;', '')
    c = without_lines(c, '#define NK_TMP_COL', 'if (i != MK_PROF_TEMP) mk_prof_temp_end();')
    c = c.replace(' && g_prefs.profile != MK_PROF_TEMP', '')
    c = replace(c, 'prof < 0 || prof > MK_PROF_TEMP', 'prof < 0 || prof >= PROFILE_COUNT')
    c = splice(c, '#define RM_TOUCH_MS', 'float ui_naoken_prof_peak(')
    c = replace(c, 'return i >= 0 && i < PROFILE_COUNT ? prof_goal(i) : 0;',
                'return i >= 0 && i < PROFILE_COUNT && g_profiles[i].scale ? prof_last_w(&g_profiles[i]) : 0;')
    c = splice(c, 'bool ui_naoken_remote_shot(', 'static const char *rm_name_bad(')
    c = splice(c, 'static void clock_leave(void);   /* ui_naoken_more.inc */',
               '/* ' + '-' * 60 + ' new firmware confirm')
    c = splice(c, '    bp_tmp_tick();', '    /* a shot started by the paddle')
    c = replace(c, '#include "ui_naoken_more.inc"', '#include "ui_naoken_more.inc"\n#include "pl_profiles.inc"')

    # The existing shot writer and record ABI are unchanged. Associate the
    # measured weights only after the native writer has assigned its slot.
    c = replace(c, '            mk_hist_add(&last_shot);', '''            if(ctrl_repeat_smart())
                snprintf(last_shot.name,sizeof last_shot.name,"%s","스마트 추출");
            mk_hist_add(&last_shot);
            pl_history_stage(s->hist_w, s->hist_n, ctrl_scale_samples());''')
    anchor = '    /* a shot started by the paddle or the machine:'
    c = replace(c, anchor, '''    pl_history_refresh();
    if (s->act == ACT_NONE && !g_nk_safe && !dfu_open && !confirm_wait &&
        (s->state == MS_READY || s->state == MS_STANDBY || s->state == MS_PREHEAT) &&
        !ctrl_steam_running() && !ctrl_auto_zero_wait() && update_status()->st == UPD_IDLE &&
        ui_naoken_web_screen() != 3) pl_history_flush();
''' + anchor)
    c = replace(c, 'mk_hist_delete(p_hk);', 'pl_history_delete(p_hk);')
    c = replace(c, 'mk_hist_clear();', 'pl_history_clear();')
    more = replace(more, 'while (mk_hist_count()) mk_hist_delete(0);',
                   'while (mk_hist_count()) pl_history_delete(0);')

    # Keep the local schedule editor, brewing presets, and LCD controls.
    # There is no Internet-driven temporary slot or write API for schedules.
    more = without_lines(more, 'bool ui_naoken_upd_open(')
    more = splice(more, '/* work log 781 [사용자 제공', 'void ui_naoken_sched_text(',
                  '/* Read-only schedule summary for the local dashboard. */\n')
    more = splice(more, '/* the whole list from the machine page', '/* run rule [')
    more = splice(more, '/* work log 284: what the server is told', 'static void idle_home_tick(void);')
    more = splice(more, '/* work log 463 [사용자 제공 2026-12-24 "브루잉도 임시 반영함"]',
                  'static br_preset_t *bp(void)')
    more = replace(more, 'g_prefs.br_preset == BR_TEMP ? &bp_tmp : ', '')
    more = splice(more, 'static bool bw_remote;', 'static void bw_tmp(float v)')
    more = replace(more, ' bw_remote = false;', '')
    more = without_lines(more, '"rm_heat1"', 'if (g_prefs.br_preset == BR_TEMP) { BJ(')
    more = splice(more, '/* ' + '-' * 60 + ' work log 224: brewing from the web',
                  'void ui_naoken_brew_json(')
    more = replace(more, 'bw_remote && run ? 1 : 0', '0')
    more = replace(more, '    else BJ("],', '    BJ("],')
    more = replace(more, '(g_prefs.br_preset == BR_TEMP ? 4 : 3)', '3')
    more = replace(more, 'k == BR_TEMP ? &bp_tmp : &BP.p[k]', '&BP.p[k]')
    more = replace(more, r'BJ("%s{\"n\":%d,\"t\":%d,\"g\":[", k ? "," : "", p->n, p->temp);',
                   r'BJ("%s{\"rev\":\"%08lx\",\"n\":%d,\"t\":%d,\"g\":[", k ? "," : "", (unsigned long)pl_brew_rev(k), p->n, p->temp);')
    more = splice(more, '#define RM_NO(code, txt)', '#undef RM_NO')
    more = without_lines(more, '#undef RM_NO')

    brew = ui / 'ui_naoken_brewing.inc'
    text = splice(brew.read_text(), 'if (g_prefs.br_preset == BR_TEMP) snprintf(', 'else snprintf(b, n,')
    text = replace(text, 'else snprintf(b, n, "%s", fmt("프리셋 %d"', 'snprintf(b, n, "%s", fmt("프리셋 %d"')
    text = replace(text, 'g_prefs.br_preset == BR_TEMP ? D_AMT : D_TXT', 'D_TXT')
    text = replace(text, ' bw_remote = false;', '')
    write(brew, replace(text, 'bw_remote ? "원격 · " : ""', '""'))
    shot = ui / 'ui_naoken_shot.inc'
    write(shot, replace(shot.read_text(), 'rm_on() ? "원격 추출" : ', ''))
    return c, more
