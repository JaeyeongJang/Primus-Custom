#include "ticks.inc"
static void count_dirty(lv_event_t *e){
 unsigned *count=lv_event_get_user_data(e);
 (*count)++;
}
static void check_brew_pixels(void){
 assert(scene_ok(cur));
 uint16_t *partial=malloc(sizeof rgb);
 assert(partial);
 memcpy(partial,sc_mem,sizeof rgb);
 dp_all();
 assert(!memcmp(partial,sc_mem,sizeof rgb));
 free(partial);
}

static void check_brew_editor_idle(void){
 assert(cur==M_BRSTEP);
 lv_display_t *display=lv_display_get_default();
 unsigned dirty=0;
 lv_display_add_event_cb(display,count_dirty,LV_EVENT_INVALIDATE_AREA,&dirty);
 for(unsigned i=0;i<100;i++) { ts+=20; page_values(cur); }
 assert(!dirty);
 uint8_t temp=bp()->temp;
 bp()->temp=temp==98?97:temp+1;
 page_values(cur);
 assert(dirty>0);
 check_brew_pixels();
 bp()->temp=temp;
 page_values(cur);
 check_brew_pixels();
 assert(lv_display_remove_event_cb_with_user_data(display,count_dirty,&dirty)==1);
 puts("PASS idle brew editor 100 refreshes without redraw, preset change repaints");
}

static void check_eta(ctrl_status_t *st){
 ctrl_status_t orig=*st;
 st->state=MS_PREHEAT;st->tgt_st=175;st->tgt_gp=96;st->tgt_hw=98;
 st->t_hw=st->t_gp=st->t_st=26;
 g_prefs.steam_power=5;
 show(M_HOME);
 for(int i=0;i<=10;i++){
  st->t_hw=26+i*2;st->t_gp=26+i;st->t_st=26+3*i;
  if(i)ts+=1000;
  page_values(cur);
  if(i<8)assert(pl_coffee_eta.seconds<0&&pl_steam_eta.seconds<0);
  if(i==1)capture_live("heat-start");
 }
 assert(pl_coffee_eta.seconds==56&&pl_steam_eta.seconds==40);
 capture_live("heat-both");check_brew_pixels();
 st->state=MS_READY;st->t_gp=92;st->t_hw=98;st->t_st=59;
 ts+=1000;page_values(cur);
 assert(!pl_coffee_eta.seconds&&pl_steam_eta.seconds==39);
 capture_live("heat-steam");check_brew_pixels();
 st->t_st=175;ts+=1000;page_values(cur);assert(!pl_steam_eta.seconds);
 st->t_st=155;ts+=1000;page_values(cur);assert(!pl_steam_eta.seconds);
 st->t_st=145;ts+=1000;page_values(cur);assert(pl_steam_eta.seconds<0);
 st->link_ok=0;page_values(cur);assert(!pl_steam_eta.seconds);
 *st=orig;page_values(cur);
 puts("PASS independent brew and steam ETA, latch, partial redraw and link loss");
}
static void check_startup(void){
 assert(pl_boot_style==PL_SIGNATURE);
 show(M_BOOT);
 static uint16_t partial[480*480];
 for(int style=0;style<3;style++){
  pl_boot_style=style;
  pl_boot_pm=0;
  lv_obj_invalidate(bt_gauge);
  lv_refr_now(NULL);
  const int steps[]={10,50,90,100,160,205,245,260,450,500,560,601,660,720,750,790,900,960,990,1000};
  for(unsigned i=0;i<sizeof steps/sizeof *steps;i++){
   pl_boot_refresh(steps[i]);lv_refr_now(NULL);
   memcpy(partial,rgb,sizeof rgb);
   lv_obj_invalidate(bt_gauge);lv_refr_now(NULL);
   assert(!memcmp(partial,rgb,sizeof rgb));
   if(steps[i]==720)capture_live((const char*[]){"startup-a","startup-b","startup-c"}[style]);
  }
 }
 pl_boot_style=PL_SIGNATURE;
 puts("PASS startup progress repaints match full frames");
}
static void caramel_test(ctrl_status_t *st){
 check_eta(st);
 check_ticks();
 check_startup();
 #define TAP(x,y,page) do{finger(x,y,0,0,60);assert(cur==page);}while(0)
 #define FRAME(name) do{ts+=650;page_values(cur);capture_live(name);}while(0)
 st->t_hw=98;st->t_gp=96;st->t_st=175;g_prefs.steam_power=5;
 show(M_HOME);FRAME("single");
 TAP(240,325,M_PLTEMP);TAP(364,280,M_PLTEMP);TAP(364,325,M_PLTEMP);
 assert(pl_sensors==7);FRAME("temperature");TAP(240,400,M_HOME);FRAME("home");
 TAP(240,209,M_PLSET);FRAME("menu");
 TAP(240,395,M_HOME);
 TAP(355,181,M_NUM);assert(N.set==set_steam);FRAME("steam");
 finger(330,199,-190,0,120);assert(N.set==pl_purge_edit);FRAME("purge");
 TAP(408,266,M_NUM);assert(fabsf(N.v-3)<0.01f);
 finger(140,196,200,0,100);assert(N.set==set_steam&&ctrl_purge_ds()==30);
 TAP(72,266,M_NUM);assert(g_prefs.steam_power==1);
 assert(scene_ok(M_NUM));
 uint16_t *drag=malloc(480*480*2);assert(drag);
 memcpy(drag,sc_mem,480*480*2);dp_all();assert(!memcmp(drag,sc_mem,480*480*2));free(drag);
 TAP(375,202,M_NUM);assert(g_prefs.steam_power==2);TAP(240,400,M_HOME);
 finger(355,181,0,0,510);assert(!g_prefs.steam_on);
 TAP(240,111,M_PROF);FRAME("profile");
 card_samples=0;
 int first=p_k;TAP(56,225,M_PROF);assert(p_k!=first);
 assert(card_samples==CARD_POINTS);
 assert(scene_ok(M_PROF));
 uint16_t *partial=malloc(480*480*2);assert(partial);
 memcpy(partial,sc_mem,480*480*2);
 dp_all();assert(!memcmp(partial,sc_mem,480*480*2));free(partial);
 dp_put(10,151,468,310);assert(card_samples==CARD_POINTS);
 TAP(424,225,M_PROF);assert(p_k==first&&card_samples==2*CARD_POINTS);
 // Compare all three reused curves against fresh samples after reversing.
 int shown[PROFILE_COUNT],total=prof_shown(shown);
 for(int j=0;j<3;j++){
    card_curve_t ref={0};card_snapshot(&ref,shown[(first+j-1+total)%total],false,j==1);
    assert(!memcmp(&ref,&cards.line[j],sizeof ref));
 }
 finger(290,220,-120,0,200);assert(p_k!=first);
 lv_anim_delete(&cards,pl_card_offset);pl_card_offset(NULL,0);
 finger(170,220,120,0,200);assert(p_k==first);
 lv_anim_delete(&cards,pl_card_offset);pl_card_offset(NULL,0);
 TAP(240,145,M_PROF);FRAME("manage");ask_close();
 TAP(112,87,M_PROF);assert(p_tab==TAB_FAV);TAP(369,87,M_PROF);assert(p_tab==TAB_HIST);
 TAP(159,383,M_HOME);
 finger(240,210,0,151,50);assert(cur==M_BREWING);FRAME("brew");
 st->t_gp=95;page_values(cur);check_brew_pixels();
 st->t_gp=96;page_values(cur);check_brew_pixels();
 TAP(240,60,M_PLPICK);FRAME("preset");
 int pr=g_prefs.br_preset;TAP(415,211,M_PLPICK);assert(pr==g_prefs.br_preset);
 TAP(159,405,M_BREWING);assert(pr==g_prefs.br_preset);
 TAP(348,60,M_BRSTEP);FRAME("edit");
 check_brew_editor_idle();
 TAP(420,189,M_BRSTEP);assert(bw_edit==1);FRAME("edit1");
 int start=bp()->g[1];TAP(240,190,M_NUM);FRAME("amount");
 TAP(375,202,M_NUM);TAP(240,400,M_BRSTEP);assert(bp()->g[1]==start+5);
 TAP(159,405,M_BREWING);assert(bp()->g[1]==start);
 finger(195,266,0,-36,60);assert(bp()->g[1]==start+15);
 TAP(195,266,M_BRSTEP);assert(bw_edit==1);TAP(157,255,M_NUM);FRAME("ramp");
 TAP(240,400,M_BRSTEP);TAP(240,417,M_BREWING);
 assert(st->act==ACT_NONE);
 show(M_PLSET);gl[M_PLSET].offset=180;TAP(200,223,M_PLTHEME);FRAME("themes");
 TAP(344,115,M_PLTHEME);assert(pl_layout_tab==PL_STARTUP);FRAME("startup-selection");
 for(int i=1;i<=3;i++){
  uint8_t value=255;
  TAP(118+122*(i%3),225,M_PLTHEME);
  assert(pl_boot_style==i%3&&load_item(PL_BOOT_KEY,&value,1)&&value==i%3);
  assert(pl_sensors==7&&nk_th()==6);
 }
 TAP(240,115,M_PLTHEME);FRAME("layout");
 TAP(364,302,M_PLTHEME);assert(pl_sensors==3);TAP(364,302,M_PLTHEME);assert(pl_sensors==7);
 TAP(240,395,M_HOME);
 show(M_SMART);FRAME("smart");
 assert(pl_targets==3);
 float saved_s=g_prefs.sm_s,saved_g=g_prefs.sm_g;
 TAP(155,182,M_NUM);assert(pl_goal_bit()==PL_TIME_GOAL);FRAME("smart-time");
 TAP(295,125,M_NUM);assert(pl_targets==2);FRAME("smart-time-off");
 TAP(72,266,M_NUM);TAP(375,202,M_NUM);
 assert(g_prefs.sm_s==16 && pl_targets==2);
 TAP(240,395,M_SMART);FRAME("smart-weight-only");
 TAP(325,120,M_NUM);assert(pl_goal_bit()==PL_WEIGHT_GOAL);FRAME("smart-weight");
 TAP(206,125,M_NUM);assert(!pl_targets);FRAME("smart-weight-off");
 TAP(408,266,M_NUM);TAP(105,202,M_NUM);
 assert(g_prefs.sm_g==79.5f && !pl_targets);
 TAP(240,395,M_SMART);FRAME("smart-manual");
 pl_targets=3;pl_load_goals();assert(pl_targets==0);
 TAP(240,395,M_SMART);assert(ask_o && ask_cb==pl_smart_start && st->act==ACT_NONE);
 FRAME("smart-confirm");
 finger(159,383,0,0,60);assert(!ask_o && st->act==ACT_NONE);
 // The confirmation must not outlive a change in machine readiness.
 TAP(240,395,M_SMART);assert(ask_o && ask_cb==pl_smart_start);
 zero_paddle=false;finger(240,395,0,0,60);zero_paddle=true;
 assert(!ask_o && cur==M_SMART && st->act==ACT_NONE);
 no_sample=true;TAP(240,395,M_SMART);assert(ask_o && !ask_cb);
 ev_ask_yes(NULL);no_sample=false;
 TAP(155,143,M_NUM);assert(N.v==16);
 TAP(295,125,M_NUM);TAP(240,395,M_SMART);assert(pl_targets==1);FRAME("smart-time-only");
 TAP(325,143,M_NUM);assert(N.v==79.5f);
 TAP(295,125,M_NUM);TAP(240,395,M_SMART);assert(pl_targets==3);
 for(unsigned mask=0;mask<=3;mask++){
    pl_targets=mask;pl_smart_shot=true;
    pl_smart_grams=mask&2?g_prefs.sm_g:0;
    assert(run_dose()==(mask&2?79.5f:0));
    char l1[112],l2[112];
    b_lines(st,&b_live,true,false,0,l1,l2,sizeof l1);
    assert(!!strstr(l2,"16초")==!!(mask&1));
    assert(!!strstr(l2,"79.5 g")==!!(mask&2));
    if(!mask)assert(!strcmp(l2,"직접 정지"));
    pl_smart_shot=false;
 }
 uint8_t bad=0;assert(save_item("pl-smart",&bad,1));pl_load_goals();assert(pl_targets==3);
 g_prefs.sm_s=saved_s;g_prefs.sm_g=saved_g;
 puts("PASS Smart time and weight switches, editing, persistence, cancel and fallback");
 show(M_CLOCK);FRAME("clock");
 text_open("프로필 이름","Classic Espresso",24,pn_check,M_HOME);FRAME("keyboard");TAP(159,383,M_HOME);
 show(M_WATER);FRAME("water");TAP(240,395,M_HOME);
 have_last=true;last_shot.n=100;last_shot.dur_s=25;last_shot.final_g=36;
 strcpy(last_shot.name,"Classic Espresso");
 for(int i=0;i<100;i++){
    last_shot.t[i]=25*i;last_shot.p[i]=i<40?i*20:800;last_shot.f[i]=i<30?i*6:180;
 }
 show(M_BREW);FRAME("shot");
 bw_st=1;bw_t0=ts-2000;bw_i=0;bw_ns=true;show(M_BREWING);FRAME("pouring");
 for(int i=0;i<12;i++){ts+=167;page_values(cur);check_brew_pixels();}
 bw_ns=false;bw_done_g=1;page_values(cur);check_brew_pixels();
 bw_done_g=18.5f;ts+=300;page_values(cur);assert(!strcmp(wv.g,"18.5"));check_brew_pixels();
 st->t_gp=90;page_values(cur);check_brew_pixels();
 st->t_gp=96;bw_ns=true;bw_done_g=0;page_values(cur);check_brew_pixels();
 puts("PASS time, weight, progress bars and temperature partial redraws match full brew frames");
 finger(240,417,0,0,30);assert(bw_st==1);
 finger(240,417,0,0,90);assert(bw_st==3);
 assert(st->act==ACT_NONE);
 show(M_MIRROR);FRAME("mirror");
 show(M_PLSET);gl[cur].offset=0;TAP(205,133,M_PREINF);FRAME("preinfusion");
 check_key(159,383);check_key(240,395);TAP(159,383,M_PLSET);
 TAP(205,133,M_PREINF);TAP(240,395,M_HOME);
 pl_show_pi();fw_dll_redraw();check_key(240,400);TAP(240,400,M_HOME);
 show(M_SCHED);FRAME("schedule");check_key(159,383);check_key(240,395);
 ev_sc_add(NULL);assert(cur==M_SCHEDE);FRAME("schedule-edit");
 TAP(159,383,M_SCHED);TAP(240,395,M_HOME);
 show(M_SYSTEM);FRAME("system");gl_rows();
 for(int i=0;i<lv_obj_get_child_count(gl[M_SYSTEM].box);i++){
    lv_obj_t *row=lv_obj_get_child(gl[M_SYSTEM].box,i);
    assert(strcmp(lv_label_get_text(lv_obj_get_child(row,0)),"테마 설정"));
 }
 show(M_AOFF);TAP(161,233,M_AOFF);assert(g_prefs.auto_off_heat);
 if(g_prefs.aoff_screen)TAP(341,283,M_AOFF);
 TAP(92,154,M_AOFF);assert(!g_prefs.auto_off_min);
 drag_sample(92,154,true);drag_sample(269,154,true);
 assert(idle_drag==3&&!g_prefs.auto_off_min);
 drag_sample(269,154,false);assert(g_prefs.auto_off_min==30&&idle_drag==-1);
 TAP(345,105,M_AOFF);assert(g_prefs.auto_off_min==60);
 TAP(135,105,M_AOFF);assert(g_prefs.auto_off_min==30);
 FRAME("idle");check_key(159,383);check_key(240,395);check_key(321,383);
 bool heat=g_prefs.heat_on,steam=g_prefs.steam_on;
 TAP(240,331,M_AOFF);assert(!lv_obj_has_flag(idle_layer,LV_OBJ_FLAG_HIDDEN));
 FRAME("idle-clock");TAP(240,200,M_AOFF);assert(lv_obj_has_flag(idle_layer,LV_OBJ_FLAG_HIDDEN));
 TAP(341,283,M_AOFF);assert(g_prefs.aoff_screen);
 TAP(240,331,M_AOFF);FRAME("idle-dark");ts+=10001;idle_tick();
 assert(lv_obj_has_flag(idle_layer,LV_OBJ_FLAG_HIDDEN)&&!so_on);
 assert(heat==g_prefs.heat_on&&steam==g_prefs.steam_on&&st->act==ACT_NONE);
 TAP(341,283,M_AOFF);TAP(321,383,M_SYSTEM);show(M_AOFF);
 TAP(159,383,M_SYSTEM);show(M_AOFF);TAP(240,395,M_HOME);
 show(M_CLEAN);FRAME("maintenance");TAP(190,133,M_NUM);assert(N.set==alarm_level);
 for(int i=0;i<6;i++){TAP(72+(336*i+2)/5,266,M_NUM);assert(g_prefs.clean_alarm_l==CL_L[i]);}
 TAP(139,266,M_NUM);FRAME("alarm");check_key(159,383);check_key(240,395);
 TAP(375,202,M_NUM);assert(g_prefs.clean_alarm_l==50);
 TAP(105,202,M_NUM);assert(g_prefs.clean_alarm_l==25);
 TAP(159,383,M_CLEAN);TAP(190,133,M_NUM);TAP(240,395,M_HOME);
 const char *names[]={"coffee","steam-clean","drain","backflush"};
 int states[]={0,20,10,30};
 for(int k=0;k<4;k++){
    run_kind=k;run_st=states[k];run_was_going=false;show(M_RUN);update_run(st);
    FRAME(names[k]);check_key(159,383);check_key(240,395);
    assert(st->act==ACT_NONE);
 }
 st->clean_left_s=155;
 run_kind=1;run_st=21;update_run(st);FRAME("steam-run");
 run_kind=0;run_st=2;update_run(st);FRAME("paused");
 run_st=3;update_run(st);FRAME("finished");
 run_st=4;update_run(st);FRAME("stopped");
 run_kind=3;run_st=32;st->pressure=6;update_run(st);FRAME("backflush-run");
 st->pressure=0;st->clean_left_s=0;run_st=34;update_run(st);
 show(M_WATER);TAP(180,155,M_NUM);FRAME("flush-number");TAP(240,395,M_HOME);
 show(M_PLSET);gl[cur].offset=0;pl_show_pi();
 if(!pi_w.end)TAP(184,133,M_PREINF);
 TAP(188,313,M_NUM);TAP(375,202,M_NUM);assert(pi_dirty);TAP(240,395,M_HOME);assert(!pi_dirty);
 assert(neo_width(18,"수요일 · 출수/스팀 · 세척 알림 · 자동 꺼짐")>0);
 char frame[24];
 lv_obj_t *web_qr=mi_qr, *update_qr=d_code;
 lv_draw_buf_t *web_pixels=lv_canvas_get_draw_buf(web_qr), *update_pixels=lv_canvas_get_draw_buf(update_qr);
 assert(web_pixels && update_pixels);
 for(int i=0;i<8;i++){
    pl_theme_open(M_PLSET);finger(111+86*(i%4),194+88*(i/4),0,0,60);ts+=120;lv_timer_handler();
    assert(nk_th()==i&&!rb_note);
    assert(mi_qr==web_qr && lv_obj_get_parent(mi_qr)==mi_box && lv_canvas_get_draw_buf(mi_qr)==web_pixels);
    assert(d_code==update_qr && lv_obj_get_parent(d_code)==d_qr && lv_canvas_get_draw_buf(d_code)==update_pixels);
    assert(cur==M_PLTHEME&&pl_boot_style==PL_SIGNATURE);
    TAP(344,115,M_PLTHEME);
    sprintf(frame,"startup-%d-3",i);FRAME(frame);
    show(M_BOOT);pl_boot_pm=720;
    for(int style=0;style<3;style++){
        pl_boot_style=style;
        sprintf(frame,"startup-%d-%d",i,style);capture_live(frame);
        assert(rgb[150*480+100]==lv_color_to_u16(lv_color_hex(NIGHT)));
        uint16_t color=lv_color_to_u16(lv_color_hex(GOLD));
        int count=0;
        for(int j=0;j<480*480;j++)count+=rgb[j]==color;
        assert(count>100);
    }
    pl_boot_style=PL_SIGNATURE;
    show(M_WATER);sprintf(frame,"water-%d",i);FRAME(frame);
    assert(rgb[190*480+52]==lv_color_to_u16(lv_color_hex(NIGHT)));
    show(M_CLEAN);sprintf(frame,"clean-%d",i);FRAME(frame);
    show(M_PLSET);gl[cur].offset=0;pl_show_pi();sprintf(frame,"pi-%d",i);FRAME(frame);
    show(M_SYSTEM);show(M_AOFF);sprintf(frame,"idle-%d",i);FRAME(frame);
    assert(st->act==ACT_NONE);
 }
 show(M_HOME);ev_tw_edit(NULL);FRAME("weight-grid");
 for(int i=0;i<=10;i++){
    TAP(72+(336*i+5)/10,266,M_NUM);assert(N.v==10*i);
 }
 ev_bri(NULL);FRAME("brightness-grid");
 ev_fl(NULL);FRAME("flush-grid");
 ev_hw(NULL);FRAME("hot-grid");
 ev_bs_f(NULL);FRAME("flow-grid");
 puts("PASS flat settings, eight palettes, navigation and cleaning prompts");
 puts("PASS native LCD gestures, steam, menus, profile tabs, brew selection, edit, cancel and save");
 #undef TAP
 #undef FRAME
}
