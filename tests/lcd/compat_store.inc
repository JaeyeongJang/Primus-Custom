/* PC-only, synthetic HAL test data. Exercise the normal boot/load routines
 * of the next client, not just sizes of in-memory configuration structs. */
#ifdef PL_PREVIOUS_OTA
#include "local_web.inc"
#endif

static void check_browser_grant(void)
{
    ctrl_status_t *st=(void *)ctrl_status();
    st->state=MS_READY;st->link_ok=st->have_resp=1;
    st->act=ACT_NONE;st->err=0;prep_done=true;
    show(M_HOME);
    g_prefs.wifi_on=true;
    hal_wifi_power(true);
    nk_mirror_set(true);
    nk_mirror_tick();
    ts+=5000;
    char query[32],client[64]={0};
    snprintf(query,sizeof query,"v=%s&r=0",nk_mirror_pin());
    web_request("/pin",query,200);
    snprintf(request.cookie,sizeof request.cookie,"%.36s",reply.set_cookie);
    web_request("/session",NULL,200);
    if (*reply.set_cookie) snprintf(request.cookie,sizeof request.cookie,"%.36s",reply.set_cookie);
    const char *token=strstr(web_out,"\"csrf\":\"");
    assert(token);
    memcpy(submission.csrf,token+8,32);
    if (!getenv("PL_RESTORE")) {
        web_pair(client);
        /* Synthetic browser state lives in the PC fixture only. */
        assert(save_item("test-cookie",client,sizeof client));
    } else {
        assert(load_item("test-cookie",client,sizeof client));
        assert(nk_mirror_saved()==1 && nk_mirror_ctl());
        web_request("/live","wi=0",200);
        assert(strstr(web_out,"\"ctl\":0"));
        strcat(request.cookie,"; ");strcat(request.cookie,client);
        web_request("/session",NULL,200);
        web_request("/live","wi=0",200);
        assert(strstr(web_out,"\"ctl\":1"));
        /* First edit of a restored 0.23 enrollment moves the registry. */
        assert(nk_mirror_ctl_set(false) && !nk_mirror_ctl());
        assert(nk_mirror_ctl_set(true) && nk_mirror_ctl());
        uint8_t migrated[272];
        assert(load_item("pl_clients2",migrated,sizeof migrated));
    }
}

#ifdef PL_VERSION
/* Exercise the real companion writer and reader across two host executables
 * with a fixed controller outcome. No motors, scale or network are involved. */
bool __wrap_ctrl_smart_result(pl_shot_result_t *out)
{
    *out=(pl_shot_result_t){.id=9,.origin_ms=40000,.stop_ms=24000,.drop_ms=5210,
        .seconds=25,.goal10=360,.stop10=340,.comp100=185,.settled10=362,
        .state=PL_STABLE,.major=PL_MAJOR,.minor=PL_MINOR,.reason="예측 정지"};
    return true;
}

static void check_smart_archive(void)
{
#if PL_VERSION == PL_BRIDGE
    mk_shot_t shot={.n=5,.dur_s=24,.target_g=36,.final_g=34};
    strcpy(shot.name,"스마트 추출");
    float grams[241]={0};
    uint8_t valid[31]={0};
    for(int i=0;i<5;i++) {
        shot.t[i]=i*600;shot.p[i]=700;shot.f[i]=120;
        grams[i*60]=8.5f*i;
        valid[i*60/8]|=1u<<(i*60%8);
    }
    mk_hist_add(&shot);
    pl_history_stage(grams,241,valid);
    ts+=4200;pl_history_flush();
#endif
    assert(mk_hist_count()==2);
    web_request("/history","slot=1&from=0",200);
    assert(strstr(web_out,"\"smart_result\":{\"local\":\"0.24\"") &&
           strstr(web_out,"\"finish\":[25,360,24000,340,185,2,362]") &&
           strstr(web_out,"\"end\":\"예측 정지\"") &&
           strstr(web_out,"\"w\":[0,850,1700,2550,3400]"));
}
#endif

static void restore_sample_store(void)
{
    FILE *file=fopen(getenv("PL_RESTORE"),"rb");
    assert(file);
    char key[64]; uint32_t size;
    for (int n=0;fread(key,1,sizeof key,file)==sizeof key;n++) {
        assert(n<64 && memchr(key,0,sizeof key));
        assert(fread(&size,sizeof size,1,file)==1 && size>0 && size<=1024*1024);
        void *bytes=malloc(size);
        assert(bytes && fread(bytes,1,size,file)==size);
        assert(save_item(key,bytes,size));
        free(bytes);
    }
    fclose(file);
}
static void check_sample_store(void)
{
    if (!getenv("PL_RESTORE")) {
        int i=mk_prof_new();
        assert(i>=0 && !mk_prof_fixed(i));
        mk_steps_t steps={.kind=SEG_PRESSURE,.pmax=9,.wmax=40,.scale=1,.n=2,
          .tgt={3,8},.dur={6,19},.ramp={1,3}};
        mk_prof_set_steps(i,&steps);mk_prof_set_name(i,"Fixture 25");
        g_prefs.profile=i;g_prefs.sm_s=25;g_prefs.sm_g=35.5f;
        g_prefs.max_flow=4.3f;g_prefs.target_weight=34.5f;
        g_prefs.tare_start=true;
        prefs_save();
        nkcal_set_paddle_raw(312,3340);
        nkcal_set_pressure(.004f,-1.1f);
        mk_shot_t shot={.n=11,.dur_s=3.0f,.target_g=35.5f,.final_g=6.25f};
        strcpy(shot.name,"Archive 23");
        for (int k=0;k<11;k++){shot.t[k]=k*30;shot.p[k]=k*38;shot.f[k]=75;}
        mk_hist_add(&shot);
        prefs_flush();
    }
    int i=g_prefs.profile;
    assert(i>=0 && i<PROFILE_COUNT && !strcmp(g_profiles[i].name,"Fixture 25"));
    mk_steps_t steps;
    mk_prof_get_steps(i,&steps);
    assert(steps.n==2 && steps.tgt[1]==8 && steps.dur[0]==6 && steps.ramp[1]==3);
    assert(g_prefs.sm_s==25 && g_prefs.sm_g==35.5f && g_prefs.tare_start);
    assert(fabsf(g_prefs.max_flow-4.3f)<.001f && g_prefs.target_weight==34.5f);
    assert(nkcal()->pad_min==312 && nkcal()->pad_max==3340);
    assert(nkcal()->p_slope==.004f && nkcal()->p_intercept==-1.1f);
    const int count=mk_hist_count();
#if PL_MAJOR >= 1
    assert(count==2);
#else
    assert(count==1);
#endif
    const mk_shot_t *shot=mk_hist_get(count-1);
    assert(shot && !strcmp(shot->name,"Archive 23"));
    assert(shot->n==11 && shot->p[10]==380 && shot->final_g==6.25f);
    check_browser_grant();
#ifdef PL_VERSION
    check_smart_archive();
#endif
    FILE *file=fopen(getenv("PL_SAVE"),"wb");
    assert(file);
    for (int j=0;j<64;j++) if (items[j].data) {
        uint32_t size=(uint32_t)items[j].size;
        assert(fwrite(items[j].key,1,64,file)==64);
        assert(fwrite(&size,sizeof size,1,file)==1);
        assert(fwrite(items[j].data,1,size,file)==size);
    }
    assert(!fclose(file));
    puts("PASS reboot with saved profile, tare, smart goals, calibration, history and browser grant");
}
