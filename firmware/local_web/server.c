/* Primus Local station server. tools/primus_web.py inlines the native record
 * codecs from the pinned source. The update AP is a separate server. */
#include "nk_mirror.h"
#include "nk_web_assets.h"
#include "../core/ctrl.h"
#include "../core/pl_channel.h"
#include "../core/prefs.h"
#include "../core/profiles.h"
#include "../core/nkset.h"
#include "../core/nk_sig.h"
#include "../core/nk_syslog.h"
#include "../core/nk_update.h"
#include "../ui/ui_naoken.h"
#include "hal/hal.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdarg.h>
#ifdef PL_DEVICE_HTTPS
#include "local_https.h"
#endif

static bool on, srv_up, dev_ok;
static uint32_t my_ip, my_mask, seq;
static char addr[24], dev_id[17];
static uint8_t dev_code[16];

/* Keep the NVS device identity, PIN file, cookie MAC and PIN lockout format. */
#include "native/identity.inc"

/* LittleFS loads an exact record size. Read the old web switch in place.
 * Never use any stored account, server key or permission to authorize a request. */
typedef struct {
    uint32_t magic;
    uint16_t version, count;
    uint8_t enabled, permission, reserved[2];
    char device[20];
    uint8_t unused[860];
} web_settings_t;
#define WEB_MAGIC 0x524d4b4eu
_Static_assert(sizeof(web_settings_t) == 892, "nk_mpair v1");

static void settings(bool save)
{
    web_settings_t *p = hal_psram_alloc(sizeof *p);
    if (!p) { hal_log("primus: no memory for web settings"); return; }
    bool valid = hal_store_load("nk_mpair", p, sizeof *p) &&
        p->magic == WEB_MAGIC && p->version == 1 && p->count <= 5 &&
        !strncmp(p->device, dev_id, sizeof p->device);
    if (save) {
        if (!valid) memset(p, 0, sizeof *p);
        p->magic = WEB_MAGIC;
        p->version = 1;
        snprintf(p->device, sizeof p->device, "%s", dev_id);
        p->enabled = on;
        p->permission = 0;
        if (!hal_store_save("nk_mpair", p, sizeof *p)) hal_log("primus: web settings not saved");
    } else {
        on = valid && p->enabled == 1;
    }
    hal_psram_free(p);
}

typedef struct { uint32_t id; uint8_t model; char proof[33]; } grant_t;
typedef struct {
    char tok[33], csrf[33], browser[33], proof[33];
    grant_t request;
    uint32_t client,requested_ms;
    uint32_t ip, last_ms, cmd_ms, pump_ms, wand_ms, tare_ms, steam_id, water_id;
    struct {uint32_t issued,id,plan; unsigned profile,ops;} tickets[2];
    bool used;
} ses_t;
static ses_t ses[NK_MIRROR_MAX];
#include "clients.inc"

static void close_all(void) { memset(ses, 0, sizeof ses); }

void nk_mirror_init(void)
{
    on = srv_up = false;
    close_all();
    dev_load();
    settings(false);
    clients_load();
}

static void stop_server(void)
{
    if (srv_up) hal_mirror_serve(false);
    srv_up = false;
    addr[0] = 0;
    close_all();
}

void nk_mirror_suspend(void)
{
    on = false;
    stop_server();
}

void nk_mirror_set(bool enabled)
{
    if (on == enabled) return;
    if (enabled) {
        if (!dev_ok) dev_load();
        on = true;
    } else nk_mirror_suspend();
    settings(true);
}

bool nk_mirror_on(void) { return on; }

void nk_mirror_forget(void)
{
    nk_mirror_suspend();
    memset(&grants,0,sizeof grants);
    bound=false;
    hal_nvs_nk_erase();
    dev_ok = wp_ok = false;
    memset(dev_code, 0, sizeof dev_code);
    dev_id[0] = 0;
    memset(&WP, 0, sizeof WP);
    hal_store_remove(PL_DEVICE_FILE);
    hal_store_remove(PL_DEVICE_FILE ".tmp");
    client_legacy=client_unreadable=client_hold=false;
    client_issue=PL_CLIENT_OK;
    hal_store_remove("nk_mpair");
    hal_store_remove("nk_wpin");
}

bool nk_mirror_pin_new(void)
{
    if(!clients_clear()){
        client_pause_on_error();
        hal_log("primus: device list reset failed");
        return false;
    }
    close_all();
    client_hold=false;
    wp_new();
    clients_bind();
    return true;
}

int nk_mirror_viewers(void)
{
    int n = 0;
    uint32_t now = hal_millis();
    for (int i = 0; i < NK_MIRROR_MAX; i++)
        if (ses[i].used && now - ses[i].last_ms < NK_MIRROR_SES_MS) n++;
    return n;
}

const char *nk_mirror_addr(void) { return addr; }

void nk_mirror_tick(void)
{
    if (!on) return;
    for(int i=0;i<NK_MIRROR_MAX;i++){
        ses_t *s=&ses[i];
        if(!s->used)continue;
        if(hal_millis()-s->last_ms>=NK_MIRROR_SES_MS)memset(s,0,sizeof *s);
        else if(s->request.id&&!pending(s))s->request.id=0;
    }
    uint32_t ip, mask;
    if (hal_wifi_status(NULL) != 2 || !hal_wifi_ip(&ip, &mask)) {
        if (srv_up) stop_server();
        return;
    }
    if (srv_up && (ip != my_ip || mask != my_mask)) stop_server();
#ifdef PL_DEVICE_HTTPS
    const ctrl_status_t *machine = ctrl_status();
    bool idle = machine && machine->act == ACT_NONE && !ctrl_steam_running() &&
                update_status()->st == UPD_IDLE;
    if (srv_up && idle && pl_https_expired()) stop_server();
    if (srv_up || !idle || !pl_https_prepare(dev_id)) return;
#else
    if (srv_up) return;
#endif
    int port = hal_mirror_serve(true);
    if (!port) return;
    clients_bind();
    my_ip = ip;
    my_mask = mask;
#ifdef PL_DEVICE_HTTPS
    snprintf(addr, sizeof addr, "%s", pl_https_host());
#else
    snprintf(addr, sizeof addr, "%u.%u.%u.%u", (unsigned)(ip >> 24),
             (unsigned)(ip >> 16 & 255), (unsigned)(ip >> 8 & 255), (unsigned)(ip & 255));
#endif
    srv_up = true;
}

bool nk_mirror_qr_local(char *url, size_t size, int *left_s)
{
    if (left_s) *left_s = 0;
    if (url && size) url[0] = 0;
    if (!on || !srv_up) return false;
    if (url) snprintf(url, size, "https://%s/a/check.html", addr);
    return true;
}

static bool same_subnet(uint32_t ip)
{
    return ip == 0x7f000001u || (ip && my_mask && (ip & my_mask) == (my_ip & my_mask));
}

bool fw_mirror_asset(const char *path, uint32_t ip, const uint8_t **gz, size_t *n, const char **type)
{
    if (!on || !srv_up || !same_subnet(ip)) return false;
    for (const nk_web_asset_t *a = nk_web_assets; a->path; a++) {
        if (strcmp(a->path, path)) continue;
        *gz = a->gz;
        *n = a->n;
        *type = a->ctype;
        return true;
    }
    return false;
}

/* One HTTP worker. Only copy live values while holding the LCD lock. */
enum {
    R_OFF, R_SUBNET, R_ROOT, R_SESSION, R_COMPAT, R_FULL, R_LIVE, R_SHOT, R_AUTH,
    R_404, R_CTL, R_CTL_DENY, R_CTL_RATE, R_CTL_BAD, R_PROF, R_PIN_OK, R_PIN_BAD,
    R_PIN_LOCK, R_LOGOUT, R_PL_HISTORY, R_PL_INFO
};
#define PJS_N 8192
#define SHOT_MAX 200
#define LIVE_PTS 32  /* Reserve space for sensors alongside drive and wand batches. */
#define RM_GAP_MS 700u
static char *pjs;
static void prof_json(int i, bool ctl_ok);

static struct reply_snapshot {
    int kind, lang;
    char cookie[33], pcookie[33], csrf[33], device[17];
    bool remember;
    int state, act, phase, sp_kind, level, scr, slp;
    bool link_ok, scale, paddle_mode, so, sw_ok, mo, rm, ctl_ok, rdy, heat, steam, pm;
    float sw, t_hw, t_gp, t_st, tgt_hw, tgt_gp, tgt_st, pressure, flow, weight, setpoint;
    float brew_s, preinf_s, shot_ml, fill_pct, preheat_pct, bt, hb, mp, mf;
    uint32_t err, adc_bad, uptime, seq, shots;
    uint32_t board_ms, applied_ms;
    uint8_t pump_cmd;
    int hist_n, pi_n, steam_elapsed_s;
    bool tare_start, zero_wait;
    char state_name[20], stop[64], prof[40], sc[80], nwhy[96];
    bool c_ok;
    uint32_t guard_id;
    char c_cmd[12], c_code[12], c_msg[120];
    float c_v;
    int brew_eta,steam_eta;
    bool compact, pts, has_smart, with_drive, tail, with_wand, have_profile;
    unsigned profile_slot;
    uint32_t profile_rev;
    int from, n;
    /* shot_pts overwrites exactly n samples. Avoid zeroing the point buffers on every poll. */
    uint16_t p[SHOT_MAX], f[SHOT_MAX], w[SHOT_MAX], sp[SHOT_MAX];
    uint8_t spk[SHOT_MAX];
    pl_smart_sample_t smart[SHOT_MAX];
    pl_drive_batch_t drive;
    pl_wand_batch_t wand;
    unsigned ops,start_op,purge_ds,device_code,request_code;
    uint32_t plan;
    bool pairing,paused;
    uint32_t ticket;
    pl_aux_t aux, water_aux;
    pl_brew_live_t brief;
} Q;

static void pl_capture_profile(void);
static bool begin_request(const fw_mreq_t *rq)
{
    memset(&Q, 0, offsetof(struct reply_snapshot, p));
    Q.aux.op=Q.water_aux.op=0;
    Q.brief.n=0;
    Q.lang = g_prefs.lang;
    if (!on || !srv_up) { Q.kind = R_OFF; return false; }
    if (!same_subnet(rq->client_ip)) { Q.kind = R_SUBNET; return false; }
    Q.kind = R_404;
    return true;
}

#include "native/query.inc"
#include "session.inc"
#include "native/points.inc"
#include "monitor.inc"

#if defined(PL_DEVICE_HTTPS) && defined(ESP_PLATFORM)
bool pl_stream_accept(fw_mreq_t *rq)
{
    if (!on || !srv_up || !same_subnet(rq->client_ip)) return false;
    ses_t *s = ses_of(rq);
    if (!s) return false;
    // Retain only the session and browser proof. A stream must never
    // be able to use the remembered-login cookie to create a new session.
    memset(rq->cookie, 0, sizeof rq->cookie);
    snprintf(rq->cookie, sizeof rq->cookie, "nkm=%s%s%s", s->tok,
             s->browser[0] ? "; " PL_CLIENT_COOKIE : "", s->browser);
    return true;
}
#endif

void fw_mirror_take(const fw_mreq_t *rq)
{
    if (!begin_request(rq) || strcmp(rq->method, "GET")) return;
    ses_t *se = ses_of(rq);
    if (!strcmp(rq->path, "/") || !strcmp(rq->path, "/session") ||
        !strcmp(rq->path, "/session/v0")) {
        if (rq->query[0]) return;
        session_reply(rq, se);
        return;
    }
#include "native/pin.inc"
    if (!strcmp(rq->path, "/logout")) {
        if (se) memset(se, 0, sizeof *se);
        Q.kind = R_LOGOUT;
        return;
    }
    const ctrl_status_t *s = ctrl_status();
    Q.ctl_ok=client_allowed(se);
#include "native/telemetry.inc"
    if (!strcmp(rq->path, "/history") || !strcmp(rq->path, "/info")) {
        if (!se) { Q.kind = R_AUTH; return; }
        pl_capture(rq, s, Q.ctl_ok);
        return;
    }
    if (!strcmp(rq->path, "/prof") || !strcmp(rq->path, "/brew")) {
        if (!se) { Q.kind = R_AUTH; return; }
        if (!pjs) pjs = hal_psram_alloc(PJS_N);
        if (!pjs) return;
        if (!strcmp(rq->path, "/prof")) {
            char index[8];
            qget(rq->query, "i", index, sizeof index);
            prof_json(index[0] ? atoi(index) : -1, false);
        } else ui_naoken_brew_json(pjs, PJS_N, false);
        Q.kind = R_PROF;
    }
}

#include "fields.inc"
#include "profile_fields.inc"
#include "post.inc"
#include "native/writer.inc"
#include "format.inc"
#include "drive.inc"
#include "response.inc"
