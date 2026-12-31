/* Included after the native editors. Keep their range checks, storage and
 * ramp calculations. Reading /live must never enter a machine action handler. */
static const char *pl_screen_reason(void)
{
    if (confirm_wait || g_nk_safe) return "새 펌웨어 확정 전이거나 안전 모드입니다";
    if (dfu_open || cur == M_DFU || update_status()->st != UPD_IDLE) return "업데이트 중입니다";
    if (ctrl_machine_off_now()) return "기계가 꺼져 있습니다";
    if (ui_naoken_touch_ms && hal_millis() - ui_naoken_touch_ms < 3000u)
        return "기계 화면을 사용 중입니다 (3초)";
    if (ask_o) return "기계 화면에 확인 창이 열려 있습니다";
    return NULL;
}

/* A shot key is bound to the visible LCD mode. Never map a paddle
 * result, editor, settings screen or a confirmation to a profile start. */
static bool pl_control_page(void){
    return cur==M_HOME||cur==M_BREW||cur==M_SMART||cur==M_BREWING;
}
unsigned pl_start_op(void){
    if(cur==M_BREWING)return PL_OP_BREW;
    if(cur==M_SMART)return PL_OP_SMART;
    if(cur==M_BREW){
        if(ctrl_status()->paddle_mode)return 0;
        return ctrl_repeat_smart()?PL_OP_SMART:PL_OP_PROFILE;
    }
    return cur==M_HOME?PL_OP_PROFILE:0;
}
uint32_t pl_start_plan(void){
    unsigned op=pl_start_op();
    if(op==PL_OP_SMART){
        const float goals[]={pl_targets,g_prefs.sm_s,g_prefs.sm_g};
        return pl_revision(op,goals,sizeof goals);
    }
    if(op==PL_OP_BREW){
        int i=g_prefs.br_preset;
        return i>=0&&i<3?pl_revision(pl_brew_rev(i),&i,sizeof i):0;
    }
    return op;
}

const char *pl_start_reason(void)
{
    const char *reason = pl_screen_reason();
    if (reason) return reason;
    const ctrl_status_t *s = ctrl_status();
    int page = cur == M_CLOCK ? ck_from : cur;
    if (page == M_BREWING) {
        float w;
        if (bw_st == 1) return "이미 브루잉 중입니다";
        if (bw_st >= 2) return "LCD에서 브루잉 준비 화면으로 돌아가세요";
        if (s->state == MS_STANDBY) return "기계가 대기 중입니다. 기계 화면을 눌러 깨워 주세요";
        if (!mk_scale_weight(&w) && !mk_scale_time_only()) return "저울을 연결해 주세요";
        if (s->act != ACT_NONE) return "다른 동작 중입니다";
        if (s->state != MS_READY || !ctrl_paddle_at_zero()) return "예열 · 패들 원위치 확인";
        return NULL;
    }
    if (pl_start_op()==PL_OP_SMART) {
        float g;
        if (!pl_targets) return "시간과 무게 목표가 모두 꺼져 있어 LCD에서 직접 시작하세요";
        if (g_prefs.scale_off || !mk_scale_weight(&g) || !isfinite(g)) return "스마트 추출은 저울 연결이 필요합니다";
    } else if (page != M_HOME && pl_start_op()!=PL_OP_PROFILE)
        return "LCD에서 추출할 모드를 선택하세요";
    if (s->state == MS_STANDBY) return "기계가 대기 중입니다. 기계 화면을 눌러 깨워 주세요";
    if (s->act == ACT_BREW) return "이미 추출 중입니다";
    if (s->act != ACT_NONE) return "다른 동작 중입니다";
    if (!g_prefs.heat_on) return "가열 꺼짐";
    if (s->state != MS_READY)
        return s->state == MS_PREHEAT ? "예열이 끝나면 시작할 수 있습니다" : "패들·수위·연결 상태 확인";
    if (!ctrl_paddle_at_zero()) return "패들을 원위치로 복귀한 뒤 시작하세요";
    if (s->err) {
        const char *title = NULL, *extra = NULL;
        ctrl_error_text(s->err, &title, &extra);
        return title ? title : "오류가 있어 시작할 수 없습니다";
    }
    return s->link_ok ? NULL : "패들·수위·연결 상태 확인";
}

static void pl_local_activity(void)
{
    ctrl_user_activity();
    lv_display_trigger_activity(NULL);
}

static bool pl_action_writable(const char **why, bool tare)
{
    *why = pl_screen_reason();
    if (*why) return false;
    const ctrl_status_t *s = ctrl_status();
    if ((tare ? !pl_control_page() : cur != M_HOME) || ui_naoken_web_sleep() || hal_touch_count() ||
        (s->act != ACT_NONE && !(tare && (s->act==ACT_FLUSH || s->act==ACT_HOTWATER))) ||
        (!tare && ctrl_steam_running()) || ctrl_auto_zero_wait() || !s->link_ok || s->err ||
        s->state == MS_STANDBY || bw_st == 1) {
        *why = "머신 홈 화면과 대기 상태를 확인하세요.";
        return false;
    }
    return true;
}

static bool pl_writable(const char **why){return pl_action_writable(why,false);}

static bool pl_has_profile(int slot)
{
    if (slot < 0 || slot >= PROFILE_COUNT) return false;
    int count = mk_prof_count();
    for (int k = 0; k < count; k++) if (mk_prof_at(k) == slot) return true;
    return false;
}

uint32_t pl_brew_rev(int slot)
{
    return pl_revision(2166136261u, &BP.p[slot], sizeof BP.p[slot]);
}

/* Same clocks and cumulative dose as the native /brew, including pauses
 * between pours. Capture only the selected preset under the LCD lock. */
void pl_brew_snapshot(pl_brew_live_t *out)
{
    out->n=0;
    int slot=g_prefs.br_preset;
    if(slot<0||slot>=3||bp()->n<1||bp()->n>UI_BR_POURS)return;
    const ctrl_status_t *s=ctrl_status();
    bool run=bw_st==1;
    out->cur=slot;out->rev=pl_brew_rev(slot);
    out->st=bw_st;out->index=bw_i;
    out->pour=run&&s->act==ACT_BREW;
    out->elapsed=(run?hal_millis()-bw_t0:bw_st>=2?bw_t1-bw_t0:0)/1000.0f;
    out->grams=out->pour?s->weight:bw_done_g;
    snprintf(out->end,sizeof out->end,"%s",bw_end&&!run?tr(bw_end):"");
    out->n=bp()->n;
    for(int i=0;i<out->n;++i)out->left[i]=bw_left(i);
}

static bool pl_ready_to_select(const char **why)
{
    const ctrl_status_t *s = ctrl_status();
    if (!s->have_resp || (s->state != MS_PREHEAT && s->state != MS_READY) ||
        !ctrl_paddle_at_zero()) {
        *why = "홈 화면과 패들 위치를 확인한 후 3초간 기다려 주세요.";
        return false;
    }
    return true;
}

static void pl_choose_brew(int slot)
{
    if (g_prefs.br_preset != slot) {
        g_prefs.br_preset = (uint8_t)slot;
        prefs_save();
    }
}

/* Decimal values in a profile can differ by a few float ULPs after
 * rounding to the display precision. Reject a real adjustment on transfer. */
static float pl_snapped(float input, float rounded, bool *adjusted)
{
    if (fabsf(input - rounded) > 0.00002f) *adjusted = true;
    return rounded;
}

#define RM_NO(code, txt) do { *why = (txt); return (code); } while (0)
const char *pl_save_espresso(int i, pl_espresso_t *q, const char **why)
{
    if (!pl_writable(why)) return "busy";
    if (!q || !(q->has_pi || q->has_st || q->has_name)) RM_NO("bad", "변경할 값이 없습니다");
    if (q->select && !pl_ready_to_select(why)) return "locked";
    if (q->create) {
        /* mk_prof_new() takes the first unused slot. Do not allocate until all
         * fields have passed the LCD editor's validators. No reuse on retry. */
        int first = MK_BUILTIN;
        while (first < PROFILE_COUNT && mk_prof_used(first)) ++first;
        if (first >= PROFILE_COUNT) RM_NO("full", "프로필 저장 공간이 가득 찼습니다");
        if (i != first || mk_prof_fixed(i)) RM_NO("conflict", "빈자리가 변경되었습니다");
        const char *e = rm_name_bad(q->name, -1);
        if (e) RM_NO("name", e);
    } else if (!pl_has_profile(i)) RM_NO("noprof", "없는 프로필입니다");
    if (q->select && (!q->has_st || !q->has_name || !q->has_pi ||
                      q->st.pmax <= 0 || q->st.wmax <= 0))
        RM_NO("bad", "프로필 전체 설정을 확인하세요");
    bool adjusted = false;
    #define SNAP(x, lo, hi, step) pl_snapped((x), PL_ROUND(x, lo, hi, step), &adjusted)
#include "native/espresso_validate.inc"
    #undef PL_ROUND
    if (q->has_st && q->st.linear && !pl_linear_times(q->st.n, q->st.dur, q->st.ramp))
        RM_NO("range", "막대 시각과 추출 시간을 확인하세요");
    if (q->select || (q->has_st && q->st.linear)) {
        if (adjusted) RM_NO("range", "조절 범위 또는 단위를 확인하세요");
        for (int j = 0; j < q->st.n; ++j) {
            if (q->st.dur[j] < 1.0f) RM_NO("range", "단계 시간은 1초 이상이어야 합니다");
        }
    }
    if (q->create && mk_prof_new() != i) RM_NO("full", "프로필을 추가할 수 없습니다");
    if (q->has_st) mk_prof_set_steps(i, &q->st);
    if (q->has_pi) mk_prof_set_pi(i, &q->pi);
    if (q->has_name && !mk_prof_fixed(i) && strcmp(q->name, g_profiles[i].name))
        mk_prof_set_name(i, q->name);
    if (q->select) prof_choose(i);
    page_values(M_HOME);
    pl_local_activity();
    return NULL;
}

const char *pl_save_brewing(int k, const pl_brewing_t *q, const char **why)
{
    if (!pl_writable(why)) return "busy";
    if (k < 0 || k >= 3) RM_NO("bad", "없는 프리셋입니다");
    if (q && q->select && !pl_ready_to_select(why)) return "locked";
#include "native/brewing_validate.inc"
    if (q->select) {
        for (int j = 0; j < q->n; ++j) {
            if (q->g[j] != np.g[j] || q->s[j] != np.start_s[j] ||
                q->f[j] != np.flow[j] || q->ri[j] != np.ri[j] ||
                (j && q->s[j] <= q->s[j-1]))
                RM_NO("range", "주입 설정의 순서, 범위 또는 단위를 확인하세요");
        }
    }
    BP.p[k] = np;
    bp_save();
    if (q->select) pl_choose_brew(k);
    pl_local_activity();
    return NULL;
}
#undef RM_NO
