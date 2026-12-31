/* Independent of the espresso ring. At 4 Hz this holds >4 min of ordinary
 * samples in PSRAM. Record the valve edges even between polling intervals. */
#define PL_WAND_CAP 1024u
enum { WS_RUN=1, WS_RECOVER, WS_READY, WS_TIMEOUT, WS_INTERRUPTED };
static struct {
    pl_wand_row_t *ring;
    uint32_t boot, count, session, start, stop, last, drive;
    int display;
    bool recovering,purge,remote;
    uint32_t remote_at,refresh,limit;
    int saved_display;
    uint8_t deciseconds;
} wand;

static void pl_wand_init(void){
    if(!wand.ring)wand.ring=hal_psram_alloc(sizeof(*wand.ring)*PL_WAND_CAP);
    uint8_t ds=0;
    wand.deciseconds=hal_store_load("pl-purge",&ds,1)&&ds>=5&&ds<=30?ds:15;
    wand.remote=wand.purge=false;
    wand.boot=hal_random_u32()|1u;
    wand.count=wand.session=0;wand.display=-1;wand.recovering=false;
}
/* Same identity used by the dashboard's completed espresso record. */
bool ctrl_history_session(uint32_t session[3]){
    if(!wand.boot||!pl_id||pl_running||pl_pours||!pl_finish.stop_ms)return false;
    session[0]=wand.boot; session[1]=pl_id; session[2]=pl_origin;
    return true;
}
int ctrl_steam_display_s(void){
    return st_run?ctrl_steam_elapsed_s():wand.display;
}
bool ctrl_dismiss_steam(void){
    if(st_run||wand.display<0)return false;
    wand.display=-1;
    return true;
}
static bool pl_st_valid(void){
    return S.have_resp && S.link_ok && !(S.err&E_NTC_ST) && S.t_st>=5 && S.t_st<=212;
}
static void pl_wand_sample(unsigned state){
    wand.last=t_now;
    if(!wand.ring)return;
    bool running=state==WS_RUN;
    uint32_t drive=running && pl_running && !tz_on ? pl_id : 0;
    wand.drive=drive;
    wand.ring[wand.count++%PL_WAND_CAP]=(pl_wand_row_t){
        .session=wand.session,.start=wand.start,.ms=t_now-wand.start,.drive=drive,
        .temp=pl_st_valid()?(int16_t)lroundf(S.t_st):-1,
        .target=running?190:g_prefs.steam_on&&g_prefs.steam_power?175:0,
        .duty10=(int16_t)lroundf(clampf(S.duty_st,0,100)*10),
        .power=g_prefs.steam_power,.state=state,.purge=wand.purge
    };
}
static void pl_wand_start(void){
    if(wand.recovering)pl_wand_sample(WS_INTERRUPTED);
    wand.session++;wand.recovering=wand.purge=wand.remote=false;wand.display=-1;
    wand.start=t_st0;
    pl_wand_sample(WS_RUN);
}
static void pl_recovery_sample(void){
    unsigned state=!pl_st_valid()||!g_prefs.steam_on||!g_prefs.steam_power||S.err?WS_INTERRUPTED:
        S.t_st>=175?WS_READY:t_now-wand.stop>=60000?WS_TIMEOUT:WS_RECOVER;
    wand.recovering=state==WS_RECOVER;
    pl_wand_sample(state);
}
static void pl_wand_stop(void){
    wand.display=wand.purge?wand.saved_display:ctrl_steam_elapsed_s();
    wand.remote=false;
    wand.stop=t_now;
    pl_recovery_sample();
}
int ctrl_purge_ds(void){return wand.deciseconds;}
bool ctrl_purge_save(int ds){
    if(ds<5||ds>30)return false;
    if(ds==wand.deciseconds)return true;
    uint8_t value=ds;
    if(!hal_store_save("pl-purge",&value,1))return false;
    wand.deciseconds=value;return true;
}
bool ctrl_web_steam_ready(void){
    return !st_run && S.state==MS_READY &&
        (S.act==ACT_NONE||S.act==ACT_BREW||S.act==ACT_FLUSH||S.act==ACT_HOTWATER) &&
        !S.err && S.have_resp && S.link_ok && S.allow_heat && S.allow_hydraulics &&
        g_prefs.heat_on && g_prefs.steam_on && g_prefs.steam_power && hw_reached &&
        st_reached && mkf.phase==2 && mk_steam_rdy>0 && pl_st_valid();
}
uint32_t ctrl_web_steam(bool purge){
    if(!ctrl_web_steam_ready())return 0;
    int previous=wand.display;
    ctrl_steam_toggle(); // Normal permission checks, never toggle a running valve.
    if(!st_run)return 0;
    wand.saved_display=previous;
    wand.remote=true;wand.purge=purge;
    wand.remote_at=wand.refresh=hal_millis();
    wand.limit=purge?wand.deciseconds*100u:0;
    if(purge&&wand.ring)wand.ring[(wand.count-1)%PL_WAND_CAP].purge=1;
    return wand.session;
}
void ctrl_web_steam_live(uint32_t id){
    if(id && wand.remote && wand.session==id)wand.refresh=hal_millis();
}
void ctrl_web_steam_end(void){if(st_run)steam_stop("web stop");}
static void pl_wand_tick(void){
    if(st_run&&wand.remote){
        uint32_t now=hal_millis();
        if((wand.limit&&now-wand.remote_at>=wand.limit)||now-wand.refresh>=5000u||
           S.err||!S.link_ok||!S.allow_heat||!S.allow_hydraulics||S.state!=MS_READY||
           !g_prefs.heat_on||!g_prefs.steam_on){
            steam_stop("web steam limit");return;
        }
    }
    if(st_run){
        uint32_t drive=pl_running&&!tz_on?pl_id:0;
        if(drive!=wand.drive||t_now-wand.last>=250)pl_wand_sample(WS_RUN);
    }else if(wand.recovering&&t_now-wand.last>=250)pl_recovery_sample();
}
void ctrl_wand_read(pl_wand_batch_t *b,uint32_t boot,uint32_t from){
    b->boot=wand.boot;b->total=wand.count;b->ok=wand.ring!=NULL;
    if(boot!=wand.boot||from>wand.count)from=0;
    if(wand.count-from>PL_WAND_CAP)from=wand.count-PL_WAND_CAP;
    b->from=from;b->n=0;
    while(from<wand.count&&b->n<PL_WAND_BATCH)
        b->rows[b->n++]=wand.ring[from++%PL_WAND_CAP];
}
