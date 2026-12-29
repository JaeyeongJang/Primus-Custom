/* Caramel displays cards instead of a timeline. Keep one snapshot for the
 * two mutually exclusive pages. Compare the preset directly so an idle UI
 * doesn't format 5 floating-point values for every pour on each tick. */
static const char *pl_reading(const ctrl_status_t *, int);

static bool brew_layout_changed(int view, int selected)
{
    static struct {
        br_preset_t preset;
        int view, selected, index, theme, lang;
        bool valid;
    } prev;
    const br_preset_t *p = bp();
    if (prev.valid && prev.view == view && prev.selected == selected &&
        prev.index == g_prefs.br_preset && prev.theme == g_prefs.theme &&
        prev.lang == g_prefs.lang && !memcmp(&prev.preset, p, sizeof *p)) return false;
    memcpy(&prev.preset, p, sizeof *p);
    prev.view = view;
    prev.selected = selected;
    prev.index = g_prefs.br_preset;
    prev.theme = g_prefs.theme;
    prev.lang = g_prefs.lang;
    prev.valid = true;
    return true;
}

static void brew_cards(const ctrl_status_t *s, const br_preset_t *p, int w0)
{
    static uint32_t group, scale, last_g, seconds;
    static int last_steam=-1;
    int steam=ctrl_steam_display_s()+(ctrl_steam_running()?1000:0);
    const bool ready = bw_st == 0, run = bw_st == 1;
    bool all = brew_layout_changed(bw_st, w0) || wv.i != bw_i;
    wv.st = bw_st;
    wv.i = bw_i;
    wv.w0 = w0;
    for (int i = 0; i < bw_rdn; ++i) vis(bw_rd[i], ready);
    vis(bw_o_cells, run);
    vis(pl_back, !ready);
    vis(pl_mid, !ready);
    uint32_t temp = md_hs(pl_reading(s, 1));
    bool readings = group != temp || steam != last_steam;
    last_steam = steam;
    group = temp;

    if (ready) {
        float g = 0;
        bool off = g_prefs.scale_off;
        bool ok = !off && mk_scale_weight(&g) && isfinite(g);
        uint32_t weight = ok ? md_hs(fmt("%.1f", (double)g)) : off ? 1 : 0;
        bool can = bw_can_start(), time_only = mk_scale_time_only();
        all |= wv.can != can || wv.ns != time_only;
        wv.can = can;
        wv.ns = time_only;
        if (all) dp_all();
        else {
            if (readings) dp_put(307, 88, 425, 151);
            if (scale != weight) dp_put(180, 154, 300, 194);
        }
        scale = weight;
        return;
    }

    uint32_t now = hal_millis();
    uint32_t elapsed = (run ? now : bw_t1) - bw_t0;
    uint32_t sec = elapsed / 1000u;
    int ci = bw_i < p->n ? bw_i : p->n - 1;
    if (ci < 0) ci = 0;
    const char *label;
    if (!run) label = tr(bw_st == 2 ? "주입 완료" : bw_end ? bw_end : "주입 중단");
    else if (dk_hint()) label = tr("길게 누르면 멈춤");
    else if (s->act == ACT_BREW)
        label = fmt("%s · %.0f g까지", pour_name(ci), (double)bw_cum(ci));
    else {
        int left = (int)ceilf(fmaxf(0, p->start_s[ci] - (elapsed / 1000.0f - bw_off)));
        label = left ? fmt("%s · %d초 뒤", pour_name(ci), left) : fmt("%s 준비", pour_name(ci));
    }
    bool title = strcmp(wv.l1, label) != 0;
    if (title) snprintf(wv.l1, sizeof wv.l1, "%s", label);

    float got = run && s->act == ACT_BREW ? s->weight : bw_done_g;
    if (!(got > 0)) got = 0;
    all |= wv.ns != bw_ns;
    readings |= seconds != sec;
    seconds = sec;
    wv.ns = bw_ns;
    if (all || readings || !run || now - last_g >= 250u) {
        char value[sizeof wv.g];
        if (bw_ns) snprintf(value, sizeof value, "%u:%02u", (unsigned)(sec / 60), (unsigned)(sec % 60));
        else snprintf(value, sizeof value, "%.1f", (double)got);
        if (strcmp(wv.g, value)) {
            strcpy(wv.g, value);
            readings = true;
        }
        last_g = now;
    }
    /* Move the progress bar on pixel boundaries even between clock ticks. */
    int old_tip = wv.tip;
    if (bw_ns || readings || all) {
        float fraction = bw_ns ? elapsed * .001f / fmaxf(1, bw_tend(p)) :
                                strtof(wv.g, NULL) / fmaxf(1, bp_total(p));
        wv.tip = 89 + lroundf(302 * (bw_st == 2 ? 1 : fminf(1, fmaxf(0, fraction))));
    }
    bool bars = false;
    int count = ww_n();
    for (int j = 0; j < count; ++j) {
        int i = w0 + j;
        float before = i ? bw_cum(i - 1) : 0;
        float f = i < bw_i || bw_st == 2 ? 1 : (got - before) / fmaxf(p->g[i], 1);
        int h = (int)(60 * fminf(1, fmaxf(0, f))) & ~1;
        bars |= h != wv.h[j];
        wv.h[j] = (int16_t)h;
    }
    if (all) dp_all();
    else {
        if (title) dp_put(119, 34, 361, 80);
        if (readings) dp_put(55, 88, 425, 185);
        else if (old_tip != wv.tip) dp_put(80, 166, 400, 182);
        if (bars) dp_put(58, 268, 422, 282);
    }
}
