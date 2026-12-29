/* Only accept an exact cookie name and a full 128-bit token. Never put a
 * remembered PIN, its MAC or the session token into a response body. */
static const char *cookie_value(const char *header, const char *key)
{
    size_t prefix = strlen(key);
    for (const char *p = header; p && *p; ) {
        p += strspn(p, " \t;");
        const char *end = strchr(p, ';');
        size_t len = end ? (size_t)(end - p) : strlen(p);
        if (len == prefix + 32 && !memcmp(p, key, prefix)) return p + prefix;
        p = end ? end + 1 : NULL;
    }
    return NULL;
}

static ses_t *ses_of(const fw_mreq_t *rq)
{
    const char *token = cookie_value(rq->cookie, "nkm=");
    if (!token) return NULL;
    uint32_t now = hal_millis();
    for (int i = 0; i < NK_MIRROR_MAX; i++) {
        ses_t *s = &ses[i];
        if (s->used && now - s->last_ms < NK_MIRROR_SES_MS &&
            s->ip == rq->client_ip && ct_eq(s->tok, token, 32)) {
            s->last_ms = now;
            client_present(s,rq);
            return s;
        }
    }
    return NULL;
}

static ses_t *open_session(uint32_t ip)
{
    uint32_t now = hal_millis();
    ses_t *slot = NULL;
    for (int i = 0; i < NK_MIRROR_MAX; i++) {
        ses_t *s = &ses[i];
        /* Safari and the installed PWA can share an IP, not a grant. */
        if (!s->used || now - s->last_ms >= NK_MIRROR_SES_MS) slot = s;
    }
    if (!slot) return NULL;
    memset(slot, 0, sizeof *slot);
    slot->used = true;
    slot->ip = ip;
    slot->last_ms = now;
    uint8_t bytes[16];
    rnd(bytes, sizeof bytes);
    hexs(slot->tok, bytes, sizeof bytes);
    rnd(bytes, sizeof bytes);
    hexs(slot->csrf, bytes, sizeof bytes);
    return slot;
}

static void session_reply(const fw_mreq_t *rq, ses_t *se)
{
    Q.kind = !strcmp(rq->path, "/") ? R_ROOT :
             !strcmp(rq->path, "/session") ? R_SESSION : R_COMPAT;
    if (!se) {
        const char *saved = cookie_value(rq->cookie, "nkw=");
        if (!saved) return;
        char want[33];
        wp_cookie(want);
        if (!ct_eq(want, saved, 32)) return;
        se = open_session(rq->client_ip);
        if (!se) { Q.kind = R_FULL; return; }
        memcpy(Q.cookie, se->tok, sizeof Q.cookie);
    }
    memcpy(Q.csrf, se->csrf, sizeof Q.csrf);
    memcpy(Q.device, dev_id, sizeof Q.device);
}
