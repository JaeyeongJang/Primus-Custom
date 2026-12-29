/* PC only. No board, pump, network, or persistent storage. */
#include "core/ctrl.c"
#include <assert.h>
#include <stdio.h>

static void guards(uint32_t *now, bool *offline, const char *mode)
{
    if (!strcmp(mode, "trace")) {
        pl_drive_batch_t batch;
        ctrl_brew_stop(NULL);
        pl_trace_start(true);
        br_on=true; S.act=ACT_BREW; S.sp_kind=SEG_FLOW; S.setpoint=4; S.pump_out=8;
        R.flow=4.25f; R.flow_cnt=71; S.pressure=.4f; fd.out=3.8f;
        pressure_sample(800);
        for (int i=0; i<1250; i++) {
            t_now+=100;
            pl_trace_tick(false);
        }
        ctrl_drive_read(&batch,0,0);
        assert(batch.available && batch.brew && batch.from==50 && batch.total==1250 && batch.n==PL_BATCH);
        pl_drive_row_t a=batch.rows[0];
        assert(a.ms==5100 && a.mode==5 && a.pump==8 && a.adc==800 && a.pulses==71);
        assert(a.rate==4000 && a.bar==-1 && a.board_f==4250 && a.disp_f==3800);
        act_stop("주입 완료");
        t_now+=100;
        pl_trace_tick(false);
        ctrl_drive_read(&batch,pl_id,1250);
        assert(batch.n==2 && batch.rows[0].pump==0 && batch.rows[1].mode==0);
        ctrl_brewing_session_end();
        assert(!pl_running);
        pl_trace_start(false);
        S.act=ACT_BREW; sm_on=false;
        for(int k=0;k<3;k++){
            S.paddle_mode=k>0; S.sp_kind=k==2 ? SEG_FLOW : SEG_PRESSURE;
            t_now+=100; pl_trace_tick(false);
        }
        ctrl_drive_read(&batch,batch.id,batch.total);
        assert(batch.from==0 && batch.n==3 && batch.rows[0].mode==2 &&
               batch.rows[1].mode==3 && batch.rows[2].mode==4);
        return;
    }
    if (!strcmp(mode, "cap")) {
        S.pressure = 1.4f;
        assert(pl_smart_drive(3, 3) > 0);
        S.pressure = 3;
        assert(!pl_smart_drive(3, 3) && pl_drive_stage == PL_AT_CAP && !OF.on);
        S.pressure = 2.95f;
        assert(!pl_smart_drive(3, 3));
        S.pressure = 2.8f;
        assert(pl_smart_drive(3, 3) > 0 && pl_drive_stage != PL_AT_CAP);
        pressure_sample(850); /* raw > 3 while filtered is still below the limit */
        assert(pressure_bar_raw() > 3 && !pl_smart_drive(3, 3));
        pressure_reset();
        S.pressure = 9;
        assert(!pl_smart_drive(6, 9) && !ML.fail);
        pl_capture_smart(0);
        assert(pl_samples[0].stage == 3);
        ctrl_brew_stop(NULL);
        assert(!LF.tl && !OF.on && pl_drive_stage != PL_AT_CAP && !S.pump_out);
        return;
    }
    const char *reason = "보호 정지";
    if (!strcmp(mode, "loss")) { *offline = true; reason = "저울 연결 끊김"; }
    else if (!strcmp(mode, "stale")) p_stale_n = P_STALE_MAX;
    else if (!strcmp(mode, "over")) S.pressure = 12;
    else if (!strcmp(mode, "invalid")) S.flow = NAN;
    else if (!strcmp(mode, "inlet")) reason = "물 부족";
    else if (!strcmp(mode, "paddle")) { pad_cmd = .5f; reason = "패들 조작으로 중단"; }
    else assert(0);
    for (int i=0; i<55 && S.act==ACT_BREW; ++i) {
        t_now = *now += 100;
        act_step(.1f);
        if (strcmp(mode,"inlet")) break;
    }
    assert(S.act == ACT_NONE && !S.pump_out && !strcmp(S.stop_reason,reason));
}

void smart_replay(uint32_t *now, float *grams, bool *offline)
{
    have_r = true; R.level = 3000; R.err = 0; mkf.phase = 2;
    pressure_reset();
    pad_cmd = 0; S.pressure = S.flow = fd.out = *grams = 0;
    g_prefs.tare_start = false; /* recording begins after the tare */
    t_now = *now;
    assert(ctrl_smart_start(36,30) && sm_on && !tz_on);
    if (getenv("GUARD")) {
        guards(now, offline, getenv("GUARD"));
        return;
    }

    /* Use the recorded pressure for the filtered input. Raw pressure, flow
     * pulse count, BLE timestamps and learned brewing k are not in this file.
     * Test inlet protection separately rather than inventing pulses. */
    float t,p,q,w,target;
    bool fixed = getenv("FIXED") != NULL;
    while (scanf("%f%f%f%f%f",&t,&p,&q,&w,&target)==5) {
        assert(S.hist_n < CTRL_HIST);
        t_now = *now += 100;
        S.pressure = p; S.flow = fd.out = q; *grams = w;
        if (fixed) {
            /* Drive-only comparison with recorded targets and modelled cap. */
            assert(mk_smart_step(&SM,t_now,t_now,w,p,q)==1);
            sm_drop = SM.w_step >= 0.3f;
            S.setpoint = target;
            S.pump_out = pl_smart_drive(target,SM.cap);
        } else {
            brew_step(.1f);
            assert(sm_on && S.act==ACT_BREW && !ML.fail);
            assert(!BD.on); /* the new path never touches brewing state */
        }
        pl_trace_tick(false);
        unsigned i = S.hist_n;
        pl_capture_smart(i);
        S.hist_p[i]=p; S.hist_w[i]=w; S.hist_sp[i]=S.setpoint; S.hist_spk[i]=SEG_FLOW;
        S.hist_n++;
        pl_smart_sample_t sample = ctrl_smart_sample(i);
        assert(sample.pump == S.pump_out && sample.pump<=100 && sample.stage);
        unsigned old = fixed ? br_drive(target) : 0;
        printf("ROW %.1f %.3f %.3f %u %u %u\n", t,S.setpoint,SM.cap,old,S.pump_out,sample.stage);
    }
    assert(S.hist_n && feof(stdin));
    ctrl_brew_stop(NULL);
    assert(!S.pump_out && !LF.tl && !OF.on && !strcmp(S.stop_reason,"화면 정지"));
    assert(ctrl_smart_sample(S.hist_n-1).stage && !ctrl_smart_sample(S.hist_n).stage);
}
