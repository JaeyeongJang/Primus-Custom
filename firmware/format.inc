extern int pl_wifi_rssi(void);
static void pl_format(wb_t *b)
{
    if (Q.kind == R_PL_INFO) {
        pl_info_t *x = (pl_info_t *)pjs;
        x->battery = -1; x->scale[0] = 0;
        x->scale_link = hal_scale_link(x->scale, sizeof x->scale, &x->battery);
        x->scale[sizeof x->scale - 1] = 0;

        put(b, "{\"viewers\":%d,\"battery\":%d,\"scale_link\":%d,\"scale_kind\":",
            x->viewers, x->battery, x->scale_link);
        put_js(b, x->scale);
        int err = 0, stage = hal_scale_stage(&err);
        put(b, ",\"scale_stage\":%d,\"scale_error\":%d,\"model\":%d,\"registered\":", stage, err, x->model);
        put_js(b, x->registered);
        hal_scale_sample_t sample;
        if (hal_scale_sample(&sample)) {
            put(b, ",\"age_ms\":%lu,\"frames\":%lu,\"links\":%lu,\"tare_pending\":%d,\"tare_ms\":%lu",
                (unsigned long)(uint32_t)(hal_millis()-sample.t), (unsigned long)sample.seq,
                (unsigned long)sample.link, sample.tare_pending, (unsigned long)sample.tare_t);
            if (sample.tare_t && !sample.tare_pending && (int32_t)(sample.t-sample.tare_t)>0 && isfinite(sample.g))
                put(b, ",\"tare_g\":%.1f", (double)sample.g);
        }
        size_t hf=0, hm=0, hl=0, pf=0, pl=0;
        hal_heap_internal(&hf, &hm, &hl);
        hal_psram_size(&pf, &pl);
        put(b, ",\"heap\":%u,\"heapMin\":%u,\"heapBlock\":%u,\"psram\":%u,\"psramBlock\":%u",
            (unsigned)hf,(unsigned)hm,(unsigned)hl,(unsigned)pf,(unsigned)pl);
        int dbm=pl_wifi_rssi();
        put(b, ",\"wifi_dbm\":%d,\"signal_ms\":%lu", dbm, (unsigned long)hal_millis());
        put(b, ",\"edit\":%d,\"sm_goals\":%u,\"recipe_api\":1", x->permission, x->sm_goals);
        put(b,",\"mass_pending\":%u,\"mass_retry\":%u",x->history_state&255,x->history_state>>8);
        put(b,",\"local_version\":\"%s\"",PL_RELEASE);
        if(x->settings_rev){
            put(b,",\"settings_rev\":%lu,\"settings_v1\":[",(unsigned long)x->settings_rev);
            for(int i=0;i<PL_SETTING_COUNT;i++)put(b,"%s%u",i?",":"",x->settings[i]);
            put(b,"]");
        }
        if (x->indexed) {
            put(b, ",\"slots\":[");
            for (int i = 0; i < MK_HIST_MAX; i++)
                put(b, "%s%lu", i ? "," : "", (unsigned long)x->slots[i]);
            put(b, "]");
        }
        int n = 0;
#define PL_NUM(k) do { double v = x->data[n++]; \
    if (isfinite(v)) put(b, ",\"" #k "\":%.7g", v); else put(b, ",\"" #k "\":null"); } while (0);
        PL_STATUS(PL_NUM)
        PL_PREFS(PL_NUM)
#undef PL_NUM
        put(b, "}");
        return;
    }
    const pl_entry_t *x = (const pl_entry_t *)pjs;
    const mk_shot_t *h = &x->shot;
    if (x->result == -2) { put(b, "{\"err\":\"settling\"}"); return; }
    if (x->result < 0) { put(b, "{\"err\":\"busy\"}"); return; }
    if (!x->result) { put(b, "{\"empty\":true}"); return; }
    if (h->n > MK_HIST_PTS || !isfinite(h->dur_s) || !isfinite(h->final_g) ||
        !isfinite(h->target_g) || !memchr(h->name, 0, sizeof h->name)) {
        put(b, "{\"err\":\"invalid\"}"); return;
    }
    put(b, "{\"slot\":%d,\"seq\":%lu,\"n\":%d,\"name\":", x->slot, (unsigned long)x->seq, h->n);
    put_js(b, h->name);
    put(b, ",\"kind\":%u,\"duration\":%.2f,\"final\":%.2f,\"target\":%.2f", h->kind,
        (double)h->dur_s, (double)h->final_g, (double)h->target_g);
    put(b, ",\"drop_ms\":%u,\"r1\":%u,\"r2\":%u,\"r9\":%u,\"pc\":[%u,%u,%u,%u],\"delay\":%u,\"qd\":%u",
        h->sm_fd_ms, h->sm_r1, h->sm_r2, h->sm_r9, h->sm_pc[0], h->sm_pc[1], h->sm_pc[2],
        h->sm_pc[3], h->sm_dly, h->sm_qd);
    if (x->from==0 && x->smart.id) {
        const pl_shot_result_t *s=&x->smart;
        put(b,",\"smart_result\":{\"local\":\"%u.%u\",\"drop_ms\":%lu,\"finish\":[%u,%d,%lu,%d,%d,%u,%d],\"end\":",
            s->major,s->minor,(unsigned long)s->drop_ms,s->seconds,s->goal10,
            (unsigned long)s->stop_ms,s->stop10,s->comp100,s->state,s->settled10);
        put_js(b,s->reason);
        put(b,"}");
    }
    if (x->from >= 0) {
        put(b, ",\"from\":%d,\"points\":[", x->from);
        for (int j = x->from; j < h->n && j < x->from + 160; j++)
            put(b, "%s[%u,%u,%u,%u,%u]", j == x->from ? "" : ",", h->t[j], h->p[j],
                h->f[j], h->sp[j], h->spk[j]);
        put(b, "]");
        if (x->weighted) {
            put(b, ",\"w\":[");
            for (int j=x->from;j<h->n && j<x->from+160;j++) {
                if (j!=x->from) put(b,",");
                if (x->grams[j]==UINT16_MAX) put(b,"null");
                else put(b,"%u",(unsigned)x->grams[j]);
            }
            put(b,"]");
        }
    }
    put(b, "}");
}
