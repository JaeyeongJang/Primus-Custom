// The transport emits the 80-byte header only after ECDSA verification.
static unsigned pl_release, pl_notified;
static size_t pl_length;
static uint8_t pl_digest[32];
static uint32_t pl_last_query, pl_asked_at;
static bool pl_approved;
static int up_all;
static int up_mark(const up_ent_t *e) {
    long mine=nk_build_total(NK_FW_VERSION), b=nk_build_total(e->build);
    return b>mine ? 1 : b==mine ? 0 : -1;
}

// Match the packaging tool's YYYYMMDD_total_daily_T descriptor. Reject
// malformed counters before passing them to the legacy build comparator.
static bool pl_build_tag(const char *v)
{
    if (strspn(v,"0123456789")!=8 || v[8]!='_') return false;
    const char *n=v+9;
    size_t digits=strspn(n,"0123456789");
    if (!digits || digits>10 || (digits==10 && strncmp(n,"2147483647",10)>0) ||
        n[digits]!='_') return false;
    n+=digits+1;
    digits=strspn(n,"0123456789");
    return digits && !strcmp(n+digits,"_T") && nk_build_total(v)>0;
}

static void up_parse(void)
{
    up_n=up_all=0;
    pl_approved=false;
    pl_release=0;pl_length=0;
    if (!upm || up_ln!=PL_HEADER || memcmp(up_lbuf,PL_MAGIC,16)) return;
    const uint8_t *p=(const uint8_t *)up_lbuf;
    unsigned v=pl_be32(p+16);
    size_t len=pl_be32(p+20);
    if (!pl_channel_version(v) || len<1024 || len>=0x640000 || p[47]) return;
    up_ent_t *e=&UPL[0];
    memset(e,0,sizeof *e);
    memcpy(e->build,p+24,24);
    if (!pl_build_tag(e->build)) return;
    up_all=1;
    if (v<=PL_VERSION || up_mark(e)<=0) return;
    snprintf(e->ver,sizeof e->ver,"%u.%u",PL_PARTS(v));
    snprintf(e->name,sizeof e->name,PL_ARTIFACT_NAME,PL_PARTS(v));
    pl_release=v;
    pl_length=len;
    memcpy(pl_digest,p+48,32);
    up_n=1;
}

static bool pl_idle(void)
{
    const ctrl_status_t *s=ctrl_status();
    return (s->state==MS_PREHEAT || s->state==MS_READY) && s->link_ok && s->have_resp &&
        !s->err && s->act==ACT_NONE && !ctrl_steam_running() && !ctrl_machine_off_now() &&
        ctrl_paddle_at_zero() && update_status()->st==UPD_IDLE && !g_nk_safe && !so_on && !up_freed;
}

static bool pl_install_ready(void)
{
    return pl_idle() && !g_prefs.heat_on && !g_prefs.steam_on && !ctrl_status()->pump_out &&
        g_prefs.wifi_on && hal_wifi_status(NULL)==2;
}

// Rechecked before opening the slot and on each write, independently of the web UI.
bool pl_ota_running(void)
{
    const ctrl_status_t *s=ctrl_status();
    return pl_approved && up_freed && s->state==MS_UPDATE && s->link_ok && s->have_resp &&
        !s->err && s->act==ACT_NONE && !g_prefs.heat_on && !g_prefs.steam_on &&
        !ctrl_steam_running() && !ctrl_machine_off_now() && ctrl_paddle_at_zero();
}

bool pl_ota_matches(const char *build,size_t size,const uint8_t *digest)
{
    return pl_ota_running() && up_n==1 && up_sel==0 && up_mark(&UPL[0])>0 &&
        pl_release>PL_VERSION && !strcmp(build,UPL[0].build) && size==pl_length &&
        !memcmp(pl_digest,digest,32);
}
