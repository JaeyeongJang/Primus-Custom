static int pl_slider_x(float v){
    float span=N.max-N.min;
    return PL_SLIDER_X+(span>0?lroundf(PL_SLIDER_W*fmaxf(0,fminf(1,(v-N.min)/span))):0);
}
static unsigned pl_goal_bit(void){
    if(N.back!=M_SMART)return 0;
    return N.set==sm_set_s?PL_TIME_GOAL:N.set==sm_set_g?PL_WEIGHT_GOAL:0;
}
static unsigned control_color(void){
    return pl_steam_editor()?CORAL:pl_limit_key()?PL_MINT:(N.set==set_tw||pl_goal_bit()==PL_WEIGHT_GOAL)?PL_GOLD:GOLD;
}
static void pl_goal_switch(void){
    bool on=pl_targets&pl_goal_bit();
    unsigned c=control_color();
    tile(240,125,190,44,22,PL_CARD,on?c:PL_EDGE);
    neo(213,125,117,on?c:SAND,on?"사용 중":"사용 안 함");
    pl_toggle_at(295,125,on,c);
}
static void pl_goal_toggle(void){
    unsigned next=pl_targets^pl_goal_bit();
    uint8_t value=pl_goal_record(next);
    if(!hal_store_save("pl-smart",&value,1)){
        ask("스마트 추출","목표 설정을 저장하지 못했습니다",NULL,NULL);return;
    }
    pl_targets=next;
    dp_all();
}
static void pl_mark(float v,int shift){
    int x=pl_slider_x(v);
    const char *label=N.set==alarm_level?fmt("%d",CL_L[(int)v]):N.set==bs_t_set?pl_clock_text(v):v==N.max&&n_top_txt?n_top_txt:
        v==N.min&&N.zero_txt&&N.set!=set_tw&&N.set!=set_hw?"끔":
        v==(int)v?fmt("%d",(int)v):fmt("%.1f",(double)v);
    dot(x,266,2,v<N.v?NIGHT:SAND);
    neo(x+shift,297,15,fabsf(v-N.v)<.001f?control_color():SAND,label);
}
static bool settings_number(void){
    return N.back==M_CLEAN||N.back==M_SYSTEM||N.back==M_WATER||N.back==M_SCALE||N.back==M_EXTRACT||
        (N.back==M_PREINF&&pi_mode==0&&pi_from==M_PLSET);
}
static void settings_number_home(lv_event_t *e){
    if(!settings_number())return;
    if(N.back==M_PREINF)pi_flush();
    ev_to_home(e);
}
static void pl_slider_paint(void){
    bool muted=(N.set==set_steam&&!g_prefs.steam_on)||(N.set==set_brew_temp&&!g_prefs.heat_on)||pl_special_value();
    float shown=pl_special_value()&&pl_weight_paused?g_prefs.tw_last:N.v;
    int x=pl_slider_x(shown);
    unsigned c=muted?SAND:control_color();
    if(md_vis(70,156,410,241)){
        bool word=(N.zero_txt&&N.v<=N.min)||(n_top_txt&&N.v>=N.max)||pl_special_value();
        const char *value=N.set==bs_t_set?pl_clock_text(N.v):pl_special_value()?"꺼짐":num_txt(N.v);
        const char *unit=word||N.set==bs_t_set||!N.unit?"":N.unit;
        if(N.set==alarm_level)measure(240,202,49,184,fmt("%d",CL_L[(int)N.v]),"L",INK,GOLD);
        else if(pl_special_value())measure(240,202,49,184,fmt("%g",(double)shown),"g",SAND,SAND);
        else if(word)fit_label(240,202,32,178,c,value);
        else measure(240,202,49,184,value,unit,muted?SAND:INK,c);
        for(int d=-1;d<=1;d+=2){
            int a=240+135*d;
            pl_disc(a,202,29,PL_CARD,PL_EDGE,1);
            symbol(d>0?&ci_plus:&ci_minus,a,202,INK);
        }
    }
    stroke(72,266,408,266,8,PL_DIM);stroke(72,266,x,266,8,c);
    if(md_vis(44,259,436,312)){
        pl_ticks_t ticks=pl_ticks(N.min,N.max,N.step,N.gap,N.set==bs_t_set,n_top_txt!=NULL);
        /* Separate 0.5 and 1 on a short first interval. The dots and
           touch mapping stay exactly on the value coordinates. */
        bool tight=ticks.count>1&&pl_slider_x(ticks.value[1])-PL_SLIDER_X<24;
        for(int j=0;j<ticks.count;j++)pl_mark(ticks.value[j],!j&&tight?-6:0);
    }
    dot(x,266,17,dl_c(D_FACE));dot(x,266,14,c);dot(x,266,6,NIGHT);
    if(md_vis(38,316,442,353)){
        const ctrl_status_t *s=ctrl_status();
        if(pl_goal_bit())neo(240,337,15,SAND,pl_targets&pl_goal_bit()?"스마트 추출에 적용":"값만 저장하고 추출에 사용하지 않음");
        else if(N.set==set_steam)neo(240,337,18,SAND,fmt("스팀 온도  %s°C",pl_steam_valid(s)?pl_reading(s,2):"—"));
        else if(N.set==set_brew_temp||N.set==bs_tm_set||N.back==M_BREWING)neo(240,337,15,SAND,pl_heat_text(s));
        else if(N.back==M_BRSTEP)neo(240,337,15,SAND,fmt("약 %.0f초 주입  ·  총 %.0f g",(double)bw_dur(bp(),bw_edit),(double)bp_total(bp())));
        else if(n_has_def)neo(240,337,15,GOLD,fmt("기본값 %s",num_txt(n_def)));
    }
    if(!md_vis(119,348,361,441))return;
    if(settings_number()){
        dl_wing(DW_COM,false,&dm_back,false);
        dot(240,395,38,GOLD);symbol(&ci_home,240,395,NIGHT);
    }else pl_solo();
}
