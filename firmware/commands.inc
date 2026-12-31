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
    if (st->act==ACT_BREW || (!tare_request && ui_naoken_web_screen()!=1) || ui_naoken_web_sleep() ||
        (!tare_request && (st->act!=ACT_NONE || ctrl_steam_running())) || st->err || !st->link_ok || ctrl_machine_off_now() ||
        update_status()->st!=UPD_IDLE || (ui_naoken_touch_ms && now-ui_naoken_touch_ms<3000u)) {
        Q.kind=R_CTL_DENY; strcpy(Q.c_code,"busy"); return;
    }
    if (pl==12) {
        // Legacy selectors omit the revision. New pages compare the
        // revision under the same LCD lock as the actual selection.
        const bool pick=!strcmp(cmd,"pick"), preset=!strcmp(cmd,"preset");
        const bool automatic=!strcmp(cmd,"atare");
        if ((!pick && !preset && !automatic && strcmp(cmd,"tare")) ||
            (automatic && v!=0 && v!=1) ||
            (extra && (extra!=FIELD(K_REV) || !(pick || preset)))) {
            Q.kind=R_CTL_BAD; return;
        }
        char expected[64];
        const char *rev=extra?fields.text[K_REV-K_CMD]:NULL;
        if (rev)
            snprintf(expected,sizeof expected,"{\"pl\":12,\"cmd\":\"%s\",\"v\":%d,\"rev\":\"%.8s\"}",cmd,(int)v,rev);
        else
            snprintf(expected,sizeof expected,"{\"pl\":12,\"cmd\":\"%s\",\"v\":%d}",cmd,(int)v);
        if (strcmp(expected,body)) { Q.kind=R_CTL_BAD; return; }
        const char *message=NULL, *err;
        if (rev && !pl_unchanged(pick,(int)v,rev)) {
            message="머신 설정이 바뀌었습니다. 다시 읽어 주세요.";
            err="conflict";
        } else err=pl_local_action(cmd,(int)v,&message);
        Q.kind=R_CTL; Q.c_ok=!err; Q.c_v=v;
        strcpy(Q.c_cmd,cmd);
        snprintf(Q.c_code,sizeof Q.c_code,"%s",err?err:automatic?"saved":!strcmp(cmd,"tare")?"sent":"selected");
        snprintf(Q.c_msg,sizeof Q.c_msg,"%s",message?message:"");
        return;
    }
    // Receipt tests never enter the remote-control dispatcher.
    if (!strcmp(cmd,"probe")) {
        char key[8];
        if (v<100 || v>999 || extra != FIELD(K_KEY) || !read_word(&fields,K_KEY,key,sizeof key) ||
            (strcmp(key,"shot") && strcmp(key,"stop") && strcmp(key,"brew") &&
             strcmp(key,"heat") && strcmp(key,"steam") && strcmp(key,"sheat") &&
             strcmp(key,"hoff") && strcmp(key,"shoff") &&
             strcmp(key,"purge") && strcmp(key,"soff") && strcmp(key,"flush") &&
             strcmp(key,"hot") && strcmp(key,"tare"))) { Q.kind=R_CTL_BAD; return; }
        pl_show_receipt((int)v);
        Q.kind=R_CTL; Q.c_ok=true; Q.c_v=v;
        strcpy(Q.c_cmd,"probe"); strcpy(Q.c_code,"rx"); strcpy(Q.c_msg,key);
        return;
    }
    const unsigned steps = FIELD(K_K) | FIELD(K_M) | FIELD(K_SC) | FIELD(K_W) | FIELD(K_S);
    /* A library transfer supplies the complete recipe and selects it. A
     * replacement must also identify the exact revision that was backed up. */
    bool create = !strcmp(cmd, "padd");
    bool espresso = create || !strcmp(cmd, "psend") || !strcmp(cmd, "pset");
    bool transfer = create || !strcmp(cmd, "psend") || !strcmp(cmd, "bsend");
    unsigned revision = extra & FIELD(K_REV);
    extra &= ~FIELD(K_REV);
    if (transfer && (create == !!revision)) { Q.kind = R_CTL_BAD; return; }
    if (espresso) {
        if (extra & FIELD(K_LINEAR)) {
            if (fields.number[K_LINEAR] != 1 || (extra & steps) != steps) {
                Q.kind = R_CTL_BAD; return;
            }
            extra &= ~FIELD(K_LINEAR);
        }
        if (!extra || extra & ~(FIELD(K_NH) | FIELD(K_PI) | steps) ||
            (transfer && extra != (FIELD(K_NH) | FIELD(K_PI) | steps)) ||
            ((extra & steps) && (extra & steps) != steps)) {
            Q.kind = R_CTL_BAD; return;
        }
    } else if ((strcmp(cmd, "bset") && strcmp(cmd, "bsend")) ||
               extra != (FIELD(K_BT) | FIELD(K_BP))) {
        Q.kind = R_CTL_BAD; return;
    }
