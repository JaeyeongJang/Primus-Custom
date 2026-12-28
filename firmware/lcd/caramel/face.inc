/* Caramel, in physical LCD coordinates. Paint from the native state snapshots. */
#define PL_CARD dl_c(D_WIN)
#define PL_EDGE dl_c(D_LINE)
#define PL_DIM (nk_th()==TH_CREAM?0xcdbba6:0x57463a)
#define PL_GOLD (nk_th()==TH_CREAM?0x855019:0xffda82)
static void tile(int x,int y,int w,int h,int r,uint32_t fill,uint32_t border){
    dl_box(x-w/2,y-h/2,w,h,r,border);
    dl_box(x-w/2+1,y-h/2+1,w-2,h-2,r-1,fill);
}
static void arc_scale(int start,int end,int count,int major,float part,unsigned c){
    int lo=start<end?start:end,hi=start<end?end:start;
    part=fminf(1,fmaxf(0,part));
    int tip=start+lroundf((end-start)*part);
    sweep(240,240,224,lo,hi,2,PL_DIM);
    if(tip!=start)sweep(240,240,224,start<end?start:tip,start<end?tip:start,3,c);
    for(int i=0;i<=count;i++){
        float a=90+start+(end-start)*(float)i/count;
        dl_ray(a,i%major?229:226,231,i<=part*count&&part>0?c:SAND,1);
    }
    if(part>0)dot(dl_px(224,90+tip),dl_py(224,90+tip),3,c);
}
static void pl_steam_gauge(const ctrl_status_t *s,int power,bool preview){
    arc_scale(356,274,7,1,power/7.f,g_prefs.steam_on||preview?CORAL:SAND);
    if(g_prefs.steam_on){
        sweep(240,240,217,274,356,2,PL_DIM);
        sweep(240,240,217,356-pl_steam_arc(s),356,2,CORAL);
    }
}
static void pl_boiler_gauge(const ctrl_status_t *s,float t,bool preview){
    arc_scale(184,266,28,4,(t-70)/28,g_prefs.heat_on||preview?GOLD:SAND);
    if(g_prefs.heat_on){
        sweep(240,240,217,184,266,2,PL_DIM);
        sweep(240,240,217,184,184+pl_boiler_arc(s),2,GOLD);
    }
}
static int pl_limit_divisions(void){return h_flow()?90:12;}
static void pl_scale(int y){
    float w=0;
    bool off=g_prefs.scale_off,ok=!off&&mk_scale_weight(&w)&&isfinite(w);
    unsigned c=off?SAND:ok?GOLD:CORAL;
    tile(240,y,112,34,17,PL_CARD,PL_EDGE);
    stroke(195,y-6,213,y-6,2,c);
    dl_frame(197,y-2,15,9,3,c,1);dot(204,y+2,2,c);
    if(off)stroke(194,y-9,214,y+9,2,CORAL);
    neo(252,y,15,ok?INK:c,off?"꺼짐":ok?fmt("%.1f g",(double)w):"미연결");
}
static void pl_guide(void){
    static const int x[]={0,99,381,240,240},y[]={0,222,222,365,91};
    static const char *const names[]={"","프리인퓨전","스마트 추출","브루잉","히스토리"};
    for(int i=1;i<=4;i++){
        bool on=i==pl_direction;
        stroke(240,222,x[i],y[i],2,on?GOLD:PL_DIM);
        tile(x[i],y[i],146,54,27,on?GOLD:PL_CARD,on?GOLD:PL_EDGE);
        neo(x[i],y[i],18,on?NIGHT:INK,names[i]);
    }
    keycap(240,222,29,4,true);
    neo(240,417,15,SAND,pl_direction==5?"원하는 방향으로 미세요":"손을 떼면 선택돼요");
}
static bool pl_weight_paused;
static void milk_home(void){
    const ctrl_status_t *s=ctrl_status();
    dial_base();
    if(pl_direction){pl_guide();return;}
    float temp=hp.cell==0?hp.temp:g_prefs.brew_temp;
    int steam=hp.cell==2?hp.steam:g_prefs.steam_power;
    float target=hp.cell==1?hp.tw:mk_dose();
    bool boiler=g_prefs.heat_on||hp.cell==0,hot=g_prefs.steam_on||hp.cell==2,weight=target>0&&!g_prefs.scale_off;
    if(md_vis(0,0,234,234))pl_boiler_gauge(s,temp,hp.cell==0);
    if(md_vis(245,0,479,234))pl_steam_gauge(s,steam,hp.cell==2);
    if(md_vis(0,236,244,479))arc_scale(90,180,pl_limit_divisions(),h_flow()?10:1,h_max()/h_range(),PL_MINT);
    if(md_vis(245,245,479,479))arc_scale(86,4,100,10,(pl_weight_paused&&!target&&hp.cell!=1?g_prefs.tw_last:target)/100,weight?PL_GOLD:SAND);
    neo(240,65,15,hv.can?GOLD:CORAL,hv.l1);
    tile(240,111,276,42,21,PL_CARD,PL_EDGE);
    pl_title(hv.pf?228:240,111,hv.pf?222:255,hv.l2,hv.pf?INK:PL_GOLD);
    if(hv.pf){stroke(344,109,349,114,2,GOLD);stroke(349,114,354,109,2,GOLD);}
    stroke(62,221,187,221,1,PL_EDGE);stroke(293,221,418,221,1,PL_EDGE);
    thermo(81,164);neo(127,164,15,boiler?GOLD:SAND,"목표 온도");
    for(int j=0;j<3;j++){int x=326+5*j;stroke(x,158,x+2,164,1,hot?CORAL:SAND);stroke(x+2,164,x,170,1,hot?CORAL:SAND);}
    neo(366,164,15,hot?CORAL:SAND,"스팀");
    if(boiler){neo(109,195,29,INK,fmt("%.0f",(double)temp));neo(145,199,15,GOLD,"°C");}
    else neo(121,195,22,SAND,"꺼짐");
    if(hot){neo(348,195,29,INK,fmt("%d",steam));neo(373,199,15,CORAL,"단");}
    else neo(357,195,22,SAND,"꺼짐");
    keycap(240,209,29,4,true);
    neo(119,246,15,PL_MINT,h_flow()?"패들 유량":"패들 압력");
    neo(102,276,29,INK,fmt(h_flow()?"%.1f":"%.0f",(double)h_max()));
    neo(150,281,15,PL_MINT,h_flow()?"mL/s":"bar");
    neo(359,246,15,weight?PL_GOLD:SAND,"목표 무게");
    if(weight){int w=neo(350,276,29,INK,fmt("%g",(double)target));neo(362+w/2,281,15,PL_GOLD,"g");}
    else neo(359,276,22,SAND,"꺼짐");
    pl_scale(277);
    int n=pl_sensor_count(),j=0;
    dl_box(90,305,300,36,18,PL_CARD);
    for(int i=0;i<3;i++)if(pl_sensors&(1<<i)){
        int x=240+(2*j++-n+1)*50;
        neo(x-21,323,15,SAND,i==1?"그룹":pl_sensor_names[i]);
        neo(x+24,323,15,i==0?GOLD:i==1?PL_MINT:CORAL,fmt("%s°",pl_reading(s,i)));
    }
    keys(true,hv.can,false);
}
static void milk_profile(void){
    dial_base();sweep(240,240,229,0,360,1,PL_EDGE);
    tile(240,87,286,46,23,PL_CARD,PL_EDGE);
    const char *labels[]={"즐겨찾기","프로필","히스토리"};
    for(int i=0;i<3;i++){
        int x=147+i*93;
        if(p_tab==i)dl_box(x-47,67,94,40,20,GOLD);
        neo(x,87,18,p_tab==i?NIGHT:SAND,labels[i]);
    }
    if(pv.empty)neo(240,218,18,INK,p_tab==TAB_HIST?"아직 추출 기록이 없어요":"저장된 프로필이 없어요");
    else{
        for(int d=-1;d<=1;d+=2)if(d<0?pv.prev:pv.next||pv.plus){
            tile(240+276*d,225,230,172,24,PL_CARD,PL_EDGE);
            int x=240+189*d;stroke(x-6*d,215,x+2*d,223,2,GOLD);stroke(x-6*d,231,x+2*d,223,2,GOLD);
        }
        tile(240,216,254,192,28,PL_CARD,GOLD);
        pl_title(233,148,192,pv.name,INK);
        for(int j=-1;j<=1;j++)dot(345,148+j*6,2,GOLD);
        dl_tc(240,174,D_SUB,pv.sub,224);
        const lv_area_t a={139,192,341,256};p_plot_paint(&a);
        neo(240,285,15,INK,pv.val);
    }
    keys(false,!pv.empty,false);
}
