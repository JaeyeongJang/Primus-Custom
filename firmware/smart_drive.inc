/* Smart uses the espresso flow loop, including its low-pressure fill path.
 * Both PID state and fill correction must start clean even on a quick restart. */
enum { PL_BEFORE_DROP = 1, PL_AFTER_DROP, PL_AT_CAP, PL_LOW_FLOW };
static uint8_t pl_drive_stage;
/* One-shot, short lived recovery hint. Never retain PID error across a cut. */
static struct { uint32_t at; float duty, cap; } pl_recover;
static void pl_smart_reset(void)
{
    memset(&LF, 0, sizeof LF);
    of_reset();
    pl_drive_stage = 0;
    memset(&pl_recover, 0, sizeof pl_recover);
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
    bool paired = SM.goal_mask == 3;
    bool fresh = paired && !p_stale_n && t_now-(uint32_t)SM.scale_t <= 250 &&
                 fd.init && t_now-fd.last_ms <= 120 && t_now-fd.t_pulse <= 500 &&
                 isfinite(R.flow) && R.flow > 0 && S.flow > 0.3f && ctrl_flow_disp() > 0.3f;
    float left = SM.W - SM.w_last;
    bool delivery = sm_drop && paired && cap >= 8 && left > 3 && SM.near_t == 0;
    if (!delivery || !fresh || cap < pl_recover.cap || t_now-pl_recover.at > 500)
        pl_recover.duty = 0;
    if (pressure >= cap || (pl_drive_stage == PL_AT_CAP && pressure > cap - 0.1f)) {
        if (pl_drive_stage != PL_AT_CAP) {
            pl_smart_reset();
            if (delivery && fresh && flow > ctrl_flow_disp() && S.pump_out) {
                pl_recover.at = t_now;
                pl_recover.cap = cap;
                pl_recover.duty = fminf(24, 0.6f * S.pump_out);
            }
        }
        pl_drive_stage = PL_AT_CAP;
        return 0;
    }
    pl_drive_stage = sm_drop ? PL_AFTER_DROP : PL_BEFORE_DROP;
    float work_cap = cap;
    if (paired) {
        uint32_t age_ms = t_now - (uint32_t)SM.t0;
        float elapsed = age_ms * .001f;
        /* During fill, assist only a verified, slowing inlet. Never increase
         * output on a missing pulse, a dry inlet or a stale scale. */
        if (fresh && !sm_drop && pressure < 1 && elapsed > 3 && elapsed < 12 &&
            ctrl_flow_disp() > 1.5f && ctrl_flow_disp() < flow && flow >= 3) {
            flow += fminf(.30f, .5f * (flow - ctrl_flow_disp()));
        }
        if (delivery && fresh && pressure < cap-1.5f && SM.rate_mid > 0 &&
            SM.T > elapsed+3 && SM.pred_end > SM.T+1.5f && age_ms >= (uint32_t)SM.drop_t+500) {
            float deficit = left / (SM.T-elapsed) - SM.rate_mid;
            flow += clampf(.5f * deficit, 0, .30f);
        }
        /* The hard cutoff above always uses the unmodified planner cap.
         * Start easing off early, with extra headroom on a rising edge. */
        if (sm_drop && cap > 7) {
            float blend = fminf(1, cap - 7);
            work_cap -= blend * (.27f + clampf(raw - S.pressure, 0, .30f));
            float room = fmaxf(0, work_cap - pressure);
            float available = fmaxf(S.flow, ctrl_flow_disp());
            float feasible = available + .55f + 1.4f * room;
            flow -= blend * fmaxf(flow - feasible, 0);
        }
        S.setpoint = flow = fminf(6, flow);
    }
    /* A short cut can leave both PI loops starting at 1% even as the
     * pressure collapses. With fresh feedback, bring their held outputs
     * and integrators up together. Limit the hint to two points per tick
     * and let the normal PI and cutoffs take precedence on every tick. */
    if (pl_recover.duty > 0) {
        if (flow <= ctrl_flow_disp() || raw < 5 || raw > S.pressure+.1f)
            pl_recover.duty = 0;
        else if (OF.on && pressure < work_cap-.25f && raw < S.pressure-.15f) {
            float seed = fminf(pl_recover.duty, 12 * (work_cap-raw));
            seed = fminf(seed, S.pump_out + 2);
            OF.If = fmaxf(OF.If, seed);
            OF.Ip = fmaxf(OF.Ip, seed);
            OF.uf = fmaxf(OF.uf, seed);
            OF.up = fmaxf(OF.up, seed);
            if (seed >= pl_recover.duty) pl_recover.duty = 0;
        }
    }
    uint8_t out = flow_drive(flow, work_cap);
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
