/* Fixed 10 Hz session clock, independent of the 90 s LCD shot history.
 * Capture while the LCD lock is held. Never allocate or format in a tick. */
#define PL_RING 1200u
static pl_drive_row_t *pl_ring;
static uint32_t pl_id, pl_origin, pl_count, pl_last;
static bool pl_running, pl_pours;
static void pl_trace_init(void)
{
    if (!pl_ring) pl_ring = hal_psram_alloc(sizeof(*pl_ring) * PL_RING);
    pl_count = 0;
    pl_running = false;
}
static void pl_trace_start(bool pours)
{
    ++pl_id;
    if (!pl_id) ++pl_id;
    pl_origin = pl_last = t_now;
    pl_count = 0;
    pl_pours = pours;
    pl_running = true;
}
static int16_t pl_units(float v)
{
    return isfinite(v) && v >= 0 && v < 32.767f ? (int16_t)(v * 1000 + .5f) : -1;
}
static void pl_trace_tick(bool stop)
{
    if (!pl_running || !pl_ring || tz_on) return;
    if (!stop && t_now - pl_last < 100) return;
    pl_last = t_now;
    bool on = !stop && S.act == ACT_BREW;
    pl_drive_row_t sample = {
        .ms = t_now - pl_origin, .pump = on ? S.pump_out : 0,
        .mode = !on ? 0 : pl_pours ? 5 : sm_on ? 1 : !S.paddle_mode ? 2 :
                S.sp_kind == SEG_FLOW ? 4 : 3,
        .bar = on && S.sp_kind == SEG_PRESSURE ? pl_units(S.setpoint) : -1,
        .rate = on && S.sp_kind == SEG_FLOW ? pl_units(S.setpoint) : -1,
        .adc = pressure_last_adc(), .pulses = R.flow_cnt,
        .raw_p = pl_units(pressure_bar_raw()), .board_f = pl_units(R.flow),
        .disp_p = pl_units(S.pressure), .disp_f = pl_units(ctrl_flow_disp()),
        .control_f = pl_units(S.flow), .adc_stale = p_stale_n > 0 || pressure_bad_reads(),
        .link = S.link_ok
    };
    pl_ring[pl_count++ % PL_RING] = sample;
}
static void pl_trace_stop(bool more)
{
    pl_trace_tick(true);
    if (!more) pl_running = false;
}
void ctrl_drive_read(pl_drive_batch_t *b, uint32_t id, uint32_t from)
{
    b->id = pl_id;
    b->total = pl_count;
    b->brew = pl_pours;
    b->available = pl_ring != NULL;
    b->running = pl_running;
    if (id != pl_id || from > pl_count) from = 0;
    if (pl_count - from > PL_RING) from = pl_count - PL_RING;
    b->from = from;
    b->n = 0;
    while (from < pl_count && b->n < PL_BATCH)
        b->rows[b->n++] = pl_ring[from++ % PL_RING];
}
