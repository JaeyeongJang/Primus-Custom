/* Write the copy, never call the controller outside the LCD lock. */
static void pl_write_drive(wb_t *b)
{
    const pl_drive_batch_t *d = &Q.drive;
    put(b, ",\"drive\":{\"id\":%lu,\"origin_ms\":%lu,\"from\":%lu,\"total\":%lu,\"brew\":%u,\"ok\":%u,\"running\":%u,\"rows\":[",
        (unsigned long)d->id, (unsigned long)d->origin_ms, (unsigned long)d->from, (unsigned long)d->total, d->brew, d->available, d->running);
    for (unsigned i=0; i<d->n; ++i) {
        const pl_drive_row_t *r = &d->rows[i];
        put(b,"%s[%lu,%u,%d,%d,%u,%u,%d,%u,%d,%d,%d,%d,%u,%u]",
            i ? "," : "", (unsigned long)r->ms, r->mode, r->bar, r->rate, r->pump,
            r->adc, r->raw_p, r->pulses, r->board_f, r->control_f, r->disp_p,
            r->disp_f, r->adc_stale, r->link);
    }
    put(b, "]");
    if (d->n || Q.tail) {
        put(b,",\"local\":\"%u.%u\"",PL_MAJOR,PL_MINOR);
        if (d->smart) put(b,",\"smart\":1,\"drop_ms\":%lu",(unsigned long)d->drop_ms);
        if (Q.have_profile) put(b,",\"profile\":{\"cur\":%u,\"rev\":\"%08lx\"}",
            Q.profile_slot,(unsigned long)Q.profile_rev);
    }
    if (!d->brew && d->total) {
        if (d->n) {
            put(b,",\"detail\":[");
            for (unsigned i=0;i<d->n;i++){
                const pl_drive_row_t *r=&d->rows[i];
                const int32_t detail[]={r->net10,r->age_ms,r->paddle10,r->pulse_age_ms,
                                        r->target10,r->phase,r->step,r->cap10};
                pl_row(b,i!=0,detail,sizeof detail/sizeof *detail);
            }
            put(b,"]");
        }
        const pl_finish_t *f=&d->finish;
        if (d->n || Q.tail) {
            put(b,",\"finish\":[%u,%d,%lu,%d,%d,%u,%d]",f->seconds,f->goal10,
                (unsigned long)f->stop_ms,f->stop10,f->comp100,f->state,f->settled10);
            if (f->state!=PL_NO_SCALE)
                put(b,",\"scale_diag\":[%u,%u,%d,%d,%d,%u,%u]",f->scale_issue,f->issue_ms,
                    f->stop_age_ms,f->last_age_ms,f->peak_age_ms,f->missed_reads,f->clock_ahead_ms);
            if (f->n && f->state!=1) {
                put(b,",\"tail\":[");
                for (int i=0;i<f->n;i++)
                    put(b,"%s[%u,%d]",i?",":"",f->ms[i],f->grams10[i]);
                put(b,"]");
            }
        }
    }
    put(b,"}");
}

static void pl_aux_field(wb_t *b,const char *name,const pl_aux_t *a)
{
    if(!a->op)return;
    put(b,",\"%s\":{\"kind\":\"%s\",\"id\":\"%08lx\",\"ms\":%lu,\"limit\":%lu,\"ml\":%u,\"target\":%u}",
        name,a->op==8?"purge":a->op==32?"flush":"hot",(unsigned long)a->id,
        (unsigned long)a->elapsed_ms,(unsigned long)a->limit_ms,a->ml,a->target_ml);
}
static void pl_write_aux(wb_t *b)
{
    pl_aux_field(b,"aux",&Q.aux);
    pl_aux_field(b,"water_aux",&Q.water_aux);
}
static void pl_write_wand(wb_t *b)
{
    put(b,",\"eta\":[%d,%d]",Q.brew_eta,Q.steam_eta);
    pl_write_aux(b);
    const pl_brew_live_t *p=&Q.brief;
    if(p->n){
        put(b,",\"brief\":{\"cur\":%d,\"rev\":\"%08lx\",\"st\":%d,\"i\":%d,\"el\":%.1f,\"got\":%.1f,\"pour\":%d,\"end\":",
            p->cur,(unsigned long)p->rev,p->st,p->index,(double)p->elapsed,(double)p->grams,p->pour);
        put_js(b,p->end);
        put(b,",\"left\":[");
        for(int i=0;i<p->n;++i)put(b,"%s%.0f",i?",":"",(double)p->left[i]);
        put(b,"]}");
    }
    const pl_wand_batch_t *w=&Q.wand;
    put(b,",\"board_ms\":%lu,\"pump_cmd\":%u",(unsigned long)Q.board_ms,Q.pump_cmd);
    put(b,",\"ops\":%u,\"ticket\":\"%08lx\",\"purge_ds\":%u",Q.ops,(unsigned long)Q.ticket,Q.purge_ds);
    if(Q.start_op==PL_OP_SMART||Q.start_op==PL_OP_BREW)
        put(b,",\"start_op\":\"%s\",\"plan\":%lu",Q.start_op==PL_OP_SMART?"smart":"brew",(unsigned long)Q.plan);
    if(Q.pairing){
        put(b,",\"client\":%u",Q.device_code);
        if(Q.request_code)put(b,",\"pair\":%u",Q.request_code);
        if(Q.paused)put(b,",\"paused\":1");
    }
    put(b,",\"wand\":{\"boot\":%lu,\"from\":%lu,\"total\":%lu,\"ok\":%u,\"rows\":[",
        (unsigned long)w->boot,(unsigned long)w->from,(unsigned long)w->total,w->ok);
    for(unsigned i=0;i<w->n;i++){
        const pl_wand_row_t *r=&w->rows[i];
        put(b,"%s[%lu,%lu,%lu,%d,%d,%d,%u,%u,%lu]",i?",":"",
            (unsigned long)r->session,(unsigned long)r->start,(unsigned long)r->ms,
            r->temp,r->target,r->duty10,r->power,r->state+(r->purge?8:0),(unsigned long)r->drive);
    }
    put(b,"]}");
}
