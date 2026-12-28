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
 g_prefs.steam_on=1;st->t_st=110;pl_home_update(st);
 capture_live("steam-only");
 assert(!g_prefs.heat_on&&g_prefs.steam_on);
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
