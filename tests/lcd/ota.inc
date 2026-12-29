// Test only. Mock the authenticated transport output, mainboard ACK and flash HAL.
static uint8_t manifest[PL_HEADER], *image, *source;
static size_t length, pos, available, written;
static int gets, opened, booted, aborted;
static const char *scenario;
static int connected(int *r){return 2;}
int __wrap_ctrl_update_ack(void){return !strcmp(scenario,"noack") ? -1 : 1;}
static bool get_ota(const char *method,const char *url,const char *headers,const void *body,size_t n){
 assert(!strcmp(method,"GET") && !headers && !body && !n);
 if(!strcmp(url,PL_LIST)){source=manifest;available=sizeof manifest;}
 else {
  const char *expected=getenv("PL_EXPECT_URL");
  assert(pl_approved && up_freed && !strcmp(url,expected?expected:PL_ROOT "firmware/v0.24/Primus-Local-v0.24-KD360X-test.bin"));
  source=image;available=length;
  if(!strcmp(scenario,"cut"))available-=600;
 }
 gets++;pos=0;return true;
}
static int status_ota(size_t *n){*n=source==manifest ? sizeof manifest : (size_t)-1;return 200;}
static int read_ota(void *buf,size_t n){
 if(pos==available)return -1;
 if(n>available-pos)n=available-pos;
 memcpy(buf,source+pos,n);pos+=n;return (int)n;
}
static bool begin_slot(size_t n){assert(pl_approved && n==length);opened++;return true;}
static bool write_slot(const void *buf,size_t n){
 assert(opened==1 && written+n<=length && !memcmp(buf,image+written,n));
 written+=n;return true;
}
static bool end_slot(void){assert(written==length);booted++;return true;}
static void abort_slot(void){aborted++;}
static void check_update_progress(const char *frame){
 page_values(M_UPD);capture_live(frame);
 lv_area_t bar;lv_obj_get_coords(up_bar,&bar);
 gl_rows();
 int bottom=gl_y0()+gl_cnt()*gl_step();
 assert(gl_cnt()==2&&!lv_obj_has_flag(up_bar,LV_OBJ_FLAG_HIDDEN));
 assert(bar.y1>=bottom+12&&bar.y2<PL_ACTION-PL_RADIUS-8);
 assert(lv_bar_get_value(up_bar)==up_gauge_pct());
 fprintf(stderr,"gauge %s %d%%, bottom of rows %d, bar %d-%d\n",frame,up_gauge_pct(),bottom,bar.y1,bar.y2);
}
static void update_test(ctrl_status_t *st){
 FILE *f=fopen(getenv("PL_IMAGE"),"rb");assert(f);fseek(f,0,SEEK_END);length=ftell(f);rewind(f);
 image=malloc(length);assert(fread(image,1,length,f)==length);fclose(f);
 f=fopen(getenv("PL_HEADER_PATH"),"rb");assert(f&&fread(manifest,1,sizeof manifest,f)==sizeof manifest);fclose(f);
 assert(pl_be32(manifest+20)==length);
 if(!strcmp(scenario,"corrupt"))image[8192]^=1;
 if(!strcmp(scenario,"digest"))manifest[49]^=1;
 if(!strcmp(scenario,"build"))manifest[24]='1';
 extern void nk_sim_set_build(const char *);
 nk_sim_set_build(getenv("PL_CURRENT_BUILD")?getenv("PL_CURRENT_BUILD"):"20261229_16_7_T");
 const uint32_t offered=pl_be32(manifest+16);
#ifdef PL_VERSION
 const uint32_t current=PL_VERSION;
#else
 const uint32_t current=PL_MINOR;
#endif
 if(getenv("PL_EXPECT_FEED"))assert(!strcmp(PL_LIST,getenv("PL_EXPECT_FEED")));
 else assert(offered==24 && current==23);
 for(int i=0;i<4;i++)manifest[19-i]=(uint8_t)(current>>(8*i));
 show(M_HOME);g_prefs.wifi_on=true;
 ts=21000;st->act=ACT_BREW;update_upd_bg();assert(!gets);st->act=ACT_NONE;
 hal_wifi_power(true);update_upd_bg();update_upd_bg();
 assert(gets==1 && up_st==2 && !up_n && !ask_o);
 // Restore the verified release after checking same-release suppression.
 for(int i=0;i<4;i++)manifest[19-i]=(uint8_t)(offered>>(8*i));
 ts+=21600001;update_upd_bg();update_upd_bg();update_upd_bg();
 assert(gets==2 && up_n==1 && ask_o && ask_cb==pl_details && !pl_approved);
 if(getenv("PL_EXPECT_VERSION"))assert(!strcmp(UPL[0].ver,getenv("PL_EXPECT_VERSION")));
 snap("offer",M_HOME);finger(159,383,0,0,100);assert(!ask_o && !up_freed);
 update_upd_bg();assert(!ask_o && !up_freed && gets==2);
 show(M_UPD);ev_up_row(NULL);assert(ask_o && !ask_cb);ev_ask_yes(NULL);
 g_prefs.heat_on=false;g_prefs.steam_on=false;
 st->state=MS_PREHEAT;assert(pl_install_ready());
 snap("list",M_UPD);ev_up_row(NULL);assert(ask_cb==pl_lcd_approve);
 finger(159,383,0,0,100);assert(!ask_o && !pl_approved && !up_freed);
 ev_up_row(NULL);st->act=ACT_BREW;ev_ask_yes(NULL);assert(!up_freed && !pl_approved);st->act=ACT_NONE;
 ev_ask_yes(NULL);ev_up_row(NULL);snap("approve",M_UPD);
 assert(!opened && gets==2 && !up_freed);
 finger(240,395,0,0,100);assert(pl_approved && up_freed && !opened && gets==2);
 bool downloaded=false;
 for(int i=0;i<3000 && up_st==6;i++){
  ts+=10;update_upd_bg();
  if(!strcmp(scenario,"ok")&&!downloaded&&up_st==6&&up_gauge_pct()>=26){
   check_update_progress("download");downloaded=true;
  }
 }
 if(!strcmp(scenario,"noack"))assert(gets==2 && up_st==11 && !opened);
 else if(!strcmp(scenario,"interrupted")){
  assert(opened && !booted);update_tick();st->link_ok=false;update_tick();
  assert(!booted && aborted && update_status()->st==UPD_FAILED);
 } else if(!strcmp(scenario,"ok")){
  assert(opened && !booted && update_status()->st==DFU_WRITING);
  assert(downloaded);
  bool writing=false;
  for(int i=0;i<500 && !booted;i++){
   update_tick();
   if(!writing&&update_status()->st==DFU_WRITING&&up_gauge_pct()>=50){
    check_update_progress("writing");writing=true;
   }
  }
  assert(writing);
  assert(booted==1 && update_status()->st==UPD_DONE && !update_status()->erase_data);
 } else assert(!booted && !opened && update_status()->st==UPD_FAILED);
 printf("PASS OTA %s, requests %d, flash begins %d, slot commits %d\n",scenario,gets,opened,booted);
}
