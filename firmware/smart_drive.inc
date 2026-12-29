/* Smart uses the espresso flow loop, including its low-pressure fill path.
 * Both PID state and fill correction must start clean even on a quick restart. */
enum { PL_BEFORE_DROP = 1, PL_AFTER_DROP, PL_AT_CAP, PL_LOW_FLOW };
static uint8_t pl_drive_stage;
static void pl_smart_reset(void)
{
    memset(&LF, 0, sizeof LF);
    of_reset();
    pl_drive_stage = 0;
}

static uint8_t pl_smart_drive(float flow, float cap)
{
    float raw = pressure_bar_raw();
    if (!pump_guard() || !isfinite(raw) || !isfinite(S.pressure) ||
        !isfinite(S.flow) || !isfinite(ctrl_flow_disp()) ||
        !(flow > 0 && flow <= 6) || !(cap >= 1 && cap <= 9)) {
        ML.fail = true;
        return 0;
    }
    /* The fill path below 1 bar has no pressure PID. Guard both paths on
     * every tick. Drop accumulated error when limited and use the pressure
     * PID's 0.1 bar dead band before resuming. */
    float pressure = fmaxf(raw, S.pressure);
    if (pressure >= 12) {
        ML.fail = true;
        return 0;
    }
    if (pressure >= cap || (pl_drive_stage == PL_AT_CAP && pressure > cap - 0.1f)) {
        pl_smart_reset();
        pl_drive_stage = PL_AT_CAP;
        return 0;
    }
    pl_drive_stage = sm_drop ? PL_AFTER_DROP : PL_BEFORE_DROP;
    uint8_t out = flow_drive(flow, cap);
    /* Once pumping, do not integrate a missing flow signal into a larger
     * command in the inlet watcher's low-pressure zone. The watcher still
     * sees the actual pulses and decides when to stop. Allow reductions. */
    if (pressure < 2 && S.pump_out >= 5 && S.flow < 0.15f &&
        ctrl_flow_disp() < 0.15f && out >= S.pump_out) {
        pl_smart_reset();
        pl_drive_stage = PL_LOW_FLOW;
        return S.pump_out;
    }
    return out;
}

/* Keep the same indices and lifetime as hist_sp, including the tail fetched
 * after act_stop. The scale flag distinguishes real zero from disconnection. */
static uint8_t pl_scale_valid[(CTRL_HIST+7)/8];
const uint8_t *ctrl_scale_samples(void) { return pl_scale_valid; }
static pl_smart_sample_t pl_samples[CTRL_HIST];
pl_smart_sample_t ctrl_smart_sample(unsigned index)
{
    return index < S.hist_n ? pl_samples[index] : (pl_smart_sample_t){0};
}
static void pl_capture_smart(unsigned index)
{
    const uint8_t mask=(uint8_t)(1u<<(index%8));
    if(S.scale && !S.taring && isfinite(S.weight)) pl_scale_valid[index/8]|=mask;
    else pl_scale_valid[index/8]&=(uint8_t)~mask;
    /* Keep raw BLE mass separate from the shot's net mass. Sample the
       three whole-degree board bytes on the same clock as hist_p. */
    pl_smart_sample_t sample = { .scale10=INT16_MIN };
    if (S.have_resp && S.link_ok) {
        if (!(S.err&E_NTC_HW) && S.t_hw>0 && S.t_hw<=255) sample.hw=(uint8_t)S.t_hw;
        if (!(S.err&E_NTC_GP) && S.t_gp>0 && S.t_gp<=255) sample.gp=(uint8_t)S.t_gp;
        if (!(S.err&E_NTC_ST) && S.t_st>0 && S.t_st<=255) sample.st=(uint8_t)S.t_st;
    }
    hal_scale_sample_t sc;
    if (!S.taring && hal_scale_sample(&sc) && !sc.tare_pending && hal_millis()-sc.t<=500u)
        sample.scale10=pl_fixed(sc.g,10);
    if (sm_on && !tz_on) {
        sample.pump = S.pump_out;
        sample.cap10 = (uint8_t)(SM.cap * 10 + 0.5f);
        sample.stage = pl_drive_stage;
    }
    pl_samples[index] = sample;
}
