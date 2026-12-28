static int pl_drag_grams,pl_drag_index=-1;
static int pl_pick;
static const char *pl_clock_text(float seconds){
    int t=lroundf(fmaxf(0,seconds));return fmt("%02d:%02d",t/60,t%60);
}
static const char *pl_preset_name(void){
    return g_prefs.br_preset<3?fmt("프리셋 %d",g_prefs.br_preset+1):"임시 프리셋";
}
static void pl_picker_page(void){
    dial_base();sweep(240,240,229,0,360,1,PL_EDGE);
    neo(240,65,26,INK,"브루잉 프리셋");
    for(int j=-1;j<=1;j++){
        int i=(pl_pick+j+3)%3,x=240+276*j;
        const br_preset_t *p=&BP.p[i];
        tile(x,216,j?230:254,j?172:192,26,PL_CARD,j?PL_EDGE:GOLD);
        if(!j){
            neo(x,148,22,INK,fmt("프리셋 %d",i+1));
            if(i==g_prefs.br_preset)dl_icon(&dm_check,334,148,GOLD);
            neo(x,174,15,SAND,fmt("%d°C  ·  %d회 주입",p->temp,p->n));
            neo(x,286,15,INK,fmt("%.0f g  ·  %s",(double)bp_total(p),pl_clock_text(bw_tend(p))));
        }
        float length=fmaxf(1,bw_tend(p)),peak=1;
        for(int k=0;k<p->n;k++)peak=fmaxf(peak,p->flow[k]);
        stroke(x-101,256,x+101,256,1,PL_EDGE);
        for(int k=0;k<p->n;k++){
            int a=x-101+lroundf(202*p->start_s[k]/length);
            int b=x-101+lroundf(202*(p->start_s[k]+bw_dur(p,k))/length);
            int l=a+lroundf(202*p->ri[k]/length),r=b-lroundf(202*p->ro[k]/length);
            int y=256-lroundf(62*p->flow[k]/peak);
            unsigned c=j?SAND:GOLD;
            stroke(a,256,l,y,3,c);stroke(l,y,r,y,3,c);stroke(r,y,b,256,3,c);
        }
        dot(240+17*j,332,4,pl_pick==j+1?GOLD:PL_DIM);
    }
    pl_pour_back();dot(240,417,38,GOLD);dl_icon(&dm_check,240,417,NIGHT);
}
static void pl_brew_temp(int x,int y){
    int t=bp()->temp;
    arc_scale(184,258,28,4,(t-70)/28.f,GOLD);
    neo(x,y-27,15,GOLD,"목표 온도");
    neo(x,y,22,GOLD,fmt("%d°C",t));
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
        tile(240,60,158,42,21,PL_CARD,PL_EDGE);neo(228,60,18,INK,pl_preset_name());
        stroke(287,58,292,63,2,GOLD);stroke(292,63,297,58,2,GOLD);
        keycap(348,60,20,3,true);pl_brew_temp(113,127);
        neo(240,99,15,SAND,"총 주입량");neo(240,132,29,INK,fmt("%.0f g",(double)(bp_total(p)+(pl_drag_index>=0&&pl_drag_index<p->n?pl_drag_grams-p->g[pl_drag_index]:0))));
        pl_scale(174);
        if(mk_scale_time_only())neo(365,174,15,CORAL,"시간 기준");
    }else{
        uint32_t c=st==3?CORAL:GOLD;
        tile(240,57,234,38,19,PL_CARD,c);dl_tc(240,57,st==3?D_NED:D_AMT,wv.l1,210);
        float el=((st==1?hal_millis():bw_t1)-bw_t0)*.001f;
        neo(113,100,15,SAND,wv.ns?"총 주입량":"경과 시간");
        neo(113,131,22,INK,wv.ns?fmt("%.0f g",(double)bp_total(p)):pl_clock_text(floorf(el)));
        neo(240,99,15,SAND,wv.ns?"경과 시간":"누적 주입량");
        neo(240,131,29,INK,wv.ns?wv.g:fmt("%s g",wv.g));
        float f=wv.ns?el/fmaxf(1,bw_tend(p)):strtof(wv.g,NULL)/fmaxf(1,bp_total(p));
        int tip=89+lroundf(302*(st==2?1:fminf(1,fmaxf(0,f))));
        stroke(89,174,391,174,6,PL_DIM);stroke(89,174,tip,174,6,c);dot(tip,174,5,c);
    }
    stroke(174,103,174,143,1,PL_EDGE);stroke(306,103,306,143,1,PL_EDGE);
    neo(366,100,15,SAND,"그룹헤드");neo(366,131,22,INK,fmt("%s°C",pl_reading(ctrl_status(),1)));
    for(int j=0;j<count;j++){
        int x=240+(2*j-count+1)*89/2,i=start+j;
        bool active=st==1&&i==wv.i,done=st&&(i<wv.i||st==2);
        tile(x,265,82,128,18,PL_CARD,active?GOLD:PL_EDGE);
        if(active)dl_box(x-30,207,60,26,13,GOLD);
        if(done){stroke(x-26,220,x-22,224,2,PL_MINT);stroke(x-22,224,x-15,216,2,PL_MINT);}
        neo(x+(done?8:0),220,15,active?NIGHT:done?PL_MINT:SAND,pour_name(i));
        neo(x,253,22,INK,fmt("%.0f g",(double)(i==pl_drag_index?pl_drag_grams:p->g[i])));
        stroke(x-28,275,x+28,275,st?4:1,PL_DIM);
        if(st&&wv.h[j])stroke(x-28,275,x-28+56*wv.h[j]/60,275,4,active?GOLD:PL_MINT);
        neo(x,293,18,INK,pl_clock_text(p->start_s[i]));
        neo(x,313,15,SAND,NK_IS_FMAX(p->flow[i])?"최대":fmt("%g mL/s",(double)p->flow[i]));
    }
    pl_more_pours(start,count,p->n,199,265);
    const char *summary=st&&!wv.ns?fmt("목표 %.0f g",(double)bp_total(p)):p->n>count?fmt("%d-%d / %d회",start+1,start+count,p->n):fmt("%d회 주입",p->n);
    neo(240,350,15,SAND,fmt("%s  ·  예상 %s",summary,pl_clock_text(bw_tend(p))));
    if(!st)keys(false,wv.can,true);
    else{pl_pour_back();dot(240,417,38,st==1?CORAL:GOLD);dl_icon(st==1?&dm_stop:&dm_check,240,417,NIGHT);}
}
static void pl_bs_page(void){
    const br_preset_t *p=bp();int k=bw_edit,start=bw_w0(p,k),count=ww_n();
    dial_base();neo(240,48,22,INK,fmt("%s 편집",pl_preset_name()));
    pl_brew_temp(125,112);neo(240,85,15,SAND,"총 주입량");
    neo(240,116,29,INK,fmt("%.0f g",(double)bp_total(p)));
    neo(372,80,15,GOLD,pour_name(k));
    pl_disc(350,118,20,PL_CARD,k?CORAL:PL_DIM,1);dl_icon(&dm_trash24,350,118,k?CORAL:PL_DIM);
    pl_disc(403,118,20,PL_CARD,p->n<BR_POURS?GOLD:PL_DIM,1);
    dl_icon(&dm_plus24,403,118,p->n<BR_POURS?GOLD:PL_DIM);
    if(k)pl_next(59,189,-1);
    if(k+1<p->n)pl_next(421,189,1);
    const char *labels[]={k?"시작 시각":"시작 고정","주입량","유량"};
    for(int j=0;j<3;j++){
        int x=132+j*108;
        tile(x,189,102,76,16,PL_CARD,PL_EDGE);
        neo(x,171,15,j||k?GOLD:SAND,labels[j]);
    }
    neo(132,204,22,k?INK:SAND,pl_clock_text(p->start_s[k]));
    neo(240,204,22,INK,fmt("%.0f g",(double)p->g[k]));
    neo(348,204,18,INK,NK_IS_FMAX(p->flow[k])?"최대":fmt("%.1f mL/s",(double)p->flow[k]));
    tile(157,255,158,40,20,PL_CARD,PL_EDGE);
    neo(116,255,15,SAND,"램프업");
    neo(180,255,15,bs_ri_max()>0?GOLD:SAND,bs_ri_max()<=0?"불가":p->ri[k]?fmt("%.1f초",(double)p->ri[k]):"끔");
    if(bs_ri_max()>0)pl_next(218,255,1);
    neo(319,255,15,SAND,sv.l2);
    if(count>1)stroke(240-(count-1)*77/2,299,240+(count-1)*77/2,299,2,PL_DIM);
    for(int j=0;j<count;j++){
        int x=240+(2*j-count+1)*77/2,i=start+j;
        dot(x,299,i==k?8:5,i==k?GOLD:PL_DIM);if(i==k)dot(x,299,3,NIGHT);
        neo(x,321,15,i==k?GOLD:SAND,pour_name(i));neo(x,344,15,i==k?INK:SAND,pl_clock_text(p->start_s[i]));
    }
    pl_more_pours(start,count,p->n,174,326);
    pl_pour_back();dot(240,417,38,GOLD);dl_icon(&dm_check,240,417,NIGHT);
}
