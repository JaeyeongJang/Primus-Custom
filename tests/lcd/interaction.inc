static void drag_sample(int x,int y,bool down){
 lv_indev_t *in=lv_indev_get_next(NULL);assert(in);
 tx=x;ty=y;contacts=down;ts+=16;lv_indev_read(in);
}
static void capture_live(const char *name){
 dp_all();lv_obj_invalidate(lv_screen_active());fw_dll_redraw();
 FILE *f=fopen(name,"wb");assert(f);fwrite(rgb,2,480*480,f);fclose(f);
}
static void interactions(ctrl_status_t *st){
 show(M_HOME);page_values(cur);fw_dll_redraw();
 int hits=ui_naoken_water_presses;
 drag_sample(24,181,true);drag_sample(83,83,true);
 assert(edge.active&&edge.moved&&hp.cell==0&&hp.temp==84&&g_prefs.brew_temp==92);
 capture_live("temp-drag");
 drag_sample(83,83,false);
 assert(g_prefs.brew_temp==84 && hp.cell<0);
 finger(456,181,-59,-98,60);assert(g_prefs.steam_power==4);
 finger(456,181,-101,-138,60);assert(g_prefs.steam_power==5);
 finger(25,300,58,97,60);assert(g_prefs.max_pres==6);
 finger(455,300,-58,97,60);assert(g_prefs.target_weight==50);
 g_prefs.ctrl_mode=CTRL_FLOW;
 finger(25,300,58,97,60);assert(g_prefs.max_flow==4.5f&&g_prefs.max_pres==6);
 g_prefs.ctrl_mode=CTRL_PRESSURE;
 drag_sample(455,300,true);drag_sample(397,397,true);
 st->act=ACT_BREW;drag_sample(430,350,false);st->act=ACT_NONE;
 assert(g_prefs.target_weight==50 && hp.cell==-1);
 finger(25,300,215,-60,60);assert(g_prefs.max_pres==6);
 zero_paddle=false;finger(25,300,25,50,60);zero_paddle=true;
 assert(g_prefs.max_pres==6);
 g_prefs.scale_off=1;finger(455,300,-25,50,60);g_prefs.scale_off=0;
 assert(g_prefs.target_weight==50);
 g_prefs.heat_on=0;g_prefs.steam_on=0;
 finger(24,181,91,-138,60);finger(456,181,-59,-98,60);
 assert(!g_prefs.heat_on&&!g_prefs.steam_on&&g_prefs.steam_power==4);
 finger(357,112,0,0,1050);assert(ask_o&&!g_prefs.heat_on&&!g_prefs.steam_on);
 ev_ask_yes(NULL);
 finger(357,112,0,0,50);assert(cur==M_NUM);
 finger(240,124,0,0,50);assert(ask_o&&!g_prefs.steam_on&&!g_prefs.heat_on);
 ev_ask_yes(NULL);finger(240,400,0,0,50);assert(cur==M_HOME);
 g_prefs.heat_on=1;st->state=MS_PREHEAT;
 drag_sample(357,112,true);drag_sample(357,88,true);ts+=1300;
 drag_sample(357,88,true);drag_sample(357,88,false);
 assert(cur==M_HOME&&g_prefs.steam_power==5&&!g_prefs.steam_on);
 finger(357,112,0,25,60);assert(g_prefs.steam_power==4&&!g_prefs.steam_on);
 finger(357,112,0,0,990);assert(cur==M_NUM&&!g_prefs.steam_on);
 finger(240,124,0,0,50);assert(g_prefs.steam_on&&!ctrl_steam_running());
 finger(240,124,0,0,50);assert(!g_prefs.steam_on);
 finger(240,400,0,0,50);assert(cur==M_HOME);
 finger(456,181,-101,-138,60);assert(!g_prefs.steam_on&&g_prefs.steam_power==5);
 finger(456,181,0,0,2050);assert(cur==M_HOME&&g_prefs.steam_on);
 st->t_st=110;pl_home_update(st);assert(pl_steam_arc(st)==47);
 capture_live("steam-on");
 finger(456,181,0,0,50);assert(cur==M_NUM&&g_prefs.steam_on);
 capture_live("steam-settings");
 // The settings page has no upper-right rings, even with steam enabled.
 for(int x=265;x<340;x++)for(int y=8;y<38;y++)
  assert(rgb[y*480+x]==rgb[240]);
 // Check the visible glyphs, allowing half a pixel for even-width digits.
 for(int tick=73;tick<=407;tick+=334){
  int left=480,right=-1;
  assert(rgb[310*480+tick]!=rgb[240]);
  for(int x=tick-14;x<=tick+14;x++)for(int y=333;y<350;y++){
   if((rgb[y*480+x]>>11)<8)continue; // Ignore faint antialiasing in RGB565.
   if(x<left)left=x;
   if(x>right)right=x;
  }
  assert(right>=left&&abs(left+right-2*tick)<=1);
 }
 finger(73,305,0,0,50);assert(g_prefs.steam_power==1);
 finger(407,305,0,0,50);assert(g_prefs.steam_power==7);
 finger(296,305,0,0,50);assert(g_prefs.steam_power==5);
 finger(240,400,0,0,50);assert(cur==M_HOME);
 st->t_st=175;pl_home_update(st);assert(pl_steam_arc(st)==75);
 st->link_ok=0;assert(pl_steam_arc(st)==0);st->link_ok=1;
 finger(357,112,0,0,1000);assert(!g_prefs.steam_on&&cur==M_HOME&&pl_steam_arc(st)==0);
 st->err=1;finger(357,112,0,0,1100);assert(!g_prefs.steam_on);st->err=0;
 finger(357,112,0,0,1100);assert(g_prefs.steam_on&&!ctrl_steam_running());
 st->state=MS_READY;g_prefs.steam_power=4;
 puts("PASS steam settings, hold threshold, sustained drag, heat interlock, sensor loss and power only");
 assert(ui_naoken_water_presses==hits && st->act==ACT_NONE);
 g_prefs.heat_on=1;st->t_st=135;set_brew_temp(92);set_tw(36);set_maxp(9);set_maxf(6);
 show(M_PLSET);fw_dll_redraw();capture_live("released");
 uint16_t before[64*64];
 for(int y=0;y<64;y++)memcpy(before+y*64,rgb+(368+y)*480+208,128);
 drag_sample(240,400,true);assert(dk_down);capture_live("pressed");
 for(int i=0;i<64;i++)for(int j=0;j<64;j++)
  if(!i||i==63||!j||j==63)assert(before[i*64+j]==rgb[(368+i)*480+208+j]);
 assert(before[32*64+3]!=rgb[400*480+211]);
 drag_sample(240,400,false);assert(cur==M_HOME);
 show(M_PLSET);fw_dll_redraw();
 drag_sample(240,268,true);drag_sample(240,234,true);assert(gl[cur].offset==34);
 drag_sample(240,211,true);assert(gl[cur].offset==57);
 drag_sample(240,211,false);
 assert(lv_anim_get(&gl[cur],gl_shift));
 drag_sample(240,212,true);drag_sample(240,212,false);
 assert(cur==M_PLSET&&!lv_anim_get(&gl[cur],gl_shift));
 gl[cur].offset=0;
 show(M_DIAG);update_diag(st);fw_dll_redraw();
 drag_sample(210,150,true);drag_sample(210,132,true);assert(!gs.held);
 drag_sample(210,132,false);assert(!gs.held);
 gl[cur].offset=0;lv_anim_delete(&gl[cur],gl_shift);
 show(M_HOME);fw_dll_redraw();
 puts("PASS four arcs + flow, preview, cancellation, no power toggles, pressed outline, continuous scroll, brake and diagnostic guard");
}
