/* PC only. No board, pump, network, or persistent storage. */
#include "core/ctrl.c"
#include <assert.h>
#include <stdio.h>

static void guards(uint32_t *now, bool *offline, const char *mode)
{
    if (!strcmp(mode, "flow_age")) {
        fd.init=true; sm_drop=true; fd.last_ms=t_now; fd.out=R.flow=0;
        fd.t_pulse=t_now-900; S.flow=2;
        assert(pl_model_flow()==1);
        fd.t_pulse=t_now-1300;
        assert(pl_model_flow()==0 && S.flow==2);
        R.flow=.3f;
        assert(pl_model_flow()==2);
        R.flow=0;sm_on=false;
        assert(pl_model_flow()==2);
        return;
    }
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
        uint32_t session[3];
        assert(!pl_running && !ctrl_history_session(session));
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
    if (!strcmp(mode, "recovery")) {
        for (int trial=0; trial<7; trial++) {
            pl_smart_reset();
            sm_drop=true; SM.w_last=20; SM.goal_mask=3; SM.near_t=0;
            SM.scale_t=t_now; fd.init=true; fd.t_pulse=fd.last_ms=t_now;
            S.flow=fd.out=R.flow=1.6f;
            S.pressure=8.96f; S.pump_out=41;
            pressure_sample(1505); /* raw exceeds the cap between history frames */
            S.pump_out=pl_smart_drive(4,9);
            assert(!S.pump_out && !OF.on && pl_recover.duty==24);
            pressure_sample(1440);
            t_now+=20;
            assert(!pl_smart_drive(4,9)); /* filtered reading still above 8.9 */
            if(trial==1)t_now+=501;
            if(trial==2)fd.t_pulse=t_now-501;
            if(trial==3)SM.scale_t=t_now-251;
            if(trial==4)SM.w_last=34;
            if(trial==5)pl_smart_reset();
            float cap=trial==6?8.8f:9;
            pressure_sample(1200);
            S.pressure=7.1f;
            S.pump_out=pl_smart_drive(4,cap);
            assert(OF.on && S.pump_out<10);
            uint8_t prev=S.pump_out;
            t_now+=20;
            S.pump_out=pl_smart_drive(4,cap);
            if(!trial) {
                assert(pl_recover.duty==24 && S.pump_out==prev+2);
                fd.t_pulse=t_now-501;
                pl_smart_drive(4,cap);
                assert(!pl_recover.duty);
            }else assert(!pl_recover.duty && OF.If<10);
            S.pressure=cap; /* renewed pressure always wins */
            assert(!pl_smart_drive(4,cap) && !OF.on);
        }
        pl_smart_reset();
        assert(!pl_recover.duty && !OF.on);
        return;
    }
    if (!strcmp(mode, "fill")) {
        pressure_reset();
        SM.t0=t_now-7000; SM.scale_t=t_now;
        S.pressure=0; S.flow=fd.out=R.flow=2.6f;
        fd.init=true; fd.t_pulse=fd.last_ms=t_now;
        for (int trial=0;trial<6;trial++) {
            SM.goal_mask=trial<4?trial:3;
            SM.scale_t=t_now-(trial==4?251:0);
            fd.t_pulse=t_now-(trial==5?501:0);
            S.setpoint=3.5f;
            pl_smart_drive(S.setpoint,7);
            if(trial==3)assert(S.setpoint>3.5f && S.setpoint<=3.8f);
            else assert(S.setpoint==3.5f);
        }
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
        S.t_hw=96; S.t_gp=92; S.t_st=174; S.have_resp=S.link_ok=true;
        pl_capture_smart(0);
        assert(pl_samples[0].stage == 3 && pl_samples[0].hw==96 &&
               pl_samples[0].gp==92 && pl_samples[0].st==174);
        S.link_ok=false; *offline=true;
        pl_capture_smart(1);
        assert(!pl_samples[1].hw && !pl_samples[1].gp && !pl_samples[1].st &&
               pl_samples[1].scale10==INT16_MIN);
        *offline=false; S.link_ok=true;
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
    if (getenv("SCALE_CASE")) {
        extern void replay_frame(int,uint32_t,uint32_t);
        int issue=atoi(getenv("SCALE_CASE"));
        /* Model a delayed control loop reading BLE timestamps from millis().
           Cross the 32-bit wrap during settling. */
        *now=UINT32_MAX-8350; t_now=*now-20;
        pl_trace_start(false);
        S.scale=true; S.taring=false; S.act=ACT_BREW;
        S.weight=*grams=38; w0=0; scs_link=7;
        replay_frame(17,7,0);
        *now+=8100; t_now=*now-20;
        if (issue==PL_SC_BASE) *grams=42;
        act_stop("예측 정지");
        assert(!S.pump_out && pl_finish.stop_ms==8100 && pl_ring[0].age_ms==17);
        if (issue!=PL_SC_BASE) {
            assert(pl_finish.state==PL_SETTLING && pl_finish.stop10==380);
            for (int i=1;i<=40;i++) {
                *now+=100; t_now=*now-20;
                *offline=issue==PL_SC_MISSING || (!issue && i==2);
                replay_frame(issue==PL_SC_STALE?501:7,issue==PL_SC_LINK?8:7,issue==PL_SC_TARE?55:0);
                *grams=issue==PL_SC_INVALID?NAN:38.2f;
                pl_settle_tick();
                assert(!S.pump_out);
                if (i==1&&!issue) assert(pl_finish.state==PL_SETTLING);
            }
        }
        assert(pl_finish.scale_issue==issue && pl_finish.stop_age_ms==17);
        if (!issue) {
            assert(pl_finish.state==PL_STABLE && pl_finish.settled10==382);
            assert(pl_finish.clock_ahead_ms==13 && pl_finish.missed_reads==1);
        } else {
            assert(pl_finish.state==PL_LOST && pl_finish.settled10==INT16_MIN);
            assert(pl_finish.issue_ms==(issue==PL_SC_BASE?0:issue==PL_SC_MISSING?500:100));
        }
        return;
    }
    if (getenv("RUNOFF")) {
        int kind=atoi(getenv("RUNOFF"));
        for (int mode=1;mode<=4;mode++) {
            if (mode>1){pl_smart_origin=false;pl_trace_start(false);}
            S.act=ACT_BREW; S.phase=PH_MAIN; S.paddle_mode=mode>=3;
            S.paddle=S.paddle_mode?.75f:0; S.sp_kind=mode==3?SEG_PRESSURE:SEG_FLOW;
            S.scale=kind!=PL_NO_SCALE; S.taring=false;
            S.weight=*grams=34.5f; w0=0;
            if(mode==1){SM.state=2; SM.stop_comp=1.5f;}
            else pl_finish.comp100=150;
            for(int i=0;i<50;i++){t_now=*now+=100;pl_trace_tick(false);}
            act_stop("예측 정지");
            assert(!S.pump_out && S.act==ACT_NONE);
            for(int i=1;i<=40;i++){
                t_now=*now+=100;
                *grams=34.5f+fminf(i*.2f,1.5f);
                if(i>=(mode==4?40:22) || (kind==PL_UNSTABLE && i>=22)){
                    if(kind==PL_MOVED)*grams=-30;
                    if(kind==PL_LOST)*offline=true;
                    if(kind==PL_UNSTABLE)*grams+=.1f*(i-22);
                    if(kind==PL_INTERRUPTED)S.act=ACT_FLUSH;
                }
                pl_settle_tick();
                assert(!S.pump_out);
            }
            *offline=false;
            pl_drive_batch_t b;
            ctrl_drive_read(&b,0,0);
            uint32_t session[3];
            assert(ctrl_history_session(session) && session[0]==wand.boot &&
                   session[1]==b.id && session[2]==b.origin_ms);
            assert(b.finish.state==kind && b.finish.stop_ms==5000 && b.total==51 && b.n==48);
            assert(b.rows[0].mode==mode && b.rows[0].paddle10==(mode>=3?750:0));
            assert(b.smart==(mode==1));
            assert(b.rows[0].net10==(kind==PL_NO_SCALE?INT16_MIN:345));
            assert(b.finish.seconds==(mode==1?30:0));
            if (mode==1) {
                pl_shot_result_t archived;
                assert(ctrl_smart_result(&archived));
                assert(archived.state==kind && archived.id==b.id && archived.stop_ms==5000);
                assert(archived.seconds==30 && archived.goal10==360);
                assert(archived.major==PL_MAJOR && archived.minor==PL_MINOR);
                assert(archived.settled10==b.finish.settled10 && !strcmp(archived.reason,"예측 정지"));
            }
            if(kind==PL_STABLE){
                assert(b.finish.settled10==360 && b.finish.stop10==345 && b.finish.comp100==150);
                assert(b.finish.n==39 && b.finish.ms[38]==3900);
            }else assert(b.finish.settled10==INT16_MIN);
        }
        return;
    }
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
