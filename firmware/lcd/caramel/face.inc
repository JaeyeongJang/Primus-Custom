/* Caramel, in physical LCD coordinates. Paint from the native state snapshots. */
#define PL_CARD dl_c(D_WIN)
#define PL_EDGE dl_c(D_LINE)
#define PL_DIM (nk_th()==TH_CREAM?0xcdbba6:0x57463a)
#define PL_GOLD (nk_th()==TH_CREAM?0x855019:0xffda82)
static void tile(int x,int y,int w,int h,int r,uint32_t fill,uint32_t border){
    dl_box(x-w/2,y-h/2,w,h,r,border);
    dl_box(x-w/2+1,y-h/2+1,w-2,h-2,r-1,fill);
}
static void arc_scale(const pl_arc_t *arc,float part,unsigned c){
    int start=arc->start,end=arc->end,count=arc->count,major=arc->major;
    int lo=start<end?start:end,hi=start<end?end:start;
    part=fminf(1,fmaxf(0,part));
    int tip=start+lroundf((end-start)*part);
    sweep(240,240,224,lo,hi,2,PL_DIM);
    if(tip!=start)sweep(240,240,224,start<end?start:tip,start<end?tip:start,3,c);
    unsigned minor=PL_DIM,big=nk_th()==TH_CREAM?0x9d8269:0x8e7460;
    float limit=part*count;
    for(int i=0;i<=count;i++){
        const pl_ray_t *r=arc->rays+i;
        if(!md_vis(r->x-7,r->y-7,r->x+7,r->y+7))continue;
        lv_draw_line_dsc_t d;lv_draw_line_dsc_init(&d);
        d.p1.x=r->x;d.p1.y=r->y;d.p2.x=r->xx;d.p2.y=r->yy;
        d.width=1;d.color=lv_color_hex(i<=limit&&part>0?c:i%major?minor:big);
        lv_draw_line(md_l,&d);
    }
    if(part>0)dot(dl_px(224,90+tip),dl_py(224,90+tip),3,c);
}
static void pl_steam_gauge(const ctrl_status_t *s,int power,bool preview){
    arc_scale(&arc_steam,power/7.f,g_prefs.steam_on||preview?CORAL:SAND);
    if(g_prefs.steam_on){
        sweep(240,240,217,274,356,2,PL_DIM);
        sweep(240,240,217,356-pl_steam_arc(s),356,2,CORAL);
    }
}
static void pl_boiler_gauge(const ctrl_status_t *s,float t,bool preview){
    arc_scale(&arc_heat,(t-70)/28,g_prefs.heat_on||preview?GOLD:SAND);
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
static const char *pl_clock_eta(int t){
    return t<0?"--:--":fmt("%02d:%02d",t/60,t%60);
}

static void milk_home(void){
    const ctrl_status_t *s=ctrl_status();
    dial_base();
    if(pl_direction){pl_guide();return;}
    float temp=hp.cell==0?hp.temp:g_prefs.brew_temp;
    int steam=hp.cell==2?hp.steam:g_prefs.steam_power;
    float target=hp.cell==1?hp.tw:mk_dose();
    bool boiler=g_prefs.heat_on||hp.cell==0,hot=g_prefs.steam_on||hp.cell==2,weight=target>0&&g_prefs.target_weight>0&&!g_prefs.scale_off;
    if(md_vis(0,0,234,234))pl_boiler_gauge(s,temp,hp.cell==0);
    if(md_vis(245,0,479,234))pl_steam_gauge(s,steam,hp.cell==2);
    if(md_vis(0,236,244,479))arc_scale(h_flow()?&arc_flow:&arc_pressure,h_max()/h_range(),PL_MINT);
    if(md_vis(245,245,479,479))arc_scale(&arc_weight,(pl_weight_paused&&!target&&hp.cell!=1?g_prefs.tw_last:target)/100,weight?PL_GOLD:SAND);
    if(md_vis(68,46,412,139)){
        int eta=pl_coffee_eta.seconds,max=eta?136:194;
        int sw=neo_width(15,hv.l1);
        if(sw<0||sw>max)sw=max;
        int x=247-(eta?27:0);
        dot(x-13-sw/2,65,3,hv.can?GOLD:CORAL);
        fit_label(x,65,15,max,hv.can?GOLD:CORAL,hv.l1);
        if(eta)neo(x+sw/2+31,65,14,SAND,pl_clock_eta(eta));
        tile(240,111,276,44,22,PL_CARD,PL_EDGE);
        fit_label(hv.pf?230:240,111,hv.pf?22:18,hv.pf?192:222,hv.pf?INK:PL_GOLD,hv.l2);
        if(hv.pf)symbol(&ci_more,348,111,GOLD);
    }
    stroke(55,222,193,222,1,PL_EDGE);stroke(287,222,425,222,1,PL_EDGE);
    const char *labels[]={"목표 온도","스팀",h_flow()?"패들 유량":"패들 압력","목표 무게"};
    const dl_mask_t *icons[]={&ci_heat,&ci_steam,h_flow()?&ci_flow:&ci_pressure,&ci_weight};
    const unsigned colors[]={boiler?GOLD:SAND,hot?CORAL:SAND,PL_MINT,weight?PL_GOLD:SAND};
    for(int i=0;i<4;i++){
        int x=i%2?364:116,y=i<2?162:249;
        if(!md_vis(x-75,y-16,x+75,y+51))continue;
        symbol(icons[i],x-neo_width(16,labels[i])/2-4,y,colors[i]);
        neo(x+12,y,16,colors[i],labels[i]);
        if((i==0&&!boiler)||(i==1&&!hot&&ctrl_steam_display_s()<0)||(i==3&&!weight))neo(x,y+32,24,SAND,"꺼짐");
    }
    if(md_vis(40,165,440,222)){
        if(boiler)measure(116,194,34,132,fmt("%.0f",(double)temp),"°C",INK,GOLD);
        if(hot||ctrl_steam_display_s()>=0){
            int elapsed=ctrl_steam_display_s(),eta=pl_steam_eta.seconds;
            if(elapsed>=0){
                measure(323,194,27,51,fmt("%d",steam),"단",INK,CORAL);
                neo(388,194,22,ctrl_steam_running()?CORAL:SAND,pl_clock_eta(elapsed));
            }else{
                measure(eta?337:364,194,34,eta?54:132,fmt("%d",steam),"단",INK,CORAL);
                if(eta)neo(389,199,14,SAND,pl_clock_eta(eta));
            }
        }
    }
    if(md_vis(40,250,440,306)){
        measure(116,281,34,132,fmt(h_flow()?"%.1f":"%.0f",(double)h_max()),h_flow()?"mL/s":"bar",INK,PL_MINT);
        if(weight)measure(364,281,34,132,fmt("%g",(double)target),"g",INK,PL_GOLD);
        pl_scale(278);
    }
    if(md_vis(208,177,272,241))keycap(240,209,30,4,true);
    if(md_vis(74,307,406,346)){
        int n=pl_sensor_count(),j=0,step=n==3?101:109;
        dl_box(240-(n*step+9)/2,308,n*step+9,37,18,PL_CARD);
        for(int i=0;i<3;i++)if(pl_sensors&(1<<i)){
            int x=240+(2*j-n+1)*step/2;
            if(j++)stroke(x-step/2,319,x-step/2,333,1,PL_EDGE);
            neo(x-21,326,14,SAND,i==1?"그룹":pl_sensor_names[i]);
            neo(x+23,326,117,i==0?GOLD:i==1?PL_MINT:CORAL,fmt("%s°",pl_reading(s,i)));
        }
    }
    if(md_vis(106,346,374,447))keys(true,hv.can,false);
}
static void page_marks(int index,int count){
    if(count>10){neo(240,333,15,SAND,fmt("%d / %d",index+1,count));return;}
    for(int i=0;i<count;i++){
        int x=240+(2*i-count+1)*17/2,w=i==index?13:6;
        dl_box(x-w/2,329,w,6,3,i==index?GOLD:PL_DIM);
    }
}
/* Keep the card geometry continuous when the center index changes on release. */
static int card_distance(int x){int d=abs(x-240);return d<276?d:276;}
static void card_shell(int x){
    int d=card_distance(x);
    unsigned fill=nk_th()==TH_CREAM?0xfffdf8:PL_CARD;
    unsigned edge=tint(fill,GOLD,134);
    tile(x,216+9*d/276,254-24*d/276,192-20*d/276,28-3*d/276,
         tint(fill,tint(NIGHT,fill,140),255*d/276),
         tint(edge,tint(NIGHT,PL_EDGE,140),255*d/276));
}
static void card_line(int x,const uint16_t *t,const uint16_t *v,int n,unsigned color){
    if(!t||!v||n<2||!t[n-1]||!md_vis(x-105,189,x+105,266))return;
    int d=card_distance(x),half=102-10*d/276,base=257+5*d/276,height=65-7*d/276,peak=100;
    for(int i=0;i<n;i++)if(v[i]>peak)peak=v[i];
    color=tint(color,PL_CARD,129*d/276);
    if(md_vis(x-half,base-1,x+half,base+1))stroke(x-half,base,x+half,base,1,PL_EDGE);
    int a=0,b=0;
    for(int k=0;k<n;k++){
        int px=x-half+2*half*t[k]/t[n-1],py=base-height*v[k]/peak;
        if(k&&md_vis(a-3,(b<py?b:py)-3,px+3,(b>py?b:py)+3))
            stroke(a,b,px,py,3,color);
        a=px;b=py;
    }
}
static void milk_profile(void){
    if(md_vis(96,63,384,111)){
        tile(240,87,286,46,23,PL_CARD,PL_EDGE);
        for(int i=0;i<3;i++){
            int x=147+i*93;
            if(p_tab==i)dl_box(x-47,67,94,40,20,GOLD);
            neo(x,87,p_tab==i?117:17,p_tab==i?NIGHT:SAND,PV_TAB[i]);
        }
    }
    if(md_vis(115,345,365,440))keys(false,!pv.empty,false);
    if(!md_vis(0,117,479,344))return;
    bool hist=p_tab==TAB_HIST;
    int count=cards.count,pos=cards.pos;
    if(pv.empty||!count||pos<0||pos>=count){
        neo(240,209,20,INK,hist?"아직 추출 기록이 없어요":"저장된 프로필이 없어요");
        neo(240,248,17,SAND,hist?"추출이 끝나면 여기에 저장돼요":"프로필 탭에서 추가하세요");
    }else{
        for(int j=-1;j<=1;j++){
            if(j&&count<2)continue;
            int x=240+276*j+cards.shift;
            if(!md_vis(x-129,118,x+129,314))continue;
            card_shell(x);
            const card_curve_t *curve=&cards.line[j+1];
            card_line(x,curve->t,curve->v,curve->n,curve->flow?GOLD:PL_MINT);
            if(!j){
                if(hist){
                    neo(x,174,14,SAND,"추출 기록  ·  압력");
                    neo(x,286,15,INK,cards.history);
                }else{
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
}
