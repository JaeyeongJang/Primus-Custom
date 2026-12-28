static void caramel_test(ctrl_status_t *st){
 #define TAP(x,y,page) do{finger(x,y,0,0,60);assert(cur==page);}while(0)
 #define FRAME(name) do{ts+=650;page_values(cur);capture_live(name);}while(0)
 show(M_HOME);FRAME("home");
 TAP(240,209,M_PLSET);FRAME("menu");
 TAP(240,395,M_HOME);
 TAP(355,181,M_NUM);assert(N.set==set_steam);FRAME("steam");
 TAP(72,266,M_NUM);assert(g_prefs.steam_power==1);
 TAP(375,202,M_NUM);assert(g_prefs.steam_power==2);TAP(240,400,M_HOME);
 finger(355,181,0,0,510);assert(!g_prefs.steam_on);
 TAP(240,111,M_PROF);FRAME("profile");
 TAP(112,87,M_PROF);assert(p_tab==TAB_FAV);TAP(369,87,M_PROF);assert(p_tab==TAB_HIST);
 TAP(159,383,M_HOME);
 finger(240,210,0,151,50);assert(cur==M_BREWING);FRAME("brew");
 TAP(240,60,M_PLPICK);FRAME("preset");
 int pr=g_prefs.br_preset;TAP(415,211,M_PLPICK);assert(pr==g_prefs.br_preset);
 TAP(159,405,M_BREWING);assert(pr==g_prefs.br_preset);
 TAP(348,60,M_BRSTEP);FRAME("edit");
 TAP(420,189,M_BRSTEP);assert(bw_edit==1);
 int start=bp()->g[1];TAP(240,190,M_NUM);FRAME("amount");
 TAP(375,202,M_NUM);TAP(240,400,M_BRSTEP);assert(bp()->g[1]==start+5);
 TAP(159,405,M_BREWING);assert(bp()->g[1]==start);
 finger(195,266,0,-36,60);assert(bp()->g[1]==start+15);
 TAP(195,266,M_BRSTEP);assert(bw_edit==1);TAP(157,255,M_NUM);FRAME("ramp");
 TAP(240,400,M_BRSTEP);TAP(240,417,M_BREWING);
 assert(st->act==ACT_NONE);
 show(M_PLSET);gl[M_PLSET].offset=180;TAP(200,223,M_PLTHEME);FRAME("themes");
 TAP(240,395,M_HOME);show(M_MIRROR);FRAME("mirror");
 puts("PASS native LCD gestures, steam, menus, profile tabs, brew selection, edit, cancel and save");
 #undef TAP
 #undef FRAME
}
