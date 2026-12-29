/* Host-only test translation unit. Use the prepared, unmodified controller
 * so that only the mainboard response and the BLE scale are simulated. */
#include "core/ctrl.c"
#include <assert.h>

void check_auto_tare(const char *mode, uint32_t *now, float *grams, int *tares, bool *offline)
{
    assert(mode && g_prefs.tare_start);
    const bool paddle = !strcmp(mode, "paddle");
    const bool next = !strcmp(mode, "second");
    const bool first = !strcmp(mode, "first");
    const bool empty = !strcmp(mode, "empty");
    const bool disabled = !strcmp(mode, "disabled");
    const bool loss = !strcmp(mode, "loss");
    const bool timeout = !strcmp(mode, "timeout");
    const bool no_scale = !strcmp(mode, "no_scale");
    have_r = true;
    R.level = 3000;
    R.err = 0;
    mkf.phase = 2;
    pad_cmd = paddle ? 0.5f : 0;
    t_now = *now;
    *grams = empty ? 0 : 126.4f;
    g_profiles[g_prefs.profile].scale = !no_scale;
    g_prefs.tare_start = !disabled;
    assert(can_start());
    if (first || next) {
        assert(ctrl_brewing_start(4, first ? 40 : 120, 0, first));
    } else if (!strcmp(mode, "smart")) {
        assert(ctrl_smart_start(36, 30));
    } else {
        pad_start = paddle;
        ctrl_brew_toggle();
        pad_start = false;
    }
    assert(S.act == ACT_BREW && !*tares);
    if (paddle || next || disabled || no_scale) {
        assert(!ctrl_auto_zero_wait());
        return;
    }
    assert(ctrl_auto_zero_wait());
    // Newly placed cup moves briefly. No early tare or pump movement.
    for (int i = 0; i < 4; i++) {
        *grams = empty ? 0 : 126.4f+i;
        t_now = *now += 150;
        brew_step(.15f);
        assert(ctrl_auto_zero_wait() && !*tares && !S.pump_out && !S.weight);
    }
    if (loss || timeout) {
        *offline = loss;
        t_now = *now += loss ? 100 : 6500;
        brew_step(.1f);
        assert(!ctrl_auto_zero_wait() && !*tares && !S.pump_out && S.act == ACT_NONE);
        return;
    }
    // The cup stabilizes, then the scale sends a fresh zero frame.
    *grams = empty ? 0 : 126.4f;
    for (int i = 0; i < 5; i++) {
        t_now = *now += 200;
        brew_step(.20f);
        if (empty) {
            // The earlier readings were all 0 g. Already stable, no BLE write.
            assert(!ctrl_auto_zero_wait() && !*tares);
            break;
        }
        if (i < 4) assert(ctrl_auto_zero_wait() && !*tares && !S.pump_out);
    }
    if (!empty) {
        assert(*tares == 1 && ctrl_auto_zero_wait() && !S.pump_out);
        *grams = 0;
        t_now = *now += 100;
        brew_step(.10f);
    }
    assert(!ctrl_auto_zero_wait() && S.act == ACT_BREW && !S.weight);
    assert(t_hist == *now && !S.hist_n && !ctrl_hist_pi_n());
    for (int i = 0; i < 4; i++) {
        *grams += .3f;
        t_now = *now += 100;
        brew_step(.1f);
        assert(!ctrl_auto_zero_wait() && *tares == (empty ? 0 : 1));
    }
}
