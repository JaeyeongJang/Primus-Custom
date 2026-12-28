/* Local LCD presentation. Loaded after the native UI and the 0.10 touch handlers. */
static void pl_heading(const char *title){
    neo(240,62,29,dl_c(D_TXT),tr(title));
}
static void pl_toggle_at(int x,int y,bool on,uint32_t color){
    dl_box(x-25,y-13,50,26,13,on?color:0x504b46);
    dot(x+(on?12:-12),y,10,on?0x211e1c:0xccc4b7);
}
static void pl_switch(int x,int y,bool on){pl_toggle_at(x,y,on,dl_c(D_OKB));}
static void pl_next(int x,int y,int dir){
    stroke(x-3*dir,y-6,x+3*dir,y,2,GOLD);
    stroke(x+3*dir,y,x-3*dir,y+6,2,GOLD);
}

#include "themes.inc"

/* Settings use the same viewport and gesture tracking as the native lists. */
static const int pl_ids[]={M_PREINF,M_WATER,M_SCALE,M_EXTRACT,M_SCHED,M_CLEAN,M_PLTHEME,M_SYSTEM,M_MIRROR};
static int pl_index_count(void){return sizeof pl_ids/sizeof *pl_ids;}
static const char *const pl_titles[]={"프리인퓨전","출수/스팀","저울연동","추출","예약","세척/관리","테마 설정","시스템","웹 연결"};
static const char *pl_summary(int i){
    nk_pi_t pi;
    switch(i){
        case 0:mk_prof_get_pi(g_prefs.profile,&pi);
            return !pi.end?"꺼짐":pi.end==1?fmt("%d초",(int)pi.time):fmt("%d mL",(int)pi.ml);
        case 1:return fmt("%.0f초 · %s",(double)g_prefs.flush_s,g_prefs.hot_water_ml?"정량":"수동");
        case 2:return g_prefs.scale_off?"꺼짐":"검색 · 등록";
        case 3:return h_flow()?"유량 모드":"압력 모드";
        case 4:return fmt("%d / 4",SC.n);
        case 5:return fmt("%.1f L",(double)g_prefs.water_l);
        case 6:return NK_TH_NAME[nk_th()];
        case 7:return "Wi-Fi · 화면";
        default:return nk_mirror_on()?"켜짐":"꺼짐";
    }
}
static void pl_index_icon(int i,int y){
    int x=86;
    dot(x,y,19,pl_surface(0x36312b));
    if(i==0||i==4){
        sweep(x,y,10,0,360,2,GOLD);stroke(x,y,x,y-7,2,GOLD);stroke(x,y,x+5,y+2,2,GOLD);
        if(!i)dot(x+8,y-7,3,GOLD);
    }else if(i==1){
        dl_frame(x-10,y-7,16,14,4,GOLD,2);sweep(x+6,y,5,270,450,2,GOLD);
    }else if(i==2){
        dl_frame(x-11,y-7,22,16,4,GOLD,2);stroke(x-5,y-2,x+5,y-2,2,GOLD);
    }else if(i==3){
        for(int k=0;k<3;k++)dl_box(x-9+7*k,y-1-4*k,4,9+4*k,2,GOLD);
    }else if(i==5){
        for(int k=-1;k<=1;k++)stroke(x+6*k,y+1,x+6*k,y+7,2,GOLD);
        stroke(x-10,y-4,x+10,y-4,3,GOLD);
    }else if(i==6){
        dot(x-5,y-4,5,GOLD);dot(x+5,y-4,5,CORAL);dot(x,y+5,5,PL_MINT);
    }else if(i==7)dl_icon(&dm_power20,x,y,GOLD);
    else {sweep(x,y+7,15,226,314,2,GOLD);sweep(x,y+7,9,226,314,2,GOLD);dot(x,y+7,2,GOLD);}
}
static void pl_index(void){
    dial_base();pl_heading("설정");
    #ifdef FW_SIM_DLL
    neo(240,94,15,SAND,"LCD · 미리보기");
#else
    neo(240,94,15,SAND,fmt("펌웨어 %s",NK_FW_VERSION));
#endif
    gl_rows();
    lv_area_t clip;
    if(gl_clip(&clip)){
        for(int i=0;i<pl_index_count();i++){
            int y=138+i*53-gl[cur].offset;
            if(y<86||y>=350)continue;
            pl_index_icon(i,y);
            dl_text(115,y,1,INK,&nkt20,pl_titles[i]);
            dl_text(371,y,2,GOLD,&nkt20,pl_summary(i));
            pl_next(391,y,1);dl_box(65,y+26,343,1,0,0x514a41);
        }
        gl_track();
        md_l->_clip_area=clip;
    }
    pl_solo();
}
static void pl_index_open(int index){
    if(index<0||index>=pl_index_count())return;
    int id=pl_ids[index];
    if(id==M_PREINF)pl_show_pi();
    else if(id==M_PLTHEME)pl_theme_open(M_PLSET);
    else{gl[id].offset=0;show(id);}
}
static void pl_build_index(void){
    lv_obj_t *f=dp_screen(M_PLSET,pl_index,NULL);
    gl_touch(f,M_PLSET);
    pl_move_solo(dk_wing(f,DW_COM,false,ev_to_home));
}

#include "sliders.inc"
static void pl_steam_tick(const ctrl_status_t *s){
    static md_dirty_t dirty;
    if(cur==M_NUM){
        int y=pl_slider_active()?334:276;
        dp_chg(&dirty,0,pl_steam_valid(s)?1+lroundf(s->t_st):0,132,y-16,348,y+16);
        dp_chg(&dirty,1,g_prefs.steam_on,150,103,330,147);
    }else{
        unsigned key=g_prefs.steam_on?256*g_prefs.steam_power+pl_steam_arc(s):0;
        dp_chg(&dirty,2,key,245,0,479,236);
    }
}
static void pl_detail_tick(const ctrl_status_t *s){
    static md_dirty_t dirty;
    if(N.set==set_steam)pl_steam_tick(s);
    else if(N.set==set_brew_temp){
        dp_chg(&dirty,0,g_prefs.heat_on,150,103,330,147);
        if(pl_slider_active())dp_chg(&dirty,1,md_hs(pl_heat_text(s)),60,316,420,352);
    }else if(N.set==set_tw){
        int y=pl_slider_active()?334:125;
        dp_chg(&dirty,2,md_hs(pl_weight_value()),90,y-17,390,y+17);
    }
}
enum { PL_BAR_LEFT=73, PL_BAR_RIGHT=407, PL_BAR_WIDTH=PL_BAR_RIGHT-PL_BAR_LEFT };
static void pl_num_page(void){
    dial_base();pl_heading(N.title);
    if(pl_limit_key()){
        bool flow=N.set==set_maxf;
        dl_box(126,101,228,48,24,pl_surface(0x34312f));
        dl_box(129+111*flow,104,111,42,21,GOLD);
        neo(184,125,18,flow?INK:NIGHT,"압력");
        neo(295,125,18,flow?NIGHT:INK,"유량");
    }else if(pl_heat_key()){
        bool steam=N.set==set_steam;
        const char *t=steam?(g_prefs.steam_on?"스팀 끄기":"스팀 켜기"):(g_prefs.heat_on?"보일러 끄기":"보일러 켜기");
        bool on=steam?g_prefs.steam_on:g_prefs.heat_on;
        uint32_t label=on?0x24180f:INK;
        dl_box(150,103,180,44,22,on?(steam?0xff9769:0xffcc78):pl_surface(0x4a4239));
        if(on)dl_frame(150,103,180,44,22,0xffe0af,1);
        dl_icon(&dm_power20,179,125,label);dl_text(256,125,0,label,&nkt20,t);
    }else if(N.set==set_tw&&!pl_slider_active()){
        pl_weight_text(125);
    }else{
        const char *sub=n_sub_dose>0?fmt("%.1f g · 1 : %.2f",(double)n_sub_dose,(double)N.v/n_sub_dose):n_sub_txt;
        if(sub)dl_tc(240,123,D_SUB,sub,332);
    }
    if(pl_slider_active()){pl_slider_paint();return;}
    const char *v=num_txt(N.v);
    neo(240,199,strlen(v)>5?29:48,CORAL,v);
    if(N.unit&&!pl_special_value())neo(240,249,18,INK,N.unit);
    if(N.set==set_steam){
        const ctrl_status_t *s=ctrl_status();
        neo(240,276,15,SAND,fmt("스팀 온도  %s°C",pl_steam_valid(s)?pl_reading(s,2):"—"));
    }
    for(int i=0;i<2;i++){
        int x=i?375:105;uint32_t c=(i?N.v<N.max:N.v>N.min)?INK:0x736c64;
        dot(x,213,32,pl_surface(0x353230));
        stroke(x-11,213,x+11,213,2,c);if(i)stroke(x,202,x,224,2,c);
    }
    int count=N.step>0?(int)lroundf((N.max-N.min)/N.step):0;
    if(count<1||(count>52&&N.set!=set_maxf))count=30;
    for(int i=0;i<=count;i++){
        int x=PL_BAR_LEFT+i*PL_BAR_WIDTH/count;
        stroke(x,305,x,305+(i%5?7:14),1,SAND);
    }
    float frac=N.max>N.min?(N.v-N.min)/(N.max-N.min):0;
    int x=PL_BAR_LEFT+lroundf(PL_BAR_WIDTH*frac);
    stroke(x,298,x,322,3,CORAL);
    int inset=pl_limit_key()||N.set==set_steam?0:11;
    neo(PL_BAR_LEFT+inset,341,15,SAND,fmt("%g",(double)N.min));
    neo(PL_BAR_RIGHT-inset,341,15,SAND,fmt("%g",(double)N.max));
    if(n_has_def)dl_t(240,337,0,D_SUB,fmt("기본값 %s",num_txt(n_def)));
    pl_solo();
}
static void pl_num_bar(lv_event_t *e){
    (void)e;lv_indev_t *in=lv_indev_active();if(!in)return;
    lv_point_t p;lv_indev_get_point(in,&p);
    if(ask_o||so_on||hal_touch_count()>1||ctrl_status()->act!=ACT_NONE)return;
    bool slider=pl_slider_active();
    float f=(float)(p.x-(slider?PL_SLIDER_X:PL_BAR_LEFT))/(slider?PL_SLIDER_W:PL_BAR_WIDTH);
    float v=N.min+(N.max-N.min)*fminf(1,fmaxf(0,f));
    num_apply(v);
}
static void pl_num_toggle(lv_event_t *e){
    if(cur!=M_NUM||ask_o||so_on||g_nk_safe||ctrl_status()->act!=ACT_NONE||hal_touch_count()>1)return;
    if(pl_limit_key()){
        bool flow=(intptr_t)lv_event_get_user_data(e)!=0;
        if(flow==(N.set==set_maxf)||!ctrl_paddle_at_zero()||ctrl_steam_running())return;
        int back=N.back;
        if(flow!=h_flow())mode_toggle();
        ev_h_mode(NULL);
        N.back=back;
        return;
    }
    if(!pl_heat_key())return;
    if(N.set==set_steam)steam_toggle();else heat_toggle();
    page_values(M_NUM);
}
static lv_obj_t *pl_num_classic[5],*pl_slider_area,*pl_heat_area,*pl_mode_areas[2];
static void pl_num_sync(void){
    bool slider=pl_slider_active();
    for(int i=0;i<5;i++)vis(pl_num_classic[i],!slider);
    vis(pl_slider_area,slider);
    vis(pl_heat_area,pl_heat_key());
    for(int i=0;i<2;i++)vis(pl_mode_areas[i],pl_limit_key());
}
static lv_obj_t *pl_bar_area(lv_obj_t *f,int y,int width,int height){
    lv_obj_t *o=dk_area(f,240,y,width,height,NULL,NULL);
    lv_obj_add_flag(o,LV_OBJ_FLAG_PRESS_LOCK);
    lv_obj_add_event_cb(o,pl_num_bar,LV_EVENT_PRESSED,NULL);
    lv_obj_add_event_cb(o,pl_num_bar,LV_EVENT_PRESSING,NULL);
    return o;
}
static void pl_num_controls(lv_obj_t *f){
    pl_num_classic[0]=dw_obj(f,&NW);
    pl_num_classic[1]=pl_key(f,105,213,34,ev_num_minus);
    pl_num_classic[2]=pl_key(f,375,213,34,ev_num_plus);
    pl_heat_area=dk_area(f,240,125,180,44,pl_num_toggle,NULL);
    for(int i=0;i<2;i++)
        pl_mode_areas[i]=dk_area(f,184+111*i,125,111,48,pl_num_toggle,(void*)(intptr_t)i);
    pl_num_classic[3]=pl_bar_area(f,304,360,36);
    pl_num_classic[4]=dk_area(f,240,337,148,28,ev_num_def,NULL);
    pl_slider_area=pl_bar_area(f,260,384,80);
    pl_move_solo(dk_wing(f,DW_COM,false,ev_num_back));
}
static void pl_pi_page(void){
    pl_heading("프리인퓨전");
    dl_tc(240,94,D_SUB,pi_mode?"프로필 편집":g_profiles[g_prefs.profile].name,302);
    const char *titles[]={"종료 기준","적심 방식","적심 세기","적심 종료","대기 시간"};
    for(int i=0;i<5;i++){
        int y=133+45*i;
        dl_t(76,y,1,D_TXT,titles[i]);
        const char *value;
        if(!i)value=pi_w.end==2?"누적량":pi_w.end?"시간":"끄기";
        else if(i==1)value=pi_w.method?"유량":"압력";
        else{dcell_t c={0};pw_get(i-2,&c);value=fmt("%s %s",c.val,i==2?(pi_w.method?"mL/s":"bar"):i==3&&pi_w.end==2?"mL":"초");}
        dl_t(401,y,2,!pi_w.end&&i>1?D_SUB:D_AMT,value);
        dl_box(71,y+22,337,1,0,dl_c(D_LINE));
    }
    pl_solo();
}
static void pl_pi_row(lv_event_t *e){
    int k=(int)(intptr_t)lv_event_get_user_data(e);
    if(k==0){
        pi_w.end=(pi_w.end+1)%3;
        if(pi_w.end)pi_last=pi_w.end;
        pi_changed();page_values(M_PREINF);
    }else if(k==1){pi_w.method=!pi_w.method;pi_changed();page_values(M_PREINF);}
    else pw_tap(k-2);
}
static void pl_pi_controls(void){
    lv_obj_t *f=dp_screen(M_PREINF,pl_pi_page,NULL);
    for(int i=0;i<5;i++)dk_area(f,240,133+i*45,340,44,pl_pi_row,(void*)(intptr_t)i);
    pl_move_solo(dk_wing(f,DW_COM,false,ev_pi_back));
}
static void pl_metric(int x,const char *value,const char *unit,uint32_t color){
    char b[16];snprintf(b,sizeof b,"%s",value);
    char *p=strchr(b,' ');if(p)*p=0;
    neo(x,310,strlen(b)>5?22:29,color,b);
    neo(x,331,15,color,unit);
}
static void pl_shot_page(void){
    const ctrl_status_t *s=s_now();
    const mk_shot_t *h=b_shot(bv.run);
    const char *status;
    bool long_reason=b_top_line(s,bv.run,&status);
    if(md_vis(0,0,479,142)){
        dl_tc(240,33,D_AMT,status,214);
        const char *name=h&&h->name[0]?h->name:"수동 추출";
        pl_title(240,64,284,name,INK);
        neo(240,98,29,INK,fmt("%s초",bv.big));
        if(long_reason||bv.run)dl_tc(240,129,D_SUB,bv.l2,278);
    }
    if(h){
        if(md_vis(28,119,452,297)){
            bool o=th_graph;th_graph=true;sc_chart_paint(s,h,bv.run);th_graph=o;
        }
        if(md_vis(60,294,420,346)){
            pl_metric(bv.ws?125:172,bv.pv,"bar",INK);
            pl_metric(bv.ws?240:308,bv.fv,"mL/s",GOLD);
            if(bv.ws){float goal=b_goal(h,bv.run);pl_metric(355,bv.wv,goal>0?fmt("/ %g g",(double)goal):"g",CORAL);}
            for(int i=0;i<(bv.ws?2:1);i++)dl_box(bv.ws?182+116*i:240,303,1,35,0,0x54493d);
        }
    }
    if(bv.run){
        dot(PL_MID,PL_ACTION,PL_RADIUS,0x9b3c29);dl_box(PL_MID-11,PL_ACTION-11,22,22,5,0xfff4dc);
    }else{
        keycap(PL_MID,PL_ACTION,PL_RADIUS,0,true);keycap(PL_RIGHT,PL_ROW,32,2,true);
    }
    dl_wing(DW_SHOT,false,&dm_back,false);
    sweep(240,240,235,94,179,2,0x614d3c);
    for(int i=0;i<=12;i++)dl_ray(184+7*i,i%3?227:220,235,i%3?SAND:INK,1);
    if(h&&bv.ws&&b_goal(h,bv.run)>0){
        float g=strtof(bv.wv,NULL);
        sweep(240,240,235,4,86,2,0x614d3c);
        sweep(240,240,235,86-(int)(82*fminf(1,fmaxf(0,g/b_goal(h,bv.run)))),86,3,CORAL);
    }
}

/* Field taps and drags use the existing Naoken edit functions and constraints. */
static void pl_field_input(lv_event_t *e){
    static int y0,dx0,delta,page;
    static bool moved;
    lv_event_code_t code=lv_event_get_code(e);
    lv_indev_t *in=lv_indev_active();if(!in||ask_o)return;
    lv_point_t p;lv_indev_get_point(in,&p);
    int i=(intptr_t)lv_event_get_user_data(e);
    if(code==LV_EVENT_PRESSED){y0=p.y;dx0=p.x;delta=0;page=cur;moved=false;return;}
    if(cur!=page||hal_touch_count()>1){page=-1;return;}
    if(abs(dx0-p.x)>12||abs(y0-p.y)>10)moved=true;
    const dwin_t *w=cur==M_EDIT?&EW:cur==M_BRSTEP?&BC:&SW;
    if(i>=w->n())return;
    if(code==LV_EVENT_PRESSING){
        int step=(y0-p.y)/w->px[i];
        if(step!=delta){
            dcell_t v={0};w->get(i,&v);
            if(!v.dim&&!v.fix){w->step(i,step-delta);page_values(cur);}
            delta=step;
        }
    }else if(code==LV_EVENT_RELEASED&&!moved&&w->tap)w->tap(i);
}
static void pl_field(lv_obj_t *f,int x,int y,int w,int h,int i){
    lv_obj_t *o=dk_area(f,x,y,w,h,NULL,NULL);
    lv_obj_add_flag(o,LV_OBJ_FLAG_PRESS_LOCK);
    lv_obj_add_event_cb(o,pl_field_input,LV_EVENT_PRESSED,(void*)(intptr_t)i);
    lv_obj_add_event_cb(o,pl_field_input,LV_EVENT_PRESSING,(void*)(intptr_t)i);
    lv_obj_add_event_cb(o,pl_field_input,LV_EVENT_RELEASED,(void*)(intptr_t)i);
}
static void pl_edit_cells(void){
    for(int i=0;i<4;i++){
        int x=i%2?320:160,y=i<2?220:294;
        dcell_t cell={0};ew_get(i,&cell);
        dl_t(x,y,0,D_SUB,cell.name);
        neo(x,y+28,i<2?29:22,dl_c(i==1||i==3?D_AMT:D_TXT),cell.val);
    }
    dl_box(240,211,1,44,0,dl_c(D_LINE));dl_box(240,294,1,43,0,dl_c(D_LINE));
    dl_box(80,272,100,1,0,dl_c(D_LINE));dl_box(300,272,100,1,0,dl_c(D_LINE));
    neo(240,272,15,dl_c(D_AMT),fmt("%d / %d 단계",e_sel<E.n?e_sel+1:E.n,E.n));
}
static void pl_edit_fields(lv_obj_t *f){
    for(int i=0;i<4;i++)pl_field(f,i%2?320:160,i<2?235:308,156,63,i);
}
static void pl_glass_draw(int x,int y,int h,int grams,bool selected){
    unsigned line=selected?GOLD:SAND;
    dl_frame(x-32,y-29,64,59,12,line,2);
    dl_box(x-30,y-30,60,8,0,dl_c(D_FACE));
    if(h>0){
        h=h>53?53:h;
        dl_box(x-28,y+26-h,56,h,h>12?9:2,nk_th()==TH_CREAM?(selected?0xe9bc72:0xe1d2bb):(selected?0x9e6439:0x685037));
    }
    neo(x,y+1,22,INK,fmt("%d",grams));
}
static void pl_pour_page(void){
    const br_preset_t *p=bp();int n=p->n<BW_WIN?p->n:BW_WIN;
    neo(240,46,22,dl_c(D_AMT),"브루잉");
    dl_tc(240,82,wv.c1,wv.l1,300);
    neo(240,129,strlen(wv.g)>5?29:48,dl_c(D_TXT),wv.g);
    if(!wv.ns)neo(333,142,18,dl_c(D_SUB),"g");
    for(int j=0;j<n;j++){
        int i=wv.w0+j,x=80+160*(2*j+1)/n;bool now=wv.st==1&&i==wv.i;
        pl_glass_draw(x,202,wv.h[j]*53/60,lroundf(p->g[i]),now);
        dl_t(x,248,0,now?D_AMT:D_SUB,pour_name(i));
    }
    dl_t(240,275,0,D_TXT,wv.tm);
    bw_line_page(p,wv.w0,wv.st==1?wv.i:-1,wv.st,wv.cx);
    pl_pour_back();
    bool run=wv.st==1;
    dot(PL_MID,PL_POUR_ACTION,PL_RADIUS,run?0x9b3c29:GOLD);
    dl_icon(run?&dm_stop:&dm_check,PL_MID,PL_POUR_ACTION,run?0xfff4dc:NIGHT);
}
static void pl_bs_page(void){
    const br_preset_t *p=bp();
    int k=bw_edit,w0=bw_w0(p,k),n=p->n<BW_WIN?p->n:BW_WIN;
    neo(240,49,22,dl_c(D_TXT),g_prefs.br_preset<3?fmt("프리셋 %d",g_prefs.br_preset+1):"임시");
    neo(240,108,bp_total(p)>=1000?29:48,dl_c(D_TXT),fmt("%.0f",(double)bp_total(p)));
    neo(302,120,18,GOLD,"g");
    neo(119,108,22,CORAL,fmt("%d°C",p->temp));
    dl_t(369,85,0,D_AMT,pour_name(k));
    dot(350,127,20,dl_c(D_KTOP));dl_icon(&dm_trash24,350,127,dl_c(k?D_KIC:D_SUB));
    if(p->n<BR_POURS){dot(403,127,20,dl_c(D_KTOP));dl_icon(&dm_plus24,403,127,GOLD);}
    if(k)pl_next(60,189,-1);
    if(k+1<p->n)pl_next(420,189,1);
    dl_t(132,170,0,D_SUB,"시작 시각");
    int t=(int)p->start_s[k];
    neo(132,208,22,dl_c(D_TXT),fmt("%02d:%02d",t/60,t%60));
    pl_glass_draw(240,194,lroundf(53*fminf(1,p->g[k]/100)),lroundf(p->g[k]),true);
    dl_t(350,170,0,D_SUB,"유량");
    dcell_t v={0};bc_get(2,&v);
    dl_t(350,208,0,D_TXT,fmt("%s mL/s",v.val));
    bc_get(3,&v);
    dl_t(240,244,0,D_AMT,fmt("%s · %s",v.name,v.val));
    dl_tc(240,275,D_SUB,sv.l2,298);
    bw_line_page(p,w0,k,0,-1);
    pl_pour_back();
    dot(PL_MID,PL_POUR_ACTION,PL_RADIUS,GOLD);dl_icon(&dm_check,PL_MID,PL_POUR_ACTION,NIGHT);
}
static void pl_bs_fields(lv_obj_t *f){
    dk_area(f,120,108,101,58,ev_bs_temp,NULL);
    for(int i=0;i<3;i++)pl_field(f,132+i*108,190,103,79,i);
    pl_field(f,240,248,192,34,3);
}
static void pl_timer_page(void){
    sched_t *s=se();bool heat=!(s->flags&2);
    neo(240,47,22,dl_c(D_TXT),fmt("예약 %d / %d",sc_sel+1,SE.n));
    neo(240,101,48,dl_c(D_TXT),fmt("%02d:%02d",s->h,s->m));
    dl_icon(&dm_trash24,361,103,dl_c(D_SUB));
    for(int i=0;i<7;i++){
        int x=99+47*i;bool on=s->days&(1<<i);
        dot(x,160,19,dl_c(on?D_OKB:D_WIN));
        dl_text(x,160,0,dl_c(on?D_OKF:D_SUB),&nkt20,g_prefs.lang==NK_LANG_EN?EN2[i]:WDS[i]);
    }
    for(int i=0;i<2;i++){
        int x=165+i*150;bool lit=heat==!i;
        dl_box(x-71,194,142,40,20,dl_c(lit?D_OKB:D_WIN));
        dl_text(x,214,0,dl_c(lit?D_OKF:D_SUB),&nkt20,i?"가열 끄기":"가열 켜기");
    }
    dl_t(84,265,1,D_TXT,"보일러");
    if(heat){
        neo(310,265,22,dl_c(D_AMT),fmt("%d°C",s->temp));
        for(int i=0;i<2;i++){
            int x=235+i*147;dot(x,265,18,dl_c(D_KTOP));
            stroke(x-7,265,x+7,265,2,INK);if(i)stroke(x,258,x,272,2,INK);
        }
    }else dl_t(392,265,2,D_SUB,"꺼짐");
    dl_t(84,313,1,D_TXT,"스팀");pl_switch(170,313,heat&&(s->flags&1));
    dl_t(298,313,0,D_TXT,"예약");pl_switch(374,313,s->flags&4);
    dl_wing(DW_COM,false,&dm_back,false);
    if(SE.n<4)dl_wing(DW_COM,true,&dm_plus,false);
    dot(PL_MID,PL_ACTION,PL_RADIUS,GOLD);dl_icon(&dm_check,PL_MID,PL_ACTION,NIGHT);
}
static void pl_timer_key(lv_event_t *e){
    int key=(int)(intptr_t)lv_event_get_user_data(e);
    if(key==3)sw_tap(3);
    else if(abs(key)==2){sw_step(2,key);page_values(cur);}
    else if(se_rim())se_rset(((int)se()->temp+key-70)/30.f);
}
static void pl_timer_fields(lv_obj_t *f){
    for(int i=0;i<2;i++){
        pl_field(f,200+80*i,102,79,66,i);
        dk_area(f,165+150*i,214,143,43,pl_timer_key,(void*)(intptr_t)(i?-2:2));
        dk_area(f,235+147*i,265,54,46,pl_timer_key,(void*)(intptr_t)(i?1:-1));
    }
    for(int i=0;i<7;i++)dk_area(f,99+47*i,160,46,45,ev_se_day,(void*)(intptr_t)i);
    dk_area(f,361,103,51,49,ev_se_del,NULL);
    dk_area(f,143,313,137,41,pl_timer_key,(void*)3);
    dk_area(f,341,313,134,41,ev_se_on,NULL);
    dk_wing(f,DW_COM,false,ev_se_back);dk_wing(f,DW_COM,true,ev_se_add);
    pl_key(f,PL_MID,PL_ACTION,PL_RADIUS,ev_se_ok);
}
static void pl_shot_over(void){
    if(bv.run&&g_prefs.steam_on)pl_steam_gauge(ctrl_status(),g_prefs.steam_power,false);
    if(bv.run && bn.ned>=184 && bn.ned<=268)dl_ray(bn.ned,212,238,GOLD,3);
}
