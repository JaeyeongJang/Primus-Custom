"""Opt-in execution for the web editor's fixed-time espresso profiles.

Old zero targets mean an immediate pause, and old pressure/flow conditions
arm after the ramp. Keep both rules for unmarked slots and LCD-only recipes.
"""


def install(fw, replace, write):
    for filename, adapt in [('profiles.h', header), ('profiles.c', storage), ('ctrl.c', controller)]:
        path = fw / 'src/core' / filename
        write(path, adapt(path.read_text(encoding='utf8'), replace))


def header(text, replace):
    text = replace(text, '    uint8_t     nseg;',
                   '    uint8_t     nseg;\n    bool        linear;')
    text = replace(text, 'uint8_t kind, n; float tgt[MK_SEG_MAX]',
                   'uint8_t kind, n, linear; float tgt[MK_SEG_MAX]')
    text = replace(text, '} mk_steps_t;', '''} mk_steps_t;
bool pl_linear_times(int n, const float *dur, const float *travel);''')
    return text


def storage(text, replace):
    # The three bytes between name and target_g are padding in every existing
    # ESP32 slot. Leave all offsets, file sizes and the nprof magic unchanged.
    text = replace(text, 'char name[33]; float target_g;',
                   'char name[33]; char timeline[3]; float target_g;')
    text = replace(text, '} uprof_t;', '''} uprof_t;
_Static_assert(offsetof(uprof_t, timeline) == 37 && offsetof(uprof_t, target_g) == 40 &&
               sizeof(uprof_t) == 44 + 12 * MK_SEG_MAX, "nprof legacy layout");
bool pl_linear_times(int n, const float *dur, const float *travel)
{
    if (n < 1 || n > MK_SEG_MAX) return false;
    float total = 0;
    for (int i = 0; i < n; ++i) {
        if (!(travel[i] >= 1 && travel[i] <= dur[i] && dur[i] <= 120) ||
            (i + 1 < n && travel[i] != dur[i]) ||
            travel[i]*2 != floorf(travel[i]*2) || dur[i]*2 != floorf(dur[i]*2)) return false;
        total += dur[i];
    }
    return total <= 120;
}''')
    text = replace(text, '    p->nseg = u->used ? u->n : 0;',
                   '''    p->nseg = u->used ? u->n : 0;
    p->linear = X && !memcmp(u->timeline, "TL1", 3) &&
                pl_linear_times(p->nseg, u->dur, X->s[slot].ramp);''')
    text = replace(text, '        P.u[d] = o->u[s];',
                   '''        P.u[d] = o->u[s];
        memset(P.u[d].timeline, 0, sizeof P.u[d].timeline);''')
    text = replace(text, '    s->kind = u->kind; s->n = u->n;',
                   '''    s->linear = g_profiles[i].linear;
    s->kind = u->kind; s->n = u->n;''')
    text = replace(text, '    uint8_t old_kind = u->kind;',
                   '''    uint8_t old_kind = u->kind;
    if (s->linear == 1 && pl_linear_times(s->n, s->dur, s->ramp))
        memcpy(u->timeline, "TL1", 3);
    else memset(u->timeline, 0, sizeof u->timeline);''')
    return text


def controller(text, replace):
    text = replace(text, 'bool ec_up = mk_ec_s10 < ec_v10;',
                   '''/* A linear interval has no plateau in which to arm a
           threshold. Honor the selected direction and the normal debounce. */
        bool ec_up = pr->linear ? g->ehi != 0 : mk_ec_s10 < ec_v10;''')
    text = replace(text, '(g->ec == EC_WEIGHT || in >= g->ramp_s)',
                   '(g->ec == EC_WEIGHT || pr->linear || in >= g->ramp_s)')
    text = replace(text, 'if (g->end <= 0) *sp = 0;',
                   'if (!pr->linear && g->end <= 0) *sp = 0;')
    text = replace(text, 'if (!t_end || g->end <= 0) {',
                   'if (!t_end || (!pr->linear && g->end <= 0)) {')
    return text
