    char cmd[8];
    float v = 0, pl = 0;
    if (!printable || !js_word(body,"cmd",cmd,sizeof cmd) ||
        !js_num(body,"pl",&pl) || (pl != 9 && pl != 12) || !js_num(body,"v",&v) || (int)v != v) {
        Q.kind = R_CTL_BAD; return;
    }
    const ctrl_status_t *st = ctrl_status();
    if (ui_naoken_web_screen()!=1 || ui_naoken_web_sleep() || st->act!=ACT_NONE ||
        ctrl_steam_running() || st->err || !st->link_ok || ctrl_machine_off_now() ||
        update_status()->st!=UPD_IDLE || (ui_naoken_touch_ms && now-ui_naoken_touch_ms<3000u)) {
        Q.kind=R_CTL_DENY; strcpy(Q.c_code,"busy"); return;
    }
    if (pl==12) {
        // Only the three canonical requests emitted by this version of the dashboard.
        char expected[64];
        snprintf(expected,sizeof expected,"{\"pl\":12,\"cmd\":\"%s\",\"v\":%d}",cmd,(int)v);
        if (strcmp(expected,body) ||
            (strcmp(cmd,"tare") && strcmp(cmd,"pick") && strcmp(cmd,"preset"))) {
            Q.kind=R_CTL_BAD; return;
        }
        extern const char *pl_local_action(const char *,int,const char **);
        const char *message=NULL;
        const char *err=pl_local_action(cmd,(int)v,&message);
        Q.kind=R_CTL; Q.c_ok=!err; Q.c_v=v;
        strcpy(Q.c_cmd,cmd);
        snprintf(Q.c_code,sizeof Q.c_code,"%s",err?err:!strcmp(cmd,"tare")?"sent":"selected");
        snprintf(Q.c_msg,sizeof Q.c_msg,"%s",message?message:"");
        return;
    }
    // Receipt tests never enter the remote-control dispatcher.
    if (!strcmp(cmd,"probe")) {
        char key[8];
        if (v<100 || v>999 || !js_word(body,"key",key,sizeof key) ||
            (strcmp(key,"shot") && strcmp(key,"stop") && strcmp(key,"brew") &&
             strcmp(key,"heat") && strcmp(key,"steam"))) { Q.kind=R_CTL_BAD; return; }
        extern void pl_show_receipt(int);
        pl_show_receipt((int)v);
        Q.kind=R_CTL; Q.c_ok=true; Q.c_v=v;
        strcpy(Q.c_cmd,"probe"); strcpy(Q.c_code,"rx"); strcpy(Q.c_msg,key);
        return;
    }
    int c = !strcmp(cmd,"pset") ? UI_RM_PSET : !strcmp(cmd,"bset") ? UI_RM_BSET : 0;
    if (!c) { Q.kind=R_CTL_BAD; return; }
