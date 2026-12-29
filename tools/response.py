"""Timing and bounded setpoint compensation for the pinned 20 ms control loop."""


def tune(text, replace):
    def edit(old, new):
        nonlocal text
        text = replace(text, old, new)

    # Use an integral number of controller ticks. Keep the 2 s transition
    # and 1 s steady-state requirements despite the faster pressure loop.
    edit('OP.band = 20; OP.t = t_now - 100;', 'OP.band = 34; OP.t = t_now - 60;')
    edit('OP.band = 20; OP.t0 = t_now; OP.t = t_now - 100;',
         'OP.band = 34; OP.t0 = t_now; OP.t = t_now - 60;')
    edit('else OP.band = 20;', 'else OP.band = 34;')
    edit('OP.stab >= 10;', 'OP.stab >= 17;')
    edit('if (t_now - OP.t > 99)', 'if (t_now - OP.t >= 60)')
    edit('float acc, lsp;', 'float acc, lsp; bool tracking;')
    edit('OP.I = clampf(OP.I + ki * 0.1f * e, 0, 100);', '''/* Bounded feed-forward for ramps. Never kick at start or
         * on a change that would drive away from the target. */
        float ds = sp - OP.lsp;
        float lead = OP.tracking && ds * e > 0 ? k * clampf(1.5f * ds, -0.6f, 0.6f) : 0;
        OP.tracking = true;
        OP.I = clampf(OP.I + ki * 0.060f * e + lead, 0, 100);''')

    # Flow PI and low pressure fill. Preserve the pressure limiting PI.
    edit('u, lq, kt, res;', 'u, lq, kt, res, prev_sp;')
    edit('OF.tf = t_now - 500;', 'OF.prev_sp = f_sp; OF.tf = t_now - 200;')
    edit('t_now - OF.tf > 499', 't_now - OF.tf >= 200')
    edit('OF.If = clampf(OF.If + 4.5f * g * 0.5f * e, lo, 100);',
         '''float ds = f_sp - OF.prev_sp;
        OF.prev_sp = f_sp;
        float lead = ds * e > 0 && (ds < 0 || (recent && P < p_lim - 0.5f))
                   ? clampf(2.0f * ds, -1, 1) : 0;
        /* Accelerate only with fresh evidence and pressure headroom. */
        float ki = recent && P < p_lim - 1.0f ? 5.4f : 4.5f;
        OF.If = clampf(OF.If + ki * g * 0.2f * e + lead, lo, 100);''')
    edit('0.15f / 0.5f * (Q - OF.lq)', '0.06f / 0.2f * (Q - OF.lq)')
    edit('t_now - LF.tc >= 500','t_now - LF.tc >= 200')
    edit('LF.c + st, -0.5f * ff', 'LF.c + 0.4f * st, -0.5f * ff')

    # A pour already has feed-forward and soft start. Keep the startup delay,
    # scale the integral per second and leave the >1 bar reduction intact.
    edit('el >= 2.0f && t_now - BD.t >= 500', 'el >= 2.0f && t_now - BD.t >= 240')
    edit('if (F > tgt + 1) st = -2;', 'if (F > tgt + 1) st = -2;\n        st *= 0.48f;')
    edit('float F = hi ? ctrl_flow_disp() : S.flow;', """float F = hi ? ctrl_flow_disp() : S.flow;
    /* Prefer recent meter evidence when the slow estimator trails a ramp. */
    if (!hi && fd.init && t_now - fd.t_pulse < 500 && ctrl_flow_disp() > 0)
        F += 0.75f * (ctrl_flow_disp() - F);""")
    edit('        g = clampf(12.26f / ((float)S.pump_out + 2.26f), 0.25f, 1.0f);\n', '')
    edit('float g = 1;\n    if (t_now - OF.tf', 'float g = clampf(12.26f / ((float)S.pump_out + 2.26f), 0.25f, 1.0f);\n    if (t_now - OF.tf')
    edit('float Q = ctrl_flow_disp(), P = fmaxf(S.pressure, pressure_bar_raw());',"""float Q = ctrl_flow_disp(), P = fmaxf(S.pressure, pressure_bar_raw());
    bool recent = fd.init && t_now - fd.last_ms <= 120 && t_now - fd.t_pulse <= 500 && R.flow > 0 && isfinite(R.flow);
    if (recent)
        Q += clampf(0.5f * (R.flow * FD_K - Q), -0.25f, 0.25f);""")
    return text


def install(name, text, replace):
    from pathlib import Path
    if name == 'pressure.c':
        return text + '\nint pressure_last_adc(void) { return raw_adc; }\n'
    if name == 'pressure.h':
        return replace(text, 'float pressure_bar_raw(void);', 'int pressure_last_adc(void);\nfloat pressure_bar_raw(void);')
    if name == 'ctrl.h':
        anchor = 'pl_smart_sample_t ctrl_smart_sample(unsigned index);'
        return replace(text,anchor,anchor+'''
#define PL_BATCH 48
typedef struct {
    uint32_t ms;
    int16_t bar, rate, raw_p, board_f, disp_p, disp_f, control_f;
    uint16_t adc, pulses;
    uint8_t pump, mode, adc_stale, link;
} pl_drive_row_t;
typedef struct {
    uint32_t id, from, total;
    uint8_t n, brew, available, running;
    pl_drive_row_t rows[PL_BATCH];
} pl_drive_batch_t;
void ctrl_drive_read(pl_drive_batch_t *batch, uint32_t id, uint32_t from);''')
    assert name == 'ctrl.c'
    text = tune(text,replace)
    inc = (Path(__file__).resolve().parents[1]/'firmware/drive_trace.inc').read_text()
    def edit(a,b):
        nonlocal text
        text = replace(text,a,b)
    edit('void ctrl_init(lcdlink_t *link)\n{','''static void pl_trace_init(void);
static void pl_trace_start(bool pours);
static void pl_trace_stop(bool more);
void ctrl_init(lcdlink_t *link)
{
''')
    edit('    S.boots = ++boot_n;', '    S.boots = ++boot_n;\n    pl_trace_init();')
    edit('    if (sm_on) pl_smart_reset();', '''    if (S.act == ACT_BREW) pl_trace_stop(pour_done);
    if (sm_on) pl_smart_reset();''')
    edit('    act_start(ACT_BREW);','    act_start(ACT_BREW);\n    if (!br_pour) pl_trace_start(false);')
    edit('    br_on = true; br_flow = NK_IS_FMAX(flow)', '''    if (first) pl_trace_start(true);
    br_on = true; br_flow = NK_IS_FMAX(flow)''')
    edit('void ctrl_brewing_session_end(void) {',inc+'''
void ctrl_brewing_session_end(void) { if (pl_pours) pl_running = false;''')
    edit('static void tz_done_restart(void)\n{','static void tz_done_restart(void)\n{\n    pl_origin = pl_last = t_now;')
    edit('    act_step(dt);','    act_step(dt);\n    pl_trace_tick(false);')
    return text
