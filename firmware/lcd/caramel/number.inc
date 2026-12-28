static int pl_slider_x(float v){
    float span=N.max-N.min;
    return PL_SLIDER_X+(span>0?lroundf(PL_SLIDER_W*fmaxf(0,fminf(1,(v-N.min)/span))):0);
}
static void pl_mark(float v){
    int x=pl_slider_x(v);
    const char *label=N.set==bs_t_set?pl_clock_text(v):v==N.max&&n_top_txt?n_top_txt:
        v==N.min&&N.zero_txt?"끔":fmt("%g",(double)v);
    dot(x,266,2,v<N.v?NIGHT:SAND);
    neo(x,297,15,SAND,label);
}
static void pl_slider_paint(void){
    int x=pl_slider_x(N.v);
    bool word=(N.zero_txt&&N.v<=N.min)||(n_top_txt&&N.v>=N.max)||pl_special_value();
    const char *value=N.set==bs_t_set?pl_clock_text(N.v):pl_special_value()?"꺼짐":num_txt(N.v);
    const char *unit=word||N.set==bs_t_set||!N.unit?"":N.unit;
    int u=*unit?dl_w(&nkt20,unit):0;
    int width=neo(240-u/2,202,word||strlen(value)>=5?29:48,INK,value);
    if(u)neo(244+width/2,209,18,GOLD,unit);
    for(int d=-1;d<=1;d+=2){
        int a=240+135*d;
        pl_disc(a,202,29,PL_CARD,PL_EDGE,1);
        stroke(a-8,202,a+8,202,2,INK);if(d>0)stroke(a,194,a,210,2,INK);
    }
    stroke(72,266,408,266,8,PL_DIM);stroke(72,266,x,266,8,GOLD);
    float span=N.max-N.min;
    pl_mark(N.min);
    if(span>0){
        float step=fmaxf(.01f,N.step);
        const float ticks[]={.1f,.2f,.5f,1,2,3,4,5,10,15,20,25,30,50,60,100,120,150,200,300,600};
        float gap=span;
        for(unsigned j=0;j<sizeof ticks/sizeof *ticks;j++)
            if(ticks[j]>=span/(N.set==bs_t_set?5:6)&&fabsf(ticks[j]/step-roundf(ticks[j]/step))<.001f){gap=ticks[j];break;}
        if(N.set==set_steam)gap=1;
        if(N.min==70&&N.max==98)gap=4;
        if(N.set==set_tw)gap=20;
        int prev=72,minGap=N.set==bs_t_set?54:36;
        for(int j=1;j<=10;j++){
            float v=N.min==70&&N.max==98?70+gap*j:(floorf(N.min/gap)+j)*gap;
            if(v>=N.max)break;
            if(v<N.gap||pl_slider_x(v)-prev<minGap||408-pl_slider_x(v)<minGap)continue;
            pl_mark(v);prev=pl_slider_x(v);
        }
        pl_mark(N.max);
    }
    dot(x,266,17,dl_c(D_FACE));dot(x,266,14,GOLD);dot(x,266,6,NIGHT);
    const ctrl_status_t *s=ctrl_status();
    if(N.set==set_steam)neo(240,337,18,SAND,fmt("스팀 온도  %s°C",pl_steam_valid(s)?pl_reading(s,2):"—"));
    else if(N.set==set_brew_temp||N.set==bs_tm_set||N.back==M_BREWING)neo(240,337,15,SAND,pl_heat_text(s));
    else if(N.back==M_BRSTEP)neo(240,337,15,SAND,fmt("약 %.0f초 주입  ·  총 %.0f g",(double)bw_dur(bp(),bw_edit),(double)bp_total(bp())));
    else if(n_has_def)neo(240,337,15,GOLD,fmt("기본값 %s",num_txt(n_def)));
    pl_solo();
}
