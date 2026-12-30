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
    assert(st->act==ACT_FLUSH&&pl_operations()==2);
    stop_current_dose("flush");
    assert(st->act==ACT_NONE);
    send_motion("hot",64);
    stop_current_dose("hot");
    assert(st->act==ACT_NONE);
    send_motion("flush",32);
    web_post(stop,200,"accepted");
    assert(st->act==ACT_NONE);
    send_motion("hot",64);
    assert(st->act==ACT_HOTWATER&&pl_operations()==2);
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
            web_post(stop,200,"accepted");
        }
        assert(!ctrl_steam_running()&&ctrl_status()->act==ACT_NONE);
    }
    extern void check_smart_mode(uint32_t now,int mask);
    g_prefs.sm_g=35.5f;g_prefs.sm_s=27;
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
