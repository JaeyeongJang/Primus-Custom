/* PC fixture. Exercise the same start, timer and auto-stop as the device. */
#include "core/ctrl.c"
#include <assert.h>

/* Advance the simulated board independently of the web command. */
void verify_web_timeout(void){pl_wand_tick();assert(!ctrl_steam_running());}

void web_pipe_frame(uint32_t now)
{
    pl_board_ms=now;
    if(S.act==ACT_NONE) S.pump_out=0;
}

void web_pipe_ready(uint32_t now)
{
    t_now=now;
    S.state=MS_READY;
    S.allow_heat=S.allow_hydraulics=true;
    S.t_st=175;hw_reached=st_reached=have_r=true;
    mkf.phase=2;mk_steam_rdy=1;
    R.level=3000;pad_cmd=0;
    g_prefs.flush_s=4;
    g_prefs.hot_water_ml=150;
    g_prefs.tare_start=false;
}

void steam_test_tick(uint32_t now, bool toggle)
{
    static bool started;
    t_now=now;
    if(!started){
        assert(ctrl_steam_elapsed_s()==-1);
        S.t_st=175; hw_reached=st_reached=have_r=true;
        mkf.phase=2; mk_steam_rdy=1;
        ctrl_steam_toggle();
        assert(ctrl_steam_elapsed_s()==0);
        t_st0-=9000;
        started=true;
    }
    if(toggle) ctrl_steam_toggle();
    steam_step();pl_wand_tick();
}

static void test_web_timer(void){
    S.allow_heat=S.allow_hydraulics=true;
    R.level=3000;pad_cmd=0; /* Ready tank and closed paddle for the subsequent profile-start test. */
    S.t_st=175;
    float prev=g_prefs.flush_s;
    g_prefs.flush_s=4;
    assert(ctrl_web_water_start(false));
    pl_aux_t dose;
    t_now=t_act+2000;ctrl_web_aux(&dose);
    assert(dose.op==32&&dose.id&&dose.elapsed_ms==2000&&dose.limit_ms==4000);
    t_now=t_act+3999;act_step(.01f);assert(S.act==ACT_FLUSH);
    t_now++;act_step(.01f);assert(S.act==ACT_NONE&&!web_water_id);
    assert(!ctrl_web_end_aux(&dose));
    g_prefs.flush_s=prev;
    int prev_ml=g_prefs.hot_water_ml;
    g_prefs.hot_water_ml=150;
    assert(ctrl_web_water_start(true));
    assert(!ctrl_web_end_aux(&dose)&&S.act==ACT_HOTWATER);
    act_pul=118;act_step(.01f);ctrl_web_aux(&dose);
    assert(dose.op==64&&dose.id&&dose.ml==60&&dose.target_ml==150);
    act_pul=292;act_step(.01f);assert(S.act==ACT_HOTWATER);
    act_pul=293;act_step(.01f);assert(S.act==ACT_NONE&&!web_water_id);
    g_prefs.hot_water_ml=0;
    uint32_t token=ctrl_web_water_start(true);assert(token);
    assert(!ctrl_web_end_aux(&dose)&&S.act==ACT_HOTWATER);
    ctrl_web_aux(&dose);
    assert(dose.id==token&&dose.op==64&&!dose.ml&&!dose.target_ml);
    water_refresh-=4999;assert(ctrl_web_guard(true,token,false));web_water_tick();
    assert(S.act==ACT_HOTWATER);
    water_refresh-=5000;assert(!ctrl_web_guard(true,token,false));web_water_tick();
    assert(S.act==ACT_NONE);
    ctrl_hotwater_toggle();web_water_tick();assert(S.act==ACT_HOTWATER);
    ctrl_hotwater_toggle();g_prefs.hot_water_ml=prev_ml;
    puts("PASS flush timer, hot water pulse target, remote timeout and independent LCD controls");
    assert(!ctrl_purge_save(4)&&!ctrl_purge_save(31));
    for(int ds=5;ds<=30;ds++){
        assert(ctrl_purge_save(ds));
        pl_wand_init();
        assert(ctrl_purge_ds()==ds);
        wand.display=18;
        uint32_t id=ctrl_web_steam(true);
        assert(id&&st_run&&!ctrl_web_steam(false));
        assert(wand.ring[0].purge);
        wand.remote_at-=ds*100-1;
        ctrl_web_aux(&dose);
        assert(dose.op==8&&dose.id==id&&dose.limit_ms==ds*100&&dose.elapsed_ms+1==dose.limit_ms);
        pl_wand_tick();assert(st_run);
        wand.remote_at--;
        pl_wand_tick();assert(!st_run&&wand.display==18);
    }
    assert(ctrl_purge_save(15));
    uint32_t id=ctrl_web_steam(false);
    assert(id&&st_run);
    assert(!ctrl_web_end_aux(&dose)&&st_run);
    wand.refresh-=4999;assert(ctrl_web_guard(false,id,false));
    pl_wand_tick();assert(st_run);
    wand.refresh-=5000;assert(!ctrl_web_guard(false,id,false));
    pl_wand_tick();assert(!st_run);
    S.allow_heat=false;assert(!ctrl_web_steam(true));
    S.allow_heat=true;
    ctrl_steam_toggle();assert(st_run);
    assert(!ctrl_web_guard(false,id,true));
    wand.refresh-=5000;pl_wand_tick();assert(st_run);
    ctrl_web_steam_end();ctrl_web_steam_end();assert(!st_run);
    S.act=ACT_BREW;
    assert(ctrl_web_steam(true));
    ctrl_web_aux(&dose);
    assert(dose.op==8&&ctrl_web_end_aux(&dose)&&!st_run&&S.act==ACT_BREW);
    S.act=ACT_NONE;
    puts("PASS timed steam 0.5 to 3.0 s, persisted duration, prior timer and remote session timeout");
}

void steam_trace_test(void){
    test_web_timer();
    pl_wand_init(); S.t_st=175; S.duty_st=45;
    ctrl_steam_toggle();assert(ctrl_steam_running()&&!ctrl_dismiss_steam());
    t_now+=250;pl_trace_start(false);assert(ctrl_steam_running()&&ctrl_steam_display_s()==0);pl_wand_tick();
    t_now+=250;S.t_st=165;pl_wand_tick();
    t_now+=250;ctrl_steam_toggle();assert(wand.recovering);
    assert(ctrl_steam_display_s()==0);
    pl_trace_start(false);assert(ctrl_steam_display_s()==-1&&wand.recovering);
    uint32_t prior=pl_id-1;
    t_now+=250;S.t_st=170;pl_wand_tick();
    t_now+=250;S.t_st=175;pl_wand_tick();
    pl_wand_batch_t b;
    ctrl_wand_read(&b,0,0);
    assert(b.n==6&&b.rows[0].ms==0&&b.rows[0].drive==0);
    assert(b.rows[1].drive==prior&&b.rows[1].duty10==450);
    assert(b.rows[3].state==WS_RECOVER&&b.rows[3].ms==750);
    assert(b.rows[5].state==WS_READY&&b.rows[5].ms==1250);
    ctrl_wand_read(&b,b.boot,b.total);assert(!b.n);
    ctrl_steam_toggle();S.t_st=166;ctrl_steam_toggle();
    t_now+=60000;pl_wand_tick();assert(!wand.recovering);
    ctrl_wand_read(&b,b.boot,6);assert(b.n==3&&b.rows[2].state==WS_TIMEOUT);
    for(int j=0;j<PL_WAND_CAP;j++)pl_wand_sample(WS_RUN);
    ctrl_wand_read(&b,0,0);assert(b.from==9&&b.n==PL_WAND_BATCH);
}

void check_smart_mode(uint32_t now, int mask){
    t_now=now;
    if(mask>=0){
        assert(sm_on&&S.act==ACT_BREW&&ctrl_repeat_smart());
        assert(SM.goal_mask==mask&&sm_s==27&&br_g==35.5f);
    }
}
