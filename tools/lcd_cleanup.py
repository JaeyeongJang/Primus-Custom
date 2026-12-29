"""Remove replaced native views after both Primus design passes.

Keep the page numbers stable for the device, the simulator and saved state.
All slices are bounded by declarations in the pinned input, never by line count.
"""
from primus_web import splice, without_lines


def remove_cards(c, more, replace):
    """The disabled card feature still had a scene cache and a boot pass."""
    more = splice(more, '#if NK_BEANS   ', 'static void clock_tick(void);')
    more = splice(more, '#if NK_BEANS\n', '#ifdef FW_SIM_DLL')
    # The active smart-start handlers are already extracted to pl_native.inc.
    more = splice(more, '#if NK_SMART   ', '#endif /* NK_SMART */')
    more = without_lines(more, '#endif /* NK_SMART */')
    c = splice(c, '/* work log 255 [사용자 제공 2026-12-22 "스마트 추출 삭제.', '#include "lvgl_private.h"')
    c = splice(c, 'static bool bn_src_make(int ill)', 'static void scene_boot(')
    c = splice(c, '    uint8_t used[BN_SRC_N];', '    sc_boot_ms = hal_millis() - t0;')
    c = splice(c, '    hal_log("naoken: scene pictures ready at boot', 'static lv_obj_t *bt_gauge;', '''}
/* Warm the face and shot glyphs while the boot logo is displayed. */
static int bt_shown, bt_min_seen = 100;
static bool bt_pics_done, bt_face_ready;
static uint32_t bt_pics_ms;
''')
    c = splice(c, '        bean_pictures_used(bt_used);', '    bt_pics_ms += hal_millis()', '''        bt_face_ready = true;
    } else {
        bt_pics_done = true;
        sc_boot_ms = bt_pics_ms;
    }
''')
    c = replace(c, 'if (bt_pic_i < 0)', 'if (!bt_face_ready)')
    c = replace(c, 'bt_items ? 30 * (bt_done_items + 1) / (bt_items + 2)', 'bt_face_ready ? 20')
    c = replace(c, 'bt_pic_i = -1; bt_items = bt_done_items = bt_nb = 0;', 'bt_face_ready = false;')
    c = splice(c, '    int ill = dp_is(id)', '    if (dp_is(id)) sc_draw(',
               '    memcpy(sc_mem, face_src, SC_PX * 2);\n')
    c = replace(c, ', *bn_src[BN_SRC_N]', '')
    c = without_lines(c, '#define BN_SRC_N', 'static lv_area_t bn_src_area;', 'static uint8_t bn_src_theme[',
                      'static int bean_scene_ill(', 'static void bean_scene_paint(', 'static void bean_pictures_used(',
                      'static lv_obj_t *bn_card_obj(', 'if (id == M_BEANS) { int ill', 'static void paint_bean(',
                      'i < BN_SRC_N; i++) bn_src_theme', 'i < BN_SRC_N; i++) if (bn_src[i])')
    return c, more


def apply(fw, replace, write):
    ui = fw / 'src/ui'
    main = ui / 'ui_naoken.c'
    details = ui / 'ui_naoken_more.inc'
    c, more = remove_cards(main.read_text(), details.read_text(), replace)
    # Both the standard simulator and Caramel use the new page constructors.
    c = splice(c, 'static void build_prof(void)', '/* ' + '-' * 60 + ' work log 544')
    c = without_lines(c, 'static uint32_t occ_hash(', 'static float prof_wtop(', 'static void set_temp_heat(', 'static bool o1_schase(',
                      'static void ev_pv_fav(', 'static void ev_pv_del(', 'static void ev_pv_edit(')
    c = replace(c, 'mn_hot = -1; gl_did = -1; mn_last = mn_of(M_MIRROR);', 'gl_did = -1;')
    more = splice(more, 'static void ck_page(void)', '/* next enabled 가열 켜기')
    more = replace(more, ' static dneedle_t ck_n = { -1, -1 };', '')
    write(main, c)
    write(details, more)

    path = ui / 'ui_naoken_draw.inc'
    draw = splice(path.read_text(), 'static void md_tri(', 'static void md_disc(')
    write(path, splice(draw, '/* ---- icons: size and per-theme colours', '/* face light:'))

    for page, tokens in {
        'list': ('static int mn_hot =',),
        'shot': ('static int b_hw(',),
        'sched': ('static md_dirty_t se_d;',),
        'edit': ('static md_dirty_t ed_d;',),
        'preinf': ('static void ev_pi_end(', 'static void ev_pi_m('),
    }.items():
        path = ui / f'ui_naoken_{page}.inc'
        part = without_lines(path.read_text(), *tokens)
        if page == 'list':
            part = replace(part, ' mn_hot = -1;', '')
        if page == 'preinf':
            part = replace(part, 'static md_dirty_t pi_d; ', '')
        write(path, part)

    path = ui / 'ui_naoken_home.inc'
    home = path.read_text()
    # Only the native commit-on-release and tap handlers remain shared.
    home = ('''/* State used by Primus home, touch and rim handlers. */
static struct { int cell; bool rim; float temp, tw, mx; int steam; } hp = { .cell = -1 };
static struct { char l1[96], l2[96]; bool can, pf; int act; } hv;
''' + home[home.index('static md_dirty_t hd;'):home.index('static float h_top(')] +
            home[home.index('static void hw_end('):home.index('static void hw_hold(')])
    write(path, home)
    path = ui / 'ui_naoken_prof.inc'
    profile = splice(path.read_text(), 'static void pv_page(void)', 'static void pv_time(')
    write(path, without_lines(profile, 'static md_dirty_t pv_d;'))
    path = ui / 'ui_naoken_brewing.inc'
    brew = splice(path.read_text(), 'static void build_brewing(void)', 'static float bw_need(')
    brew = splice(brew, 'static void bw_page_ready(void)', 'static bool bw_run(void)')
    brew = without_lines(brew, 'static void dl_chev(', 'static void bw_unit(', 'static void ev_bw_prev(',
                         'static void ev_bw_next(', 'if (!sc) c0 = g_prefs.scale_off')
    brew = replace(brew, 'uint8_t c0 = D_TXT, c1 = D_SUB;', 'uint8_t c1 = D_SUB;')
    brew = replace(brew, 'uint8_t c0, c1;', 'uint8_t c1;')
    write(path, brew)


def clean_caramel(ui):
    """The comparison simulator still uses the original Primus plots.
    Only the Caramel build can discard those renderers and their storage.
    """
    path = ui / 'ui_naoken.c'
    c = path.read_text()
    # Six vertices per pour, two series. Caramel draws espresso directly from
    # the record. Keep the native history and live measurement buffers intact.
    c = splice(c, '/* one line of the shot chart,', '#define UIB_DB_N', '''#define FL_PTS 96
#define PL_POUR_POINTS (6 * UI_BR_POURS)
static uint16_t *pour_points;
static void init_pour_points(void)
{
    if (pour_points) return;
    const size_t bytes = 2 * PL_POUR_POINTS * sizeof *pour_points;
    pour_points = hal_psram_alloc(bytes);
    if (!pour_points) pour_points = malloc(bytes);
}
''')
    c = c.replace('chb_init(); uib_init();', 'init_pour_points(); uib_init();')
    c = splice(c, 'static float fl_bv[FL_PTS]', 'static const float SC_R[7]')
    c = splice(c, 'static void sc_chart_paint(', 'static const ctrl_status_t *s_now(')
    c = splice(c, 'static void pi_paint_body(', 'static int prof_shown(int *idx)   /* the list')
    c = splice(c, '/* work log 559 [사용자 제공', '/* work log 570 [사용자 제공')
    c = splice(c, '/* a profile as chart points:', '/* work log 142 [사용자 제공')
    c = without_lines(c, '#define PI_BAND', 'static void ev_pv_next(', 'static int32_t SC_X0 =',
                      'static float sc_span(', 'static void ev_ao_k(')
    c = c.replace(', pl_pour_page(void);', ';')
    path.write_text(c)

    # These samples were read only by the old LCD timeline. The web app
    # obtains actual flow from /live. Keep the brewing and stop logic intact.
    path = ui / 'ui_naoken_more.inc'
    more = splice(path.read_text(), '/* work log 354 [사용자 제공', '/* work log 229: the window of BW_WIN')
    more = splice(more, 'static int bw_win_at(', 'static void brewing_tick(void)\n{')
    more = without_lines(more, 'static void bw_fq_clear(', 'static void bw_fq_end(',
                         '    bw_fq_clear();', '    bw_fq_rec(el - bw_off,')
    more = more.replace('bw_fq_end((hal_millis() - bw_t0) / 1000.0f - bw_off); ', '')
    path.write_text(more.replace('bw_fq_end(el - bw_off); ', ''))

    path = ui / 'ui_naoken_brewing.inc'
    brew = splice(path.read_text(), '/* ui_naoken_brewing.inc', 'static float bw_tend(', '''/* Visible state for the Caramel pour cards. */
static struct {
    int st, i, w0, tip;
    bool can, ns;
    char l1[96], g[12];
    int16_t h[BW_WIN];
} wv;
''')
    brew = splice(brew, 'static const dwin_t WW =', 'static bool bw_run(')
    brew = splice(brew, 'static void ev_bw_shift(', 'static bool bw_scale_key(')
    brew = splice(brew, 'static bool bw_rim_can(', 'static void bs_temp_open(void);')
    brew = splice(brew, 'static struct { char l1[96], l2[48]; } sv;', 'static void ev_bs_add(')
    brew = splice(brew, 'static void bs_sw_step(', 'static void ev_bs_mv(')
    brew = splice(brew, 'static void ev_bs_tl(', 'static void bs_leave(')
    path.write_text(without_lines(brew, 'static void ev_bs_temp(', 'static void ww_get(',
                                  'static const drim_t BW_RIM ='))
