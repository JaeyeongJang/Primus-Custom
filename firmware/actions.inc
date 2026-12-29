/* Called under the LCD lock after the local PIN, origin and command checks.
 * Profile selection and tare never change screen mode. */
const char *pl_local_action(const char *cmd, int slot, const char **why)
{
    if (!pl_writable(why) || !pl_ready_to_select(why)) return "locked";
    /* This sets the same start preference as the LCD. The controller alone
     * can tare at pump start. No BLE command or shot is triggered here. */
    if (!strcmp(cmd,"atare") && (slot==0 || slot==1)) {
        if (g_prefs.tare_start != (slot!=0)) {
            g_prefs.tare_start = slot!=0;
            prefs_save();
            pl_local_activity();
        }
        return NULL;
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
    if (!strcmp(cmd,"pick") && pl_has_profile(slot)) {
        prof_choose(slot);
        page_values(M_HOME);
    } else if (!strcmp(cmd,"preset") && slot>=0 && slot<3) {
        pl_choose_brew(slot);
    } else return "bad";
    pl_local_activity();
    return NULL;
}
