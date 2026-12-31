static void send_motion(const char *action,unsigned required){
    web_request("/live","wi=0&wb=0",200);
    const char *key=strstr(web_out,"\"ticket\":\"");
    const char *ops=strstr(web_out,"\"ops\":");
    assert(key&&ops&&(atoi(ops+6)&required));
    char cmd[96];
    snprintf(cmd,sizeof cmd,"{\"pl\":23,\"cmd\":\"%s\",\"v\":0,\"rev\":\"%.8s\"}",action,key+10);
    web_post(cmd,200,"accepted");
}
static void stop_current_dose(const char *kind){
    char packet[96],label[48];
    snprintf(label,sizeof label,"\"aux\":{\"kind\":\"%s\",\"id\":\"",kind);
    assert(strstr(web_out,label)); /* included in the start response */
    web_request("/live","wi=0&wb=0",200);
    const char *id=strstr(web_out,label);
    assert(id&&strstr(id,"\"limit\":")&&strstr(id,"\"ml\":"));
    snprintf(packet,sizeof packet,"{\"pl\":23,\"cmd\":\"end%s\",\"v\":0,\"rev\":\"%.8s\"}",kind,id+strlen(label));
    char wrong[96];strcpy(wrong,packet);
    wrong[strlen(wrong)-3]=wrong[strlen(wrong)-3]=='0'?'1':'0';
    web_post(wrong,403,"changed");
    web_post(packet,200,"accepted");
    snprintf(label,sizeof label,"\"cmd\":\"end%s\"",kind);
    assert(strstr(web_out,label));
    web_post(packet,403,"changed");
}
static void web_heat_and_water_test(const char *stop){
    ctrl_status_t *st=(void*)ctrl_status();
    uint32_t unused=0;
    send_motion("shoff",1024);
    assert(!g_prefs.steam_on&&g_prefs.heat_on&&!(pl_operations()&12));
    assert(!pl_operate(1024,&unused)&&!g_prefs.steam_on);
    send_motion("sheat",256);
    assert(g_prefs.steam_on);
    send_motion("hoff",512);
    assert(!g_prefs.steam_on&&!g_prefs.heat_on&&pl_operations()==128);
    assert(!pl_operate(512,&unused)&&!pl_operate(256,&unused));
    uint16_t settings[PL_SETTING_COUNT];
    unsigned rev=pl_settings_read(settings);
    assert(rev);
    char backup[320];
    settings[5]=32;
    int used=snprintf(backup,sizeof backup,"{\"pl\":27,\"cmd\":\"settings\",\"v\":[");
    for(int i=0;i<PL_SETTING_COUNT;i++)used+=snprintf(backup+used,sizeof backup-used,"%s%u",i?",":"",settings[i]);
    snprintf(backup+used,sizeof backup-used,"],\"rev\":%u}",rev);
    web_post(backup,200,"saved");
    assert(g_prefs.sm_s==32&&!g_prefs.heat_on&&!g_prefs.steam_on);
    web_post(backup,200,"changed");
    send_motion("heat",128);
    assert(!pl_settings_apply(settings,pl_settings_read(settings)));
    assert(st->state==MS_PREHEAT&&g_prefs.heat_on&&!g_prefs.steam_on);
    send_motion("sheat",256);
    assert(g_prefs.steam_on&&!(pl_operations()&(1|4|8|32|64)));
    st->state=MS_READY;
    st->err=1;assert(!pl_operations());st->err=0;
    send_motion("flush",32);
    assert(st->act==ACT_FLUSH&&pl_operations()==(2|4|8));
    stop_current_dose("flush");
    assert(st->act==ACT_NONE);
    send_motion("hot",64);
    stop_current_dose("hot");
    assert(st->act==ACT_NONE);
    send_motion("flush",32);
    web_post(stop,200,"accepted");
    assert(st->act==ACT_NONE);
    send_motion("hot",64);
    assert(st->act==ACT_HOTWATER&&pl_operations()==(2|4|8));
    web_post(stop,200,"accepted");
    assert(st->act==ACT_NONE&&g_prefs.heat_on&&g_prefs.steam_on);
    puts("PASS heater ON/OFF, readiness, separate steam and boiler dependency, flush/stop, hot/stop");
}
/* RAM-only HAL, current session issued by the real PIN handler. */
static void web_motion_test(void){
    show(M_HOME);
    ts+=3500;
    web_request("/session",NULL,200);
    const char *token=strstr(web_out,"\"csrf\":\"");
    assert(token);
    memcpy(submission.csrf,token+8,32);
    strcpy(submission.ctype,"application/json");
    snprintf(submission.origin,sizeof submission.origin,"https://%s",nk_mirror_addr());
    web_pair(NULL);
    char cmd[96];
    const char *stop="{\"pl\":23,\"cmd\":\"stop\",\"v\":0,\"rev\":\"00000000\"}";
    web_heat_and_water_test(stop);
    pl_coffee_eta.seconds=93;pl_steam_eta.seconds=47;
    web_request("/live","wi=0&wb=0",200);
    assert(strstr(web_out,"\"eta\":[93,47]"));
    pl_coffee_eta.seconds=pl_steam_eta.seconds=0;
    send_motion("steam",4);
    const char *guard=strstr(web_out,"\"guard\":\"");
    assert(guard);
    char id[9];memcpy(id,guard+9,8);id[8]=0;
    snprintf(cmd,sizeof cmd,"{\"pl\":27,\"cmd\":\"keep\",\"v\":0,\"rev\":\"%s\"}",id);
    web_post(cmd,200,"\"ok\":true");
    snprintf(cmd,sizeof cmd,"{\"pl\":27,\"cmd\":\"release\",\"v\":0,\"rev\":\"%s\"}",id);
    web_post(cmd,200,"\"ok\":true");
    assert(!ctrl_steam_running());
    send_motion("steam",4);
    web_post(cmd,400,"bad");
    assert(ctrl_steam_running());
    // Passive polling must never keep an unattended steam run alive.
    for(int i=0;i<6;i++){ts+=1000;web_request("/live","wi=0&wb=0",200);}
    extern void verify_web_timeout(void);
    verify_web_timeout();
    send_motion("steam",4);
    web_post(stop,200,"accepted");
    show(M_BREWING);
    web_request("/live","wi=0&wb=0",200);
    assert(strstr(web_out,"\"brief\":{\"cur\":")&&strstr(web_out,"\"left\":[")&&!strstr(web_out,"\"ps\":["));
    show(M_HOME);ts+=3500;
    web_request("/live","wi=0&wb=0",200);
    assert(!strstr(web_out,"\"brief\":"));
    for(int i=0;i<4;i++){
        web_request("/live","wi=0&wb=0",200);
        const char *key=strstr(web_out,"\"ticket\":\"");
        assert(key&&strstr(web_out,"\"purge_ds\":15"));
        assert(pl_operations()&8);
        snprintf(cmd,sizeof cmd,"{\"pl\":23,\"cmd\":\"%s\",\"v\":0,\"rev\":\"%.8s\"}",i==3?"shot":"purge",key+10);
        if(!i){
            ts+=2600;
            web_post(cmd,403,"busy");
        }else if(i==1){
            web_post(stop,200,"accepted");
            web_post(cmd,400,"bad");
        }else{
            web_post(cmd,200,"accepted");
            if(i==2){assert(ctrl_steam_running());stop_current_dose("purge");}
            else assert(ctrl_status()->act==ACT_BREW);
            web_post(cmd,400,"bad");
            if(i==3){
                assert(pl_operations()&2048);
                assert(ctrl_web_steam(false));
                web_post("{\"pl\":23,\"cmd\":\"brewoff\",\"v\":0,\"rev\":\"00000000\"}",200,"accepted");
                assert(ctrl_status()->act==ACT_NONE&&ctrl_steam_running());
                assert(!(pl_operations()&2048));
            }
            web_post(stop,200,"accepted");
        }
        assert(!ctrl_steam_running()&&ctrl_status()->act==ACT_NONE);
    }
    extern void web_pipe_ready(uint32_t now);
    const char *zero="{\"pl\":12,\"cmd\":\"tare\",\"v\":0}";
    const char *off="{\"pl\":23,\"cmd\":\"soff\",\"v\":0,\"rev\":\"00000000\"}";
    web_pipe_ready(ts+=3500);show(M_HOME);
    send_motion("steam",4);
    guard=strstr(web_out,"\"guard\":\"");assert(guard);
    memcpy(id,guard+9,8);
    assert((pl_operations()&(1|32|64))==(1|32|64));
    send_motion("shot",1);
    assert(ctrl_steam_running()&&ctrl_status()->act==ACT_BREW);
    snprintf(cmd,sizeof cmd,"{\"pl\":27,\"cmd\":\"keep\",\"v\":0,\"rev\":\"%s\"}",id);
    web_post(cmd,200,"\"ok\":true");
    web_post(zero,403,"busy");
    web_post("{\"pl\":23,\"cmd\":\"brewoff\",\"v\":0,\"rev\":\"00000000\"}",200,"accepted");
    assert(ctrl_steam_running()&&ctrl_status()->act==ACT_NONE);
    web_pipe_ready(ts+=2000);
    assert(cur==M_BREW && (pl_operations()&1));
    send_motion("shot",1);
    web_post(off,200,"accepted");
    assert(!ctrl_steam_running()&&ctrl_status()->act==ACT_BREW);
    send_motion("steam",4);
    assert(ctrl_steam_running()&&ctrl_status()->act==ACT_BREW);
    web_post(stop,200,"accepted");
    puts("PASS espresso and steam in both orders, independent stops, repeat and steam guard");
    web_pipe_ready(ts+=3500);show(M_HOME);
    for(int first=0;first<2;first++){
        int prev=tares;
        if(first)send_motion("purge",8);
        send_motion(first?"hot":"flush",first?64:32);
        if(!first)send_motion("purge",8);
        assert((pl_operations()&127)==18);
        web_request("/live","wi=0&wb=0",200);
        const char *w=strstr(web_out,"\"water_aux\":{\"kind\":");
        const char *p=strstr(web_out,"\"aux\":{\"kind\":\"purge\"");
        assert(p&&w&&strstr(w,first?"\"hot\"":"\"flush\""));
        char end[96],end_water[96];
        snprintf(end,sizeof end,"{\"pl\":23,\"cmd\":\"endpurge\",\"v\":0,\"rev\":\"%.8s\"}",strstr(p,"\"id\":\"")+6);
        snprintf(end_water,sizeof end_water,"{\"pl\":23,\"cmd\":\"end%s\",\"v\":0,\"rev\":\"%.8s\"}",first?"hot":"flush",strstr(w,"\"id\":\"")+6);
        web_post(zero,200,"sent");
        assert(tares==prev+1);
        web_post("{\"pl\":12,\"cmd\":\"atare\",\"v\":1}",403,"busy");
        web_post(first?end_water:end,200,"accepted");
        assert(ctrl_steam_running()==first && ctrl_status()->act==(first?ACT_NONE:ACT_FLUSH));
        web_post(first?end_water:end,403,"changed");
        web_post(first?end:end_water,200,"accepted");
        assert(ctrl_status()->act==ACT_NONE&&!ctrl_steam_running());
    }
    puts("PASS tare + purge + water both orders, separate live dose IDs and stale stops");
    extern void check_smart_mode(uint32_t now,int mask);
    g_prefs.sm_g=35.5f;g_prefs.sm_s=27;
    web_pipe_ready(ts+=3500);
    show(M_SMART);
    pl_targets=0;
    assert(!(pl_operations()&(PL_OP_SMART|PL_OP_PROFILE)));
    pl_targets=PL_BOTH_GOALS;
    no_sample=true;
    assert(!(pl_operations()&PL_OP_SMART));
    no_sample=false;
    assert((pl_operations()&PL_OP_SMART)&&!(pl_operations()&PL_OP_PROFILE));
    web_request("/live","wi=0&wb=0",200);
    assert(strstr(web_out,"\"start_op\":\"smart\""));
    snprintf(cmd,sizeof cmd,"{\"pl\":23,\"cmd\":\"smart\",\"v\":0,\"rev\":\"%.8s\"}",strstr(web_out,"\"ticket\":\"")+10);
    pl_targets=1;
    web_post(cmd,403,"busy");
    pl_targets=PL_BOTH_GOALS;
    show(M_HOME);
    web_post(cmd,403,"busy");
    assert(ctrl_status()->act==ACT_NONE);
    show(M_SMART);
    web_pipe_ready(ts+=3500);
    send_motion("steam",4);
    send_motion("smart",PL_OP_SMART);
    check_smart_mode(ts,PL_BOTH_GOALS);
    assert(ctrl_steam_running());
    web_post(stop,200,"accepted");
    web_pipe_ready(ts+=3500);
    assert(cur==M_BREW&&!(pl_operations()&PL_OP_PROFILE));
    send_motion("smart",PL_OP_SMART);
    check_smart_mode(ts,PL_BOTH_GOALS);
    web_post(stop,200,"accepted");
    web_pipe_ready(ts+=3500);
    show(M_BREWING);
    web_request("/live","wi=0&wb=0",200);
    assert(strstr(web_out,"\"start_op\":\"brew\""));
    snprintf(cmd,sizeof cmd,"{\"pl\":23,\"cmd\":\"brew\",\"v\":0,\"rev\":\"%.8s\"}",strstr(web_out,"\"ticket\":\"")+10);
    int previous_preset=g_prefs.br_preset;
    g_prefs.br_preset=(previous_preset+1)%3;
    web_post(cmd,403,"busy");
    assert(bw_st==0);
    g_prefs.br_preset=previous_preset;
    send_motion("brew",PL_OP_BREW);
    assert(bw_st==1&&!(pl_operations()&(1|32|64|512|PL_OP_BREW|PL_OP_SMART)));
    send_motion("steam",4);
    web_post("{\"pl\":23,\"cmd\":\"brewoff\",\"v\":0,\"rev\":\"00000000\"}",200,"accepted");
    assert(ctrl_steam_running()&&bw_st==3&&!(pl_operations()&PL_OP_BREW));
    web_post(stop,200,"accepted");
    ev_bw_ret(NULL);
    show(M_HOME);
    puts("PASS LCD smart goals, repeat, stale mode/plan rejection, brewing between pours and independent steam");
    for(int mask=0;mask<4;mask++){
        check_smart_mode(ts+=3000,-1);
        pl_targets=mask;
        show(M_SMART);pl_smart_start();
        check_smart_mode(ts,mask);
        ctrl_brew_stop("done");
        check_smart_mode(ts+=3000,-1);
        ev_b_again(NULL);
        if(!mask){
            assert(ask_o&&ask_cb==pl_smart_start);
            ev_ask_yes(NULL);
        }
        check_smart_mode(ts,mask);
        ctrl_brew_stop("done");
    }
    puts("PASS smart repeat through LCD handler, all four masks, 27 seconds and 35.5 grams");
    puts("PASS authenticated starts, expired and replayed tickets, stop ordering and stop while idle");
}
