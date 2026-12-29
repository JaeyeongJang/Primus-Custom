// Browser-only, read-only lens. Both designs drive the same LVGL targets.
// Return the native frame for protected dialogs and special service pages.
API(view) const char *view_name(void){
 if(so_on||rb_note||confirm_wait)return "Native";
 if(ov_o){
  if(ask_o==ov_o&&ov_fn==menu_draw)return "Menu";
  if(ask_o==ov_o&&!ov_fn)return "Question";
  return "Native";
 }
 if(cur==M_PLSET || (gl[cur].box && gp[cur].more==gl_page && !gp[cur].nb)){
  gl_rows();return "List";
 }
 return ui_naoken_screen_name(cur);
}
static lv_obj_t *view_row(int i){
 if(cur==M_PLSET||!gl[cur].box||i<0||i>GL_N)return NULL;
 return gl_r[i];
}
// Read previews by index without changing the active profile or history.
static int card_count(void){
 int idx[PROFILE_COUNT];
 return p_tab==TAB_HIST?mk_hist_count():prof_shown(idx);
}
static int card_index(void){return p_tab==TAB_HIST?p_hk:p_k;}
static const profile_t *card_profile(int k){
 int idx[PROFILE_COUNT];
 return k>=0&&k<prof_shown(idx)?&g_profiles[idx[k]]:NULL;
}
static const mk_shot_t *view_shot(int k){
 if(cur==M_BREW)return b_shot(bv.run);
 if(cur==M_PROF&&p_tab==TAB_HIST&&k>=0&&k<mk_hist_count())return mk_hist_get(k);
 return NULL;
}
#include "../firmware/lcd/caramel/ticks.inc"
API(number) float view_num(int k,int i){
 switch(k){
 // Theme, sensors and home gesture previews
 case 0:return nk_th();
 case 1:return pl_sensors;
 case 2:return hp.cell==0?hp.temp:g_prefs.brew_temp;
 case 3:return hp.cell==2?hp.steam:g_prefs.steam_power;
 case 4:return h_max();
 case 5:return hp.cell==1?hp.tw:mk_dose();
 case 125:return sim_weight_paused&&!mk_dose()&&hp.cell!=1?g_prefs.tw_last:0;
 case 131:return pl_coffee_eta.seconds;
 case 132:return pl_steam_eta.seconds;
 case 133:return ctrl_steam_elapsed_s();
 case 134:return ctrl_steam_display_s();
 case 126:return PL_HOME_HOLD_MS;
 // Use the controller's timing, including ramps, for both preview and playback.
 case 127:return bw_tend(bp());
 case 128:return bw_st ? ((bw_st==1?hal_millis():bw_t1)-bw_t0)*.001f : 0;
 case 129:return cur==M_BRSTEP&&bs_ri_max()>0;
 case 6:return hv.can;
 case 7:return pl_boiler_arc(ctrl_status())/82.f;
 case 8:return pl_steam_arc(ctrl_status())/82.f;
 case 9:return pl_direction;
 // Value editor and layout
 case 10:return N.v;
 case 98:return N.set==sm_set_s?1:N.set==sm_set_g?2:0;
 case 11:return N.min;
 case 12:return N.max;
 case 13:return N.step;
 case 130:{
  pl_ticks_t t=pl_ticks(N.min,N.max,N.step,N.gap,N.set==bs_t_set,n_top_txt!=NULL);
  return i<0||i>=t.count?t.count:t.value[i];
 }
 case 113:return N.gap;
 case 114:return N.set==bs_t_set;
 case 14:return N.set==pl_purge_edit?6:N.set==set_brew_temp?1:N.set==set_steam?2:N.set==set_maxp?3:N.set==set_maxf?4:N.set==set_tw?5:0;
 case 15:return pl_slider_active();
 case 16:return n_has_def;
 case 17:return pl_home_layout;
 case 18:return pl_layout_tab;
 case 19:return hv.pf;
 // Scroll viewport and visible rows
 case 20:return cur==M_PLSET;
 case 21:return gl_top();
 case 22:return gl_step();
 case 23:return cur==M_PLSET?gl_top()-gl[cur].offset:gl_y0();
 case 24:return gl[cur].offset;
 case 25:return gl_limit();
 case 26:return gl_height();
 case 27:return cur==M_PLSET?pl_index_count():GL_N+1;
 case 28:return view_row(i)&&gl_dim(lv_obj_get_child(view_row(i),0));
 case 29:return view_row(i)&&lv_obj_has_flag(lv_obj_get_child(view_row(i),1),LV_OBJ_FLAG_USER_2);
 // Profiles, espresso and brewing
 case 30:return p_tab;
 case 36:return card_index();
 case 37:return card_count();
 case 97:{nk_pi_t pi;mk_prof_get_pi(g_prefs.profile,&pi);return pi.end!=0;}
 case 31:return pv.empty;
 case 32:return pv.prev;
 case 33:return pv.next;
 case 34:return pv.plus;
 case 35:return pv.fav;
 case 38:return bv.run;
 case 39:return bv.ws;
 case 40:return g_prefs.br_preset;
 case 41:return bp()->temp;
 case 42:return bp_total(bp());
 case 43:return bp()->n;
 case 44:return cur==M_BRSTEP?bw_w0(bp(),bw_edit):wv.w0;
 case 45:return cur==M_BRSTEP?bw_edit:wv.i;
 case 46:return bp()->g[i];
 case 47:return bp()->flow[i];
 case 48:return bp()->start_s[i];
 case 49:return wv.can;
 case 50:return menu_n;
 case 51:return ov_back;
 case 52:return ov.acc;
 case 53:return pi_w.end;
 case 54:return pi_w.method;
 case 55:return g_prefs.sm_s;
 case 56:return g_prefs.sm_g;
 case 57:return pl_ready();
 case 58:return pi_mode;
 case 59:return BW_WIN;
 case 60:return wv.h[i];
 case 61:return BR_POURS;
 case 63:return nk_mirror_on();
 case 64:return nk_mirror_ctl();
 case 135:return nk_mirror_saved();
 case 136:return !ov_o&&nk_mirror_on()&&(cur==M_MIRROR||(cur==M_APP&&mi_devices));
 case 137:{
  pl_device_t rows[PL_DEVICE_ROWS];
  return nk_mirror_devices(rows)&&rows[0].pending?nk_mirror_code(rows[0].id):0;
 }
 case 138:return cur==M_APP&&mi_devices;
 case 139:return cur==M_APP&&mi_devices?lv_obj_get_scroll_y(mi_list):0;
 case 140:return i>=0&&i<PL_DEVICE_ROWS&&mi_shown[i].id?(mi_shown[i].pending?1:2):0;
 // Espresso step editor
 case 68:return E.n;
 case 69:return e_sel;
 case 70:return e_first;
 case 71:return e_last();
 case 72:return E.n<MK_SEG_MAX;
 case 73:return e_x(e_t0(i));
 case 74:return E.tgt[i];
 case 75:return E.ramp[i]/e_w_of(i);
 case 76:return e_max();
 case 77:return E.kind==SEG_FLOW;
 case 78:return wv.ns;
 case 79:return e_span();
 case 81:return gp[cur].dim;
 case 82:return g_prefs.auto_off_min;
 case 83:return g_prefs.auto_off_heat;
 case 84:return g_prefs.aoff_screen;
 case 85:return sc_sel;
 case 86:return SE.n;
 case 87:return se()->h;
 case 88:return se()->m;
 case 89:return se()->days;
 case 90:return se()->flags;
 case 91:return se()->temp;
 case 94:return b_goal(b_shot(bv.run),bv.run);
 case 95:return mk_scale_time_only();
 case 96:return pl_cert_page;
 case 99:return so_on;
 case 100:{int64_t t=0;hal_clock(&t);return t%60;}
 case 101:return ck.warn;
 case 102:return N.back==M_SYSTEM||N.back==M_EXTRACT||N.back==M_WATER||N.back==M_CLEAN||N.back==M_SCALE||N.back==M_SCHEDE||(N.back==M_PREINF&&!pi_mode);
 case 103:return nk_log_on();
 case 105:return gl_n;
 // The maintenance page uses the current service state and native keys.
 case 106:return run_kind;
 case 107:return run_st;
 case 108:return ru.win;
 case 109:return ru.rd;
 case 110:return ru.dim;
 case 111:return run_water();
 case 112:return ctrl_status()->clean_left_s;
 // Read the same key bounds and composed labels as the native keyboard.
 case 115:case 116:case 117:{
  int x,y,width;
  if(cur!=M_PNAME||i<0||i>33||(i>25&&i<30)||!tx_rect(i,&x,&y,&width))return -1;
  return k==115?x:k==116?y:width;
 }
 case 118:return tx_hot;
 case 119:return tx_mode;
 case 120:return cur==M_PNAME?tx_len():0;
 case 121:return tx_warn;
 case 122:return tx_ascii;
 case 123:return cur==M_PNAME&&tx_done==pn_check?sizeof g_profiles[0].name-1:0;
 case 124:return cur==M_PNAME?tx_max:0;
 case 104:return N.set==sim_alarm?6:N.set==sim_reaction?3:0;
 }
 return 0;
}
API(word) const char *view_word(int k,int i){
 const mk_shot_t *h;
 switch(k){
 case 0:return hv.l1;
 case 1:return hv.l2;
 case 2:return pl_dirs[pl_direction];
 case 3:return N.set==bs_ri_set?"램프업 시간":N.title;
 case 71:
  if(cur!=M_NUM||(N.back!=M_BRSTEP&&N.back!=M_BREWING))return "";
  if(N.set==bs_ri_set)return n_sub_txt;
  if(N.set==bs_tm_set||N.back==M_BREWING)
   return fmt("보일러 %.0f°  ·  그룹헤드 %.0f°",(double)ctrl_status()->t_hw,(double)ctrl_status()->t_gp);
  return fmt("약 %.0f초 주입  ·  총 %.0f g",(double)bw_dur(bp(),bw_edit),(double)bp_total(bp()));
 case 4:
  if(N.set==sim_alarm)return fmt("%d",CL_L[(int)N.v]);
  if(N.set==sim_reaction)return REACT_T[(int)N.v];
  return num_txt(N.v);
 case 52:return N.set==sim_alarm?fmt("%d",CL_L[i]):REACT_T[i];
 case 5:return N.unit;
 case 64:return N.zero_txt;
 case 65:return n_top_txt;
 case 67:return cur==M_PNAME?tx_line():"";
 case 70:return cur==M_PNAME?tr(tx_title):"";
 case 68:{
  static char name[140];
  if(cur!=M_PNAME||tx_ascii)return "";
  tx_text(name,sizeof name);
  return name;
 }
 case 69:{
  static char u[8];
  if(cur!=M_PNAME||i<0||i>25)return "";
  uint32_t c=tx_code(i);
  if(!c)return "";
  u[tx_put(u,c)]=0;
  return u;
 }
 case 66:
  if(N.back==M_PREINF)return pi_w.end==2?"프리인퓨전 · 누적량":"프리인퓨전 · 시간";
  if(N.back==M_SYSTEM)return "시스템";
  if(N.back==M_WATER)return "출수/스팀";
  if(N.back==M_BRSTEP||N.back==M_BREWING){
   const char *preset=fmt("프리셋 %d",g_prefs.br_preset+1);
   if(N.back==M_BREWING||N.set==bs_tm_set)return preset;
   return fmt("%s · %s",preset,pour_name(bw_edit));
  }
  return "";
 case 6:return n_sub_dose>0?fmt("%.1f g · 1 : %.2f",(double)n_sub_dose,(double)N.v/n_sub_dose):n_sub_txt;
 case 7:return num_txt(n_def);
 case 8:return cur==M_PLSET?"설정":gl[cur].title;
 case 9:return cur==M_PLSET?"":gl[cur].sub;
 case 10:return cur==M_PLSET?pl_titles[i]:view_row(i)?lv_label_get_text(lv_obj_get_child(view_row(i),0)):"";
 case 11:return cur==M_PLSET?pl_summary(i):view_row(i)?lv_label_get_text(lv_obj_get_child(view_row(i),1)):"";
 case 12:return cur==M_SCHED?gl_foot:"";
 case 46:{
  if(cur!=M_PROF||i<0||i>=card_count())return "";
  if(p_tab==TAB_HIST){const mk_shot_t *shot=view_shot(i);return shot&&shot->name[0]?shot->name:"수동 추출";}
  return card_profile(i)->name;
 }
 case 13:return pv.name;
 case 14:return pv.sub;
 case 15:return pv.val;
 case 16:h=view_shot(card_index());return h&&h->name[0]?h->name:"수동 추출";
 case 17:{const char *t;b_top_line(ctrl_status(),bv.run,&t);return t;}
 case 18:return bv.l2;
 case 19:return bv.big;
 case 20:return bv.pv;
 case 21:return bv.fv;
 case 22:return bv.wv;
 case 47:return ck.date;
 case 48:return ck.time;
 case 49:return ck.sub[0]?ck.sub:ck.next;
 case 50:return ck.temp;
 case 51:return lv_label_get_text(i_text);
 case 53:return lv_label_get_text(sr_name);
 case 54:return lv_label_get_text(sr_model);
 case 55:return lv_label_get_text(sr_state);
 case 56:return lv_label_get_text(sr_hint);
 case 57:return ru.title;
 case 58:return ru.t;
 case 59:return ru.sub;
 case 60:return ru.val;
 case 61:return ru.unit;
 case 62:return !ru.c?"":ru.c==&dm_stop?"stop":ru.c==&dm_pause?"pause":
                ru.c==&dm_play?"play":ru.c==&dm_next?"next":"check";
 case 63:return !ru.r?"":ru.r==&dm_again?"repeat":"next";
 case 23:return wv.l1;
 case 24:return wv.g;
 case 25:return wv.tm;
 case 26:return menu_title;
 case 27:return menu_items[i].t;
 case 28:return lv_label_get_text(ask_title);
 case 29:return lv_label_get_text(ask_text);
 case 30:{dcell_t c={0};pw_get(i-2,&c);return fmt("%s %s",c.val,i==2?(pi_w.method?"mL/s":"bar"):i==3&&pi_w.end==2?"mL":"초");}
 case 31:{dcell_t c={0};bc_get(i,&c);return fmt("%s · %s",c.name,c.val);}
 case 32:return sv.l2;
 case 33:return pl_reading(ctrl_status(),i);
 case 40:return gp[cur].c==&dm_search?"search":gp[cur].c==&dm_next?"next":gp[cur].c?"check":"";
 case 41:return gp[cur].r==&dm_trash?"trash":gp[cur].r?"more":"";
 case 42:return lv_label_get_text(mi_st);
 case 43:return lv_label_get_text(mi_adr);
 case 44:return lv_label_get_text(mi_pinv);
 case 45:return lv_label_get_text(mi_state);
 case 72:return lv_label_get_text(mi_sub);
 case 73:return i>=0&&i<PL_DEVICE_ROWS&&mi_shown[i].id?mi_name(mi_shown[i]):"";
 case 35:return ed_title();
 case 36:case 37:{dcell_t c={0};ew_get(i,&c);return fmt("%s",k==36?c.name:c.val);}
 case 38:return pour_name(i);
 case 39:{dcell_t c={0};bc_get(i,&c);return fmt("%s",c.val);}
 case 34:{float fd,end;int hold;bool full;
  if(mk_smart_plan(g_prefs.sm_s,g_prefs.sm_g,&fd,&end,&hold,&full)&&full)
    return fmt("첫 방울 %.1f초 · 예상 %.1f초",(double)fd,(double)end);
  return "목표 경로 · 기록 수집 중";}
 }
 return "";
}
// n, duration, goal, final weight, then [seconds, bar, flow, target bar, target flow].
API(trace) float *view_trace(int index){
 static float data[4+5*MK_HIST_PTS];
 const mk_shot_t *h=view_shot(index);
 memset(data,0,4*sizeof(float));
 if(h){
  data[0]=h->n;data[1]=h->dur_s;data[2]=b_goal(h,cur==M_BREW&&bv.run);data[3]=h->final_g;
  for(int i=0;i<h->n;i++){
   float *p=data+4+5*i;
   p[0]=h->t[i]*.01f;p[1]=h->p[i]*.01f;p[2]=h->f[i]*.01f;
   p[3]=p[4]=-1;if(h->sp[i]>0)p[3+(h->spk[i]&1)]=h->sp[i]*.01f;
  }
 }else if(cur==M_PROF&&p_tab!=TAB_HIST&&card_profile(index)){
  const profile_t *pr=card_profile(index);float d=profile_duration(pr);
  data[0]=144;data[1]=d;
  for(int i=0;i<144;i++){
   float *p=data+4+5*i;uint8_t kind=0;float v=0;
   p[0]=d*i/144;profile_setpoint(pr,p[0],&kind,&v);
   p[1]=p[2]=p[3]=p[4]=-1;p[1+(kind==SEG_FLOW)]=v;
  }
 }
 return data;
}

// Temperature, total grams, step count, then triples of start, grams and flow.
// Temperature, total grams, count, duration, then [start, duration, flow, ramp in, ramp out].
API(pourCard) float *pour_card(int index){
 static float data[4+5*BR_POURS];
 if(cur!=M_BREWING||index<0||index>=3)return NULL;
 const br_preset_t *p=&BP.p[index];
 data[0]=p->temp;data[1]=bp_total(p);data[2]=p->n;data[3]=bw_tend(p);
 for(int j=0;j<p->n;j++){
  int k=4+5*j;
  data[k]=p->start_s[j];data[k+1]=bw_dur(p,j);data[k+2]=p->flow[j];
  data[k+3]=p->ri[j];data[k+4]=p->ro[j];
 }
 return data;
}
