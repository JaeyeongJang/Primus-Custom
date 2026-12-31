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
/* Negative when the steam valve is inactive, including preheat. */
int ctrl_steam_elapsed_s(void);
int ctrl_steam_display_s(void);
bool ctrl_dismiss_steam(void);
bool ctrl_repeat_smart(void);
int ctrl_purge_ds(void);
bool ctrl_purge_save(int ds);
bool ctrl_web_water_ready(void);
bool ctrl_web_shot_ready(void);
uint32_t ctrl_web_water_start(bool hot);
void ctrl_web_water_live(uint32_t id);
bool ctrl_web_guard(bool water,uint32_t id,bool release);
void ctrl_web_water_end(void);
typedef struct {
    uint32_t id, elapsed_ms, limit_ms;
    unsigned op, ml, target_ml;
} pl_aux_t;
void ctrl_web_aux(pl_aux_t *a);
void ctrl_web_water_aux(pl_aux_t *a);
bool ctrl_web_end_aux(const pl_aux_t *request);
bool ctrl_web_steam_ready(void);
uint32_t ctrl_web_steam(bool purge);
void ctrl_web_steam_live(uint32_t id);
void ctrl_web_steam_end(void);
#define PL_WAND_BATCH 20
typedef struct {
    uint32_t session,start,ms,drive;
    int16_t temp,target,duty10;
    uint8_t power,state,purge;
} pl_wand_row_t;
typedef struct {
    uint32_t boot,from,total;
    unsigned n,ok;
    pl_wand_row_t rows[PL_WAND_BATCH];
} pl_wand_batch_t;
void ctrl_wand_read(pl_wand_batch_t *b,uint32_t boot,uint32_t from);
bool ctrl_history_session(uint32_t session[3]);
#define PL_BATCH 48
typedef struct {
    uint32_t ms;
    int16_t bar, rate, raw_p, board_f, disp_p, disp_f, control_f;
    uint16_t adc, pulses;
    uint8_t pump, mode, adc_stale, link;
    int16_t net10, age_ms, paddle10, pulse_age_ms, target10;
    uint8_t phase, step, cap10;

} pl_drive_row_t;
/* Stable wire values shared with the web archive. */
enum { PL_NO_SCALE, PL_SETTLING, PL_STABLE, PL_UNSTABLE, PL_LOST, PL_MOVED, PL_INTERRUPTED };
/* Optional /live detail. Keep the existing finish array and on-flash ABI. */
enum { PL_SC_OK, PL_SC_MISSING, PL_SC_LINK, PL_SC_TARE, PL_SC_STALE, PL_SC_INVALID, PL_SC_BASE };
typedef struct {
    uint32_t stop_ms;
    int16_t stop10, comp100, settled10, goal10;
    uint8_t seconds, state, n, scale_issue;
    uint16_t issue_ms, missed_reads, clock_ahead_ms;
    int16_t stop_age_ms, last_age_ms, peak_age_ms;
    uint16_t ms[40];
    int16_t grams10[40];
} pl_finish_t;
typedef struct {
    pl_finish_t finish;
    uint32_t id, from, total, origin_ms, drop_ms;
    uint8_t n, brew, available, running, smart;
    pl_drive_row_t rows[PL_BATCH];
} pl_drive_batch_t;
void ctrl_drive_read(pl_drive_batch_t *batch, uint32_t id, uint32_t from);
/* Compact measurement summary. The native profile/history ABI is unchanged. */
typedef struct {
    uint32_t id, origin_ms, stop_ms, drop_ms;
    int16_t stop10, comp100, settled10, goal10;
    uint16_t major, minor;
    uint8_t seconds, state;
    char reason[90];
} pl_shot_result_t;
uint32_t ctrl_board_ms(void);
bool ctrl_smart_result(pl_shot_result_t *out);''')
    assert name == 'ctrl.c'
    text = tune(text,replace)
    inc = (Path(__file__).resolve().parents[1]/'firmware/drive_trace.inc').read_text()
    def edit(a,b):
        nonlocal text
        text = replace(text,a,b)
    inc += (Path(__file__).resolve().parents[1]/'firmware/steam_trace.inc').read_text()
    inc += (Path(__file__).resolve().parents[1]/'firmware/web_water.inc').read_text()
    # Manual tare uses the scale only. Keep the native BLE freshness and
    # pending-request checks, and reject any weight-controlled operation.
    start = text.index('    /* + the machine idle', text.index('bool mk_scale_tare(void)'))
    end = text.index('    return hal_scale_command(HAL_SCC_TARE);', start)
    assert 'if (S.act != ACT_NONE || st_run) return false;' in text[start:end]
    edit(text[start:end], '    if (S.act != ACT_NONE && S.act != ACT_FLUSH && S.act != ACT_HOTWATER) return false;\n')
    edit('static void act_stop(const char *why)\n{','static void act_stop(const char *why)\n{\n    web_water_id=0;')
    edit('    st_run = false; S.steam_left_s', '    pl_wand_stop();\n    st_run = false; S.steam_left_s')
    edit('    S.steam_left_s = STEAM_CAP_S;', '    S.steam_left_s = STEAM_CAP_S;\n    pl_wand_start();')
    steam = 'bool ctrl_steam_running(void) { return st_run; }'
    edit(steam, steam + """
int ctrl_steam_elapsed_s(void) {
    return st_run ? (int)((t_now - t_st0) / 1000u) : -1;
}""")
    # Track the arrival timestamp, not the time a queued frame was removed
    # from the link task. A pre-command frame cannot confirm a later stop.
    edit('R = rr; resp_fields();', 'R = rr; pl_board_ms=ta; resp_fields();')
    edit('        fl.rx = g_link->stats.rx_ok;', '        pl_board_ms=t_now;\n        fl.rx = g_link->stats.rx_ok;')
    edit('void ctrl_init(lcdlink_t *link)\n{','''static uint32_t web_water_id, pl_board_ms;
uint32_t ctrl_board_ms(void){return pl_board_ms;}
static bool pl_smart_origin;
bool ctrl_repeat_smart(void){return pl_smart_origin && !S.paddle_mode;}
static void pl_wand_init(void);
static void pl_wand_start(void);
static void pl_wand_stop(void);
static void pl_trace_init(void);
static void pl_trace_start(bool pours);
static void pl_trace_stop(bool more);
void ctrl_init(lcdlink_t *link)
{
''')
    edit('    br_on = true; sm_on = true;', '    pl_smart_origin=true; br_on = true; sm_on = true;')
    edit('    S.boots = ++boot_n;', '    S.boots = ++boot_n;\n    pl_smart_origin=false; web_water_id=pl_board_ms=0; pl_trace_init(); pl_wand_init();')
    edit('    if (sm_on) pl_smart_reset();', '''    if (S.act == ACT_BREW) pl_trace_stop(pour_done);
    if (sm_on) pl_smart_reset();''')
    edit('    act_start(ACT_BREW);','    act_start(ACT_BREW);\n    pl_smart_origin=false; if (!br_pour) pl_trace_start(false);')
    edit('    br_on = true; br_flow = NK_IS_FMAX(flow)', '''    if (first) pl_trace_start(true);
    br_on = true; br_flow = NK_IS_FMAX(flow)''')
    edit('void ctrl_brewing_session_end(void) {',inc+'''
void ctrl_brewing_session_end(void) { if (pl_pours) pl_running = false;''')
    edit('static void tz_done_restart(void)\n{','static void tz_done_restart(void)\n{\n    pl_origin = pl_last = t_now;')
    edit('    act_step(dt);','    act_step(dt);\n    pl_trace_tick(false);\n    pl_settle_tick(); pl_wand_tick(); web_water_tick();')
    edit('if (S.weight + corr >= tw) { wl_note', 'if (S.weight + corr >= tw) { pl_finish.comp100 = pl_fixed(corr,100); wl_note')
    edit('S.weight, clampf(S.pressure, 0, 15), fmaxf(S.flow, 0)', 'S.weight, clampf(S.pressure, 0, 15), pl_model_flow()')
    edit('act_stop(r >= 2 && r <= 6 ? why[r] : "추출 완료");',
         'act_stop(r == 7 ? "목표 시간 도달" : r >= 2 && r <= 6 ? why[r] : "추출 완료");')
    edit('    if (S.bloom) { S.pump_out = 0;', '    pl_active_cap = maxp;\n    if (S.bloom) { S.pump_out = 0;')
    return text
