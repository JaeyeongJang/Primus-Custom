static int pl_drag_grams,pl_drag_index=-1;
static int pl_pick;
static const char *pl_clock_text(float seconds){
    int t=lroundf(fmaxf(0,seconds));return fmt("%02d:%02d",t/60,t%60);
}
static const char *pl_preset_name(void){
    return fmt("프리셋 %d",g_prefs.br_preset+1);
}
static void pl_picker_page(void){
    dial_base();
    neo(240,65,26,INK,"브루잉 프리셋");
    for(int j=-1;j<=1;j++){
        int i=(pl_pick+j+3)%3,x=240+276*j;
        const br_preset_t *p=&BP.p[i];
        card_shell(x);
        if(!j){
            neo(x,148,20,INK,fmt("프리셋 %d",i+1));
            if(i==g_prefs.br_preset)symbol(&ci_check,334,148,GOLD);
            neo(x,174,14,SAND,fmt("%d°C  ·  %d회 주입",p->temp,p->n));
            neo(x,286,15,INK,fmt("%.0f g  ·  %s",(double)bp_total(p),pl_clock_text(bw_tend(p))));
        }
        if(!pour_points||!md_vis(x-105,189,x+105,266))continue;
        uint16_t *tt=pour_points,*vv=tt+PL_POUR_POINTS;
        int n=0;
        for(int k=0;k<p->n&&n+6<=PL_POUR_POINTS;k++){
            float start=p->start_s[k],end=start+bw_dur(p,k),low=fminf(1.5f,p->flow[k]);
            float at[]={start,start,start+p->ri[k],end-p->ro[k],end,end};
            float v[]={0,p->ri[k]?low:p->flow[k],p->flow[k],p->flow[k],p->ro[k]?low:p->flow[k],0};
            for(int m=0;m<6;m++){tt[n]=u100(at[m]*.5f);vv[n++]=u100(v[m]);}
        }
        card_line(x,tt,vv,n,GOLD);
    }
    page_marks(pl_pick,3);
    pl_pour_back();dot(240,417,38,GOLD);symbol(&ci_confirm,240,417,NIGHT);
}
static void pl_brew_temp(int x,int y){
    int t=bp()->temp;
    arc_scale(&arc_brew,(t-70)/28.f,GOLD);
    neo(x,y-27,15,GOLD,"목표 온도");
    measure(x,y+1,24,98,fmt("%d",t),"°C",GOLD,GOLD);
    int u=x-33+(t-70)*66/28;
    stroke(x-33,y+20,x+33,y+20,2,PL_DIM);stroke(x-33,y+20,u,y+20,2,GOLD);dot(u,y+20,3,GOLD);
}
static void pl_more_pours(int start,int count,int total,int x,int y){
    for(int d=-1;d<=1;d+=2){
        int n=d<0?start:total-count-start;
        if(n<=0)continue;
        int u=240+d*x;
        stroke(u-d*3,y-12,u+d*3,y-6,2,GOLD);stroke(u+d*3,y-6,u-d*3,y,2,GOLD);
        neo(u,y+15,15,GOLD,fmt("+%d",n));
    }
}
static void milk_brewing(void){
    const br_preset_t *p=bp();int st=wv.st,count=ww_n(),start=wv.w0;
    dial_base();
    if(!st){
        tile(240,60,158,42,21,PL_CARD,PL_EDGE);fit_label(228,60,19,113,INK,pl_preset_name());
        symbol(&ci_more,292,60,GOLD);
        keycap(348,60,20,3,true);pl_brew_temp(113,127);
        neo(240,99,15,SAND,"총 주입량");measure(240,131,35,122,fmt("%.0f",(double)(bp_total(p)+(pl_drag_index>=0&&pl_drag_index<p->n?pl_drag_grams-p->g[pl_drag_index]:0))),"g",INK,PL_GOLD);
        pl_scale(174);
        if(mk_scale_time_only())neo(365,174,15,CORAL,"시간 기준");
    }else{
        uint32_t c=st==3?CORAL:GOLD;
        tile(240,57,234,38,19,PL_CARD,c);dl_tc(240,57,st==3?D_NED:D_AMT,wv.l1,210);
        float el=((st==1?hal_millis():bw_t1)-bw_t0)*.001f;
        neo(113,100,15,SAND,wv.ns?"총 주입량":"경과 시간");
        neo(113,131,22,INK,wv.ns?fmt("%.0f g",(double)bp_total(p)):pl_clock_text(floorf(el)));
        neo(240,99,15,SAND,wv.ns?"경과 시간":"누적 주입량");
        measure(240,131,35,111,wv.g,wv.ns?"":"g",INK,PL_GOLD);
        int tip=wv.tip;
        stroke(89,174,391,174,6,PL_DIM);stroke(89,174,tip,174,6,c);dot(tip,174,5,c);
    }
    stroke(174,103,174,143,1,PL_EDGE);stroke(306,103,306,143,1,PL_EDGE);
    int elapsed=ctrl_steam_display_s();
    if(elapsed>=0){
        neo(366,100,15,CORAL,"스팀");neo(366,131,24,ctrl_steam_running()?CORAL:SAND,pl_clock_eta(elapsed));
    }else{
        neo(366,100,15,SAND,"그룹헤드");measure(366,131,24,104,pl_reading(ctrl_status(),1),"°C",GOLD,INK);
    }
    for(int j=0;j<count;j++){
        int x=240+(2*j-count+1)*89/2,i=start+j;
        bool active=(!st&&i==pl_drag_index)||(st==1&&i==wv.i),done=st&&(i<wv.i||st==2);
        tile(x,265,82,128,18,PL_CARD,active?GOLD:PL_EDGE);
        if(active)dl_box(x-30,207,60,26,13,GOLD);
        if(done){stroke(x-26,220,x-22,224,2,PL_MINT);stroke(x-22,224,x-15,216,2,PL_MINT);}
        neo(x+(done?8:0),220,15,active?NIGHT:done?PL_MINT:SAND,pour_name(i));
        measure(x,253,25,70,fmt("%.0f",(double)(i==pl_drag_index?pl_drag_grams:p->g[i])),"g",INK,active?GOLD:PL_GOLD);
        stroke(x-28,275,x+28,275,st?4:1,PL_DIM);
        if(st&&wv.h[j])stroke(x-28,275,x-28+56*wv.h[j]/60,275,4,active?GOLD:PL_MINT);
        neo(x,293,16,INK,pl_clock_text(p->start_s[i]));
        neo(x,313,14,SAND,NK_IS_FMAX(p->flow[i])?"최대":fmt("%g mL/s",(double)p->flow[i]));
    }
    pl_more_pours(start,count,p->n,199,265);
    const char *summary=st&&!wv.ns?fmt("목표 %.0f g",(double)bp_total(p)):p->n>count?fmt("%d-%d / %d회",start+1,start+count,p->n):fmt("%d회 주입",p->n);
    neo(240,350,15,SAND,fmt("%s  ·  예상 %s",summary,pl_clock_text(bw_tend(p))));
    if(!st)keys(false,wv.can,true);
    else{pl_pour_back();dot(240,417,38,st==1?CORAL:GOLD);symbol(st==1?&ci_stop:&ci_confirm,240,417,NIGHT);}
}
static void pl_bs_page(void){
    const br_preset_t *p=bp();int k=bw_edit,start=bw_w0(p,k),count=ww_n();
    dial_base();neo(240,48,22,INK,fmt("%s 편집",pl_preset_name()));
    pl_brew_temp(125,112);neo(240,85,15,SAND,"총 주입량");
    measure(240,116,33,122,fmt("%.0f",(double)bp_total(p)),"g",INK,PL_GOLD);
    neo(372,80,15,GOLD,pour_name(k));
    pl_disc(350,118,20,PL_CARD,k?CORAL:PL_DIM,1);symbol(&ci_trash,350,118,k?CORAL:PL_DIM);
    pl_disc(403,118,20,PL_CARD,p->n<BR_POURS?GOLD:PL_DIM,1);
    symbol(&ci_plus,403,118,p->n<BR_POURS?GOLD:PL_DIM);
    if(k)pl_next(59,189,-1);
    if(k+1<p->n)pl_next(421,189,1);
    const char *labels[]={"시작 시각","주입량","유량"};
    for(int j=0;j<3;j++){
        int x=132+j*108;
        tile(x,189,102,76,16,PL_CARD,PL_EDGE);
        if(!j&&!k)symbol(&ci_lock,x-32,171,SAND);
        neo(x+(!j&&!k?9:0),171,15,j||k?GOLD:SAND,labels[j]);
    }
    neo(132,204,22,k?INK:SAND,pl_clock_text(p->start_s[k]));
    measure(240,204,24,90,fmt("%.0f",(double)p->g[k]),"g",INK,PL_GOLD);
    if(NK_IS_FMAX(p->flow[k]))neo(348,204,22,INK,"최대");
    else measure(348,204,22,91,fmt("%.1f",(double)p->flow[k]),"mL/s",INK,PL_GOLD);
    tile(157,255,158,40,20,PL_CARD,PL_EDGE);
    neo(116,255,15,SAND,"램프업");
    neo(180,255,15,bs_ri_max()>0?GOLD:SAND,bs_ri_max()<=0?"불가":p->ri[k]?fmt("%.1f초",(double)p->ri[k]):"끔");
    if(bs_ri_max()>0)pl_next(218,255,1);
    neo(319,255,15,SAND,fmt("약 %.0f초 동안 붓기",(double)bw_dur(p,k)));
    if(count>1)stroke(240-(count-1)*77/2,299,240+(count-1)*77/2,299,2,PL_DIM);
    for(int j=0;j<count;j++){
        int x=240+(2*j-count+1)*77/2,i=start+j;
        dot(x,299,i==k?8:5,i==k?GOLD:PL_DIM);if(i==k)dot(x,299,3,NIGHT);
        neo(x,321,15,i==k?GOLD:SAND,pour_name(i));neo(x,344,15,i==k?INK:SAND,pl_clock_text(p->start_s[i]));
    }
    pl_more_pours(start,count,p->n,174,326);
    pl_pour_back();dot(240,417,38,GOLD);symbol(&ci_confirm,240,417,NIGHT);
}
