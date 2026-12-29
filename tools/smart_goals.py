"""Optional Smart targets shared by the LCD and the browser bench."""

def with_goals(model, selection):
    """Adapt the paired finish after the scale, stall and deadline guards."""
    def edit(old, new):
        nonlocal model
        assert model.count(old) == 1, old
        model = model.replace(old, new)

    edit('s->flow = clampf_(W / T, 0.5, 1.5);',
         's->goal_mask = pl_goals(); s->flow = s->goal_mask == 3 ? clampf_(W / T, 0.5, 1.5) : 1.5;')
    edit('if (w >= W || (cp > 0 && w + cp >= W)) STOP(2);',
         'if ((s->goal_mask & 2) && (w >= W || (cp > 0 && w + cp >= W))) { s->stop_comp = cp; STOP(2); }')
    # Only change the target logic after the original per-frame safeguards.
    edit('    /* common terms */', '''    if (s->goal_mask != 3) {
        if ((s->goal_mask & 1) && el >= T * 1000) STOP(7);
        s->flow = 1.5;
        s->cap = el < 5000 ? 3.0 : 9.0;
        return s->state;
    }
    /* common terms */''')
    # At high rates the original 3 s divisor can request a steep reduction
    # while several grams remain. Keep the last 3 g and the stop criteria.
    edit('        z2 = clampf_(z2, 0.2, 4.5);', """        if (u2 && !g && aa > 0 && aa < 3 && o > 3 && fsd >= 5000 &&
            ba && m > z2 && gs > z2 && now - scale_t <= 250) {
            /* Ease the taper only while fresh scale data confirms flow.
               Never request more than the recent cup rate or the schedule. */
            double room = fmin(m, gs) - z2;
            double correction = fmin(room, fmin(0.35, o / fmax(aa, 2.25) - z2));
            z2 += fmax(0, correction) * c01(o - 3);
        }
        z2 = clampf_(z2, 0.2, 4.5);""")
    return selection + model


DEVICE = """/* Set only before a Smart start. A tare restart uses the same goals. */
static unsigned pl_selected = 3;
void pl_smart_select(unsigned mask) { pl_selected = mask <= 3 ? mask : 3; }
static unsigned pl_goals(void) { return pl_selected; }
"""

SIMULATOR = """extern int sim_goals;
static unsigned pl_goals(void) { return sim_goals < 0 ? 3 : (unsigned)sim_goals; }
"""
