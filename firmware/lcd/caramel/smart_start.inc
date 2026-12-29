static void pl_smart_start(void){
    if(cur!=M_SMART||ask_o||so_on||g_nk_safe||!pl_ready()||ctrl_key_masked())return;
    /* Latch the selection before the normal smart start and any automatic tare. */
    pl_smart_select(pl_targets);
    ev_sm_go(NULL);
}
static void pl_smart_go(lv_event_t *e){
    (void)e;
    if(cur!=M_SMART||ask_o||so_on||g_nk_safe)return;
    if(!pl_ready()||ctrl_key_masked()){
        ask("스마트 추출","예열 · 패들 원위치 확인",NULL,NULL);return;
    }
    float g;
    if(!mk_scale_weight(&g)){
        ask("스마트 추출","스마트 추출은 저울 연결 필요",NULL,NULL);return;
    }
    if(!pl_targets){
        ask("직접 정지","시간과 무게 목표가 꺼져 있습니다.\n직접 정지해야 합니다.",LV_SYMBOL_PLAY,pl_smart_start);
        return;
    }
    pl_smart_start();
}
