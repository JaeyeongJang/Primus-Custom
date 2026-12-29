"""Optional Smart targets shared by the LCD and the browser bench."""

def with_goals(model, selection):
    """Keep the stock paired controller and all scale, stall and deadline guards."""
    def edit(old, new):
        nonlocal model
        assert model.count(old) == 1, old
        model = model.replace(old, new)

    edit('s->flow = clampf_(W / T, 0.5, 1.5);',
         's->flow = pl_goals() == 3 ? clampf_(W / T, 0.5, 1.5) : 1.5;')
    edit('if (w >= W || (cp > 0 && w + cp >= W)) STOP(2);',
         'if ((pl_goals() & 2) && (w >= W || (cp > 0 && w + cp >= W))) STOP(2);')
    # Only change the target logic after the original per-frame safeguards.
    edit('    /* common terms */', '''    if (pl_goals() != 3) {
        if ((pl_goals() & 1) && el >= T * 1000) STOP(7);
        s->flow = 1.5;
        s->cap = el < 5000 ? 3.0 : 9.0;
        return s->state;
    }
    /* common terms */''')
    return selection + model


DEVICE = """/* Set only before a Smart start. A tare restart uses the same goals. */
static unsigned pl_selected = 3;
void pl_smart_select(unsigned mask) { pl_selected = mask <= 3 ? mask : 3; }
static unsigned pl_goals(void) { return pl_selected; }
"""

SIMULATOR = """extern int sim_goals;
static unsigned pl_goals(void) { return sim_goals < 0 ? 3 : (unsigned)sim_goals; }
"""
