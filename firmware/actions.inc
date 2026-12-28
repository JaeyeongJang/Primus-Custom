/* Called under the LCD lock after the local PIN, origin and command checks.
 * Only literal selection commands reach Naoken. Neither changes screen mode. */
const char *pl_local_action(const char *cmd, int slot, const char **why)
{
    const ctrl_status_t *s = ctrl_status();
    *why = NULL;
    if (cur != M_HOME || ask_o || ui_naoken_web_sleep() || ui_naoken_web_screen()!=1 ||
        s->act != ACT_NONE || !s->link_ok || !s->have_resp || s->err ||
        (s->state != MS_PREHEAT && s->state != MS_READY) ||
        ctrl_steam_running() || ctrl_machine_off_now() || !ctrl_paddle_at_zero() ||
        update_status()->st != UPD_IDLE || hal_touch_count() ||
        (ui_naoken_touch_ms && hal_millis()-ui_naoken_touch_ms < 3000u)) {
        *why = "홈 화면과 패들 위치를 확인한 후 3초간 기다려 주세요.";
        return "locked";
    }
    if (!strcmp(cmd,"tare") && slot==0) {
        static uint32_t last_tare;
        uint32_t now=hal_millis();
        if (last_tare && now-last_tare<3000u) {
            *why="영점 요청 후 3초간 기다려 주세요.";
            return "wait";
        }
        float g;
        if (g_prefs.scale_off || !mk_scale_weight(&g) || !isfinite(g) ||
            mk_scale_taring() || !mk_scale_tare()) {
            *why = "저울 연결과 실시간 무게 수신 상태를 확인하세요.";
            return "scale";
        }
        last_tare=now;
        return NULL; /* BLE request accepted. The next weight is read separately. */
    }
    if (!strcmp(cmd,"pick") && slot>=0 && slot<PROFILE_COUNT)
        return ui_naoken_remote(UI_RM_PROF,slot,false,why);
    if (!strcmp(cmd,"preset") && slot>=0 && slot<3)
        return ui_naoken_remote(UI_RM_BPRE,slot,false,why);
    return "bad";
}
