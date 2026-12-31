/* Host-only browser integration. No networking or physical device. */
static bool read_line(char *out, size_t cap)
{
    size_t n = 0;
    for (;;) {
        int c = getchar();
        if (c == EOF) return false;
        if (c == '\n') break;
        assert(c > 0 && n + 1 < cap);
        out[n++] = (char)c;
    }
    out[n] = 0;
    return true;
}

#ifdef PL_STEAM_TEST
extern void web_pipe_ready(uint32_t now);
extern void web_pipe_frame(uint32_t now);
#endif
/* Input injected by the PC test driver, separate from the HTTP adapter. */
static void lcd_input(const char *event)
{
    unsigned code;
    bool grant=!strncmp(event,"approve ",8);
    if(grant||!strncmp(event,"delete ",7)){
        assert(sscanf(event,"%*s %u",&code)==1);
        pl_device_t devices[PL_DEVICE_ROWS];
        unsigned n=nk_mirror_devices(devices);
        uint32_t id=0;
        unsigned row=0;
        for(unsigned i=0;i<n;i++){
            if(devices[i].pending==grant&&nk_mirror_code(devices[i].id)==code){
                assert(!id);
                id=devices[i].id;row=i;
            }
        }
        assert(id&&row<5);
        show(M_MIRROR);ev_mi_manage(NULL);mi_values();
        assert(mi_shown[row].id==id);
        if(getenv("PL_ACCESS_SHOTS")&&grant&&!nk_mirror_saved())capture_live("lcd-request");
        unsigned previous=nk_mirror_saved();
        finger(240,130+47*row,0,0,60);
        assert(ask_o&&mi_choice.id==id&&mi_choice.pending==grant);
        if(getenv("PL_ACCESS_SHOTS")&&!grant)capture_live("lcd-delete");
        if(getenv("PL_ACCESS_SHOTS")&&grant&&!previous)capture_live("lcd-confirm");
        finger(240,395,0,0,60);
        assert(!ask_o&&nk_mirror_saved()==(grant?previous+1:previous-1));
        mi_values();
        if(getenv("PL_ACCESS_SHOTS")&&grant&&!previous)capture_live("lcd-saved");
        if(getenv("PL_ACCESS_SHOTS")&&grant&&previous)capture_live("lcd-list");
        if(getenv("PL_ACCESS_SHOTS")&&!grant)capture_live("lcd-deleted");
        ev_mi_back(NULL);show(M_HOME);
    }else if(!strcmp(event,"restart")){
        nk_mirror_suspend();
        nk_mirror_init();
        nk_mirror_tick();
    }else if(!strcmp(event,"pause"))assert(nk_mirror_ctl_set(false));
    else if(!strcmp(event,"resume"))assert(nk_mirror_ctl_set(true));
    else if(!strcmp(event,"expire")){ts+=120001;nk_mirror_tick();}
#ifdef PL_STEAM_TEST
    else if(!strcmp(event,"ready")){show(M_HOME);web_pipe_ready(ts);}
    else if(!strcmp(event,"smart")){show(M_SMART);web_pipe_ready(ts);}
    else if(!strcmp(event,"brewing")){show(M_BREWING);web_pipe_ready(ts);}
    else if(!strcmp(event,"flush"))ctrl_flush_toggle();
    else if(!strcmp(event,"hot"))ctrl_hotwater_toggle();
    else if(!strcmp(event,"steam"))ctrl_steam_toggle();
    else if(!strcmp(event,"shot"))ev_h_play(NULL);
#endif
    else assert(!"unexpected test input");
    ts+=3200;
}

static void browser_pipe(void)
{
    show(M_HOME);
    g_prefs.wifi_on = true;
    hal_wifi_power(true);
    nk_mirror_set(true);
    nk_mirror_tick();
    assert(!nk_mirror_ctl()&&!nk_mirror_saved());
    int slot = mk_prof_new();
    assert(slot >= 0 && !mk_prof_fixed(slot) && nk_mirror_addr()[0]);
    printf("%s %s %d\n",nk_mirror_addr(),nk_mirror_pin(),slot);
    fflush(stdout);
    ts += 3200;
    while (read_line(request.method,sizeof request.method)) {
        if(!strcmp(request.method,"@lcd")){
            char event[32];
            assert(read_line(event,sizeof event));
            lcd_input(event);
            puts("OK");fflush(stdout);
            continue;
        }
#define READ(x) assert(read_line(x, sizeof x))
        READ(request.path);
        READ(request.query);
        READ(request.cookie);
        READ(submission.csrf);
        READ(submission.ctype);
        READ(submission.origin);
        READ(submission.body);
#undef READ
        submission.len = strlen(submission.body);
#ifdef PL_STEAM_TEST
        if(!strcmp(request.path,"/live")){ts+=100;web_pipe_frame(ts);}
#endif
        const uint8_t *body;
        size_t len;
        const char *mime;
        if (fw_mirror_asset(request.path,request.client_ip,&body,&len,&mime)) {
            printf("200 %zu %s\n%s\n\n\n",len,!strcmp(mime,"image/png")?"raw":"gzip",mime);
        } else {
            if (!strcmp(request.method,"POST")) {
                ts += 800;
                fw_mirror_take_post(&request,&submission);
            } else fw_mirror_take(&request);
            len = fw_mirror_format(web_out,sizeof web_out,&reply);
            body = (const uint8_t *)web_out;
            printf("%d %zu raw\n%s\n%s\n%s\n",reply.status,len,reply.ctype,reply.location,reply.set_cookie);
        }
        assert(fwrite(body,1,len,stdout)==len);
        fflush(stdout);
    }
    assert(ctrl_status()->act == ACT_NONE && !ctrl_steam_running());
}
