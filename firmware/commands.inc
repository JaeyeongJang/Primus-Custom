    fields_t fields;
    char cmd[8];
    if (!printable || !read_fields(body, &fields) || !read_word(&fields, K_CMD, cmd, sizeof cmd)) {
        Q.kind = R_CTL_BAD; return;
    }
    float v = fields.number[K_V], pl = fields.number[K_PL];
    if ((pl != 9 && pl != 12) || (int)v != v) {
        Q.kind = R_CTL_BAD; return;
    }
    unsigned extra = fields.seen & ~(FIELD(K_PL) | FIELD(K_V) | FIELD(K_CMD));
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
        if (v<100 || v>999 || extra != FIELD(K_KEY) || !read_word(&fields,K_KEY,key,sizeof key) ||
            (strcmp(key,"shot") && strcmp(key,"stop") && strcmp(key,"brew") &&
             strcmp(key,"heat") && strcmp(key,"steam"))) { Q.kind=R_CTL_BAD; return; }
        pl_show_receipt((int)v);
        Q.kind=R_CTL; Q.c_ok=true; Q.c_v=v;
        strcpy(Q.c_cmd,"probe"); strcpy(Q.c_code,"rx"); strcpy(Q.c_msg,key);
        return;
    }
    const unsigned steps = FIELD(K_K) | FIELD(K_M) | FIELD(K_SC) | FIELD(K_W) | FIELD(K_S);
    bool espresso = !strcmp(cmd, "pset");
    if (espresso) {
        if (!extra || extra & ~(FIELD(K_NH) | FIELD(K_PI) | steps) ||
            ((extra & steps) && (extra & steps) != steps)) {
            Q.kind = R_CTL_BAD; return;
        }
    } else if (strcmp(cmd, "bset") || extra != (FIELD(K_BT) | FIELD(K_BP))) {
        Q.kind = R_CTL_BAD; return;
    }
