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
static void snap(const char *name,int id){
 ts+=100; show(id);
 for(int k=0;k<3;k++){ts+=20; page_values(id);dp_all();lv_obj_invalidate(lv_screen_active());fw_dll_redraw();}
 FILE *f=fopen(name,"wb");fwrite(rgb,2,480*480,f);fclose(f);
}
bool __wrap_ctrl_paddle_at_zero(void){return true;}
float __wrap_ctrl_paddle_cmd(void){return 0;}
static bool sample(void *s){*(hal_scale_sample_t*)s=(hal_scale_sample_t){.t=ts,.g=0,.seq=ts};return true;}
static int linkscale(char *k,int n,int *bat){snprintf(k,n,"BLE");*bat=80;return 2;}
static bool local_clock(int64_t *t){*t=1796941818;return true;}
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
int main(){
 signal(SIGSEGV,crash);signal(SIGABRT,crash);
 fw_host_t host={.abi=FW_DLL_ABI};
 for(void **p=(void**)&host.millis;p<=(void**)&host.mirror_serve;p++)*p=zero;
 host.millis=ms;host.wall_ms=ms;host.ota=ota_host;host.random=rnd;host.device_id=did;
 host.psram_size=ps;host.psram_alloc=malloc;host.psram_free=free;host.log=logline;host.lcd_flush=flush;host.pressure_adc_try=adc;
 host.scale_sample=sample;host.scale_link=linkscale;
 host.clock=local_clock;host.touch_count=count;host.touch=touch;host.touch_point=point;
 fw_dll_start(&host);
 ctrl_status_t *st=(void*)ctrl_status();
 st->state=MS_READY;st->link_ok=1;st->have_resp=1;st->err=0;st->t_gp=92;st->t_hw=95;st->t_st=135;st->act=ACT_NONE;
 g_prefs.heat_on=1;g_prefs.steam_on=1;g_prefs.brew_temp=92;g_prefs.target_weight=36;g_prefs.scale_off=0;g_prefs.steam_power=4;g_prefs.ctrl_mode=CTRL_PRESSURE;g_prefs.max_pres=9;
 ts+=5000;
 st->tgt_gp=92;st->tgt_st=135;st->tgt_hw=95;st->scale=1;
 prep_done=true;
 snap("home",M_HOME);assert(nk_th()==6);
 pl_show_receipt(327);snap("test",M_HOME);ts+=3000;
 snap("home",M_HOME);
 finger(240,215,0,0,40);assert(cur==M_PROF);
 snap("profile",M_PROF);
 finger(240,123,0,0,50);assert(ask_o&&menu_n==5);ask_close();
 finger(300,229,-71,0,40);assert(p_k==1);
 finger(178,229,71,0,40);assert(p_k==0);
 finger(331,70,0,0,50);assert(p_tab==TAB_HIST);
 finger(240,70,0,0,50);assert(p_tab==TAB_PROF);
 finger(159,383,0,0,50);assert(cur==M_HOME);
 finger(99,283,0,0,50);assert(g_prefs.ctrl_mode==CTRL_FLOW);
 snap("flow",M_HOME);
 finger(99,283,0,0,50);assert(g_prefs.ctrl_mode==CTRL_PRESSURE);
 finger(377,280,0,0,50);assert(g_prefs.target_weight==0);
 finger(377,280,0,0,50);assert(g_prefs.target_weight==36);
 finger(402,402,0,0,50);assert(cur==M_NUM);show(M_HOME);
 finger(99,283,0,0,540);assert(cur==M_NUM);show(M_HOME);
 finger(122,112,0,0,50);assert(cur==M_NUM);show(M_HOME);
 finger(357,112,0,0,50);assert(cur==M_NUM);show(M_HOME);
 finger(122,112,0,-32,50);assert(g_prefs.brew_temp==94);
 finger(357,112,0,25,50);assert(g_prefs.steam_power==3);
 finger(357,112,0,0,540);assert(!g_prefs.steam_on);
 finger(357,112,0,0,540);assert(g_prefs.steam_on);
 finger(122,112,0,0,540);assert(!g_prefs.heat_on);
 finger(122,112,0,0,540);assert(g_prefs.heat_on);
 finger(240,159,0,0,50);assert(cur==M_PLTEMP);
 finger(240,195,0,0,50);assert(pl_sensors==3);snap("sensors",M_PLTEMP);
 finger(240,395,0,0,50);assert(cur==M_HOME);
 finger(240,215,0,-70,550);assert(cur==M_BEANS);snap("cards",M_BEANS);
 finger(363,88,0,0,50);assert(cur==M_BEANE);snap("editor",M_BEANE);
 finger(158,389,0,0,50);assert(cur==M_BEANS);
 finger(158,389,0,0,50);assert(cur==M_HOME);
 g_prefs.sm_s=30;g_prefs.sm_g=36;
 finger(240,215,70,0,550);assert(cur==M_SMART);snap("smart",M_SMART);
 finger(159,412,0,0,50);assert(cur==M_HOME);
 finger(240,215,0,75,550);assert(cur==M_BREWING);snap("brew",M_BREWING);
 finger(120,260,0,0,50);assert(cur==M_BRSTEP&&bw_edit==0);show(M_BREWING);
 finger(366,124,0,0,50);assert(g_prefs.br_preset==1);
 finger(159,412,0,0,50);assert(cur==M_HOME);
 nk_pi_t pi;mk_prof_get_pi(g_prefs.profile,&pi);int end=pi.end;
 finger(240,215,-75,0,550);mk_prof_get_pi(g_prefs.profile,&pi);assert(!end!=!pi.end);
 ts+=3000;
 st->state=MS_PREHEAT;
 unsigned hits=ui_naoken_water_presses;
 finger(119,348,0,0,50);assert(ui_naoken_water_presses==hits);
 finger(148,376,0,0,50);assert(ui_naoken_water_presses==hits+1);
 finger(332,376,0,0,50);assert(ui_naoken_water_presses==hits+2);
 finger(240,376,0,0,50);assert(st->act==ACT_NONE&&cur==M_HOME);
 bw_st=1;bw_t0=ts-2000;bw_i=0;bw_ns=true;
 snap("pouring",M_BREWING);
 finger(240,383,0,0,30);assert(bw_st==1);
 finger(240,383,0,0,90);assert(bw_st==3);
 SC.n=1;SC.e[0]=(sched_t){.days=127,.flags=4,.h=7,.m=0,.temp=92};st->t_gp=68;
 snap("clock",M_CLOCK);
 assert(st->act==ACT_NONE);
 puts("LVGL touch and screen checks passed");

}
void hal_wifi_power(bool on){}
int hal_wifi_radio(void){return 0;}
const char *hal_wifi_line(void){return "off";}
void ctrl_water_info(ctrl_water_t *w){memset(w,0,sizeof *w);}
