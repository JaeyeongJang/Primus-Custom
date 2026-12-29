/* Fixed 10 Hz session clock, independent of the 90 s LCD shot history.
 * Capture while the LCD lock is held. Never allocate or format in a tick. */
#include "pl_channel.h"
#define PL_RING 1200u
static pl_drive_row_t *pl_ring;
static uint32_t pl_id, pl_origin, pl_count, pl_last;
static bool pl_running, pl_pours;
static pl_finish_t pl_finish;
static float pl_active_cap;
static struct {
    uint32_t t, last, link, tare;
    float base, previous;
} pl_tail;

static int16_t pl_fixed(float n, int factor)
{
    return isfinite(n) && fabsf(n)*factor < 32767 ? (int16_t)lroundf(n*factor) : INT16_MIN;
}
static int pl_age(uint32_t then)
{
    uint32_t age = t_now - then;
    return age > 32767 ? 32767 : (int)age;
}
/* Only the smart planner gets this correction. No change to pump feedback,
 * water volume accounting, manual shots, or the inlet protection. */
static float pl_model_flow(void)
{
    float q = fmaxf(S.flow,0);
    if (sm_on && sm_drop && SM.goal_mask == 3 && fd.init &&
        t_now - fd.last_ms <= 250 && R.flow == 0 && ctrl_flow_disp() == 0) {
        uint32_t age = t_now - fd.t_pulse;
        if (age >= 1200) return 0;
        if (age > 600) q *= (1200-age)/600.0f;
    }
    return q;
}
static void pl_trace_init(void)
{
    if (!pl_ring) pl_ring = hal_psram_alloc(sizeof(*pl_ring) * PL_RING);
    pl_count = 0;
    pl_finish = (pl_finish_t){ .stop10=INT16_MIN, .comp100=INT16_MIN, .settled10=INT16_MIN };
    pl_active_cap = 0;
    pl_running = false;
}
static void pl_trace_start(bool pours)
{
    /* Discard the previous display latch only. A running wand, recovery
       samples and saved sessions are independent of this new extraction. */
    ctrl_dismiss_steam();
    ++pl_id;
    if (!pl_id) ++pl_id;
    pl_origin = pl_last = t_now;
    pl_count = 0;
    pl_finish = (pl_finish_t){ .stop10=INT16_MIN, .comp100=INT16_MIN, .settled10=INT16_MIN };
    pl_active_cap = 0;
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
    sample.net10=INT16_MIN;
    sample.age_ms=sample.pulse_age_ms=-1;
    if (!pl_pours) {
        hal_scale_sample_t sc;
        if (S.scale && hal_scale_sample(&sc) && !sc.tare_pending) {
            sample.age_ms=pl_age(sc.t);
            if (sample.age_ms<=500 && !S.taring) sample.net10=pl_fixed(S.weight,10);
        }
        if (fd.init) sample.pulse_age_ms=pl_age(fd.t_pulse);
        sample.paddle10=pl_fixed(S.paddle,1000);
        sample.phase=S.phase;
        if (on && sample.mode==2 && S.phase==PH_MAIN && g_profiles[g_prefs.profile].type==PROF_AUTO &&
            mk_step>=0 && mk_step<g_profiles[g_prefs.profile].nseg) sample.step=mk_step+1;
        sample.cap10=(uint8_t)lroundf(clampf(sm_on ? SM.cap : pl_active_cap,0,12)*10);
        if (sm_on) {
            sample.control_f=pl_units(pl_model_flow());
            pl_finish.seconds=(SM.goal_mask&1)?(uint8_t)SM.T:0;
            sample.target10=(SM.goal_mask&2)?pl_fixed(SM.W,10):0;
        } else sample.target10=pl_fixed(ctrl_shot_dose(),10);
        pl_finish.goal10=sample.target10;
    }
    pl_ring[pl_count++ % PL_RING] = sample;
}
static void pl_trace_stop(bool more)
{
    pl_trace_tick(true);
    if (!more) pl_running = false;
    if (pl_pours || !pl_count || !pl_ring || tz_on) return;
    pl_finish.stop_ms=t_now-pl_origin;
    if (sm_on && SM.state==2) pl_finish.comp100=pl_fixed(SM.stop_comp,100);
    if (!S.scale || S.taring || !isfinite(S.weight)) return;
    hal_scale_sample_t sc;
    if (!hal_scale_sample(&sc) || pl_age(sc.t)>500 || sc.tare_pending ||
        sc.link!=scs_link || !isfinite(sc.g) || fabsf(sc.g-w0-S.weight)>1.5f) {
        pl_finish.state=PL_LOST;
        return;
    }
    pl_finish.stop10=pl_fixed(S.weight,10);
    pl_finish.state=PL_SETTLING;
    pl_tail.t=t_now; pl_tail.last=sc.t; pl_tail.link=sc.link; pl_tail.tare=sc.tare_t;
    pl_tail.previous=S.weight; pl_tail.base=w0;
}
/* Passive only. Never delay a stop, command the scale, update learning,
 * or keep the actuation loop open while waiting for runoff. */
static void pl_settle_tick(void)
{
    pl_finish_t *f=&pl_finish;
    if (f->state!=PL_SETTLING) return;
    if (S.act!=ACT_NONE) { f->state=PL_INTERRUPTED; return; }
    uint32_t age=t_now-pl_tail.t;
    if (age<4000 && (age<100 || (f->n && age-f->ms[f->n-1]<100))) return;
    hal_scale_sample_t sc;
    if (!hal_scale_sample(&sc) || sc.link!=pl_tail.link || pl_age(sc.t)>500 ||
        sc.tare_pending || sc.tare_t!=pl_tail.tare || !isfinite(sc.g)) {
        f->state=PL_LOST; return;
    }
    float grams=sc.g-pl_tail.base;
    if (grams<pl_tail.previous-.8f || grams<f->stop10*.1f-.8f ||
        grams>pl_tail.previous+2+.012f*(sc.t-pl_tail.last) || grams>f->stop10*.1f+12) {
        f->state=PL_MOVED; return;
    }
    if (age>=4000) {
        f->state=PL_UNSTABLE;
        int i=0;
        while (i<f->n && f->ms[i]<3000) i++;
        if (f->n-i<4 || f->ms[f->n-1]<3750 || f->ms[f->n-1]-f->ms[i]<600) return;
        int lo=pl_fixed(grams,10),hi=lo;
        for (;i<f->n;i++) {
            if (f->grams10[i]<lo) lo=f->grams10[i];
            if (f->grams10[i]>hi) hi=f->grams10[i];
        }
        if (hi-lo<=2) { f->settled10=pl_fixed(grams,10); f->state=PL_STABLE; }
        return;
    }
    if (sc.t==pl_tail.last) return;
    uint32_t ms=sc.t-pl_tail.t;
    if (ms>age || ms<100 || (f->n && ms<f->ms[f->n-1]+100)) return;
    pl_tail.previous=grams; pl_tail.last=sc.t;
    if (f->n<40) {
        f->ms[f->n]=ms; f->grams10[f->n++]=pl_fixed(grams,10);
    }
}
void ctrl_drive_read(pl_drive_batch_t *b, uint32_t id, uint32_t from)
{
    b->finish=pl_finish;
    b->id = pl_id;
    b->origin_ms = pl_origin;
    b->smart = pl_smart_origin && !pl_pours;
    b->drop_ms = b->smart && sm_drop ? (uint32_t)lroundf(sm_t_drop*1000.f) : 0;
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

/* Read-only copy for a deferred history save, under the usual LCD lock. */
bool ctrl_smart_result(pl_shot_result_t *out)
{
    if (!pl_id || pl_pours || pl_running || !ctrl_repeat_smart() || !pl_finish.stop_ms) return false;
    *out=(pl_shot_result_t){
        .id=pl_id, .origin_ms=pl_origin, .stop_ms=pl_finish.stop_ms,
        .drop_ms=sm_drop?(uint32_t)lroundf(sm_t_drop*1000.f):0,
        .seconds=pl_finish.seconds, .goal10=pl_finish.goal10,
        .stop10=pl_finish.stop10, .comp100=pl_finish.comp100,
        .state=pl_finish.state, .settled10=pl_finish.settled10,
        .major=PL_MAJOR, .minor=PL_MINOR
    };
    if (S.stop_reason && strlen(S.stop_reason)<sizeof out->reason)
        strcpy(out->reason,S.stop_reason);
    return true;
}
