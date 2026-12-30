/* Included by nk_mirror.c. One HTTP worker owns pjs through the response.
   Take bounded snapshots under the LCD lock and serialize after release. */
#include <math.h>
extern unsigned pl_smart_targets(void);
extern unsigned pl_history_state(void);
extern bool pl_history_index(uint32_t *,uint32_t *,bool);
extern uint32_t pl_history_identity(int,const mk_shot_t *,uint32_t,uint32_t *);
extern bool pl_history_weights(int, const mk_shot_t *, uint32_t, uint16_t *, pl_shot_result_t *);
extern int pl_history_read(int, mk_shot_t *, uint32_t *, bool);

// Generated from the ordered field list below when preparing both assets.
#define PL_INFO_TAG "__PL_INFO_TAG__"
#define PL_STATUS(X) \
 X(have_resp) X(duty_hw) X(duty_gp) X(duty_st) X(on_hw) X(on_gp) X(on_st) \
 X(fb_hw) X(fb_gp) X(fb_st) X(amps) X(heat_raw[0]) X(heat_raw[1]) X(heat_raw[2]) \
 X(heat_on_ms[0]) X(heat_on_ms[1]) X(heat_on_ms[2]) X(taring) X(p_adc) X(p_adc_avg) \
 X(flow) X(pump_out) X(boots) X(service_req) X(bloom) X(bloom_s) X(semi_phase) \
 X(last_ml) X(stat_cleans) X(stat_steam_cleans) X(stat_shots) X(stat_steams) \
 X(stat_water_ml) X(hw_ml) X(act_s) X(steam_left_s) X(clean_left_s) X(steam_a) \
 X(switchoff_left) X(diag_test) X(pad_adc) X(paddle) X(cal_kind) X(cal_forced) \
 X(cal_pad_min) X(cal_pad_max) X(cal_step) X(cal_adc_lo) X(cal_adc_hi) \
 X(cal_bar_lo) X(cal_bar_hi) X(cal_ok) X(cal_slope) X(cal_intercept) \
 X(err_unacked) X(mb_err) X(mb_ac) X(op_step) X(op_nsteps) X(op_step_s) \
 X(allow_heat) X(allow_hydraulics) X(life_on) X(life_phase) X(life_cycles) X(life_left_s)
#define PL_PREFS(X) \
 X(target_weight) X(steam_power) X(profile) X(flush_s) X(scale_model) X(tare_start) \
 X(clean_alarm_l) X(auto_off_min) X(steam_keep) X(brightness) X(hot_water_ml) \
 X(ws_predict) X(auto_off_heat) X(steam_fast) X(scale_reg) X(aoff_screen) \
 X(scale_off) X(br_preset) X(sm_g) X(sm_s) X(theme) X(water_l) X(lang) X(pump_react) X(wifi_on)
#define PL_FIELD(k) + 1
typedef struct {
    double data[0 PL_STATUS(PL_FIELD) PL_PREFS(PL_FIELD)];
    int battery, scale_link, viewers;
    char scale[24], registered[32];
    int model, permission;
    unsigned sm_goals,history_state;
    uint16_t settings[PL_SETTING_COUNT];
    uint32_t settings_rev;
    bool indexed, packed;
    uint32_t slots[MK_HIST_MAX],revisions[MK_HIST_MAX];
} pl_info_t;
#undef PL_FIELD
typedef struct {
    mk_shot_t shot;
    uint32_t seq,revision,session[3];
    int slot, from, result;
    bool weighted;
    pl_shot_result_t smart;
    uint16_t grams[MK_HIST_PTS];
} pl_entry_t;
_Static_assert(sizeof(pl_info_t) <= PJS_N && sizeof(pl_entry_t) <= PJS_N, "snapshot size");

static void pl_capture(const fw_mreq_t *rq, const ctrl_status_t *s, bool allowed)
{
    if (!pjs) pjs = (char *)hal_psram_alloc(PJS_N);
    if (!pjs) { Q.kind = R_404; return; }
    if (!strcmp(rq->path, "/info")) {
        pl_info_t *x = (pl_info_t *)pjs;
        x->packed = !strcmp(rq->query, "pack=" PL_INFO_TAG);
        x->settings_rev=pl_settings_read(x->settings);
        x->history_state=pl_history_state();
        int n = 0;
#define PL_S(k) x->data[n++] = s->k;
#define PL_P(k) x->data[n++] = g_prefs.k;
        PL_STATUS(PL_S)
        PL_PREFS(PL_P)
#undef PL_S
#undef PL_P
        x->indexed = pl_history_index(x->slots,x->revisions,s->act==ACT_NONE&&!ctrl_steam_running());
        x->permission = allowed;
        x->sm_goals = pl_smart_targets();
        x->model = mk_scale_registered() ? g_scale_rec.model : 0;
        snprintf(x->registered, sizeof x->registered, "%s", x->model ? g_scale_rec.name : "");
        x->viewers = nk_mirror_viewers();
        Q.kind = R_PL_INFO;
        return;
    }
    pl_entry_t *x = (pl_entry_t *)pjs;
    char id[6], from[6];
    qget(rq->query, "slot", id, sizeof id);
    qget(rq->query, "from", from, sizeof from);
    x->slot = *id ? atoi(id) : -1;
    x->from = *from ? atoi(from) : -1;
    bool idle = s->act == ACT_NONE && !ctrl_steam_running() &&
                (s->state == MS_READY || s->state == MS_STANDBY || s->state == MS_PREHEAT)
                && ui_naoken_web_screen() != 3;
    x->result = !idle && x->from>=0 ? -1 : pl_history_read(x->slot, &x->shot, &x->seq, idle);
    x->smart.id=0;
    x->session[0]=0;
    if(x->result==1)x->revision=pl_history_identity(x->slot,&x->shot,x->seq,x->from==0?x->session:NULL);
    x->weighted = x->result==1 && x->from>=0 &&
                  pl_history_weights(x->slot,&x->shot,x->seq,x->grams,&x->smart);
    if (x->smart.id && x->smart.state==PL_SETTLING) x->result=-2;
    Q.kind = R_PL_HISTORY;
}
