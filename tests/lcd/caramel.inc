static void caramel_test(ctrl_status_t *st){
 #define TAP(x,y,page) do{finger(x,y,0,0,60);assert(cur==page);}while(0)
 #define FRAME(name) do{ts+=650;page_values(cur);capture_live(name);}while(0)
 st->t_hw=98;st->t_gp=96;st->t_st=175;g_prefs.steam_power=5;
 show(M_HOME);FRAME("single");
 TAP(240,325,M_PLTEMP);TAP(364,280,M_PLTEMP);TAP(364,325,M_PLTEMP);
 assert(pl_sensors==7);FRAME("temperature");TAP(240,400,M_HOME);FRAME("home");
 TAP(240,209,M_PLSET);FRAME("menu");
 TAP(240,395,M_HOME);
 TAP(355,181,M_NUM);assert(N.set==set_steam);FRAME("steam");
 TAP(72,266,M_NUM);assert(g_prefs.steam_power==1);
 TAP(375,202,M_NUM);assert(g_prefs.steam_power==2);TAP(240,400,M_HOME);
 finger(355,181,0,0,510);assert(!g_prefs.steam_on);
 TAP(240,111,M_PROF);FRAME("profile");
 int first=p_k;TAP(56,225,M_PROF);assert(p_k!=first);
 TAP(424,225,M_PROF);assert(p_k==first);
 TAP(240,145,M_PROF);FRAME("manage");ask_close();
 TAP(112,87,M_PROF);assert(p_tab==TAB_FAV);TAP(369,87,M_PROF);assert(p_tab==TAB_HIST);
 TAP(159,383,M_HOME);
 finger(240,210,0,151,50);assert(cur==M_BREWING);FRAME("brew");
 TAP(240,60,M_PLPICK);FRAME("preset");
 int pr=g_prefs.br_preset;TAP(415,211,M_PLPICK);assert(pr==g_prefs.br_preset);
 TAP(159,405,M_BREWING);assert(pr==g_prefs.br_preset);
 TAP(348,60,M_BRSTEP);FRAME("edit");
 TAP(420,189,M_BRSTEP);assert(bw_edit==1);FRAME("edit1");
 int start=bp()->g[1];TAP(240,190,M_NUM);FRAME("amount");
 TAP(375,202,M_NUM);TAP(240,400,M_BRSTEP);assert(bp()->g[1]==start+5);
 TAP(159,405,M_BREWING);assert(bp()->g[1]==start);
 finger(195,266,0,-36,60);assert(bp()->g[1]==start+15);
 TAP(195,266,M_BRSTEP);assert(bw_edit==1);TAP(157,255,M_NUM);FRAME("ramp");
 TAP(240,400,M_BRSTEP);TAP(240,417,M_BREWING);
 assert(st->act==ACT_NONE);
 show(M_PLSET);gl[M_PLSET].offset=180;TAP(200,223,M_PLTHEME);FRAME("themes");
 TAP(310,115,M_PLTHEME);FRAME("layout");
 TAP(364,302,M_PLTHEME);assert(pl_sensors==3);TAP(364,302,M_PLTHEME);assert(pl_sensors==7);
 TAP(240,395,M_HOME);
 show(M_SMART);FRAME("smart");show(M_CLOCK);FRAME("clock");
 text_open("프로필 이름","Classic Espresso",24,pn_check,M_HOME);FRAME("keyboard");TAP(159,383,M_HOME);
 show(M_WATER);FRAME("water");TAP(240,395,M_HOME);
 have_last=true;last_shot.n=100;last_shot.dur_s=25;last_shot.final_g=36;
 strcpy(last_shot.name,"Classic Espresso");
 for(int i=0;i<100;i++){
    last_shot.t[i]=25*i;last_shot.p[i]=i<40?i*20:800;last_shot.f[i]=i<30?i*6:180;
 }
 show(M_BREW);FRAME("shot");
 bw_st=1;bw_t0=ts-2000;bw_i=0;bw_ns=true;show(M_BREWING);FRAME("pouring");
 finger(240,417,0,0,30);assert(bw_st==1);
 finger(240,417,0,0,90);assert(bw_st==3);
 assert(st->act==ACT_NONE);
 show(M_MIRROR);FRAME("mirror");
 puts("PASS native LCD gestures, steam, menus, profile tabs, brew selection, edit, cancel and save");
 #undef TAP
 #undef FRAME
}
