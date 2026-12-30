/* Both ends stay in one quadrant, so their bounding box also contains
 * the whole arc between them. Include rounded caps and antialiasing. */
static int pl_shot_arcs[3];
static int pl_shot_angle(float value, float limit)
{
    return lroundf(82*fminf(1,fmaxf(0,value/limit)));
}

static void pl_arc_change(int radius, int a, int b)
{
    if (a==b) return;
    int x0=240+((radius*lv_trigo_cos(a))>>LV_TRIGO_SHIFT);
    int x1=240+((radius*lv_trigo_cos(b))>>LV_TRIGO_SHIFT);
    int y0=240+((radius*lv_trigo_sin(a))>>LV_TRIGO_SHIFT);
    int y1=240+((radius*lv_trigo_sin(b))>>LV_TRIGO_SHIFT);
    dp_put(LV_MIN(x0,x1)-6, LV_MIN(y0,y1)-6, LV_MAX(x0,x1)+6, LV_MAX(y0,y1)+6);
}

/* Update the complete number row before any of its clips are painted.
 * Sweep angles use the rounded number shown on the LCD, as on a full draw. */
static void pl_shot_numbers(const ctrl_status_t *s, const mk_shot_t *h, float grams, bool all)
{
    const int k=h->n?h->n-1:0;
    const float p=bv.run?s->pressure:h->p[k]*.01f;
    const float f=bv.run?ctrl_flow_disp():h->f[k]*.01f;
    const float target=b_goal(h,bv.run);
    snprintf(bv.pv,sizeof bv.pv,"%.1f bar",(double)p);
    snprintf(bv.fv,sizeof bv.fv,"%.1f mL/s",(double)f);
    bool pressure=md_chg(&bd,8,md_hs(bv.pv),NULL);
    bool flow=md_chg(&bd,9,md_hs(bv.fv),NULL);
    bool weight=false;
    if (bv.ws) {
        snprintf(bv.wv,sizeof bv.wv,"%.1f g",(double)grams);
        weight=md_chg(&bd,10,md_hs(bv.wv),NULL)||bv.target!=target;
        bv.target=target;
    }
    int *arc=pl_shot_arcs;
    int old_p=arc[0], old_f=arc[1], old_w=arc[2];
    if (bv.run) {
        if (pressure||all) arc[0]=pl_shot_angle(strtof(bv.pv,NULL),12);
        if (flow||all) arc[1]=pl_shot_angle(strtof(bv.fv,NULL),9);
        if (bv.ws&&(weight||all)) {
            float g=strtof(bv.wv,NULL);
            arc[2]=pl_shot_angle(g,target>0?target:fmaxf(40,ceilf(g/40)*40));
        }
    }
    if (all) return;
    if (pressure||flow||weight) {
        int left=pressure?(bv.ws?62:120):flow?(bv.ws?180:239):298;
        int right=weight?424:flow?(bv.ws?300:360):(bv.ws?182:241);
        dp_put(left,298,right,weight?361:342);
    }
    if (bv.run) {
        pl_arc_change(228,94+old_p,94+arc[0]);
        pl_arc_change(218,94+old_f,94+arc[1]);
        if (bv.ws) pl_arc_change(228,86-old_w,86-arc[2]);
    }
}

/* The title is drawn from h->name. Only format the second line that
 * Caramel actually shows, never the retired combined title/temperature. */
static void pl_shot_subtitle(const ctrl_status_t *s, const mk_shot_t *h, bool run,
                             bool long_reason, char *line, size_t cap)
{
    line[0]=0;
    if (!run) {
        if (long_reason) snprintf(line,cap,"%s",tr(s->stop_reason));
        return;
    }
    float goal=b_goal(h,run);
    if (pl_smart_shot&&!s->paddle_mode) {
        if (pl_targets==PL_BOTH_GOALS) snprintf(line,cap,"%.0f초 · %g g",(double)g_prefs.sm_s,(double)goal);
        else if (pl_targets==PL_TIME_GOAL) snprintf(line,cap,"%.0f초 도달 시 정지",(double)g_prefs.sm_s);
        else if (pl_targets==PL_WEIGHT_GOAL) snprintf(line,cap,"%g g 예측 정지",(double)goal);
        else snprintf(line,cap,"직접 정지");
        return;
    }
    if (goal>0) snprintf(line,cap,"%gg",(double)goal);
    const profile_t *p=&g_profiles[g_prefs.profile];
    if (s->paddle_mode||p->type!=PROF_AUTO||p->nseg<=0||mk_prof_fixed(g_prefs.profile)) return;
    int st=ctrl_mk_step();
    if (st>=p->nseg) st=p->nseg-1;
    if (st<0) st=0;
    float left=ctrl_mk_step_left();
    size_t k=strlen(line);
    snprintf(line+k,cap-k,"%s%d/%d%s",k?" • ":"",st+1,p->nseg,left>=0?" ":"");
    if (left>=0) {
        k=strlen(line);
        snprintf(line+k,cap-k,tr("%d초"),(int)ceilf(left-.05f));
    }
}

static void update_brew(const ctrl_status_t *s)
{
    bool run=s->act==ACT_BREW;
    if (run) shot_from_ctrl(&b_live,s);
    if (dk_back_tick(&B_BACK)) return;
    vis(b_stop,run); vis(b_again,!run); vis(b_flush,!run);
    const mk_shot_t *h=b_shot(run);
    float w=0;
    bool ws=b_weight(h,run,&w);
    bool all=md_chg(&bd,0,md_hs(fmt("%d%d%d%d%d%p",run,h!=NULL,g_prefs.theme,g_prefs.lang,
                          ws,(const void *)(run?NULL:h)))^md_hs(h?h->name:""),NULL);
    if (all) { bd.set=1; if (run) dk_down=0; }
    bv.run=run; bv.ws=ws;
    const bool steam=ctrl_steam_running();
    int timer=ctrl_steam_display_s()+(steam?1000:0);
    bool clock_dirty=md_chg(&bd,12,(uint32_t)timer,NULL);
    uint32_t gauge=(run||steam)&&g_prefs.steam_on?
        1u+g_prefs.steam_power*100u+(uint32_t)pl_steam_arc(s):0;
    // The steam gauge is an overlay, outside the cached scene.
    if (md_chg(&bd,2,gauge,NULL)&&!all && dp_obj[cur])
        md_inv(dp_obj[cur],240,0,479,239);
    const char *status;
    bool long_reason=b_top_line(s,run,&status);
    if (md_chg(&bd,3,md_hs(status),NULL)&&!all) dp_put(45,10,435,96);
    char l2[sizeof bv.l2];
    pl_shot_subtitle(s,h,run,long_reason,l2,sizeof l2);
    bool change_top=!!bv.l2[0]!=!!l2[0];
    bool subtitle=strcmp(bv.l2,l2)!=0;
    if (subtitle) strcpy(bv.l2,l2);

    static uint32_t numbers_at;
    uint32_t now=hal_millis();
    if (!run||all||now-numbers_at>=200) {
        numbers_at=now;
        snprintf(bv.big,sizeof bv.big,"%.1f",run?s->hist_n/10.0:h?h->dur_s:0.0);
        clock_dirty|=md_chg(&bd,7,md_hs(bv.big),NULL);
        if (h) pl_shot_numbers(s,h,w,all);
    }
    if (clock_dirty&&!all) dp_put(86,99,391,146);
    bool flush=!run&&s->act==ACT_FLUSH;
    if (bv.fl!=flush) { bv.fl=flush; if (!all) dk_put(dk_id(DW_SHOT,true)); }

    // Match the full draw's 48-row bands. LVGL clips antialiased lines
    // differently at a moving left edge. Keep that edge just outside
    // the plot, only extending the right edge until the time scale changes.
    if (h) {
        float dur=h->dur_s,span=fmaxf(run?20:1,dur);
        int x=73+lroundf(334*dur/span);
        bool scale=md_chg(&bd,5,(uint32_t)lroundf(span*10),NULL);
        bool grow=md_chg(&bd,6,x,NULL);
        if (!all) {
            if (scale||change_top) dp_put(32,144,449,295);
            else {
                if (subtitle) dp_put(91,144,389,169);
                if (grow) dp_put(66,144,x+7,269);
            }
        }
    } else if (!all&&subtitle) dp_put(91,144,389,169);
    if (all) dp_all();
}
