static void steam_slider_preview(ctrl_status_t *st){
    st->t_st=110;
    show(M_HOME);
    pl_layout_select(1);
    ev_h_steam(NULL);
    assert(cur==M_NUM&&N.set==set_steam);
    assert(pl_slider_active());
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
