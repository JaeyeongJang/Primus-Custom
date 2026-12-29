"""Gestures and transitions used by both host simulator and device."""
def install(fw,replace):
    ui=fw/'src/ui'
    def edit(name,*pairs):
        p=ui/name
        text=p.read_text()
        for a,b in pairs:text=replace(text,a,b)
        p.write_text(text)
    edit('ui_naoken.c',
        ('static void ev_b_again(lv_event_t *e) { (void)e; brew_prev = -1; show(M_HOME); ev_h_play(NULL); }','''static void pl_smart_go(lv_event_t *e);
static void ev_b_again(lv_event_t *e){
    (void)e;
    if(cur!=M_BREW||ctrl_status()->act!=ACT_NONE||ask_o||so_on||g_nk_safe||ctrl_key_masked())return;
    brew_prev=-1;
    if(ctrl_repeat_smart()){
        show(M_SMART);
        pl_smart_go(NULL);
        return;
    }
    show(M_HOME);ev_h_play(NULL);
}'''))
    edit('ui_naoken_num.inc',
        ('static void ev_num_back(lv_event_t *e) { (void)e; prefs_save(); show(N.back); }','''static void set_steam(float v);
static void pl_purge_edit(float v){(void)v;}
static bool pl_steam_editor(void){return N.set==set_steam||N.set==pl_purge_edit;}
static bool pl_purge_commit(void){
    if(N.set!=pl_purge_edit||ctrl_purge_save(lroundf(N.v*10)))return true;
    ask("스팀 설정","시간을 저장하지 못했습니다",NULL,NULL);
    return false;
}
static void ev_num_back(lv_event_t *e) { (void)e; if(!pl_purge_commit())return; prefs_save(); show(N.back); }'''),
        ('static void num_top(const char *t)', '''static void pl_steam_flip(void){
    if(cur!=M_NUM||!pl_steam_editor()||ask_o||so_on||g_nk_safe||ctrl_status()->act!=ACT_NONE||!pl_purge_commit())return;
    int back=N.back;
    if(N.set==set_steam)num_open("짧은 스팀 시간","초",0.5f,3.f,0.1f,1,ctrl_purge_ds()/10.f,pl_purge_edit,NULL);
    else num_open("스팀 설정","단",1,7,1,0,g_prefs.steam_power,set_steam,NULL);
    N.back=back;
    page_values(M_NUM);
}
static void num_top(const char *t)'''))
