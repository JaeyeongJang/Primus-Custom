/* One local web page. Enrollment is available only with the device's own CA. */
static lv_obj_t *mi_st, *mi_on, *mi_off, *mi_adr, *mi_acl, *mi_pinv;
static lv_obj_t *mi_add, *mi_pin, *mi_ctl, *mi_state, *mi_box, *mi_qr, *mi_url;
static char mi_last[100];
#ifdef PL_DEVICE_HTTPS
static lv_obj_t *mi_cert;
#else
static const char *pl_https_status(void) { return "HTTPS 연결 준비 중"; }
#endif
#include "pl_qr.inc"

static void mi_values(void)
{
    if (cur == M_APP) { pl_qr_view(); return; }
    bool enabled = nk_mirror_on();
    const char *net = !g_prefs.wifi_on ? "Wi-Fi 꺼짐" :
                      hal_wifi_status(NULL) != 2 ? "Wi-Fi 연결 필요" : NULL;
    set_text(mi_st, !enabled ? "꺼져 있습니다" : net ? net :
             fmt("%s · %s %d", tr("켜져 있습니다"), tr("보는 중"), nk_mirror_viewers()));
    gb_on(mi_on, enabled);
    gb_on(mi_off, !enabled);
    vis(mi_adr, enabled);
    vis(mi_acl, enabled);
    vis(mi_pinv, enabled);
    vis(mi_add, enabled);
    vis(mi_pin, enabled);
    vis(mi_ctl, enabled);
#ifdef PL_DEVICE_HTTPS
    vis(mi_cert, enabled);
#endif
    if (enabled) {
        set_text(mi_adr, nk_mirror_addr()[0] ? fmt("https://%s", nk_mirror_addr()) : pl_https_status());
        set_text(mi_pinv, nk_mirror_pin());
        gb_on(mi_ctl, nk_mirror_ctl());
    } else set_text(mi_pinv, "-");
}

static void mi_pin_new(void) { nk_mirror_pin_new(); mi_values(); }
static void ev_mi_pin(lv_event_t *e)
{
    (void)e;
    if (nk_mirror_on())
        ask("새 PIN", "모든 브라우저에서 로그아웃됩니다.\n다시 연결하려면 새 PIN이 필요합니다.\n새 PIN을 만들까요?", LV_SYMBOL_OK, mi_pin_new);
}
static void ev_mi_on(lv_event_t *e) { (void)e; nk_mirror_set(true); mi_values(); }
static void ev_mi_off(lv_event_t *e) { (void)e; nk_mirror_set(false); mi_last[0] = 0; mi_values(); }
static void ev_mi_back(lv_event_t *e) { (void)e; show(M_MIRROR); }
static void ev_mi_add(lv_event_t *e)
{
    (void)e;
    if (nk_mirror_on()) { pl_cert_page = false; show(M_APP); }
}
#ifdef PL_DEVICE_HTTPS
static void ev_mi_cert(lv_event_t *e)
{
    (void)e;
    if (nk_mirror_on()) { pl_cert_page = true; show(M_APP); }
}
#endif

void pl_show_receipt(int number)
{
    char line[24];
    snprintf(line, sizeof line, "WEB TEST  %03d", number);
    home_msg(line);
}

static void mi_ctl_on(void) { nk_mirror_ctl_set(true); mi_values(); }
static void ev_mi_ctl(lv_event_t *e)
{
    (void)e;
    if (nk_mirror_ctl()) { nk_mirror_ctl_set(false); mi_values(); return; }
    ask("원격 조작 허용", "프로필 저장·선택과 저울 영점을\n웹에서 허용할까요?\n추출은 머신에서만 시작합니다.", LV_SYMBOL_OK, mi_ctl_on);
}
static void mi_rim_paint(void) { pl_heading("웹 연결"); }
static lv_obj_t *web_button(lv_obj_t *page, int x, int y, int w, const char *label, lv_event_cb_t cb)
{
    lv_obj_t *btn = gb_new(page, x, y, w, 38, label, cb, NULL);
    gb_line(btn);
    return btn;
}
static void build_mirror(void)
{
    lv_obj_t *g = gp_new(M_MIRROR, ev_to_menu, &dm_home, false, ev_to_home, NULL, NULL, mi_rim_paint);
    mi_st = gt_label(g, 240, 104, 320, D_SUB, "");
    mi_on = web_button(g, 182, 144, 108, "켜기", ev_mi_on);
    mi_off = web_button(g, 298, 144, 108, "끄기", ev_mi_off);
    mi_adr = gt_label(g, 240, 182, 0, D_SUB, "");
    mi_acl = gt_label(g, 240, 206, 0, D_SUB, "웹 접속 PIN");
    mi_pinv = gt_label(g, 240, 230, 0, D_TXT, "");
#ifdef PL_DEVICE_HTTPS
    mi_cert = web_button(g, 132, 268, 104, "인증서", ev_mi_cert);
    mi_add = web_button(g, 240, 268, 104, "웹 QR", ev_mi_add);
    mi_pin = web_button(g, 348, 268, 104, "새 PIN", ev_mi_pin);
#else
    mi_add = web_button(g, 182, 268, 108, "웹 QR", ev_mi_add);
    mi_pin = web_button(g, 298, 268, 108, "새 PIN", ev_mi_pin);
#endif
    mi_ctl = web_button(g, 240, 312, 128, "원격 조작", ev_mi_ctl);
    lv_obj_t *f = gp_new(M_APP, ev_mi_back, &dm_home, false, ev_to_home, NULL, NULL, NULL);
    mi_state = gt_label(f, 240, 47, 270, D_TXT, "");
    mi_box = plain(f);
    lv_obj_set_size(mi_box, 182, 182);
    lv_obj_align(mi_box, LV_ALIGN_TOP_MID, 0, 70);
    lv_obj_set_style_bg_color(mi_box, lv_color_white(), 0);
    lv_obj_set_style_bg_opa(mi_box, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(mi_box, 10, 0);
    mi_qr = lv_qrcode_create(mi_box);
    lv_qrcode_set_size(mi_qr, 156);
    lv_qrcode_set_dark_color(mi_qr, lv_color_black());
    lv_qrcode_set_light_color(mi_qr, lv_color_white());
    lv_obj_center(mi_qr);
    mi_url = gt_label(f, 240, 269, 340, D_SUB, "");
    lv_obj_set_style_text_line_space(mi_url, 0, 0);
}
