/* Browser-only virtual hardware. Nothing here is linked into the device. */
#include "fw_dll_api.h"
#include "ports.h"
int sim_goals=-1; // smart shot mask (time=1, weight=2), -1 for native runs
#include "ui/ui_naoken.c"
#define API(f) __attribute__((export_name(#f)))
#define JS(f) __attribute__((import_module("sim"),import_name(#f)))
JS(read) int js_read(const char*,void*,int);
JS(write) int js_write(const char*,const void*,int);
JS(log) void js_log(const char*);
extern int fw_dll_start(const fw_host_t*);
extern void fw_dll_loop(void),fw_dll_redraw(void);
int pl_wifi_rssi(void){return -49;}
static bool save(const char *k,const void *d,size_t n){return js_write(k,d,n);}
static bool load(const char *k,void *d,size_t n){return js_read(k,d,n);}
static bool remove_key(const char *k){return js_write(k,NULL,0);}
static int wipe(void){return js_write("",NULL,0);}
static uint32_t now=10000,epoch;
static uint32_t time_ms(void){return now;}
static bool local_clock(int64_t *t){*t=(int64_t)epoch+now/1000;return true;}
static uint32_t random_word(void){return rand();}
static void identity(char *s,size_t n){snprintf(s,n,"PRIMUSDEMO");}
static hal_ota_t slot;
static const void *ota_mock(void){return &slot;}
static size_t mem(size_t *a,size_t *b){if(a)*a=8<<20;if(b)*b=8<<20;return 8<<20;}
static int finger_x,finger_y,touches,brightness;
static void light(int v){brightness=v;}
static bool finger(int *x,int *y){*x=finger_x;*y=finger_y;return touches!=0;}
static bool point(int i,int *x,int *y){return !i&&finger(x,y);}
static int count(void){return touches;}
static uint32_t pixels[480*480];
static int dirty;
static void flush(int x,int y,int w,int h,const uint16_t *a){
 for(int j=y;j<y+h;j++)for(int i=x;i<x+w;i++){
  int v=*a++,r=v>>11,g=(v>>5)&63,b=v&31;
  pixels[j*480+i]=0xff000000u|(r<<3)|(r>>2)|(g<<10)|(g>>4<<8)|(b<<19)|(b>>2<<16);
 }
 dirty=1;
}
static bool calibrated(int *lo,int *hi,bool *ok,float *m,float *b,bool *good,int *zero){
 *lo=200;*hi=3800;*ok=true;*m=.008f;*b=-3.0246f;*good=true;*zero=350;return true;
}
static int pad,knob=1;
static float bar,flow,cup,vol,wet,boiler=98,group=92,steam=175,resistance=1;
static int paddle_adc_sim(void){return 3800-36*pad;}
static int pressure_adc_sim(int *v){*v=lroundf((bar+3.0246f)/.008f);return 0;}
static bool connected_scale=true;
static uint32_t tared;
static bool weigh(float *v){*v=cup;return connected_scale;}
static void tare(void){cup=0;tared=now;}
static bool sample(void *v){
 *(hal_scale_sample_t*)v=(hal_scale_sample_t){.t=now,.g=cup,.seq=now/40,.tare_t=tared,.link=1};
 return connected_scale;
}
static bool scale_cmd(int c){if(c==HAL_SCC_TARE)tare();return connected_scale;}
static int scale_link(char *k,int n,int *bat){if(k&&n>0)snprintf(k,n,"Acaia");if(bat)*bat=85;return connected_scale?2:0;}
static int scan(void *p,int n){
 if(n<1||!connected_scale)return 0;
 *(hal_scale_dev_t*)p=(hal_scale_dev_t){.name="Primus Demo",.kind="Acaia",.addr={1,2,3,4,5,6},.rssi=-51,.seen_ms=now};return 1;
}
static int stage(int *err){if(err)*err=0;return connected_scale?HAL_SCS_LINKED:HAL_SCS_SEEK;}
static bool wifi=false;
static int wifi_status(int *reason){if(reason)*reason=0;return wifi?2:0;}
static void join(const char *ssid,const char *pw){wifi=true;}
static void wifi_off(void){wifi=false;}
static bool ip(uint32_t *v,uint32_t *m){*v=0xc000020au;*m=0xffffff00u;return wifi;}
static int networks(void *buf,int n){
 if(n<1)return 0;
 *(hal_wifi_ap_t*)buf=(hal_wifi_ap_t){.ssid="Primus Demo",.rssi=-49};return 1;
}
static int port(bool on){return on?80:0;}
static int board_write(const uint8_t *p,int n){return n;}
static float approach(float current,float target,float delta){
 return current+fminf(delta,fmaxf(-delta,target-current));
}
/* Synthetic first-order puck and boiler response. The original controller owns
 * the recipe, limits, transitions, stop reasons, tare and on-screen history. */
static void plant(float dt){
 const ctrl_status_t *s=ctrl_status();
 bool pour=ctrl_brewing_pour();
 bool brew=s->act==ACT_BREW;
 bool water=s->act==ACT_FLUSH||s->act==ACT_HOTWATER||s->act==ACT_CLEAN||s->act==ACT_TANKFILL;
 float prime=0,rate=0;
 if(brew){
  float target=fmaxf(0,s->setpoint);
  float drag=resistance*(1.75f+fminf(wet/9,1)*3.35f);
  if(pour){rate=target;prime=rate*.085f;}
  else if(s->sp_kind==SEG_FLOW){
   float limit=s->paddle_mode?g_prefs.max_pres:12;
   rate=fminf(target,limit/drag);prime=fminf(limit,rate*drag);
  }
  else{prime=fminf(12,target);rate=prime/drag;}
  if(s->bloom||s->phase==PH_PREINF_SOAK)prime=rate=0;
 }else{
  wet=0;
  if(water&&s->pump_out){rate=fminf(9,s->pump_out*.17f);prime=.4f;}
 }
 bar+=(prime-bar)*dt*5;
 flow+=(rate-flow)*dt*7;
 if(flow<.005f)flow=0;
 if(bar<.01f)bar=0;
 /* The inlet meter includes pump bypass at low pressure. Bypassed
  * water is not part of the mass delivered to the virtual cup. */
 float inlet=(brew&&s->setpoint>0&&!s->bloom&&s->phase!=PH_PREINF_SOAK)?fmaxf(flow,.45f):flow;
 vol+=inlet*dt;
 if(brew){wet+=flow*dt;cup+=flow*dt*(pour?1:fminf(1,wet/6));}
 if(s->act==ACT_HOTWATER)cup+=flow*dt;
 if(s->state!=MS_BOOT){
  boiler=approach(boiler,s->tgt_hw>0?s->tgt_hw:26,dt*(s->tgt_hw?3:.35f));
  group=approach(group,s->tgt_gp>0?s->tgt_gp:26,dt*(s->tgt_gp?2:.25f));
  steam=approach(steam,s->tgt_st>0?s->tgt_st:26,dt*(s->tgt_st?5:.5f));
 }
}
static int board_read(uint8_t *buf,int n){
 static uint32_t sent;
 static uint8_t out[PROTO_RESP_LEN];
 static int pos=PROTO_RESP_LEN;
 if(pos==PROTO_RESP_LEN){
  if(now-sent<40)return 0;
  sent=now;pos=0;
  const ctrl_status_t *s=ctrl_status();
  proto_resp_t r={.ac=1,.level=3370,.t_hw=lroundf(boiler),.t_gp=lroundf(group),.t_st=lroundf(steam),
   .in1=s->on_hw,.in2=s->on_gp,.in3=s->on_st,.in4='0',.echo23=knob,
   .flow=flow,.flow_cnt=(uint16_t)(uint32_t)(vol/.4878f)};
  proto_resp_encode(&r,out);
 }
 if(n>PROTO_RESP_LEN-pos)n=PROTO_RESP_LEN-pos;
 memcpy(buf,out+pos,n);pos+=n;return n;
}
static int reboot;
static void restart_sim(void){reboot=1;}
API(start) int start(uint32_t unix_s){
 host.millis=time_ms;host.wall_ms=time_ms;host.ota=ota_mock;host.random=random_word;host.device_id=identity;
 host.psram_size=mem;host.psram_alloc=malloc;host.psram_free=free;host.log=js_log;host.lcd_flush=flush;
 host.scale_sample=sample;host.scale_command=scale_cmd;host.scale_link=scale_link;host.scale_weight=weigh;
 host.scale_tare=tare;host.scale_scan=scan;host.scale_stage=stage;
 host.store_save=save;host.store_load=load;host.store_remove=remove_key;host.store_erase_all=wipe;
 host.nvs_nk_read=load;host.nvs_nk_write=save;
 host.clock=local_clock;host.touch_count=count;host.touch=finger;host.touch_point=point;host.backlight=light;
 host.nvs_cal=calibrated;host.pressure_adc_try=pressure_adc_sim;host.paddle_adc=paddle_adc_sim;
 host.mb_write=board_write;host.mb_read=board_read;host.restart=restart_sim;
 host.wifi_scan_result=networks;host.wifi_status=wifi_status;host.wifi_join=join;host.wifi_off=wifi_off;host.wifi_ip=ip;host.mirror_serve=port;
 prefs_t p;
 if(!load("prefs",&p,sizeof p)){
  prefs_defaults(&p);p.heat_on=true;p.steam_keep=true;p.steam_on=true;p.theme=1;p.steam_power=5;p.max_flow=4.3f;
  save("prefs",&p,sizeof p);
  uint8_t m=6;save("thm6",&m,1);m=4;save("thm4",&m,1);uint8_t mask=7;save("pl-temp",&mask,1);uint8_t layout=1;save("pl-steam-ui",&layout,1);
 }
 epoch=unix_s-25;
 fw_dll_start(&host);
 return (int)pixels;
}
API(advance) int advance(int ms){
 while(ms>0){int d=ms>10?10:ms;ms-=d;now+=d;plant(d*.001f);fw_dll_loop();
  if(sim_goals>=0&&ctrl_status()->act!=ACT_BREW&&cur!=M_BREW)sim_goals=-1;}
 int f=dirty;dirty=0;return f;
}
API(tap) void tap_sim(int x,int y,int down){
 finger_x=x;finger_y=y;touches=down;
 lv_indev_read(lv_indev_get_next(NULL));
}
API(control) void control(int id,int v){
 if(id==0)pad=v;
 if(id==1)knob=knob==1?2:1;
 if(id==2)tare();
 if(id==3)connected_scale=v;
 if(id==4)resistance=v*.01f;
 if(id==5)prefs_flush();
}
static float fields[32];
API(state) float *sim_state(void){
 const ctrl_status_t *s=ctrl_status();
 float vals[]={now*.001f,s->state,s->act,s->err,s->pressure,ctrl_flow_disp(),cup,s->t_hw,s->t_gp,s->t_st,
  s->setpoint,s->sp_kind,s->paddle_mode,s->brew_s,ctrl_steam_running(),s->pump_out,g_prefs.ctrl_mode,
  g_prefs.max_pres,g_prefs.max_flow,g_prefs.target_weight,g_prefs.scale_off,brightness,reboot,g_prefs.heat_on,
  g_prefs.steam_on,ctrl_brewing_pour(),s->phase,bw_st,g_prefs.brew_temp,g_prefs.steam_power,s->scale,s->preheat_pct};
 memcpy(fields,vals,sizeof vals);return fields;
}
API(screen) const char *sim_screen(void){return ui_naoken_screen_name(cur);}
API(profile) const char *sim_profile(void){return g_profiles[g_prefs.profile].name;}
API(reason) const char *sim_reason(void){return ctrl_status()->stop_reason;}
static int radio_on;
void hal_wifi_power(bool on){radio_on=on;if(!on)wifi_off();}
int hal_wifi_radio(void){return radio_on;}
void ctrl_water_info(ctrl_water_t *w){memset(w,0,sizeof *w);w->lvl_min=3370;}
API(shortcut) int quick(int cmd){
 if(cur!=M_HOME||ask_o||so_on||ctrl_status()->act!=ACT_NONE||pad)return 0;
 switch(cmd){
 case 1:home_edge_open();break;
 case 2:ev_h_prof(NULL);break;
 case 3:ev_h_set(NULL);break;
 case 4:ev_h_prof(NULL);p_tab=TAB_HIST;p_hk=0;prof_values();break;
 case 5:show(M_SMART);break;
 case 6:
  if(!hv.pf||ctrl_steam_running())return 0;
  pl_toggle_pi();pl_home_update(ctrl_status());break;
 default:return 0;
 }
 return 1;
}
#include "view.inc"

// Desktop wheel input shares the list's drag bounds and invalidation path.
API(wheel) void sim_wheel(int dy){
 if(strcmp(view_name(),"List")||gs.active)return;
 lv_anim_delete(&gl[cur],gl_shift);
 gl_shift(&gl[cur],gl[cur].offset+dy);
}

// Browser carousel navigation reuses the existing selection handlers.
API(selectCard) void select_card(int index){
 if(ov_o||so_on||rb_note||confirm_wait)return;
 if(cur==M_PROF){
  if(index==-1&&p_tab!=TAB_HIST&&!pv.empty)po_open();
  else if(index>=0&&index<card_count())p_step(index-card_index());
 }else if(cur==M_BREWING&&!bw_st&&index>=0&&index<3){
  bw_pre_go(g_prefs.br_preset>2?index+1:index-g_prefs.br_preset);
 }
}

API(smartRun) void smart_run(int mask){
 if(cur!=M_SMART||mask<0||mask>3||ov_o||so_on||ctrl_status()->act!=ACT_NONE)return;
 sim_goals=mask;
 pl_smart_go(NULL);
 if(ctrl_status()->act!=ACT_BREW)sim_goals=-1;
}
API(smartMask) int smart_mask(void){return sim_goals;}

// Reuse the native handlers for the press, drag and timeline controls.
API(pourAction) void pour_action(int action,int value){
 if(ov_o||so_on||rb_note||confirm_wait||(cur!=M_BREWING&&cur!=M_BRSTEP))return;
 if(action==1&&bw_st==0){
  if(value<0){bw_rim_tap();return;}
  if(value<70||value>98)return;
  if(cur==M_BRSTEP)bs_tm_set(value);else bw_tmp(value);
  page_values(cur);
 }else if(action==2&&value>=0&&value<bp()->n){
  if(cur==M_BRSTEP)bs_sel(value);
  else if(bw_st==0&&value>=bw_view()&&value<bw_view()+ww_n())ww_tap(value-bw_view());
 }else if(action==3&&(value==1||value==-1)){
  if(cur==M_BREWING)bw_shift(value);else bs_sel(bw_edit+value);
 }
}
