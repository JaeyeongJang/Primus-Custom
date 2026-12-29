/* Bounded, RAM-only diagnostics. No HTTP requests or device identifiers.
 * Keep the original dlogc switch, watcher, stop classification and simulator ABI. */
static char *B;
static size_t cap, len, test_cap;
static nk_log_stat_t ST;
static bool log_on;
static uint32_t t_sample, t_data_due;
const char *ui_naoken_log_screen(void);

#include "native/log_records.inc"
#include "native/log_watch.inc"

const nk_log_stat_t *nk_log_stat(void)
{
    ST.bytes = len;
    ST.cap = cap;
    return &ST;
}

void nk_log_test_cap(size_t c) { test_cap = c; }
bool nk_log_on(void) { return log_on; }

/* The OTA client also calls this before it requests the download room. */
void nk_log_release(void)
{
    if (B) nk_room_free(B);
    B = NULL;
    cap = len = 0;
    log_on = false;
    memset(&ST, 0, sizeof ST);
    ST.last_status = -1;
    W.init = p0 = false;
    memset(&P0, 0, sizeof P0);
    t_sample = t_data_due = 0;
}

void nk_log_init(void)
{
    nk_psram_boot();
    nk_log_release();
    cap = test_cap && test_cap < NK_LOG_CAP ? test_cap : NK_LOG_CAP;
    B = nk_room_alloc(cap);
    if (!B && cap > 64u * 1024u) {
        cap = 64u * 1024u;
        B = nk_room_alloc(cap);
    }
    if (!B) { cap = 0; hal_log("primus: no space for diagnostics"); return; }
    log_on = true;
    nk_log("local log: %lu bytes", (unsigned long)cap);
}

void nk_log_set_on(bool on)
{
    if (on && !log_on) nk_log_init();
    if (!on) nk_log_release();
    uint8_t v = log_on ? 1 : 0;
    if (!hal_store_save("dlogc", &v, 1)) hal_log("primus: diagnostic preference not saved");
}

void nk_log_load_on(void)
{
    /* The existing startup order captures early boot events before storage is
     * available. Drop those events and release their space unless opted in. */
    uint8_t v = 0;
    if (!hal_store_load("dlogc", &v, 1) || v != 1) nk_log_release();
}

void nk_log_tick(void)
{
    if (log_on && B) watch();
}
