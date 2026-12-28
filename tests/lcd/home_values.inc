/* Exercise the actual LVGL hit targets, including switching without leaving M_NUM. */
static void check_partial_draw(void){
 static uint16_t partial[480*480];
 fw_dll_redraw();memcpy(partial,rgb,sizeof partial);
 dp_all();fw_dll_redraw();
 assert(!memcmp(partial,rgb,sizeof partial));
}
static void check_home_values(ctrl_status_t *st){
 assert(cur==M_HOME&&g_prefs.heat_on&&g_prefs.steam_on&&pl_home_layout);
 finger(122,112,0,0,50);assert(cur==M_NUM&&pl_slider_active());
 capture_live("temp-slider");
 float old=N.v;finger(375,213,0,0,40);assert(N.v==old);
 finger(240,124,0,0,50);assert(!g_prefs.heat_on&&!g_prefs.steam_on);
 capture_live("temp-off");
 finger(72,248,336,0,50);assert(N.v==98&&!g_prefs.heat_on);
 finger(336,248,0,0,50);assert(N.v==92&&!g_prefs.heat_on);
 finger(240,124,0,0,50);assert(g_prefs.heat_on&&!g_prefs.steam_on);
 finger(240,400,0,0,40);assert(cur==M_HOME);
 finger(357,112,0,0,50);capture_live("steam-off");
 finger(240,124,0,0,50);assert(g_prefs.steam_on);
 finger(240,400,0,0,40);assert(cur==M_HOME);
 assert(pl_limit_divisions()==12);
 capture_live("pressure-home");
 float hw=st->t_hw;
 pl_home_update(st);fw_dll_redraw();
 st->t_hw=55;assert(pl_boiler_arc(st)==41);
 pl_home_update(st);check_partial_draw();
 capture_live("preheat-home");
 st->t_hw=NAN;assert(!pl_boiler_arc(st));
 st->t_hw=hw;st->link_ok=false;assert(!pl_boiler_arc(st));st->link_ok=true;
 assert(pl_boiler_arc(st)>41);
 finger(99,283,0,0,50);assert(cur==M_NUM&&pl_slider_active()&&N.set==set_maxp);
 capture_live("pressure-slider");
 for(int i=1;i<=12;i++){
  finger(pl_slider_x(i),248,0,0,40);assert(g_prefs.max_pres==i);
 }
 finger(pl_slider_x(9),248,0,0,40);
 finger(295,125,0,0,40);assert(pl_limit_divisions()==90&&cur==M_NUM&&N.set==set_maxf);
 for(int i=10;i<=90;i++){
  finger(pl_slider_x(i/10.0f),248,0,0,40);
  assert(lroundf(g_prefs.max_flow*10)==i);
 }
 finger(420,248,0,0,40);assert(N.v==9&&N.max==9&&!n_top_txt);capture_live("flow-nine");
 finger(pl_slider_x(4.3f),248,0,0,40);capture_live("flow-slider");
 finger(184,125,0,0,40);assert(N.set==set_maxp&&N.v==9);
 finger(295,125,0,0,40);assert(N.set==set_maxf&&lroundf(N.v*10)==43);
 finger(240,400,0,0,40);assert(cur==M_HOME&&h_flow());
 prefs_flush();
 prefs_t saved;assert(load_item("prefs",&saved,sizeof saved));prefs_clamp(&saved);
 assert(lroundf(saved.max_flow*10)==43);
 capture_live("flow-home");
 assert(pl_sensors==3);
 finger(182,181,0,0,40);assert(cur==M_PLTEMP);
 finger(240,325,0,0,40);assert(pl_sensors==7);
 finger(240,400,0,0,40);assert(cur==M_HOME);
 capture_live("three-sensors");
 for(int i=0;i<3;i++){
  finger(146+94*i,i==1?156:181,0,0,40);assert(cur==M_PLTEMP);
  if(i==2){finger(240,325,0,0,40);assert(pl_sensors==3);}
  finger(240,400,0,0,40);assert(cur==M_HOME);
 }
 // A short sweep beyond the six-pixel threshold must refresh the preview.
 drag_sample(83,397,true);drag_sample(78,392,true);
 assert(edge.moved&&hp.rim&&lroundf(hp.mx*10)==47);
 assert(lroundf(g_prefs.max_flow*10)==43);check_partial_draw();
 drag_sample(78,392,false);assert(lroundf(g_prefs.max_flow*10)==47);
 finger(99,283,0,-10,100);assert(lroundf(g_prefs.max_flow*10)==49&&h_flow());
 drag_sample(99,283,true);drag_sample(99,270,true);assert(hp.rim);
 st->act=ACT_BREW;drag_sample(99,270,false);st->act=ACT_NONE;
 assert(!hp.rim&&lroundf(g_prefs.max_flow*10)==49);
 finger(99,283,0,0,1200);assert(!h_flow()&&cur==M_HOME);
 finger(377,280,0,0,40);assert(cur==M_NUM&&pl_slider_active()&&N.set==set_tw);
 capture_live("weight-slider");
 for(int i=0;i<=200;i++){
  finger(pl_slider_x(i/2.0f),248,0,0,40);assert(N.v==i/2.0f);
  if(i==0)capture_live("weight-zero");
 }
 finger(pl_slider_x(36.5f),248,0,0,40);assert(N.v==36.5f);
 finger(240,400,0,0,40);assert(cur==M_HOME);
 drag_sample(377,280,true);drag_sample(377,266,true);check_partial_draw();
 drag_sample(377,280,true);drag_sample(377,280,false);assert(g_prefs.target_weight==36.5f);
 finger(377,280,0,0,1200);assert(!g_prefs.target_weight&&cur==M_HOME);
 finger(377,280,0,0,500);assert(g_prefs.target_weight==36.5f);
 finger(377,280,0,8,40);assert(g_prefs.target_weight==35.5f);
 finger(377,280,0,0,40);finger(pl_slider_x(36),248,0,0,40);finger(240,400,0,0,40);
 assert(cur==M_HOME&&g_prefs.target_weight==36);
 puts("PASS home tap/hold/drag, individual 0.1 flow settings, persistence, pressure/flow return, half-gram targets and heater state");
}
