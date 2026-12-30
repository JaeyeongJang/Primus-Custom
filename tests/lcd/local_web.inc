/* Exercise the actual C handler and UI against the simulator's in-memory HAL. */
static char web_out[FW_MIRROR_OUT];
static fw_mresp_t reply;
static fw_mreq_t request = {.client_ip = 0xc000020b};
static fw_mpost_t submission;

static void web_request(const char *path, const char *query, int status)
{
    snprintf(request.path, sizeof request.path, "%s", path);
    snprintf(request.query, sizeof request.query, "%s", query ? query : "");
    if (!strcmp(path, "/ctl")) {
        strcpy(request.method, "POST");
        fw_mirror_take_post(&request, &submission);
    } else {
        strcpy(request.method, "GET");
        fw_mirror_take(&request);
    }
    size_t n = fw_mirror_format(web_out, sizeof web_out, &reply);
    if (reply.status != status)
        fprintf(stderr, "unexpected %s response: expected %d, got %d\n", path, status, reply.status);
    assert(reply.status == status && n == strlen(web_out));
}

static void web_post(const char *body, int status, const char *code)
{
    ts += 800;
    submission.len = strlen(body);
    strcpy(submission.body, body);
    web_request("/ctl", NULL, status);
    if (!strstr(web_out, code)) fprintf(stderr, "unexpected reply %s\n", web_out);
    assert(strstr(web_out, code));
}

/* Only the LCD can grant a requesting browser control. The PIN login and
 * the four-digit display number alone must never enable any command. */
static uint32_t web_pair(char *client_cookie)
{
    const char *body="{\"pl\":24,\"cmd\":\"pair\",\"v\":1}";
    strcpy(submission.ctype,"application/json");
    snprintf(submission.origin,sizeof submission.origin,"https://%s",nk_mirror_addr());
    submission.csrf[0]^=1;web_post(body,403,"csrf");submission.csrf[0]^=1;
    web_post("{\"pl\":24,\"cmd\":\"pair\",\"v\":1,\"cmd\":\"shot\"}",403,"off");
    web_post(body,200,"pending");
    assert(!strncmp(reply.set_cookie,"__Host-plc=",11)&&strstr(reply.set_cookie,"Secure; HttpOnly; SameSite=Strict"));
    assert(!strstr(web_out,"__Host-plc"));
    char token[64]={0};
    size_t n=strcspn(reply.set_cookie,";");
    assert(n<sizeof token);
    memcpy(token,reply.set_cookie,n);
    if(client_cookie)strcpy(client_cookie,token);
    assert(strlen(request.cookie)+n+2<sizeof request.cookie);
    strcat(request.cookie,"; ");strcat(request.cookie,token);
    web_request("/live","wi=0&wb=0",200);
    assert(strstr(web_out,"\"ctl\":0")&&strstr(web_out,"\"ops\":0,")&&strstr(web_out,"\"pair\":"));
    assert(!strstr(web_out,token+11));
    web_post("{\"pl\":23,\"cmd\":\"stop\",\"v\":0,\"rev\":\"00000000\"}",403,"off");
    show(M_MIRROR);ev_mi_manage(NULL);
    assert(cur==M_APP&&mi_devices&&mi_shown[0].pending&&mi_shown[0].model==1);
    uint32_t id=mi_shown[0].id;
    capture_live("device-request");
    finger(240,130,0,0,60);
    assert(ask_o&&mi_choice.id==id);
    capture_live("device-confirm");
    ev_ask_yes(NULL);
    assert(!ask_o&&nk_mirror_ctl()&&nk_mirror_saved()==1);
    mi_values();capture_live("device-saved");
    ev_mi_back(NULL);show(M_HOME);ts+=3200;
    web_request("/live","wi=0&wb=0",200);
    assert(strstr(web_out,"\"ctl\":1")&&!strstr(web_out,"\"pair\":"));
    return id;
}

/* Separate browsers can share an IP. Closing a session frees a viewer
 * slot, but must never release an approved browser's saved grant. */
static void test_device_registry(const char *saved)
{
    unsigned writes=device_writes;
    pl_device_t rows[PL_DEVICE_ROWS];
    assert(!nk_mirror_saved()&&!nk_mirror_ctl_set(true));
    const unsigned models[]={1,2,4,3,1,5};
    show(M_MIRROR);ev_mi_manage(NULL);
    mi_values();capture_live("device-empty");
    for(unsigned k=0;k<=PL_CLIENTS;k++){
        strcpy(request.cookie,saved);
        web_request("/session",NULL,200);
        const char *csrf=strstr(web_out,"\"csrf\":\"");
        assert(csrf&&strlen(reply.set_cookie)>=36);
        memcpy(submission.csrf,csrf+8,32);submission.csrf[32]=0;
        memcpy(request.cookie,reply.set_cookie,36);request.cookie[36]=0;
        web_request("/live","wi=0",200);
        assert(strstr(web_out,"\"ctl\":0")&&strstr(web_out,"\"client\":0"));
        char body[64];
        snprintf(body,sizeof body,"{\"pl\":24,\"cmd\":\"pair\",\"v\":%u}",models[k]);
        web_post(body,200,"pending");
        assert(!strncmp(reply.set_cookie,"__Host-plc=",11));
        strcat(request.cookie,"; ");
        strncat(request.cookie,reply.set_cookie,43);
        web_request("/live","wi=0",200);
        assert(nk_mirror_devices(rows)==k+1&&rows[0].pending);
        uint32_t id=rows[0].id;
        assert(!nk_mirror_device_change(id,false));
        for(unsigned j=1;j<=k;j++)assert(nk_mirror_code(rows[j].id)!=nk_mirror_code(id));
        if(k==0){
            reject_device_save=true;
            assert(!nk_mirror_device_change(id,true)&&!nk_mirror_ctl());
            reject_device_save=false;
            ts+=120000;nk_mirror_tick();
            assert(!nk_mirror_device_change(id,true)&&!nk_mirror_devices(rows));
            web_post(body,200,"pending");
            request.cookie[38]=0;strncat(request.cookie,reply.set_cookie,43);
            web_request("/live","wi=0",200);
            assert(nk_mirror_devices(rows)==1&&rows[0].pending);
            id=rows[0].id;
        }
        assert(device_writes==writes+k);
        if(k==PL_CLIENTS){
            assert(!nk_mirror_device_change(id,true));
            mi_values();capture_live("device-full");
            assert(mi_shown[0].pending&&mi_shown[k].id==rows[k].id);
            finger(240,130,0,0,40);
            assert(ask_o&&!ask_cb);
            capture_live("device-limit");ask_close();
            finger(230,296,0,-130,60);
            assert(!ask_o&&lv_obj_get_scroll_y(mi_list)>0);
            reject_device_save=true;
            assert(!nk_mirror_device_change(rows[2].id,false)&&nk_mirror_saved()==k);
            assert(!nk_mirror_ctl()&&nk_mirror_paused()&&nk_mirror_client_issue()==PL_CLIENT_WRITE);
            assert(!nk_mirror_ctl_set(true)&&!nk_mirror_ctl());
            reject_device_save=false;
            assert(nk_mirror_device_change(rows[2].id,false));
            assert(!nk_mirror_ctl()&&nk_mirror_ctl_set(true));
        }
        assert(nk_mirror_device_change(id,true)&&!nk_mirror_device_change(id,true));
        web_request("/live","wi=0",200);
        assert(strstr(web_out,"\"ctl\":1"));
        web_request("/logout",NULL,200);
        if(k==0){
            /* Reboot with the exact 0.23 layout: the first browser is in
             * NVS only. The next approval must preserve its proof. */
            uint8_t file[272],restored[240];
            assert(load_item("pl_clients2",file,sizeof file));
            assert(save_item("pl_clients1",file,240));
            assert(save_item("pl_clients2",file,1));
            nk_mirror_suspend();nk_mirror_init();nk_mirror_tick();
            assert(nk_mirror_saved()==1&&nk_mirror_ctl());
            assert(load_item("pl_clients1",restored,sizeof restored)&&!memcmp(restored,file,240));
            writes++; /* the sentinel in the mock file store */
        }
        if(k==1){
            uint8_t file[272],old[240];
            assert(load_item("pl_clients2",file,sizeof file));
            assert(!load_item("pl_clients1",old,sizeof old)&&nk_mirror_saved()==2);
            writes++; /* one durable baseline before retiring V1 */
        }
        if(k==2){mi_values();capture_live("device-list");}
    }
    assert(device_writes==writes+PL_CLIENTS+3);
    reject_device_save=true;
    assert(!nk_mirror_ctl_set(false)&&!nk_mirror_ctl()&&nk_mirror_paused());
    reject_device_save=false;
    assert(nk_mirror_saved()==PL_CLIENTS&&nk_mirror_ctl_set(false));
    nk_mirror_suspend();nk_mirror_init();nk_mirror_tick();
    assert(nk_mirror_saved()==PL_CLIENTS&&!nk_mirror_ctl());
    assert(nk_mirror_ctl_set(true)&&nk_mirror_ctl());
    nk_mirror_set(false);
    assert(nk_mirror_devices(rows)==PL_CLIENTS&&nk_mirror_device_change(rows[1].id,false));
    nk_mirror_set(true);nk_mirror_tick();
    assert(nk_mirror_saved()==PL_CLIENTS-1);
    ev_mi_back(NULL);show(M_HOME);
    puts("PASS V1 migration, 5 slots, scroll, timeout, storage failure, no polling writes, persisted pause and offline deletion");
}

/* Exercise the native compressor, history ring, HAL and live web formatter
 * together. The first sample is a real zero and sample 6 has no scale. */
static void test_history_weight(void)
{
    static ctrl_status_t samples;
    mk_shot_t shot;
    const uint8_t valid[]={0xbf,0x1f};
    assert(mk_hist_count()==0);
    samples.hist_n=13;
    samples.scale=true;
    samples.weight=3;
    for(int i=0;i<samples.hist_n;i++){
        samples.hist_sp[i]=8;
        samples.hist_p[i]=7;
        samples.hist_w[i]=i*.25f;
    }
    shot_from_ctrl(&shot,&samples);
    assert(shot.n==5&&shot.t[2]==60&&shot.t[4]==120);
    mk_hist_add(&shot);
    pl_history_stage(samples.hist_w,samples.hist_n,valid);
    web_request("/history","slot=0",200);
    assert(strstr(web_out,"\"n\":5")&&!strstr(web_out,"\"w\":"));
    web_request("/history","slot=0&from=0",200);
    assert(strstr(web_out,"\"w\":[0,75,null,225,300]"));
    extern unsigned pl_history_state(void);
    ts+=4101;
    reject_mass_save=true;
    pl_history_flush();
    assert(pl_history_state()==257);
    web_request("/history","slot=0&from=2",200);
    assert(strstr(web_out,"\"w\":[null,225,300]"));
    reject_mass_save=false;
    ts+=2100;
    pl_history_flush();
    assert(!pl_history_state());
    uint8_t file[32+2*5];
    assert(load_item("plw00",file,sizeof file));
    web_request("/history","slot=0&from=2",200);
    assert(strstr(web_out,"\"w\":[null,225,300]"));
    pl_history_delete(0);
    assert(!load_item("plw00",file,sizeof file));
    web_request("/history","slot=0",200);
    assert(strstr(web_out,"\"empty\":true"));
    puts("PASS native shot compression, weight validity, /history, deferred save and delete");
}

static void test_web(ctrl_status_t *st)
{
    prefs_t prefs;
    prefs_defaults(&prefs);
    prefs.profile = PROFILE_COUNT - 1;
    prefs.br_preset = 2;
    prefs_clamp(&prefs);
    assert(prefs.profile == PROFILE_COUNT - 1 && prefs.br_preset == 2);
    prefs.profile = PROFILE_COUNT;
    prefs.br_preset = 3;
    prefs_clamp(&prefs);
    assert(prefs.profile == 0 && prefs.br_preset == 0);
    const uint8_t *bytes;
    const char *mime;
    size_t size;
    char query[48], saved[37], session[37], pin[7];
    const char *cmd = "{\"pl\":12,\"cmd\":\"preset\",\"v\":2}";
    show(M_HOME);
    g_prefs.wifi_on = true;
    hal_wifi_power(true);
    web_request("/", NULL, 403);
    nk_mirror_set(true);
    // A prior installation with a paired account and permission bits set.
    // Never restore the legacy global permission bit.
    uint8_t old[892];
    assert(load_item("nk_mpair",old,sizeof old));
    old[6] = old[9] = old[10] = 1;
    memcpy(old+36, "legacy-owner", 13);
    assert(save_item("nk_mpair",old,sizeof old));
    nk_mirror_init();
    assert(nk_mirror_on() && !nk_mirror_ctl());
    nk_mirror_tick();
    assert(!nk_mirror_ctl());
    assert(nk_mirror_addr()[0]);
    show(M_MIRROR);
    ev_mi_add(NULL);
    char expected[100];
    snprintf(expected, sizeof expected, "https://%s/a/check.html", nk_mirror_addr());
    assert(cur == M_APP && !strcmp(mi_last,expected));
    ev_mi_back(NULL);
    show(M_HOME);
    assert(fw_mirror_asset("/a/primus.html",request.client_ip,&bytes,&size,&mime) &&
           !strncmp(mime,"text/html",9) && size && bytes[0]==0x1f);
    assert(fw_mirror_asset("/a/apple-touch-icon.png",request.client_ip,&bytes,&size,&mime) &&
           !strcmp(mime,"image/png") && size>=8 && !memcmp(bytes,"\x89PNG\r\n\x1a\n",8));
    assert(fw_mirror_asset("/a/apple-touch-icon-167x167.png",request.client_ip,&bytes,&size,&mime));
    assert(!fw_mirror_asset("/a/apple-touch-icon.png",0xc0000301,&bytes,&size,&mime));
    assert(!fw_mirror_asset("/a/nk.js",request.client_ip,&bytes,&size,&mime));
    assert(!fw_mirror_asset("/a/primus.html",0xc0000301,&bytes,&size,&mime));
    request.client_ip = 0xc0000301;
    web_request("/session", NULL, 403);
    request.client_ip = 0xc000020b;
    web_request("/", NULL, 302);
    assert(!strcmp(reply.location,"/a/check.html") && !*web_out);
    web_request("/session", NULL, 200);
    assert(!strcmp(web_out,"{}") && !*reply.set_cookie);
    web_request("/session/v0", NULL, 200);
    assert(!*web_out);
    web_request("/info", NULL, 403);
    web_request("/reg", NULL, 404);
    web_request("/stok", NULL, 404);
    web_request("/", "t=retired", 404);
    web_request("/", "b=retired", 404);
    strcpy(pin,nk_mirror_pin());
    snprintf(query,sizeof query,"v=%s&r=1",pin);
    for (int i = 0; i < 5; i++) web_request("/pin","v=wrong&r=1",i==4 ? 429 : 403);
    web_request("/pin",query,429);
    ts += 300001;
    snprintf(query,sizeof query,"v=%s&r=0",pin);
    web_request("/pin",query,200);
    assert(strstr(reply.set_cookie,"HttpOnly;") && !strstr(reply.set_cookie,"Max-Age="));
    snprintf(query,sizeof query,"v=%s&r=1",pin);
    web_request("/pin",query,200);
    assert(!strcmp(web_out,"OK") && strstr(reply.set_cookie,"Secure;") &&
           strstr(reply.set_cookie,"Max-Age=34560000;") && strstr(reply.set_cookie,"HttpOnly;"));
    memcpy(saved,reply.set_cookie,36);
    saved[36] = 0;
    snprintf(request.cookie,sizeof request.cookie,"x%s",saved);
    web_request("/session",NULL,200);
    assert(!strcmp(web_out,"{}"));
    snprintf(request.cookie,sizeof request.cookie,"old=abc; %s",saved);
    web_request("/",NULL,302);
    assert(!strcmp(reply.location,"/a/primus.html") && !*web_out);
    assert(strstr(reply.set_cookie,"nkm=")==reply.set_cookie && strstr(reply.set_cookie,"Secure;"));
    assert(!strstr(reply.set_cookie,"Max-Age="));
    memcpy(session,reply.set_cookie,36);
    session[36] = 0;
    strcpy(request.cookie,session);
    request.client_ip += 1;
    web_request("/live",NULL,403);
    request.client_ip -= 1;
    snprintf(request.cookie,sizeof request.cookie,"%s; %s",session,saved);
    web_request("/session",NULL,200);
    assert(!strcmp(reply.ctype,"application/json") && strstr(web_out,"\"dev\":\"") &&
           strstr(web_out,"\"fw\":\"") && !strstr(web_out,"nkw=") && !*reply.set_cookie);
    const char *token = strstr(web_out,"\"csrf\":\"");
    assert(token && token[40]=='"');
    memcpy(submission.csrf,token+8,32);
    web_request("/session/v0",NULL,200);
    assert(!strcmp(reply.ctype,"text/plain") && strstr(web_out,"window.NK=") &&
           strstr(web_out,submission.csrf) && !strstr(web_out,"<script"));
    assert(nk_mirror_viewers()==1);
    web_request("/live",NULL,200);
    assert(strstr(web_out,"\"scr\":1") && !strstr(web_out,"sreg"));
    assert(!strstr(web_out,"legacy-owner"));
    assert(strstr(web_out,"\"pi_n\":0") && strstr(web_out,"\"zero_wait\":0"));
    st->hist_n=3;
    st->hist_p[0]=1;st->hist_p[1]=2;st->hist_p[2]=3;
    web_request("/shot","from=0",200);
    assert(strstr(web_out,"\"p\":[100,200,300]"));
    st->hist_n=1;st->hist_p[0]=4;
    web_request("/live","from=0",200);
    assert(strstr(web_out,"\"p\":[400]") && !strstr(web_out,"200,300"));
    st->hist_n=0;
    web_request("/shot",NULL,200);
    assert(strstr(web_out,"\"p\":[]"));
    test_history_weight();
    ts += 3100;
    strcpy(submission.ctype,"application/json");
    web_post(cmd,403,"off");
    char client[64];
    uint32_t paired=web_pair(client);
    submission.origin[0]=0;
    web_post(cmd,403,"origin");
    snprintf(submission.origin,sizeof submission.origin,"https://%s",nk_mirror_addr());
    submission.csrf[0] ^= 1;
    web_post(cmd,403,"csrf");
    submission.csrf[0] ^= 1;
    web_post("{\"pl\":12,\"cmd\":\"start\",\"v\":1}",400,"bad");
    web_request("/ctl",NULL,429);
    web_post(cmd,200,"selected");
    assert(g_prefs.br_preset==2);
    int previous_tares=tares;
    const char *disable_auto="{\"pl\":12,\"cmd\":\"atare\",\"v\":0}";
    web_post(disable_auto,200,"saved");
    web_request("/live",NULL,200);
    assert(!g_prefs.tare_start && strstr(web_out,"\"tare_start\":0"));
    web_post("{\"pl\":12,\"cmd\":\"atare\",\"v\":1}",200,"saved");
    web_request("/live",NULL,200);
    assert(g_prefs.tare_start && strstr(web_out,"\"tare_start\":1"));
    web_post("{\"pl\":12,\"cmd\":\"atare\",\"v\":2}",400,"bad");
    st->act=ACT_BREW;
    web_post(disable_auto,403,"busy");
    st->act=ACT_NONE;
    assert(g_prefs.tare_start && previous_tares==tares);
    web_post("{\"pl\":9,\"cmd\":\"bset\",\"v\":2,\"bt\":94,\"bp\":\"35,0,3,0;100,25,4,2.5\"}",200,"\"ok\":true");
    assert(BP.p[2].n==2 && BP.p[2].temp==94 && BP.p[2].ri[1]==2.5f && BP.p[2].ro[1]==2.5f);
    web_request("/brew",NULL,200);
    assert(strstr(web_out,"\"t\":94"));
    web_post("{\"pl\":9,\"cmd\":\"bset\",\"v\":2,\"bt\":93,\"bp\":\"40,0,4;85,30,4,2.5,1\"}",200,"\"ok\":true");
    assert(BP.p[2].n==2 && BP.p[2].temp==93 && BP.p[2].ri[0]==0 && BP.p[2].ro[1]==2.5f);
    const char *bad[]={"40,0,4,","40,0,4;","40,0,4;;45,20,3","40,0,4,0,2,0","40,0,4.2.5","40,0"};
    for (size_t j=0; j<sizeof bad/sizeof *bad; j++) {
        char invalid[120];
        snprintf(invalid,sizeof invalid,"{\"pl\":9,\"cmd\":\"bset\",\"v\":2,\"bt\":92,\"bp\":\"%s\"}",bad[j]);
        web_post(invalid,400,"bad");
        assert(BP.p[2].temp==93 && BP.p[2].n==2);
    }
    const float manual=g_prefs.target_weight;
    int slot=mk_prof_new();
    assert(slot>=0 && !mk_prof_fixed(slot));
    char pset[128];
    snprintf(pset,sizeof pset,"{\"pl\":9,\"cmd\":\"pset\",\"v\":%d,\"m\":10,\"sc\":1,\"w\":40,\"k\":0,\"s\":\"2.5,5,1,0,0,0;9,25,2,1,1,37\"}",slot);
    web_post(pset,200,"\"ok\":true");
    assert(ui_naoken_prof_goal(slot)==37 && manual==g_prefs.target_weight);
    assert(!g_profiles[slot].linear);
    web_request("/prof",NULL,200);
    assert(strstr(web_out,"\"tg\":37"));
    snprintf(pset,sizeof pset,"{\"pl\":9,\"cmd\":\"pset\",\"v\":%d,\"tg\":38,\"nh\":\"41\"}",slot);
    web_post(pset,400,"bad");
    snprintf(pset,sizeof pset,"{\"pl\":9,\"cmd\":\"pset\",\"v\":%d,\"pi\":\"1,0,3,2,5,3,2\",\"nh\":\"ed858cec8aa4ed8ab8\"}",slot);
    web_post(pset,200,"\"ok\":true");
    web_request("/prof",NULL,200);
    assert(strstr(web_out,"테스트") && strstr(web_out,"\"tg\":37"));
    snprintf(pset,sizeof pset,"{\"pl\":9,\"cmd\":\"pset\",\"v\":%d,\"nh\":\"41\",\"pi\":\"1,0,3,2,5\"}",slot);
    web_post(pset,400,"bad");
    snprintf(pset,sizeof pset,"{\"pl\":9,\"cmd\":\"pset\",\"v\":%d,\"v\":0,\"nh\":\"41\"}",slot);
    web_post(pset,400,"bad");
    assert(!strcmp(g_profiles[slot].name,"테스트") && ui_naoken_prof_goal(slot)==37);
    assert(g_prefs.target_weight==manual && st->act==ACT_NONE && !ctrl_steam_running());
    /* The library must never consume a slot on failure, mutate the factory
     * curves, race an LCD edit or start the pump. Use the production parser. */
    const int count_before = mk_prof_count(), selected_before = g_prefs.profile;
    int free_slot = 0;
    while (free_slot < PROFILE_COUNT && mk_prof_used(free_slot)) ++free_slot;
    assert(free_slot >= MK_FACTORY && free_slot < PROFILE_COUNT);
    char add[256], replace[260];
#define PL_TEST_BODY "\"pi\":\"0,0,2,1.2,4,5,0\",\"m\":9,\"sc\":1,\"w\":40,\"k\":0,"
    const char *add_fmt = "{\"pl\":9,\"cmd\":\"padd\",\"v\":%d,\"nh\":\"%s\"," PL_TEST_BODY "\"s\":\"%s\"}";
    const char *good_row = "3,4,0,0,0,0;9,25,2,1,1,34";
    const char *linear_fmt = "{\"pl\":9,\"cmd\":\"padd\",\"v\":%d,\"nh\":\"41\"," PL_TEST_BODY "\"linear\":1,\"s\":\"%s\"}";
    const char *bad_times[] = {"3,8,2,0,0,0;9,10,10,0,0,0", "3,8,8,0,0,0;9,113,10,0,0,0", "5,5,0.5,0,0,0"};
    for (size_t i=0; i<sizeof bad_times/sizeof *bad_times; i++) {
        snprintf(add,sizeof add,linear_fmt,free_slot,bad_times[i]);
        web_post(add,200,"range");
        assert(mk_prof_count()==count_before && g_prefs.profile==selected_before);
    }
    snprintf(add,sizeof add,"{\"pl\":9,\"cmd\":\"pset\",\"v\":%d,\"linear\":1,\"nh\":\"41\"}",slot);
    web_post(add,400,"bad");
    snprintf(add,sizeof add, add_fmt, free_slot, "41","9,0,0,0,0,0");
    web_post(add,200,"noend");
    const char *off_grid[] = {"10,2,0,0,0,0","3,0.5,0,0,0,0","3,2,3,0,0,0",
                               "3.15,2,0,0,0,0","3,4,0,1,1,42"};
    for (unsigned n=0; n<sizeof off_grid / sizeof off_grid[0]; ++n) {
        snprintf(add,sizeof add,add_fmt,free_slot,"41",off_grid[n]);
        web_post(add,200,"range");
        assert(mk_prof_count()==count_before && g_prefs.profile==selected_before);
    }
    snprintf(add,sizeof add, add_fmt, free_slot, "ed858cec8aa4ed8ab8",good_row);
    web_post(add,200,"name");
    snprintf(add,sizeof add, add_fmt, slot,"41",good_row);
    web_post(add,200,"conflict");
    assert(mk_prof_count()==count_before && g_prefs.profile==selected_before);
    snprintf(add,sizeof add, add_fmt, free_slot,"41",good_row);
    web_post(add,200,"\"ok\":true");
    web_post(add,200,"conflict"); /* Lost reply, same request cannot append twice. */
    assert(mk_prof_count()==count_before+1 && g_prefs.profile==free_slot);
    assert(!strcmp(g_profiles[free_slot].name,"A") && ui_naoken_prof_goal(free_slot)==34);
    snprintf(query,sizeof query,"i=%d",free_slot);
    web_request("/prof",query,200);
    const char *version = strstr(web_out,"\"rev\":\"");
    assert(version);
    snprintf(replace,sizeof replace,"{\"pl\":9,\"cmd\":\"psend\",\"v\":%d,\"rev\":\"%.8s\",\"nh\":\"42\"," PL_TEST_BODY "\"s\":\"%s\"}",free_slot,version+7,good_row);
    char old_rev[9];
    memcpy(old_rev,version+7,8); old_rev[8]=0;
    mk_prof_set_name(free_slot,"changed");
    web_post(replace,200,"conflict");
    snprintf(replace,sizeof replace,"{\"pl\":12,\"cmd\":\"pick\",\"v\":%d,\"rev\":\"%.8s\"}",free_slot,old_rev);
    web_post(replace,200,"conflict");
    assert(!strcmp(g_profiles[free_slot].name,"changed"));
    web_request("/prof","i=0",200);
    version = strstr(web_out,"\"rev\":\"");
    assert(version);
    snprintf(replace,sizeof replace,"{\"pl\":9,\"cmd\":\"psend\",\"v\":0,\"rev\":\"%.8s\",\"nh\":\"42\"," PL_TEST_BODY "\"s\":\"%s\"}",version+7,good_row);
    web_post(replace,200,"builtin");
    assert(g_prefs.profile==free_slot && !mk_prof_used(free_slot+1));
    #undef PL_TEST_BODY
    snprintf(replace,sizeof replace,"{\"pl\":9,\"cmd\":\"bsend\",\"v\":2,\"rev\":\"%08lx\",\"bt\":94,\"bp\":\"50,0,3;100,25,4\"}",(unsigned long)pl_brew_rev(2));
    const int old_preset = g_prefs.br_preset;
    web_post("{\"pl\":9,\"cmd\":\"bset\",\"v\":2,\"bt\":95,\"bp\":\"40,0,4;85,30,4\"}",200,"\"ok\":true");
    web_post(replace,200,"conflict");
    assert(g_prefs.br_preset==old_preset && BP.p[2].temp==95);
    web_post("{\"pl\":9,\"cmd\":\"bsend\",\"v\":2,\"bt\":95,\"bp\":\"40,0,4\"}",400,"bad");
    web_post("{\"pl\":9,\"cmd\":\"padd\",\"v\":8,\"nh\":\"41\"}",400,"bad");
    const char *bad_pours[] = {"52,0,4","40,0,4;85,0,4","40,0,4,12","40,0,9.5"};
    for (unsigned j=0; j<sizeof bad_pours / sizeof bad_pours[0]; ++j) {
        snprintf(replace,sizeof replace,"{\"pl\":9,\"cmd\":\"bsend\",\"v\":2,\"rev\":\"%08lx\",\"bt\":94,\"bp\":\"%s\"}",(unsigned long)pl_brew_rev(2),bad_pours[j]);
        web_post(replace,200,"range");
        assert(g_prefs.br_preset==old_preset && BP.p[2].temp==95);
    }
    for (int j=mk_prof_count(); j<PROFILE_COUNT; ++j) {
        int added=mk_prof_new();
        assert(added>=0);
    }
    web_post(add,200,"full");
    assert(g_prefs.profile==free_slot && g_prefs.target_weight==manual && st->act==ACT_NONE && !ctrl_steam_running());
    puts("PASS full, replay, duplicate, malformed, factory, concurrent edit, selection and no automatic extraction");
    ts += NK_MIRROR_SES_MS+1;
    web_request("/live",NULL,403);
    web_request("/session",NULL,200);
    assert(strstr(web_out,"\"csrf\":") && *reply.set_cookie);
    memcpy(request.cookie,reply.set_cookie,36);request.cookie[36]=0;
    web_request("/logout",NULL,200);
    assert(strstr(reply.set_cookie,"Max-Age=0;") && nk_mirror_viewers()==0);
    web_request("/live",NULL,403);
    strcpy(request.cookie,saved);
    for (int i=0;i<3;i++) {
        request.client_ip = 0xc000020b+i;
        web_request("/session",NULL,200);
        assert(*reply.set_cookie);
    }
    request.client_ip = 0xc000020e;
    web_request("/session",NULL,429);
    nk_mirror_suspend();
    assert(!nk_mirror_ctl() && nk_mirror_viewers()==0);
    assert(!fw_mirror_asset("/a/check.html",request.client_ip,&bytes,&size,&mime));
    nk_mirror_init();
    assert(nk_mirror_on() && !nk_mirror_ctl() && !strcmp(nk_mirror_pin(),pin));
    nk_mirror_tick();
    web_request("/session",NULL,200);
    assert(strstr(web_out,"\"csrf\":"));
    memcpy(request.cookie,reply.set_cookie,36);request.cookie[36]=0;
    web_request("/live","wi=0&wb=0",200);
    assert(strstr(web_out,"\"ctl\":0")&&strstr(web_out,"\"ops\":0,"));
    strcat(request.cookie,"; ");strcat(request.cookie,client);
    web_request("/live","wi=0&wb=0",200);
    assert(strstr(web_out,"\"ctl\":1")&&nk_mirror_saved()==1);
    assert(nk_mirror_ctl_set(false));
    web_request("/live","wi=0&wb=0",200);
    assert(strstr(web_out,"\"ctl\":0")&&strstr(web_out,"\"paused\":1"));
    assert(nk_mirror_ctl_set(true));
    assert(!nk_mirror_device_change(paired+1,false));
    show(M_MIRROR);ev_mi_manage(NULL);
    finger(240,130,0,0,60);
    assert(ask_o&&!mi_choice.pending&&mi_choice.id==paired);
    capture_live("device-remove");
    ev_ask_yes(NULL);
    assert(!nk_mirror_saved()&&!nk_mirror_device_change(paired,false));
    web_request("/live","wi=0&wb=0",200);
    assert(strstr(web_out,"\"ctl\":0")&&strstr(web_out,"\"client\":0"));
    web_request("/info",NULL,200);
    assert(strstr(web_out,"\"edit\":0"));
    web_post(cmd,403,"off");
    puts("PASS browser registration, LCD-only approval, reboot, pause and immediate per-device revocation");
    test_device_registry(saved);
    strcpy(request.cookie,saved);
    assert(nk_mirror_pin_new());
    assert(!nk_mirror_saved()&&!nk_mirror_ctl());
    web_request("/session",NULL,200);
    assert(!strcmp(web_out,"{}") && nk_mirror_viewers()==0);
    nk_mirror_set(false);
    web_request("/session",NULL,403);
    puts("PASS native Primus redirects, saved PIN, lockout, viewer limits, legacy PWA, logout, profiles, commands, short shot snapshots");
}

static void test_local_log(void)
{
    assert(!nk_log_on() && !nk_log_stat()->cap);
    nk_log("ignored");
    nk_log_tick();
    assert(!nk_log_stat()->lines);
    nk_log_set_on(true);
    assert(nk_log_on() && nk_log_stat()->cap==NK_LOG_CAP);
    nk_log_error("test error");
    nk_log_stop("test", "water");
    ts += 61000;
    nk_log_tick();
    const nk_log_stat_t *s = nk_log_stat();
    assert(s->bytes && s->lines>=3 && !s->busy && !s->uploads && !s->fails);
    nk_log_release();
    assert(!nk_log_on() && !nk_log_stat()->bytes && !nk_log_stat()->cap);
    nk_log_init();
    nk_log_load_on();
    assert(nk_log_on());
    nk_log_set_on(false);
    nk_log_init();
    nk_log_load_on();
    assert(!nk_log_on() && !nk_log_stat()->cap);
    puts("PASS opt-in diagnostics, local recording, disabled cleanup and OTA buffer release");
}
