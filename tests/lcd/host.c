#include "fw_dll_api.h"
#include "ui/ui_naoken.c"
#include <assert.h>
#include <signal.h>
#include <execinfo.h>
#include <unistd.h>
int pl_wifi_rssi(void){return -55;}
void crash(int s){void *bt[32];int n=backtrace(bt,32);backtrace_symbols_fd(bt,n,2);_exit(1);}
static uint16_t rgb[480*480];
static uint32_t ts=10000;
static uint32_t ms(void){return ts;}
static uint32_t zero(){return 0;}
static int adc(int *val){*val=300;return 0;}
static uint32_t rnd(void){return rand();}
static hal_ota_t ot;
static const void* ota_host(void){return &ot;}
static size_t ps(size_t *a,size_t *b){if(a)*a=8<<20;if(b)*b=8<<20;return 8<<20;}
static void logline(const char *s){fprintf(stderr,"%s\n",s);}
static void flush(int x,int y,int w,int h,const uint16_t *a){
 for(int j=0;j<h;j++)memcpy(rgb+(j+y)*480+x,a+w*j,w*2);
}
static void did(char *out,size_t n){snprintf(out,n,"LCDPREVIEW");}
extern int fw_dll_start(const fw_host_t*);
extern void fw_dll_redraw(void);
static bool captured[M_N];
/* Resolve live LVGL targets without invoking an action. */
static unsigned aligned;
static void check_key(int x,int y) {
 lv_point_t point={x,y};
 lv_obj_t *key=lv_indev_search_obj(ask_o?ask_o:lv_screen_active(),&point);
 assert(key);
 lv_area_t a;
 lv_obj_get_coords(key,&a);
 if((a.x1+a.x2+1)/2!=x || (a.y1+a.y2+1)/2!=y){
   fprintf(stderr,"page %d expected (%d,%d), found %d,%d - %d,%d\n",cur,x,y,(int)a.x1,(int)a.y1,(int)a.x2,(int)a.y2);
   abort();
 }
 aligned++;
}
static void snap(const char *name,int id){
 captured[id]=true;
 ts+=100;show(id);assert(cur==id);
 for(int k=0;k<3;k++){ts+=20; page_values(id);dp_all();lv_obj_invalidate(lv_screen_active());fw_dll_redraw();}
 if(ask_o){
  if(!strcmp(name,"choices"))check_key(240,400);
  if(!strcmp(name,"confirm")){check_key(159,383);check_key(240,395);}
 }else if(pl_gp[id].back){
  if(!gp[id].nb && !gp[id].c && !gp[id].r)check_key(240,400);
  else{
   if(!gp[id].nb)check_key(159,383);
   if(gp[id].c)check_key(240,395);
   if(gp[id].r)check_key(321,383);
  }
 }else switch(id){
  case M_HOME: case M_PROF: case M_SMART: case M_EDIT: case M_SCHEDE: case M_PNAME:
   check_key(159,383);check_key(240,395);check_key(321,383);break;
  case M_BREW: case M_RUN:
   check_key(159,383);check_key(240,395);
   if(id==M_BREW && !bv.run)check_key(321,383);
   break;
  case M_BREWING: case M_BRSTEP:
   check_key(159,405);check_key(240,417);
   if(id==M_BREWING&&!bw_st)check_key(321,405);
   break;
  case M_PLTHEME:case M_PLSET:check_key(240,400);break;
  case M_NUM: case M_PLTEMP: case M_PREINF:check_key(240,400);break;
 }
 FILE *f=fopen(name,"wb");fwrite(rgb,2,480*480,f);fclose(f);
}
static bool zero_paddle=true;
bool __wrap_ctrl_paddle_at_zero(void){return zero_paddle;}
float __wrap_ctrl_paddle_cmd(void){return 0;}
static float fake_g;
static uint16_t fake_flow[CTRL_HIST];
const uint16_t *__wrap_ctrl_flow_disp_hist(void){return fake_flow;}
#ifdef PL_PERF_TEST
static float perf_flow;
float __wrap_ctrl_flow_disp(void){return perf_flow;}
#else
float __wrap_ctrl_flow_disp(void){return fake_flow[150]*.01f;}
#endif
static int tares,sample_age;
static uint32_t scale_tare_at,scale_link;
#ifdef PL_SMART_REPLAY
void replay_frame(int age, uint32_t link, uint32_t tare)
{
 sample_age=age;scale_link=link;scale_tare_at=tare;
}
#endif
static bool no_sample,pending;
static bool sample(void *s){
 *(hal_scale_sample_t*)s=(hal_scale_sample_t){.t=ts-sample_age,.g=fake_g,.seq=ts,.link=scale_link,.tare_pending=pending,.tare_t=scale_tare_at};
 return !no_sample;
}
static bool send_scale(int cmd){
#if defined(PL_AUTO_TARE_TEST) || defined(PL_SMART_REPLAY) || defined(PL_STEAM_TEST)
 if(cmd==HAL_SCC_TIMER_START || cmd==HAL_SCC_TIMER_STOP)return true;
 scale_tare_at=ts;
#endif
 assert(cmd==HAL_SCC_TARE);tares++;return true;
}
static int linkscale(char *k,int n,int *bat){if(k&&n>0)snprintf(k,n,"BLE");if(bat)*bat=80;return 2;}
static bool local_clock(int64_t *t){*t=1796941818;return true;}
/* A fresh RAM-only store. No persistence or host machine files. */
static struct {char key[64];size_t size;void *data;} items[64];
static bool reject_device_save,reject_mass_save;
static unsigned device_writes;
static bool save_item(const char *key,const void *data,size_t size){
 if(reject_mass_save&&!strncmp(key,"plw",3))return false;
 if(!strcmp(key,"pl_clients2")){
  if(reject_device_save)return false;
  device_writes++;
 }
 for(int i=0;i<64;i++){
  if(items[i].data&&strcmp(items[i].key,key))continue;
  void *mem=malloc(size);if(!mem)return false;
  memcpy(mem,data,size);free(items[i].data);items[i].data=mem;items[i].size=size;
  snprintf(items[i].key,sizeof items[i].key,"%s",key);return true;
 }
 return false;
}
static bool load_item(const char *key,void *data,size_t size){
 for(int i=0;i<64;i++)if(items[i].data&&!strcmp(items[i].key,key)&&size==items[i].size){
  memcpy(data,items[i].data,size);return true;
 }
 return false;
}
static bool remove_item(const char *key){
 for(int i=0;i<64;i++)if(items[i].data&&!strcmp(items[i].key,key)){
  free(items[i].data);memset(&items[i],0,sizeof items[i]);return true;
 }
 return false;
}
static int contacts,tx,ty;
static int count(void){return contacts;}
static bool touch(int *x,int *y){*x=tx;*y=ty;return contacts!=0;}
static bool point(int i,int *x,int *y){return i==0&&touch(x,y);}
static void finger(int x,int y,int dx,int dy,int hold){
 lv_indev_t *in=lv_indev_get_next(NULL);assert(in);
 ts+=650;page_values(cur);fw_dll_redraw();
 tx=x;ty=y;contacts=1;
 for(int i=0;i<hold;i+=10){ts+=10;lv_indev_read(in);}
 if(dx||dy)for(int i=1;i<=6;i++){tx=x+i*dx/6;ty=y+i*dy/6;ts+=10;lv_indev_read(in);}
 contacts=0;ts+=10;lv_indev_read(in);
 fprintf(stderr,"Touch %d,%d %+d,%+d -> page %d\n",x,y,dx,dy,cur);
}
#include "interaction.inc"
#include "steam_slider.inc"
#include "home_values.inc"
#include "themes.inc"
#include "catalog.inc"
#include "ota.inc"
#ifdef PL_COMPAT_TEST
#include "compat_store.inc"
#endif
static void local_actions(ctrl_status_t *st){
 show(M_HOME);
 const char *why=NULL;
 int e=g_prefs.profile,b=g_prefs.br_preset;
 const int other=mk_prof_at(e==mk_prof_at(0)?1:0);
 int next=(b+1)%3;
 assert(!pl_local_action("pick",other,&why)&&g_prefs.profile==other);
 assert(!pl_local_action("preset",next,&why)&&g_prefs.br_preset==next);
 assert(pl_local_action("pick",PROFILE_COUNT,&why)&&g_prefs.profile==other);
 assert(pl_local_action("preset",3,&why)&&g_prefs.br_preset==next);
 assert(!pl_local_action("pick",e,&why)&&!pl_local_action("preset",b,&why));
 assert(pl_local_action("start",0,&why)&&pl_local_action("heat",1,&why));
 assert(pl_local_action("tare",1,&why));
 zero_paddle=false;assert(pl_local_action("pick",other,&why));zero_paddle=true;
 contacts=1;assert(pl_local_action("preset",next,&why));contacts=0;
 st->act=ACT_BREW;assert(pl_local_action("tare",0,&why));st->act=ACT_NONE;
 st->err=1;assert(pl_local_action("pick",other,&why));st->err=0;
 st->link_ok=0;assert(pl_local_action("preset",next,&why));st->link_ok=1;
 show(M_PLSET);assert(pl_local_action("tare",0,&why));show(M_HOME);
 no_sample=true;assert(pl_local_action("tare",0,&why));no_sample=false;
 sample_age=501;assert(pl_local_action("tare",0,&why));sample_age=0;
 pending=true;assert(pl_local_action("tare",0,&why));pending=false;
 assert(!tares&&!pl_local_action("tare",0,&why)&&tares==1);
 assert(pl_local_action("tare",0,&why)&&tares==1);
 assert(g_prefs.profile==e&&g_prefs.br_preset==b&&st->act==ACT_NONE&&cur==M_HOME);
 puts("PASS native profile and brewing selections, one HAL tare, lockouts and duplicate rejection");
}
static bool local_ip(uint32_t *ip,uint32_t *mask){
 *ip=0xc000020au;*mask=0xffffff00u;return true; /* simulator 192.0.2.10 */
}
static int local_port(bool on){return on?80:0;}
#ifndef PL_PREVIOUS_OTA
#include "local_web.inc"
#ifdef PL_STEAM_TEST
#include "web_motion.inc"
#endif
#include "web_pipe.inc"
#endif
#ifdef PL_CARAMEL_TEST
#include "caramel.inc"
#endif
#ifdef PL_PERF_TEST
#include "../performance/lcd.inc"
#endif
int main(){
 signal(SIGSEGV,crash);signal(SIGABRT,crash);
 fw_host_t host={.abi=FW_DLL_ABI};
 for(void **p=(void**)&host.millis;p<=(void**)&host.mirror_serve;p++)*p=zero;
 host.millis=ms;host.wall_ms=ms;host.ota=ota_host;host.random=rnd;host.device_id=did;
 host.psram_size=ps;host.psram_alloc=malloc;host.psram_free=free;host.log=logline;host.lcd_flush=flush;host.pressure_adc_try=adc;
 host.scale_sample=sample;host.scale_command=send_scale;host.scale_link=linkscale;
 host.store_save=save_item;host.store_load=load_item;host.store_remove=remove_item;
 host.clock=local_clock;host.touch_count=count;host.touch=touch;host.touch_point=point;
 if(getenv("PL_WEB") || getenv("PL_QR") || getenv("PL_WEB_PIPE")){
  host.nvs_nk_read=load_item;host.nvs_nk_write=save_item;
  host.wifi_status=connected;host.wifi_ip=local_ip;host.mirror_serve=local_port;
 }
 scenario=getenv("PL_SCENARIO");
 if(scenario){
  host.http_start=get_ota;host.http_read=read_ota;host.http_status=status_ota;host.wifi_status=connected;
  host.fw_begin=begin_slot;host.fw_write=write_slot;host.fw_end=end_slot;host.fw_abort=abort_slot;
 }
 const char *boot=getenv("PL_BOOT");
 if(boot){
  prefs_t saved; prefs_defaults(&saved);
#ifdef PL_CARAMEL_TEST
  uint8_t style=(boot[0]-'0')*2+boot[1]-'0';
  if(style)assert(save_item(PL_BOOT_KEY,&style,1));
  saved.theme=style==2?6:1;
  /* Simulate existing settings after legacy palette migration. */
  assert(save_item("thm6",&(uint8_t){6},1));
  assert(save_item("thm4",&(uint8_t){4},1));
#endif
  saved.max_flow=boot[1]=='1'?NK_PAD_FMAX:4.3f;
  saved.heat_on=boot[0]=='1';
  saved.steam_keep=boot[1]=='1';
  saved.steam_on=true;
  assert(save_item("prefs",&saved,sizeof saved));
  uint8_t layout=boot[0]=='1';
  assert(save_item("pl-steam-ui",&layout,1));
 }
#ifdef PL_COMPAT_TEST
 if(getenv("PL_RESTORE"))restore_sample_store();
#endif
 fw_dll_start(&host);
#ifdef PL_COMPAT_TEST
 if(getenv("PL_SAVE")){check_sample_store();return 0;}
#endif
 if(boot){
#ifdef PL_CARAMEL_TEST
  assert(pl_boot_style==(boot[0]==boot[1]?0:boot[0]=='1'?2:1));
  assert(nk_th()==(pl_boot_style==2?3:6));
#endif
  assert(lroundf(g_prefs.max_flow*10)==(boot[1]=='1'?90:43));
  assert(pl_home_layout==(boot[0]=='1'));
  assert(g_prefs.heat_on==(boot[0]=='1'));
  assert(g_prefs.steam_keep==(boot[1]=='1'));
  assert(g_prefs.steam_on==(boot[0]=='1'&&boot[1]=='1'));
  printf("PASS boot with heat=%c, steam_keep=%c, saved steam=on\n",boot[0],boot[1]);
  return 0;
 }
 ctrl_status_t *st=(void*)ctrl_status();
 st->state=MS_READY;st->link_ok=1;st->have_resp=1;st->err=0;st->t_gp=92;st->t_hw=95;st->t_st=135;st->act=ACT_NONE;
 g_prefs.heat_on=1;g_prefs.steam_on=1;g_prefs.brew_temp=92;g_prefs.target_weight=36;g_prefs.scale_off=0;g_prefs.steam_power=4;g_prefs.ctrl_mode=CTRL_PRESSURE;g_prefs.max_pres=9;
 ts+=5000;
 st->tgt_gp=92;st->tgt_st=135;st->tgt_hw=95;st->scale=1;
 prep_done=true;
#ifdef PL_PERF_TEST
 return performance_lcd(st);
#endif
#ifdef PL_STEAM_TEST
 extern void steam_test_tick(uint32_t now, bool toggle);
 if(getenv("PL_WEB_PIPE")){web_pipe_ready(ts);browser_pipe();return 0;}
 show(M_HOME);
 static uint16_t prev_frame[480*480];
 for(int screen=0; screen<3; screen++){
  st->act=screen==1?ACT_BREW:ACT_NONE;
  st->brew_s=14.2f;
  show(screen==0?M_HOME:screen==1?M_BREW:M_BREWING);
  steam_test_tick(ts,false);
  page_values(cur);dp_all();
  memcpy(prev_frame,sc_mem,sizeof prev_frame);
  steam_test_tick(ts+=1000,false);
  page_values(cur);
  assert(memcmp(prev_frame,sc_mem,sizeof prev_frame));
  memcpy(prev_frame,sc_mem,sizeof prev_frame);
  dp_all();assert(!memcmp(prev_frame,sc_mem,sizeof prev_frame));
  capture_live(screen==0?"wand-home":screen==1?"wand-shot":"wand-brew");
 }
 steam_test_tick(ts,true);assert(ctrl_steam_elapsed_s()==-1);
 assert(ctrl_steam_display_s()==12);
 show(M_BREW);page_values(cur);finger(338,123,0,0,60);
 assert(ctrl_steam_display_s()==-1&&cur==M_BREW);
 steam_test_tick(ts+=200,true);assert(ctrl_steam_elapsed_s()==0);
 steam_test_tick(ts+=59999,false);assert(ctrl_steam_elapsed_s()==59);
 steam_test_tick(++ts,false);assert(ctrl_steam_elapsed_s()==60);
 steam_test_tick(ts+=60000,false);assert(ctrl_steam_elapsed_s()==-1);
 assert(ctrl_steam_display_s()==120);
 show(M_HOME);page_values(cur);finger(388,194,0,0,60);
 assert(ctrl_steam_display_s()==-1&&cur==M_HOME);
 finger(388,194,0,0,60);assert(cur==M_NUM&&N.set==set_steam);
 extern void steam_trace_test(void);
 steam_trace_test();
 g_prefs.wifi_on=true;hal_wifi_power(true);nk_mirror_set(true);nk_mirror_tick();
 char pin_query[32];snprintf(pin_query,sizeof pin_query,"v=%s&r=0",nk_mirror_pin());
 web_request("/pin",pin_query,200);
 snprintf(request.cookie,sizeof request.cookie,"%.36s",reply.set_cookie);
 web_request("/session",NULL,200);
 snprintf(request.cookie,sizeof request.cookie,"%.36s",reply.set_cookie);
 web_request("/live","from=0&drive=0&di=0&wi=0&wb=0",200);
 assert(strstr(web_out,"\"wand\":{")&&strstr(web_out,"\"total\":1033,\"ok\":1,\"rows\":[["));

 web_motion_test();
 puts("PASS steam clock, dismissal, restart, minute rollover, safety timeout and ring history");
 return 0;
#endif
#ifdef PL_LINEAR_TEST
 extern void linear_profile_test(void);
 linear_profile_test();
 return 0;
#endif
#ifdef PL_RESPONSE_TEST
 extern void response_test(void);
 response_test();
 return 0;
#endif
#ifdef PL_SMART_REPLAY
 extern void smart_replay(uint32_t *,float *,bool *);
 smart_replay(&ts,&fake_g,&no_sample);
 if(getenv("PL_WEB")){
  g_prefs.wifi_on=true;
  hal_wifi_power(true);
  nk_mirror_set(true);
  nk_mirror_tick();
  char query[32];
  snprintf(query,sizeof query,"v=%s&r=0",nk_mirror_pin());
  web_request("/pin",query,200);
  snprintf(request.cookie,sizeof request.cookie,"%.36s",reply.set_cookie);
  web_request("/session",NULL,200);
  snprintf(request.cookie,sizeof request.cookie,"%.36s",reply.set_cookie);
  if(getenv("RUNOFF")){
   pl_drive_batch_t b;
   ctrl_drive_read(&b,0,0);
   char tail[80];
   snprintf(tail,sizeof tail,"from=0&drive=%u&di=%u&tail=%u",b.id,b.total,b.id);
   web_request("/live","from=0&drive=0&di=0&wi=0&wb=0",200);
   printf("DETAIL %s\n",web_out);
   web_request("/live",tail,200);
   printf("LATE %s\n",web_out);
   return 0;
  }
  web_request("/shot","from=0",200);
  printf("SHOT %s\n",web_out);
  web_request("/live","from=150&drive=0&di=0",200);
  printf("TAIL %s\n",web_out);
 }
 return 0;
#endif
#ifdef PL_AUTO_TARE_TEST
 extern void check_auto_tare(const char *,uint32_t *,float *,int *,bool *);
 check_auto_tare(getenv("PL_TARE_CASE"),&ts,&fake_g,&tares,&no_sample);
 return 0;
#endif
#ifndef PL_PREVIOUS_OTA
 if(getenv("PL_WEB_PIPE")) {browser_pipe();return 0;}
 if(getenv("PL_WEB")) {local_actions(st);test_web(st);test_local_log();return 0;}
#endif
 assert(!scr[M_BEANS] && !scr[M_BEANE]);
 assert(PL_RADIUS==39 && PL_LEFT==159 && PL_MID==240 && PL_RIGHT==321 && PL_ROW==383);
#ifdef PL_CARAMEL_TEST
 caramel_test(st);return 0;
#endif
 if(scenario){update_test(st);return 0;}
 if(getenv("PL_STEAM_SLIDER")){steam_slider_preview(st);return 0;}
 if(getenv("CATALOG")){
  catalog(st);int count=0;
  for(int i=0;i<M_N;i++)if(scr[i]){assert(captured[i]);count++;}
  printf("PASS %u button centers\n",aligned);
  printf("Covered %d registered LCD pages\n",count);return 0;
 }
 if(getenv("PL_QR")){
  g_prefs.wifi_on=true;hal_wifi_power(true);nk_mirror_set(true);nk_mirror_tick();
  show(M_MIRROR);ev_mi_add(NULL);capture_live("qr");
  char url[96];
  snprintf(url,sizeof url,"https://%s/a/check.html",nk_mirror_addr());
  assert(cur==M_APP&&nk_mirror_addr()[0]&&!strcmp(mi_last,url));
  puts("PASS local LCD QR with stable URL");
  return 0;
 }
 local_actions(st);
 interactions(st);
 theme_interactions(st);
 snap("home",M_HOME);assert(nk_th()==6);
 pl_show_receipt(327);snap("test",M_HOME);ts+=3000;
 snap("home",M_HOME);
 finger(240,76,0,0,45);assert(cur==M_PLSET);
 finger(240,191,0,0,40);assert(cur==M_WATER);
 finger(159,383,0,0,40);assert(cur==M_WATER); /* old back position is inert */
 finger(240,400,0,0,40);assert(cur==M_PLSET);
 finger(240,300,0,-94,40);assert(gl[M_PLSET].offset==94&&cur==M_PLSET);
 snap("settings-drag",M_PLSET);
 finger(240,300,0,-190,40);assert(gl[M_PLSET].offset==265);
 finger(240,244,0,0,40);assert(cur==M_SYSTEM);
 finger(321,383,0,0,40);assert(cur==M_SYSTEM && gl[M_SYSTEM].offset==0);
 finger(240,278,0,-82,40);assert(gl[M_SYSTEM].offset==82);
 snap("system-drag",M_SYSTEM);
 assert(cur==M_SYSTEM);
 finger(240,300,0,-150,40);assert(gl[M_SYSTEM].offset==156);
 finger(240,244,0,0,40);assert(cur==M_UPD);
 finger(159,383,0,0,40);assert(cur==M_SYSTEM);
 finger(240,400,0,0,40);assert(cur==M_PLSET);
 finger(240,140,0,180,40);finger(240,140,0,95,40);assert(!gl[M_PLSET].offset);
 finger(240,148,0,0,40);assert(cur==M_PREINF);
 finger(240,400,0,0,40);assert(cur==M_PLSET);
 finger(240,400,0,0,40);assert(cur==M_HOME);
 finger(122,112,0,0,40);assert(cur==M_NUM);
 finger(375,213,0,0,40);assert(N.v==93);
 finger(105,213,0,0,40);assert(N.v==92);
 finger(240,400,0,0,40);assert(cur==M_HOME);
 finger(240,215,0,0,40);assert(cur==M_PROF);
 snap("profile",M_PROF);
 finger(240,123,0,0,50);assert(ask_o&&menu_n==5);
 finger(240,400,0,0,50);assert(!ask_o && cur==M_PROF);
 finger(300,229,-71,0,40);assert(p_k==1);
 finger(178,229,71,0,40);assert(p_k==0);
 finger(331,70,0,0,50);assert(p_tab==TAB_HIST);
 finger(240,70,0,0,50);assert(p_tab==TAB_PROF);
 finger(159,383,0,0,50);assert(cur==M_HOME);
 finger(99,283,0,0,540);assert(g_prefs.ctrl_mode==CTRL_FLOW);
 snap("flow",M_HOME);
 finger(99,283,0,0,540);assert(g_prefs.ctrl_mode==CTRL_PRESSURE);
 finger(377,280,0,0,540);assert(g_prefs.target_weight==0);
 finger(377,280,0,0,540);assert(g_prefs.target_weight==36);
 finger(402,402,0,0,50);assert(cur==M_NUM);show(M_HOME);
 finger(99,283,0,0,50);assert(cur==M_NUM&&!pl_slider_active()&&N.set==set_maxp);
 finger(295,125,0,0,40);assert(N.set==set_maxf&&!pl_slider_active());
 finger(375,213,0,0,40);assert(lroundf(N.v*10)==50);
 capture_live("flow-buttons");
 finger(407,305,0,0,40);finger(375,213,0,0,40);assert(N.v==9&&!n_top_txt);
 finger(105,213,0,0,40);assert(lroundf(N.v*10)==89);
 finger(184,125,0,0,40);finger(240,400,0,0,40);assert(cur==M_HOME&&!h_flow());
 finger(377,280,0,0,50);assert(cur==M_NUM&&!pl_slider_active()&&N.set==set_tw);
 finger(240,400,0,0,40);
 finger(122,112,0,0,50);assert(cur==M_NUM);show(M_HOME);
 finger(357,112,0,0,50);assert(cur==M_NUM);show(M_HOME);
 finger(122,112,0,-32,50);assert(g_prefs.brew_temp==94);
 finger(357,112,0,25,50);assert(g_prefs.steam_power==3);
 finger(357,112,0,0,540);assert(cur==M_NUM&&g_prefs.steam_on);show(M_HOME);
 finger(357,112,0,0,1050);assert(!g_prefs.steam_on);
 finger(357,112,0,0,1050);assert(g_prefs.steam_on);
 finger(122,112,0,0,540);assert(!g_prefs.heat_on&&!g_prefs.steam_on);
 finger(122,112,0,0,540);assert(g_prefs.heat_on);
 finger(240,159,0,0,50);assert(cur==M_PLTEMP);
 finger(240,280,0,0,50);assert(pl_sensors==3);snap("sensors",M_PLTEMP);
 finger(240,400,0,0,50);assert(cur==M_HOME);
 finger(240,215,0,-70,550);assert(cur==M_HOME && !pl_direction && st->act==ACT_NONE);
 g_prefs.sm_s=30;g_prefs.sm_g=36;
 finger(240,215,70,0,550);assert(cur==M_SMART);snap("smart",M_SMART);
 finger(159,383,0,0,50);assert(cur==M_HOME);
 finger(240,215,0,75,550);assert(cur==M_BREWING);snap("brew",M_BREWING);
 finger(120,241,0,0,50);assert(cur==M_BRSTEP&&bw_edit==0);
 finger(420,189,0,0,40);assert(bw_edit==1);
 finger(60,189,0,0,40);assert(bw_edit==0);
 finger(240,194,0,0,40);assert(cur==M_NUM);
 finger(240,400,0,0,40);assert(cur==M_BRSTEP);
 finger(159,405,0,0,40);assert(cur==M_BREWING);
 finger(366,124,0,0,50);assert(g_prefs.br_preset==1);
 finger(159,405,0,0,50);assert(cur==M_HOME);
 nk_pi_t pi;mk_prof_get_pi(g_prefs.profile,&pi);int end=pi.end;
 finger(240,215,-75,0,550);mk_prof_get_pi(g_prefs.profile,&pi);assert(!end!=!pi.end);
 ts+=3000;
 st->state=MS_PREHEAT;
 unsigned hits=ui_naoken_water_presses;
 finger(119,348,0,0,50);assert(ui_naoken_water_presses==hits);
 finger(159,383,0,0,50);assert(ui_naoken_water_presses==hits+1);
 finger(321,383,0,0,50);assert(ui_naoken_water_presses==hits+2);
 finger(240,395,0,0,50);assert(st->act==ACT_NONE&&cur==M_HOME);
 bw_st=1;bw_t0=ts-2000;bw_i=0;bw_ns=true;
 snap("pouring",M_BREWING);
 finger(240,417,0,0,30);assert(bw_st==1);
 finger(240,417,0,0,90);assert(bw_st==3);
 SC.n=1;SC.e[0]=(sched_t){.days=127,.flags=4,.h=7,.m=0,.temp=92};st->t_gp=68;
 SE=SC;sc_sel=0;show(M_SCHEDE);
 finger(99,160,0,0,40);assert(se()->days==126);
 finger(382,265,0,0,40);assert(se()->temp==93&&SC.e[0].temp==92);
 finger(159,383,0,0,40);assert(cur==M_SCHED&&SC.e[0].days==127);
 snap("clock",M_CLOCK);
 assert(st->act==ACT_NONE);
 puts("LVGL touch and screen checks passed");

}
void hal_wifi_power(bool on){}
int hal_wifi_radio(void){return 0;}
const char *hal_wifi_line(void){return "off";}
void ctrl_water_info(ctrl_water_t *w){memset(w,0,sizeof *w);}
