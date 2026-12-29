static void catalog(ctrl_status_t *st) {
    for(int i=0;i<M_N;i++)if(scr[i])fprintf(stderr,"PAGE %d %s\n",i,scr_names[i]);
    snap("home",M_HOME);
    pl_show_receipt(327);snap("receipt",M_HOME);ts+=3000;
    g_prefs.ctrl_mode=CTRL_FLOW;g_prefs.max_flow=6;snap("flow",M_HOME);g_prefs.ctrl_mode=CTRL_PRESSURE;
    gl[M_PLSET].offset=0;snap("settings",M_PLSET);gl[M_PLSET].offset=265;snap("settings2",M_PLSET);gl[M_PLSET].offset=0;
    pl_theme_open(M_PLSET);snap("theme-colors",M_PLTHEME);
    pl_theme_tabs(true);snap("theme-layout",M_PLTHEME);
    pl_layout_select(1);snap("theme-slider",M_PLTHEME);
    show(M_HOME);hw_tap(2);snap("slider",M_NUM);pl_layout_select(0);
    snap("water",M_WATER);snap("scale",M_SCALE);snap("scan",M_SCREG);
    snap("extract",M_EXTRACT);snap("clean",M_CLEAN);gl[M_CLEAN].offset=9999;snap("clean2",M_CLEAN);
    snap("system",M_SYSTEM);gl[M_SYSTEM].offset=9999;snap("system2",M_SYSTEM);
    snap("wifi",M_WIFI);snap("web",M_MIRROR);nk_mirror_set(true);snap("web-on",M_MIRROR);
    ev_mi_manage(NULL);snap("permission",M_APP);
    ev_mi_back(NULL);ev_mi_add(NULL);snap("pair",M_APP);nk_mirror_set(false);
    snap("updates",M_UPD);snap("info",M_INFO);
    snap("off",M_AOFF);
    show(M_HOME);hw_tap(0);snap("number",M_NUM);show(M_HOME);hw_tap(2);snap("steam",M_NUM);
    pl_show_pi();snap("infusion",M_PREINF);
    pl_sensors=7;snap("sensors",M_PLTEMP);snap("triple",M_HOME);pl_sensors=1;
    snap("smart",M_SMART);snap("brew",M_BREWING);
    bw_edit=0;bs_undo=*bp();snap("pour-edit",M_BRSTEP);
    bw_st=1;bw_t0=ts-12000;bw_i=0;bw_ns=true;snap("pouring",M_BREWING);
    bw_st=2;bw_t1=ts;bw_done_g=270;bw_end="브루잉 완료";snap("poured",M_BREWING);bw_st=0;
    SC.n=1;SC.e[0]=(sched_t){.days=127,.flags=4,.h=7,.m=0,.temp=92};
    snap("schedule",M_SCHED);sc_sel=0;SE=SC;snap("timer",M_SCHEDE);
    snap("clock",M_CLOCK);
    show(M_HOME);ev_h_prof(NULL);snap("profile",M_PROF);p_tab=TAB_FAV;snap("favorites",M_PROF);p_tab=TAB_PROF;prof_values();
    pl_manage(NULL);snap("choices",M_PROF);ask_close();
    po_open();snap("order",M_PORD);gl[M_PORD].offset=9999;snap("order2",M_PORD);
    edit_open(0);snap("kind",M_PKIND);gl[M_PKIND].offset=9999;snap("kind2",M_PKIND);
    E.n=3;E.dur[0]=10;E.dur[1]=1;E.dur[2]=15;E.tgt[0]=8.5;E.tgt[1]=9;E.tgt[2]=7;
    E.ramp[0]=5;E.ramp[1]=1;E.ramp[2]=6;e_sel=1;snap("steps",M_EDIT);
    pname_open();snap("keyboard",M_PNAME);
    show(M_HOME);ask("설정 확인","변경 사항을 저장할까요?",LV_SYMBOL_OK,NULL);snap("confirm",M_HOME);ask_close();
    run_kind=3;run_st=30;show(M_RUN);update_run(st);snap("cycle",M_RUN);run_st=0;
    show(M_PAD);update_pad(st);snap("paddle",M_PAD);
    in_service=true;snap("service",M_SET);gl[M_SET].offset=9999;snap("service2",M_SET);show(M_DIAG);update_diag(st);snap("diag",M_DIAG);for(int i=1;i<(gl_n+4)/5;i++){char id[18];snprintf(id,sizeof id,"diag%d",i+1);gl[M_DIAG].offset=190*i;snap(id,M_DIAG);}
    ((upd_status_t*)update_status())->st=DFU_WAIT;show(M_DFU);update_dfu();snap("recovery",M_DFU);((upd_status_t*)update_status())->st=UPD_IDLE;ev_set_prev(NULL);snap("previous",M_PREV);in_service=false;
    snap("boot",M_BOOT);snap("verify",M_CONFIRM);show(M_PREP);update_prep(st);snap("prepare",M_PREP);
    st->act=ACT_BREW;st->hist_n=150;st->brew_s=15;st->pressure=6;st->weight=6;
    for(int i=0;i<301;i++){
        st->hist_p[i]=fminf(9,i*.12f)*fminf(1,(300-i)/180.f);
        st->hist_sp[i]=i<150?9:6;
        fake_flow[i]=i<20?i*12:240-i/2;
        st->hist_w[i]=i*.12f;
    }
    fake_g=15.2f;snap("shot",M_BREW);
    st->hist_n=300;st->brew_s=30;shot_from_ctrl(&last_shot,st);
    last_shot.final_g=35.7;last_shot.target_g=36;have_last=true;
    st->act=ACT_NONE;st->stop_reason="추출 완료";snap("result",M_BREW);mk_hist_add(&last_shot);p_tab=TAB_HIST;p_hk=0;snap("history",M_PROF);
}
