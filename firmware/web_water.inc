/* Read-only eligibility. can_start() also clears alarms, so never poll it. */
bool ctrl_web_water_ready(void){
    return S.act==ACT_NONE && S.state==MS_READY && !S.err && S.have_resp &&
        S.allow_heat && S.allow_hydraulics && g_prefs.heat_on &&
        ctrl_paddle_at_zero() && mk_cold_ok();
}
bool ctrl_web_shot_ready(void){
    float weight;
    return ctrl_web_water_ready() &&
        (!key_mask_t || t_now-key_mask_t>=KEY_MASK_MS) &&
        (!mk_need_scale(&g_profiles[g_prefs.profile]) || mk_scale_weight(&weight));
}
static uint32_t water_refresh;
uint32_t ctrl_web_water_start(bool hot){
    if(!ctrl_web_water_ready())return 0;
    if(hot)ctrl_hotwater_toggle();else ctrl_flush_toggle();
    if(S.act!=(hot?ACT_HOTWATER:ACT_FLUSH))return 0;
    water_refresh=hal_millis();
    web_water_id=hal_random_u32()|1u;
    return web_water_id;
}
void ctrl_web_water_live(uint32_t id){
    if(id&&id==web_water_id)water_refresh=hal_millis();
}
void ctrl_web_water_end(void){
    if(S.act==ACT_FLUSH||S.act==ACT_HOTWATER)act_stop("웹 정지");
}
/* Only the foreground initiator may maintain this particular remote run.
 * Expired and local operations cannot be renewed or stopped by a late release. */
bool ctrl_web_guard(bool water,uint32_t id,bool release){
    if(!id)return false;
    uint32_t now=hal_millis();
    if(water){
        if(web_water_id!=id || (S.act!=ACT_FLUSH && S.act!=ACT_HOTWATER))return false;
        if(release)ctrl_web_water_end();
        else if(now-water_refresh<5000u)ctrl_web_water_live(id);
        else return false;
    }else{
        if(!st_run||!wand.remote||wand.session!=id)return false;
        if(release)ctrl_web_steam_end();
        else if(now-wand.refresh<5000u)ctrl_web_steam_live(id);
        else return false;
    }
    return true;
}
/* Snapshot the active dose, not the settings for the next start. An ID
 * identifies one run only. It is never a substitute for session checks. */
void ctrl_web_aux(pl_aux_t *a){
    *a=(pl_aux_t){0};
    if(st_run&&wand.remote&&wand.purge){
        a->op=8; a->id=wand.session;
        a->elapsed_ms=hal_millis()-wand.remote_at;
        a->limit_ms=wand.limit;
    }else ctrl_web_water_aux(a);
}
void ctrl_web_water_aux(pl_aux_t *a){
    *a=(pl_aux_t){0};
    if(S.act==ACT_FLUSH||S.act==ACT_HOTWATER){
        a->op=S.act==ACT_FLUSH?32:64;
        a->id=web_water_id?web_water_id:(t_act?t_act:1u);
        a->elapsed_ms=t_now-t_act;
        if(a->op==32)a->limit_ms=fl_hold?0:g_prefs.flush_s*1000u;
        else{
            a->ml=S.hw_ml>0?(unsigned)S.hw_ml:0;
            a->target_ml=hw_hold?0:g_prefs.hot_water_ml;
        }
    }
}
bool ctrl_web_end_aux(const pl_aux_t *request){
    pl_aux_t current;
    if(request->op==8)ctrl_web_aux(&current);else ctrl_web_water_aux(&current);
    if(!current.id||current.op!=request->op||current.id!=request->id)return false;
    if(current.op==8)ctrl_web_steam_end();
    else ctrl_web_water_end();
    return true;
}
/* Native act_step still owns dose, timer, flow and tank protection. The
 * additional cutoff applies only to dispensing started by this browser. */
static void web_water_tick(void){
    if(web_water_id && (hal_millis()-water_refresh>=5000u || S.err || !S.link_ok ||
       !S.allow_heat || !S.allow_hydraulics || !g_prefs.heat_on || S.state!=MS_READY))
        ctrl_web_water_end();
}
