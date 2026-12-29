static void pl_details(void)
{
    if (cur==M_HOME && up_st==2 && up_n && pl_idle()) show(M_UPD);
}

static void pl_auto(uint32_t now)
{
    if (up_freed || cur!=M_HOME || ask_o || !g_prefs.wifi_on || !pl_idle() ||
        hal_touch_count() || (ui_naoken_touch_ms && now-ui_naoken_touch_ms<5000u) ||
        hal_wifi_status(NULL)!=2) return;
    if (up_st==2 && up_n==1 && pl_notified!=pl_release) {
        pl_notified=pl_release;
        ask("새 펌웨어",fmt("Primus Local %s\n업데이트 화면을 열까요?",UPL[0].ver),
            LV_SYMBOL_DOWNLOAD,pl_details);
        return;
    }
    if (up_st!=0 && up_st!=2 && up_st!=4) return;
    // First idle home after boot, then six-hourly. A failed check backs off 15 minutes.
    if (!pl_last_query ? now<20000u : now-pl_last_query<(up_st==4 ? 900000u : 21600000u)) return;
    up_load();
}
