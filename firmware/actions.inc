/* Called under the LCD lock after the local PIN, origin and command checks.
 * Profile selection and tare never change screen mode. */
const char *pl_local_action(const char *cmd, int slot, const char **why)
{
    if (!pl_action_writable(why,!strcmp(cmd,"tare") && slot==0) || !pl_ready_to_select(why)) return "locked";
    /* This sets the same start preference as the LCD. The controller alone
     * can tare at pump start. No BLE command or shot is triggered here. */
    if (!strcmp(cmd,"atare") && (slot==0 || slot==1)) {
        if (g_prefs.tare_start != (slot!=0)) {
            g_prefs.tare_start = slot!=0;
            prefs_save();
            pl_local_activity();
        }
        return NULL;
    }
    if (!strcmp(cmd,"tare") && slot==0) {
        static uint32_t last_tare;
        uint32_t now=hal_millis();
        if (last_tare && now-last_tare<3000u) {
            *why="영점 요청 후 3초간 기다려 주세요.";
            return "wait";
        }
        float g;
        if (g_prefs.scale_off || !mk_scale_weight(&g) || !isfinite(g) ||
            mk_scale_taring() || !mk_scale_tare()) {
            *why = "저울 연결과 실시간 무게 수신 상태를 확인하세요.";
            return "scale";
        }
        last_tare=now;
        return NULL; /* BLE request accepted. The next weight is read separately. */
    }
    if (!strcmp(cmd,"pick") && pl_has_profile(slot)) {
        prof_choose(slot);
        page_values(M_HOME);
    } else if (!strcmp(cmd,"preset") && slot>=0 && slot<3) {
        pl_choose_brew(slot);
    } else return "bad";
    pl_local_activity();
    return NULL;
}

/* /live advertises available actions. Recheck everything on the LCD task.
 * 1 = selected espresso profile, 2 = stop all, 4 = steam, 8 = timed steam,
 * 16 = steam stop only, 32 = flush, 64 = hot water,
 * 128/256 = boiler/steam on, 512/1024 = boiler/steam off, 2048 = extraction stop only. */
unsigned pl_operations(void){
    const ctrl_status_t *s=ctrl_status();
    bool shot=s->act==ACT_BREW&&bw_st!=1;
    bool water=s->act==ACT_FLUSH||s->act==ACT_HOTWATER;
    unsigned mask=((shot||bw_st==1)?(2|2048):water?2:0)|(ctrl_steam_running()?18:0);
    if(pl_screen_reason()||hal_touch_count()||ui_naoken_web_sleep()||
       !s->have_resp||!s->link_ok||s->err||(s->state!=MS_READY&&s->state!=MS_PREHEAT)||
       !s->allow_heat||!s->allow_hydraulics||bw_st==1||ctrl_auto_zero_wait())return mask;
    bool home=cur==M_HOME&&s->act==ACT_NONE&&ctrl_paddle_at_zero();
    if(home&&!ctrl_steam_running()){
        if(!g_prefs.heat_on)mask|=128;
        else{
            mask|=512;
            if(g_prefs.steam_on)mask|=1024;
            else if(g_prefs.steam_power)mask|=256;
        }
    }
    if(s->state!=MS_READY||!g_prefs.heat_on)return mask;
    bool result=cur==M_BREW&&s->act==ACT_NONE&&ctrl_paddle_at_zero();
    if(home&&ctrl_web_water_ready())mask|=32|64;
    /* A profile may finish before the wand. Never replace a smart repeat
       with an unexpected profile or bypass the LCD confirmation. */
    bool repeat=result&&ctrl_steam_running()&&!ctrl_repeat_smart();
    if((home||repeat)&&ctrl_web_shot_ready())mask|=1;
    if((home||(cur==M_HOME&&water)||result||(cur==M_BREW&&shot))&&ctrl_web_steam_ready())mask|=12;
    return mask;
}
bool pl_operate(unsigned op,uint32_t *session){
    if(op==2||op==16||op==2048){
        if(op!=2048)ctrl_web_steam_end();
        if(op==2)ctrl_web_water_end();
        if(op!=16){
            if(bw_st==1)bw_stop_now();
            else if(ctrl_status()->act==ACT_BREW)ctrl_brew_stop("웹 정지");
        }
        return true;
    }
    if(!(pl_operations()&op))return false;
    if(op==128||op==256||op==512||op==1024){
        /* Explicit desired state: a late OFF can never turn a heater on. */
        bool boiler=op==128||op==512,on=op==128||op==256;
        if((boiler?g_prefs.heat_on:g_prefs.steam_on)==on)return false;
        pl_local_activity();
        if(boiler)heat_toggle();else steam_toggle();
        return (boiler?g_prefs.heat_on:g_prefs.steam_on)==on;
    }
    if(op==1){
        if(ctrl_key_masked())return false;
        if(cur==M_BREW)ev_b_again(NULL);else ev_h_play(NULL);
        return ctrl_status()->act==ACT_BREW;
    }
    if(op==32||op==64){
        *session=ctrl_web_water_start(op==64);
        return *session!=0;
    }
    if(op!=4&&op!=8)return false;
    *session=ctrl_web_steam(op==8);
    return *session!=0;
}
