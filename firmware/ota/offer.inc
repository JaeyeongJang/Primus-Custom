// The transport emits the 80-byte header only after ECDSA verification.
static unsigned pl_minor, pl_notified;
static size_t pl_length;
static uint8_t pl_digest[32];
static uint32_t pl_last_query, pl_asked_at;
static bool pl_approved;
static int up_all;
static int up_mark(const up_ent_t *e) {
    long mine=nk_build_total(NK_FW_VERSION), b=nk_build_total(e->build);
    return b>mine ? 1 : b==mine ? 0 : -1;
}

static void up_parse(void)
{
    up_n=up_all=0;
    pl_approved=false;
    if (!upm || up_ln!=PL_HEADER || memcmp(up_lbuf,PL_MAGIC,16)) return;
    const uint8_t *p=(const uint8_t *)up_lbuf;
    unsigned v=pl_be32(p+16);
    size_t len=pl_be32(p+20);
    if (v<13 || v>9999 || len<1024 || len>=0x640000 || p[47]) return;
    up_ent_t *e=&UPL[0];
    memset(e,0,sizeof *e);
    memcpy(e->build,p+24,24);
    if (nk_build_total(e->build)<=0 || strspn(e->build,"0123456789_T")!=strlen(e->build)) return;
    up_all=1;
    if (v<=PL_MINOR || up_mark(e)<=0) return;
    snprintf(e->ver,sizeof e->ver,"0.%u",v);
    snprintf(e->name,sizeof e->name,"Primus-Local-v0.%u-KD360X-test.bin",v);
    pl_minor=v;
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
        pl_minor>PL_MINOR && !strcmp(build,UPL[0].build) && size==pl_length &&
        !memcmp(pl_digest,digest,32);
}
