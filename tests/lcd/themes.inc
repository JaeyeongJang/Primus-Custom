static void theme_interactions(ctrl_status_t *st){
 assert(!pl_steam_layout);
 show(M_PLSET);
 gl[M_PLSET].offset=265;
 finger(240,191,0,0,50);assert(cur==M_PLTHEME&&!pl_layout_tab);
 finger(310,115,0,0,50);assert(pl_layout_tab);
 int power=g_prefs.steam_power;bool heat=g_prefs.heat_on,steam=g_prefs.steam_on;
 finger(325,236,0,0,50);assert(pl_steam_layout==1);
 assert(heat==g_prefs.heat_on&&steam==g_prefs.steam_on&&power==g_prefs.steam_power);
 pl_steam_layout=0;pl_layout_load();assert(pl_steam_layout==1);
 finger(240,324,0,0,50);assert(cur==M_PLTEMP);
 finger(240,280,0,0,50);assert(pl_sensors==3);
 finger(240,400,0,0,50);assert(cur==M_PLTHEME&&pl_layout_tab);
 finger(170,115,0,0,50);assert(!pl_layout_tab);
 for(int step=0;step<8;step++){
  int i=(7+step)%8;
  finger(157+166*(i%2),171+51*(i/2),0,0,50);
  assert(rb_note&&nk_th()==i);
  ts+=120;lv_timer_handler();
  assert(!rb_note&&cur==M_PLTHEME&&nk_th()==i&&pl_steam_layout&&pl_sensors==3);
  assert(heat==g_prefs.heat_on&&steam==g_prefs.steam_on&&power==g_prefs.steam_power);
  if(i==3||i==4){
   capture_live(i==3?"cream-themes":"navy-themes");
   show(M_HOME);capture_live(i==3?"cream-home":"navy-home");
   hw_tap(2);capture_live(i==3?"cream-slider":"navy-slider");
   pl_theme_open(M_PLSET);
  }
 }
 finger(240,400,0,0,50);assert(cur==M_PLSET);
 gl[cur].offset=0;finger(240,400,0,0,50);assert(cur==M_HOME);
 finger(357,112,0,0,50);assert(cur==M_NUM&&pl_slider_active());
 finger(375,213,0,0,50);finger(105,213,0,0,50);
 finger(240,185,0,60,60);assert(g_prefs.steam_power==power);
 for(int i=1;i<=7;i++){
  finger(72+(i-1)*56,284,0,0,40);assert(g_prefs.steam_power==i);
 }
 finger(408,248,-336,0,40);assert(g_prefs.steam_power==1);
 finger(72,248,224,0,40);assert(g_prefs.steam_power==5);
 assert(heat==g_prefs.heat_on&&steam==g_prefs.steam_on&&!ctrl_steam_running());
 st->t_st=110;capture_live("steam-slider");
 finger(240,124,0,0,50);assert(!g_prefs.steam_on);
 finger(240,124,0,0,50);assert(g_prefs.steam_on&&!ctrl_steam_running());
 finger(240,400,0,0,50);assert(cur==M_HOME);
 finger(122,112,0,0,50);assert(cur==M_NUM&&!pl_slider_active());
 float old=N.v;finger(375,213,0,0,40);assert(N.v==old+1);
 finger(105,213,0,0,40);finger(240,400,0,0,40);assert(cur==M_HOME);
 show(M_SYSTEM);ev_theme(NULL);assert(cur==M_PLTHEME);
 finger(310,115,0,0,50);finger(155,236,0,0,50);assert(!pl_steam_layout);
 finger(240,324,0,0,50);finger(240,280,0,0,50);assert(pl_sensors==1);
 finger(240,400,0,0,50);finger(240,400,0,0,50);assert(cur==M_SYSTEM);
 show(M_HOME);hw_tap(2);assert(!pl_slider_active());
 finger(105,213,0,0,50);assert(g_prefs.steam_power==4);
 finger(240,400,0,0,50);assert(cur==M_HOME);
 uint8_t invalid=9;assert(save_item("pl-steam-ui",&invalid,1));
 pl_layout_load();assert(!pl_steam_layout);
 st->t_st=135;
 puts("PASS themes: 8 palette rebuilds, layout storage, sensor return, A/B touch isolation and slider");
}
