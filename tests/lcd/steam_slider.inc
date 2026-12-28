/* Opt-in host preview. No firmware screen or touch handler is replaced on the device. */
static void steam_slider_paint(void){
    const ctrl_status_t *s=ctrl_status();
    dial_base();
    pl_heading(N.title);
    dl_box(150,103,180,44,22,0x4a4239);
    dl_icon(&dm_power20,179,125,INK);
    dl_text(256,125,0,INK,&nkt20,g_prefs.steam_on?"스팀 끄기":"스팀 켜기");

    int level=(int)N.v;
    neo(228,193,48,CORAL,fmt("%d",level));
    neo(261,203,18,INK,"단");

    enum { left=72, step=56, y=248 };
    int thumb=left+step*(level-1);
    dl_box(left-5,y-5,6*step+10,10,5,0x534b43);
    dl_box(left-5,y-5,thumb-left+10,10,5,CORAL);
    for(int i=1;i<=7;i++){
        int x=left+(i-1)*step;
        if(i!=level)dot(x,y,2,i<level?0x9a4e32:0xaaa093);
        neo(x,284,18,i==level?CORAL:SAND,fmt("%d",i));
    }
    dot(thumb,y,17,0x191919);
    dot(thumb,y,14,CORAL);
    dot(thumb,y,8,INK);

    for(int i=0;i<3;i++){
        int x=147+i*6;
        stroke(x,328,x+2,332,2,CORAL);
        stroke(x+2,332,x,337,2,CORAL);
        stroke(x,337,x+2,341,2,CORAL);
    }
    neo(208,334,18,SAND,"스팀 온도");
    neo(298,333,22,INK,pl_steam_valid(s)?fmt("%s°C",pl_reading(s,2)):"—");
    pl_solo();
}
static void steam_slider_preview(ctrl_status_t *st){
    st->t_st=110;
    show(M_HOME);
    ev_h_steam(NULL);
    assert(cur==M_NUM&&N.set==set_steam);
    dp_draw_f[M_NUM]=steam_slider_paint;
    for(int on=0;on<=1;on++){
        g_prefs.steam_on=on;
        for(int i=1;i<=7;i++){
            N.v=i;
            char name[40];
            snprintf(name,sizeof name,"steam-slider-%d-%d",on,i);
            capture_live(name);
        }
    }
}
