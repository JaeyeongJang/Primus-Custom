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

static void browser_pipe(void)
{
    show(M_HOME);
    g_prefs.wifi_on = true;
    hal_wifi_power(true);
    nk_mirror_set(true);
    nk_mirror_tick();
    nk_mirror_ctl_set(true);
    int slot = mk_prof_new();
    assert(slot >= 0 && !mk_prof_fixed(slot) && nk_mirror_addr()[0]);
    printf("%s %s %d\n",nk_mirror_addr(),nk_mirror_pin(),slot);
    fflush(stdout);
    ts += 3200;
    while (read_line(request.method,sizeof request.method)) {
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
        const uint8_t *body;
        size_t len;
        const char *mime;
        if (fw_mirror_asset(request.path,request.client_ip,&body,&len,&mime)) {
            printf("200 %zu gzip\n%s\n\n\n",len,mime);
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
