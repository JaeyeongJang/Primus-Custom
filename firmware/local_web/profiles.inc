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

const char *pl_start_reason(void)
{
    const char *reason = pl_screen_reason();
    if (reason) return reason;
    const ctrl_status_t *s = ctrl_status();
    int page = cur == M_CLOCK ? ck_from : cur;
    if (page == M_BREWING) {
        float w;
        if (bw_st == 1) return "이미 브루잉 중입니다";
        if (s->state == MS_STANDBY) return "기계가 대기 중입니다. 기계 화면을 눌러 깨워 주세요";
        if (!mk_scale_weight(&w) && !mk_scale_time_only()) return "저울을 연결해 주세요";
        if (s->act != ACT_NONE) return "다른 동작 중입니다";
        if (s->state != MS_READY || !ctrl_paddle_at_zero()) return "예열 · 패들 원위치 확인";
        return NULL;
    }
    if (page != M_HOME) return "기계 화면이 홈이 아닙니다";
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

static bool pl_writable(const char **why)
{
    *why = pl_screen_reason();
    if (*why) return false;
    const ctrl_status_t *s = ctrl_status();
    if (cur != M_HOME || ui_naoken_web_sleep() || hal_touch_count() ||
        s->act != ACT_NONE || ctrl_steam_running() || !s->link_ok || s->err ||
        s->state == MS_STANDBY || bw_st == 1) {
        *why = "머신 홈 화면과 대기 상태를 확인하세요.";
        return false;
    }
    return true;
}

static bool pl_has_profile(int slot)
{
    if (slot < 0 || slot >= PROFILE_COUNT) return false;
    int count = mk_prof_count();
    for (int k = 0; k < count; k++) if (mk_prof_at(k) == slot) return true;
    return false;
}

#define RM_NO(code, txt) do { *why = (txt); return (code); } while (0)
const char *pl_save_espresso(int i, pl_espresso_t *q, const char **why)
{
    if (!pl_writable(why)) return "busy";
    if (!pl_has_profile(i)) RM_NO("noprof", "없는 프로필입니다");
    if (!q || !(q->has_pi || q->has_st || q->has_name)) RM_NO("bad", "변경할 값이 없습니다");
#include "native/espresso_validate.inc"
    if (q->has_st) mk_prof_set_steps(i, &q->st);
    if (q->has_pi) mk_prof_set_pi(i, &q->pi);
    if (q->has_name && !mk_prof_fixed(i) && strcmp(q->name, g_profiles[i].name))
        mk_prof_set_name(i, q->name);
    page_values(M_HOME);
    pl_local_activity();
    return NULL;
}

const char *pl_save_brewing(int k, const pl_brewing_t *q, const char **why)
{
    if (!pl_writable(why)) return "busy";
    if (k < 0 || k >= 3) RM_NO("bad", "없는 프리셋입니다");
#include "native/brewing_validate.inc"
    BP.p[k] = np;
    bp_save();
    pl_local_activity();
    return NULL;
}
#undef RM_NO
