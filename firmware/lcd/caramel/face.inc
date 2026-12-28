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
        dl_ray(a,i%major?229:226,231,i<=part*count&&part>0?c:i%major?PL_DIM:nk_th()==TH_CREAM?0x9d8269:0x8e7460,1);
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
    int width=y==278?100:116,x=240-width/2+21;
    if(off)tile(240,y,width,35,18,PL_CARD,PL_EDGE);
    else dl_box(240-width/2,y-17,width,35,18,PL_CARD);
    symbol(&ci_scale,x,y,c);
    if(off){stroke(x-9,y-9,x+9,y+9,5,NIGHT);stroke(x-9,y-9,x+9,y+9,2,CORAL);}
    else if(!ok){dot(x+8,y-7,6,CORAL);neo(x+8,y-7,14,NIGHT,"!");}
    fit_label(253,y,width==100?15:17,width-42,ok?INK:c,off?"꺼짐":ok?fmt("%.1f g",(double)w):"미연결");
}
static void pl_guide(void){
    static const int x[]={0,99,381,240,240},y[]={0,222,222,365,91};
    static const char *const names[]={"","프리인퓨전","스마트 추출","브루잉","히스토리"};
    for(int i=1;i<=4;i++){
        bool on=i==pl_direction;
        stroke(240,222,x[i],y[i],2,on?GOLD:PL_DIM);
        tile(x[i],y[i],146,54,27,on?GOLD:PL_CARD,on?GOLD:PL_EDGE);
        symbol(i==1?&ci_drop:i==2?&ci_pressure:i==3?&ci_cup:&ci_time,x[i]-50,y[i],on?NIGHT:GOLD);
        fit_label(x[i]+12,y[i],17,104,on?NIGHT:INK,names[i]);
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
    int sw=neo_width(15,hv.l1);
    dot(234-(sw<0||sw>194?194:sw)/2,65,3,hv.can?GOLD:CORAL);
    fit_label(247,65,15,194,hv.can?GOLD:CORAL,hv.l1);
    tile(240,111,276,44,22,PL_CARD,PL_EDGE);
    fit_label(hv.pf?230:240,111,hv.pf?22:18,hv.pf?192:222,hv.pf?INK:PL_GOLD,hv.l2);
    if(hv.pf)symbol(&ci_more,348,111,GOLD);
    stroke(55,222,193,222,1,PL_EDGE);stroke(287,222,425,222,1,PL_EDGE);
    const char *labels[]={"목표 온도","스팀",h_flow()?"패들 유량":"패들 압력","목표 무게"};
    const dl_mask_t *icons[]={&ci_heat,&ci_steam,h_flow()?&ci_flow:&ci_pressure,&ci_weight};
    const unsigned colors[]={boiler?GOLD:SAND,hot?CORAL:SAND,PL_MINT,weight?PL_GOLD:SAND};
    for(int i=0;i<4;i++){
        int x=i%2?364:116,y=i<2?162:249;
        symbol(icons[i],x-neo_width(16,labels[i])/2-4,y,colors[i]);
        neo(x+12,y,16,colors[i],labels[i]);
        if((i==0&&!boiler)||(i==1&&!hot)||(i==3&&!weight))neo(x,y+32,24,SAND,"꺼짐");
    }
    if(boiler)measure(116,194,34,132,fmt("%.0f",(double)temp),"°C",INK,GOLD);
    if(hot)measure(364,194,34,132,fmt("%d",steam),"단",INK,CORAL);
    measure(116,281,34,132,fmt(h_flow()?"%.1f":"%.0f",(double)h_max()),h_flow()?"mL/s":"bar",INK,PL_MINT);
    if(weight)measure(364,281,34,132,fmt("%g",(double)target),"g",INK,PL_GOLD);
    keycap(240,209,30,4,true);pl_scale(278);
    int n=pl_sensor_count(),j=0,step=n==3?101:109;
    dl_box(240-(n*step+9)/2,308,n*step+9,37,18,PL_CARD);
    for(int i=0;i<3;i++)if(pl_sensors&(1<<i)){
        int x=240+(2*j-n+1)*step/2;
        if(j++)stroke(x-step/2,319,x-step/2,333,1,PL_EDGE);
        neo(x-21,326,14,SAND,i==1?"그룹":pl_sensor_names[i]);
        neo(x+23,326,117,i==0?GOLD:i==1?PL_MINT:CORAL,fmt("%s°",pl_reading(s,i)));
    }
    keys(true,hv.can,false);
}
static void page_marks(int index,int count){
    if(count>10){neo(240,333,15,SAND,fmt("%d / %d",index+1,count));return;}
    for(int i=0;i<count;i++){
        int x=240+(2*i-count+1)*17/2,w=i==index?13:6;
        dl_box(x-w/2,329,w,6,3,i==index?GOLD:PL_DIM);
    }
}
static void card_shell(int x,bool side){
    unsigned fill=nk_th()==TH_CREAM?0xfffdf8:PL_CARD;
    if(side)tile(x,225,230,172,25,tint(NIGHT,fill,140),tint(NIGHT,PL_EDGE,140));
    else tile(x,216,254,192,28,fill,tint(fill,GOLD,134));
}
/* Chart helpers consume centiseconds and hundredths of a bar. Restore the
   shared plot viewport before any other screen uses it. */
static void card_line(int x,bool side,const uint16_t *t,const uint16_t *v,int n,unsigned color){
    if(!t||!v||n<2||!t[n-1])return;
    int x0=SC_X0,x1=SC_X1,y0=SC_Y0,y1=SC_Y1;
    int half=side?92:102;
    SC_X0=x-half;SC_X1=x+half;SC_Y0=side?204:192;SC_Y1=side?262:257;
    int peak=100;
    for(int i=0;i<n;i++)if(v[i]>peak)peak=v[i];
    if(side)color=tint(PL_CARD,color,126);
    stroke(SC_X0,SC_Y1,SC_X1,SC_Y1,1,PL_EDGE);
    float span=(t[n-1]+.1f)*.01f,high=(peak+.1f)*.01f;
    bool raw=md_raw;md_raw=true;
    sc_fill(t,v,n,span,high,color,side?40:82,8);
    sc_series(t,v,n,span,high,color,3);
    md_raw=raw;SC_X0=x0;SC_X1=x1;SC_Y0=y0;SC_Y1=y1;
}
static void milk_profile(void){
    dial_base();
    tile(240,87,286,46,23,PL_CARD,PL_EDGE);
    const char *labels[]={"즐겨찾기","프로필","히스토리"};
    for(int i=0;i<3;i++){
        int x=147+i*93;
        if(p_tab==i)dl_box(x-47,67,94,40,20,GOLD);
        neo(x,87,p_tab==i?117:17,p_tab==i?NIGHT:SAND,labels[i]);
    }
    bool hist=p_tab==TAB_HIST;
    int idx[PROFILE_COUNT],count=hist?mk_hist_count():prof_shown(idx),pos=hist?p_hk:p_k;
    if(pv.empty||!count||pos<0||pos>=count){
        neo(240,209,20,INK,hist?"아직 추출 기록이 없어요":"저장된 프로필이 없어요");
        neo(240,248,17,SAND,hist?"추출이 끝나면 여기에 저장돼요":"프로필 탭에서 추가하세요");
    }else{
        for(int j=-1;j<=1;j++){
            if(j&&count<2)continue;
            int x=240+276*j,i=(pos+j+count)%count;
            card_shell(x,j!=0);
            if(hist){
                const mk_shot_t *h=mk_hist_get(i);
                if(!h)continue;
                card_line(x,j!=0,h->t,h->p,h->n,PL_MINT);
                if(!j){
                    neo(x,174,14,SAND,"추출 기록  ·  압력");
                    neo(x,286,15,INK,fmt("%.1f초  ·  %.1f g",(double)h->dur_s,(double)h->final_g));
                }
            }else{
                const profile_t *pr=&g_profiles[idx[i]];
                if(chb_mem){
                    uint16_t *tt=chb(1),*vv=chb(2);
                    int n=MK_HIST_PTS<144?MK_HIST_PTS:144;
                    float duration=profile_duration(pr);
                    bool flow=false;
                    for(int k=0;k<n;k++){
                        uint8_t kind=0;float v=0;
                        profile_setpoint(pr,duration*k/n,&kind,&v);
                        if(kind==SEG_FLOW)flow=true;
                        tt[k]=k;vv[k]=u100(v);
                    }
                    card_line(x,j!=0,tt,vv,n,flow?GOLD:PL_MINT);
                }
                if(!j){
                    char meta[96],summary[128];snprintf(meta,sizeof meta,"%s",pv.sub);
                    char *sep=strstr(meta," · ");if(sep)*sep=0;
                    neo(x,174,14,SAND,meta);
                    snprintf(summary,sizeof summary,"%s",pv.val);
                    char *m=strstr(summary,"최대 ");if(m)memmove(m,m+strlen("최대 "),strlen(m+strlen("최대 "))+1);
                    m=strstr(summary,"목표 꺼짐");if(m)strcpy(m,"무게 해제");
                    fit_label(x,286,15,225,INK,summary);
                }
            }
            if(!j){
                fit_label(x-6,148,20,196,INK,!hist&&pv.fav?fmt("★ %s",pv.name):pv.name);
                for(int k=-1;k<=1;k++)dot(x+105,148+k*6,2,GOLD);
            }
        }
        page_marks(pos,count);
    }
    keys(false,!pv.empty,false);
}
