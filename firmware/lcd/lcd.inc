/* 480 x 480 dial views. Draw with the current Naoken controller snapshots. */
#include "glyphs.h"
static uint8_t pl_sensors=1;
static const char *const pl_sensor_names[]={"보일러","그룹헤드","스팀"};
static int pl_sensor_count(void){return !!(pl_sensors&1)+!!(pl_sensors&2)+!!(pl_sensors&4);}
static int pl_direction;
static const char *const pl_dirs[]={"","프리인퓨전","스마트 추출","브루잉"};
/* The default amber palette retains its original widget shades. */
#define INK dl_c(D_TXT)
#define SAND dl_c(D_SUB)
#define GOLD dl_c(D_AMT)
#define CORAL dl_c(D_NED)
#define NIGHT (nk_th()==TH_CREAM?dl_c(D_FACE):0x201e1d)
#define PL_MINT (nk_th()==TH_CREAM?0x216057:0xa6d4c7)
#define COCOA pl_surface(0x483729)
static uint32_t pl_surface(uint32_t amber){
    return nk_th()==6?amber:nk_th()==TH_CREAM?0xeee2d1:dl_c(D_WIN);
}
static const neo_glyph *neo_find(int size,unsigned c){
    const neo_glyph *a;int n;
    switch(size){
#define NF(x) case x:a=neo##x;n=sizeof(neo##x)/sizeof(*a);break
    NF(15);NF(18);NF(22);NF(26);NF(29);NF(48);NF(75);
#undef NF
    default:return NULL;
    }
    int lo=0,hi=n;
    while(lo<hi){int m=(lo+hi)/2;if(a[m].code<c)lo=m+1;else hi=m;}
    return lo<n&&a[lo].code==c?a+lo:NULL;
}
static int neo(int x,int y,int size,unsigned color,const char *s){
    const neo_glyph *g[64];int n=0,w=0;
    const unsigned char *p=(const unsigned char*)s;
    while(*p&&n<64){
        unsigned code=*p++;
        if(code>=192){
            unsigned bytes=code<224?1:code<240?2:3;code&=63u>>bytes;
            while(bytes--&&(*p&192)==128)code=(code<<6)|(*p++&63);
        }
        g[n]=neo_find(size,code);
        if(!g[n]){dl_text(x,y,0,color,&nkt20,s);return dl_w(&nkt20,s);}
        w+=g[n++]->adv;
    }
    int left=x-w/2;
    for(int i=0;i<n;i++){
        const dl_mask_t *m=&g[i]->mask;
        dl_stamp(m,left+m->x,y+m->y,false,color);left+=g[i]->adv;
    }
    return w;
}
static void stroke(int x,int y,int xx,int yy,int w,uint32_t c){
    lv_draw_line_dsc_t d;lv_draw_line_dsc_init(&d);
    d.p1.x=x;d.p1.y=y;d.p2.x=xx;d.p2.y=yy;
    d.width=w;d.color=lv_color_hex(c);d.round_start=d.round_end=1;
    lv_draw_line(md_l,&d);
}
static void sweep(int x,int y,int r,int a,int b,int w,uint32_t c){
    if(b<=a)return;
    lv_draw_arc_dsc_t d;lv_draw_arc_dsc_init(&d);
    d.center.x=x;d.center.y=y;d.radius=r+w/2;d.width=w;d.start_angle=a;d.end_angle=b;
    d.rounded=1;d.color=lv_color_hex(c);lv_draw_arc(md_l,&d);
}
static void dot(int x,int y,int r,uint32_t c){dl_box(x-r,y-r,r*2,r*2,r,c);}
static void dial_base(void){
    // Clipped by the LVGL scene renderer, including its no-PSRAM fallback.
    dl_box(0,0,480,480,0,dl_c(D_FACE));
}
static int pl_title(int x,int y,int max,const char *s,unsigned c){
    int w=0;
    for(const unsigned char *p=(const unsigned char*)s;*p;p++){
        const neo_glyph *g=neo_find(26,*p);
        if(!g){w=0;break;}
        w+=g->adv;
    }
    if(w&&w<=max)return neo(x,y,26,c,s);
    if(dl_w(&nkt20,s)<max){dl_text(x,y,0,c,&nkt20,s);return dl_w(&nkt20,s);}
    char buf[100];snprintf(buf,sizeof buf,"%s",s);
    size_t n=strlen(buf);
    while(n&&dl_w(&nkt20,buf)>max-22){
        do n--;while(n&&((unsigned char)buf[n]&192)==128);
        buf[n]=0;
    }
    if(n+4<sizeof buf)strcpy(buf+n,"...");
    dl_text(x,y,0,c,&nkt20,buf);return dl_w(&nkt20,buf);
}
static float pl_temp(const ctrl_status_t *s,int i){return i==0?s->t_hw:i==1?s->t_gp:s->t_st;}
static bool pl_valid(float v){return isfinite(v)&&v>0&&v<200;}
static const char *pl_reading(const ctrl_status_t *s,int i){
    float v=pl_temp(s,i);
    return s->link_ok&&pl_valid(v)?fmt("%.0f",(double)v):"—";
}
static bool pl_ready(void){
    const ctrl_status_t *s=ctrl_status();
    return s->link_ok&&!s->err&&s->act==ACT_NONE&&s->state==MS_READY&&
           ctrl_paddle_at_zero()&&g_prefs.heat_on&&!ctrl_steam_running();
}
static void keycap(int x,int y,int r,int kind,bool active){
    unsigned c=kind==1&&nk_th()==6?0xffbb8d:GOLD;
    bool play=kind==0;
    if(play)dot(x,y,r,active?dl_c(D_AM):0x706253);
    else pl_disc(x,y,r,kind==1?pl_surface(0x55382a):COCOA,0x936a43,1);
    if((kind==1&&ctrl_status()->act==ACT_HOTWATER)||(kind==2&&ctrl_status()->act==ACT_FLUSH)){
        pl_disc(x,y,r,kind==1?pl_surface(0x55382a):COCOA,CORAL,4);
        dl_box(x-9,y-9,18,18,3,INK);return;
    }
    if(play){dl_icon(&dm_play,x+1,y,0x211d1a);return;}
    if(kind==1){
        dl_frame(x-10,y-4,16,14,5,c,2);stroke(x-9,y-4,x+5,y-4,2,c);
        sweep(x+6,y,5,270,450,2,c);
        for(int i=-6;i<=2;i+=4)stroke(x+i,y-10,x+i,y-8,2,c);
    }else if(kind==2){
        stroke(x-9,y-9,x-5,y-5,2,c);stroke(x-10,y+1,x+1,y-10,2,c);
        stroke(x-8,y+3,x+3,y-8,2,c);
        for(int i=-1;i<=1;i++)for(int j=0;j<2;j++){
            int u=x+2+4*i+4*j,v=y+2-4*i+4*j;
            stroke(u,v,u+1,v+1,2,c);
        }
    }else if(kind==4){
        for(int i=-1;i<=1;i+=2){
            stroke(x-9,y+i*5,x+9,y+i*5,2,c);dot(x+i*3,y+i*5,4,c);dot(x+i*3,y+i*5,2,COCOA);
        }
    }else dl_icon(&dm_edit20,x,y,c);
}
static void keys(bool home,bool enabled,bool pour){
    if(home)keycap(PL_LEFT,PL_ROW,33,1,true);
    else if(pour)pl_pour_back();
    else dl_wing(DW_COM,false,&dm_back,false);
    keycap(PL_MID,pour?PL_POUR_ACTION:PL_ACTION,PL_RADIUS,0,enabled);
    keycap(PL_RIGHT,pour?PL_POUR_ROW:PL_ROW,33,2,true);
}
static void weight_chip(int y){
    float w;bool has=!g_prefs.scale_off&&mk_scale_weight(&w)&&isfinite(w);
    dl_box(190,y-16,100,32,16,pl_surface(0x353230));dl_frame(190,y-16,100,32,16,0x514941,1);
    neo(240,y,18,has?INK:CORAL,has?fmt("%.1f g",(double)w):g_prefs.scale_off?"저울 꺼짐":"저울 없음");
}
static void thermo(int x,int y){
    dl_frame(x-2,y-7,5,13,2,GOLD,1);dot(x,y+5,4,GOLD);dot(x,y+5,2,NIGHT);stroke(x,y-1,x,y+5,1,GOLD);
}
/* 190 °C is the top of the display scale, independent of the changing
 * standby / dispensing target. Invalid readings leave the track empty. */
static bool pl_steam_valid(const ctrl_status_t *s){
    return s->have_resp && s->link_ok && !s->err && pl_valid(s->t_st);
}
static int pl_steam_arc(const ctrl_status_t *s){
    if(!g_prefs.steam_on || !pl_steam_valid(s))return 0;
    return (int)lroundf(81*fminf(1,s->t_st/190.0f));
}
static void pl_steam_gauge(const ctrl_status_t *s,int power,bool preview){
    for(int j=0;j<7;j++){
        bool active=(g_prefs.steam_on||preview)&&j>=7-power;
        sweep(240,240,236,274+12*j,283+12*j,6,active?(preview?GOLD:CORAL):0x554e45);
    }
    if(g_prefs.steam_on){
        sweep(240,240,226,274,355,2,0x554e45);
        sweep(240,240,226,355-pl_steam_arc(s),355,2,CORAL);
    }
}
/* Fixed scale includes the boiler offset above the brew setpoint.
 * Only a fresh boiler reading can fill the inner arc, never the group sensor. */
static int pl_boiler_arc(const ctrl_status_t *s){
    if(!g_prefs.heat_on||!s->have_resp||!s->link_ok||s->err||
       !isfinite(s->t_hw)||s->t_hw<5||s->t_hw>139)return 0;
    return lroundf(82*fminf(1,s->t_hw/110.0f));
}
static void pl_boiler_gauge(const ctrl_status_t *s,float target,bool preview){
    int end=184+lroundf(82*fminf(1,fmaxf(0,(target-70)/28)));
    sweep(240,240,236,184,266,6,0x574f44);
    if(g_prefs.heat_on||preview){
        sweep(240,240,236,184,end,6,GOLD);
        dot(dl_px(236,90+end),dl_py(236,90+end),3,GOLD);
    }
    if(g_prefs.heat_on){
        sweep(240,240,226,184,266,2,0x574f44);
        sweep(240,240,226,184,184+pl_boiler_arc(s),2,GOLD);
    }
}
static int pl_limit_divisions(void){return h_flow()?90:12;}
static void pl_limit_arc(void){
    int count=pl_limit_divisions();
    float fraction=fminf(1,h_max()/h_range());
    int end=lroundf(count*fraction);
    sweep(240,240,236,90,180,2,0x534e45);
    sweep(240,240,236,90,90+lroundf(90*fraction),3,INK);
    for(int i=0;i<=count;i++){
        bool main=!h_flow()||i%10==0;
        int r=main?225:i%5==0?229:233;
        dl_ray(180+90.0f*i/count,r,239,i<=end?INK:dl_c(D_LINE),main?2:1);
    }
    dl_ray(180+90*fminf(1,o1_paddle()/h_range()),213,226,INK,3);
    if(hp.rim)dl_ray(180+90*fraction,209,239,GOLD,4);
}
static void milk_home(void){
    const ctrl_status_t *s=ctrl_status();
    dial_base();
    float temp=hp.cell==0?hp.temp:g_prefs.brew_temp;
    int steam=hp.cell==2?hp.steam:g_prefs.steam_power;
    float target=hp.cell==1?hp.tw:mk_dose();
    if(md_vis(0,0,234,234))pl_boiler_gauge(s,temp,hp.cell==0);
    if(md_vis(245,0,479,234))pl_steam_gauge(s,steam,hp.cell==2);
    sweep(240,240,236,4,86,4,0x554e45);
    if(target>0&&!g_prefs.scale_off){
        int a=86-lroundf(82*target/100);sweep(240,240,236,a,86,4,CORAL);dl_ray(90+a,224,238,CORAL,2);dot(dl_px(223,90+a),dl_py(223,90+a),4,CORAL);
    }
    if(md_vis(0,236,244,479))pl_limit_arc();
    keycap(240,76,31,4,true);
    thermo(87,95);neo(135,95,15,SAND,"목표 온도");
    uint32_t steam_color=g_prefs.steam_on?CORAL:SAND;
    neo(364,95,15,SAND,g_prefs.steam_on?"스팀 켜짐":"스팀 꺼짐");
    for(int j=0;j<3;j++){int x=311+5*j;stroke(x,90,x+2,94,1,steam_color);stroke(x+2,94,x,100,1,steam_color);}
    if(g_prefs.heat_on||hp.cell==0){neo(118,126,29,INK,fmt("%.0f",(double)temp));neo(155,132,15,GOLD,"°C");}
    else neo(130,126,18,SAND,"꺼짐");
    neo(350,126,29,INK,fmt("%d",steam));neo(374,130,15,steam_color,"단");
    int n=pl_sensor_count(),j=0;
    for(int i=0;i<3;i++)if(pl_sensors&(1<<i)){
        int x=240+(2*j++-n+1)*(n==3?47:58);
        const char *v=pl_reading(s,i);
        uint32_t tint[]={GOLD,PL_MINT,CORAL};
        if(n==1){
            int w=neo(x,159,48,INK,v);
            neo(x+w/2+14,170,18,GOLD,"°C");
        }else{
            neo(x,156,22,tint[i],fmt("%s°",v));
            neo(x,181,15,SAND,pl_sensor_names[i]);
        }
    }
    if(s->state!=MS_READY||s->act!=ACT_NONE||!g_prefs.heat_on||ctrl_steam_running())
        dl_text(240,32,0,GOLD,&nkt20,hv.l1);
    if(hv.pf&&pl_direction)dl_text(240,215,0,GOLD,&nkt20,pl_dirs[pl_direction]);
    else if(hv.pf){
        int w=pl_title(240,215,318,hv.l2,INK);
        int x=240-w/2-17,r=240+w/2+16;
        nk_pi_t pi;mk_prof_get_pi(g_prefs.profile,&pi);
        sweep(x,216,6,0,180,1,0xb79469);stroke(x-6,216,x,206,1,0xb79469);stroke(x+6,216,x,206,1,0xb79469);
        if(pi.end)dot(x,216,5,GOLD);
        stroke(r-4,218,r,222,2,GOLD);stroke(r,222,r+4,218,2,GOLD);
    }else pl_title(240,215,423,hv.l2,CORAL);
    weight_chip(272);
    sweep(60,266,8,155,385,1,GOLD);stroke(60,266,65,261,2,GOLD);
    neo(105,265,15,SAND,h_flow()?"유량모드":"압력모드");
    if(!h_flow())neo(53,300,15,INK,"최대");
    neo(h_flow()?78:95,295,29,INK,fmt(h_flow()?"%.1f":"%.0f",(double)h_max()));
    neo(h_flow()?131:145,301,15,INK,h_flow()?"mL/s":"bar");
    stroke(350,260,350,270,2,CORAL);stroke(344,261,356,261,1,CORAL);
    for(int j=-1;j<=1;j+=2){int x=350+5*j;stroke(x,261,x-3,267,1,CORAL);stroke(x,261,x+3,267,1,CORAL);sweep(x,266,3,0,180,1,CORAL);}
    neo(398,265,15,SAND,"목표 무게");
    if(target>0&&!g_prefs.scale_off){
        int w=neo(383,295,29,INK,fmt("%.1f",(double)target));neo(393+w/2,300,15,CORAL,"g");
    }else neo(388,295,18,SAND,"꺼짐");
    keys(true,hv.can,false);
    if(s->act==ACT_BREW)dl_icon(&dm_stop,PL_MID,PL_ACTION,CORAL);
}
static void milk_profile(void){
    dial_base();
    dl_box(102,43,276,54,27,pl_surface(0x34312f));
    dl_box(104+91*p_tab,46,88,48,24,GOLD);
    dl_icon(&dm_star28,148,70,p_tab==0?NIGHT:INK);
    neo(240,70,15,p_tab==1?NIGHT:INK,"프로필");
    neo(331,70,15,p_tab==2?NIGHT:INK,"히스토리");
    if(pv.empty){dl_text(240,200,0,INK,&nkt20,p_tab==TAB_HIST?"추출 기록 없음":"즐겨찾기 없음");}
    else {
        int w=pl_title(240,123,300,pv.name,INK);
        for(int i=0;i<3;i++)dot(254+w/2,116+i*6,2,GOLD);
        const char *s=strstr(pv.sub," · ");
        neo(240,151,15,SAND,p_tab==TAB_HIST?pv.sub:s?s+4:pv.sub);
        for(int j=0;j<4;j++)stroke(72,171+j*36,408,171+j*36,1,0x49403a);
        stroke(72,171,72,279,1,0x776f63);
        const lv_area_t a={72,171,408,279};
        p_plot_paint(&a);
        neo(54,152,15,INK,"bar");neo(422,152,15,GOLD,"mL/s");
        for(int i=0;i<4;i++){
            neo(55,171+36*i,15,INK,pv.lb[i]);neo(424,171+36*i,15,GOLD,pv.rb[i]);
            neo(pv.txx[i],291,15,SAND,pv.tx[i]);
        }
        if(p_tab==TAB_HIST&&mk_hist_count()){
            const mk_shot_t *h=mk_hist_get(p_hk);int k=h->n?h->n-1:0;
            neo(129,315,22,INK,fmt("%.1f",h->p[k]*.01));
            neo(240,315,22,GOLD,fmt("%.1f",h->f[k]*.01));
            neo(351,315,22,CORAL,h->final_g>0?fmt("%.1f",(double)h->final_g):"—");
            neo(129,335,15,SAND,"bar");neo(240,335,15,SAND,"mL/s");
            neo(351,335,15,CORAL,h->target_g>0?fmt("/ %g g",(double)h->target_g):"g");
        }else dl_tc(240,319,D_TXT,pv.val,357);
    }
    for(int i=-1;i<=1;i+=2){
        int x=240+i*210;unsigned c=(i<0?pv.prev:pv.next||pv.plus)?INK:0x675744;
        stroke(x,225,x-i*8,217,2,c);stroke(x,225,x-i*8,233,2,c);
    }
    keys(false,!pv.empty,false);
    if(pv.plus)dl_icon(&dm_plus24,446,190,GOLD);
}
static void milk_brewing(void){
    if(wv.st){bw_page();return;}
    dial_base();
    const br_preset_t *p=bp();int preset=g_prefs.br_preset;
    int a=184+(p->temp-70)*75/30;
    sweep(240,240,232,184,259,3,0x50483d);
    sweep(240,240,232,184,a,3,INK);
    for(int i=0;i<=30;i++)dl_ray(274+i*2.5f,i%5?218:210,225,274+i*2.5f<=a+90?SAND:0x675b4c,1);
    dl_ray(90+a,210,230,GOLD,3);float gp=ctrl_status()->t_gp;
    if(pl_valid(gp)){
        float now=274+2.5f*fminf(30,fmaxf(0,gp-70));
        dot(dl_px(232,now),dl_py(232,now),5,INK);
    }
    for(int i=0;i<3;i++)sweep(240,240,232,283+24*i,305+24*i,i==preset?5:3,i==preset?GOLD:0xaa9984);
    neo(240,50,22,INK,"브루잉");
    int w=neo(234,115,bp_total(p)>=1000?29:48,INK,fmt("%.0f",(double)bp_total(p)));
    neo(248+w/2,131,18,SAND,"g");
    neo(113,131,22,nk_th()==6?0xffbd66:GOLD,fmt("%d°C",p->temp));
    neo(112,167,15,SAND,fmt("현재 %s°C",pl_reading(ctrl_status(),1)));
    neo(366,131,22,GOLD,preset>2?"임시":fmt("%d/3",preset+1));
    dl_box(326,150,82,35,18,pl_surface(0x604831));dl_icon(&dm_edit20,349,167,INK);neo(379,167,15,INK,"편집");
    weight_chip(171);
    int n=ww_n(),w0=wv.w0;float max=100;
    for(int i=0;i<n;i++)max=fmaxf(max,p->g[w0+i]);

    for(int i=0;i<n;i++){
        int j=w0+i,x=240+80*i-(n-1)*40;int h=lroundf(32*p->g[j]/max)+9;
        dl_frame(x-31,211,62,60,14,SAND,2);dl_box(x-30,206,60,15,0,NIGHT);
        dl_box(x-28,268-h,56,h,10,pl_surface(0x544332));
        for(int k=0;k<h-9;k++){
            int v=nk_th()==TH_CREAM?240-k*20/h:135-k*60/h;
            dl_box(x-28,268-h+k,56,1,0,(v<<16)|((v-19)<<8)|(v-40));
        }
        neo(x,241,22,INK,fmt("%.0f",(double)p->g[j]));
    }
    bw_line_page(p,w0,-1,0,-1);
    if(w0>0)dl_icon(&dm_left,47,241,GOLD);
    if(w0+n<p->n)dl_icon(&dm_right,433,241,GOLD);
    if(mk_scale_time_only())dl_text(240,196,0,CORAL,&nkt20,"시간 기준");
    keys(false,wv.can,true);
}
static void milk_smart(void){
    dial_base();
    neo(240,50,22,INK,"스마트 추출");
    neo(155,94,15,SAND,"목표 시간 · 초");neo(325,94,15,SAND,"목표 무게 · g");
    stroke(240,97,240,158,1,0x5d5041);
    neo(155,134,48,INK,fmt("%.0f",(double)g_prefs.sm_s));neo(325,134,48,GOLD,fmt("%.1f",(double)g_prefs.sm_g));
    float fd=0,end=0;int hold=0;bool full=false;
    if(mk_smart_plan(g_prefs.sm_s,g_prefs.sm_g,&fd,&end,&hold,&full)&&full)
        dl_text(240,188,0,SAND,&nkt20,fmt("첫 방울 %.1f초 · 예상 %.1f초",(double)fd,(double)end));
    else neo(240,188,15,SAND,"목표 경로 · 기록 수집 중");
    for(int i=0;i<3;i++)stroke(80,216+37*i,400,216+37*i,1,0x514638);
    for(int i=0;i<32;i++)stroke(80+10*i,290-i*74/32,85+10*i,289-i*74/32,2,SAND);
    for(int y=216;y<290;y+=6)stroke(400,y,400,y+2,1,SAND);
    dot(400,216,4,INK);neo(435,215,15,SAND,fmt("%.1f",(double)g_prefs.sm_g));
    neo(435,238,15,SAND,"g");neo(80,309,15,SAND,"0초");
    neo(399,309,15,INK,fmt("%.0f초",(double)g_prefs.sm_s));
    float grams;bool linked=mk_scale_weight(&grams);
    if(linked)weight_chip(322);
    else dl_text(240,322,0,CORAL,&nkt20,"저울 연결 필요");
    keys(false,pl_ready()&&linked,false);
}
static void milk_clock(void){
    dial_base();int64_t now=0;hal_clock(&now);int sec=now%60;
    for(int j=0;j<60;j++){
        dl_ray(6*j,j%5?214:207,220,j%5?0x92816d:INK,2);
        if(!(j%10))neo(dl_px(194,6*j),dl_py(194,6*j),18,SAND,fmt("%02d",j));
    }
    sweep(240,240,226,270,270+6*sec,2,GOLD);
    dot(dl_px(226,6*sec),dl_py(226,6*sec),3,GOLD);
    stroke(167,88,184,88,1,0x8f7353);stroke(296,88,313,88,1,0x8f7353);
    neo(240,86,15,GOLD,"P R I M U S");
    neo(240,139,22,SAND,ck.date);
    neo(240,238,75,INK,ck.time);
    thermo(124,336);neo(172,335,22,GOLD,ck.temp);
    int hr,mn,deg;char day[18];
    if(sscanf(ck.next,"%17s %d:%d · %d",day,&hr,&mn,&deg)==4){
        neo(329,322,22,INK,fmt("%02d:%02d",hr,mn));neo(324,351,15,GOLD,fmt("%s · %d°C",day,deg));
        sweep(277,325,8,0,360,2,GOLD);stroke(277,325,277,320,1,GOLD);stroke(277,325,281,325,1,GOLD);
    }else neo(317,326,18,INK,ck.sub[0]?ck.sub:ck.next);
    if(ck.warn)neo(240,375,18,CORAL,"수위 확인");
}
