/* Only thumbnails are sampled. Full shot records and the controller's
   setpoints stay untouched. Do not recalculate curves in the 48-row passes. */
enum { CARD_POINTS=72 };
typedef struct {
    uint16_t t[CARD_POINTS],v[CARD_POINTS];
    int n;
    bool flow;
} card_curve_t;
static struct {
    int count,pos,tab,shift;
    char history[64];
    uint32_t source[3];
    card_curve_t line[3];
} cards;
#ifdef PL_CARAMEL_TEST
static unsigned card_samples;
#endif
static void card_snapshot(card_curve_t *out,int i,bool history,bool center){
    out->flow=false;out->n=0;
    if(history){
        const mk_shot_t *h=mk_hist_get(i);
        if(!h)return;
        if(center)snprintf(cards.history,sizeof cards.history,"%.1f초  ·  %.1f g",(double)h->dur_s,(double)h->final_g);
        if(h->n<2)return;
        out->n=h->n<CARD_POINTS?h->n:CARD_POINTS;
        for(int k=0;k<out->n;k++){
            int j=k*(h->n-1)/(out->n-1);
            out->t[k]=h->t[j];out->v[k]=h->p[j];
        }
        return;
    }
    const profile_t *p=&g_profiles[i];
    float duration=profile_duration(p);
    out->n=CARD_POINTS;
    for(int k=0;k<CARD_POINTS;k++){
        uint8_t kind=0;float value=0;
        profile_setpoint(p,duration*k/CARD_POINTS,&kind,&value);
        out->flow|=kind==SEG_FLOW;
        out->t[k]=k;out->v[k]=u100(value);
#ifdef PL_CARAMEL_TEST
        card_samples++;
#endif
    }
}
/* A web edit can replace the curve without changing the name. */
static uint32_t curve_key(const profile_t *p){
    const unsigned char *raw=(const unsigned char *)p;
    uint32_t k=2166136261u;
    for(size_t i=0;i<sizeof *p;i++)k=(k^raw[i])*16777619u;
    if(p->type==PROF_CURVE&&p->pts)
        for(int i=0;i<p->npts;i++)k=(k^p->pts[i])*16777619u;
    return k;
}
static void prof_values(void){
    __typeof__(pv) prev=pv;
    pv_make();
    if(cur!=M_PROF)return;
    bool partial=scene_ok(M_PROF)&&cards.tab==p_tab&&prev.empty==pv.empty;
    if(!partial)cards.shift=0;
    bool history=p_tab==TAB_HIST;
    int idx[PROFILE_COUNT];
    int count=history?mk_hist_count():prof_shown(idx),pos=history?p_hk:p_k;
    bool cache=partial&&!history&&count==cards.count;
    bool same=cache&&pos==cards.pos&&!memcmp(&prev,&pv,sizeof pv);
    uint32_t key[3]={0};
    if(!history&&count>0){
        for(int j=0;j<3;j++){
            key[j]=curve_key(&g_profiles[idx[(pos+j-1+count)%count]]);
            if(cards.source[j]!=key[j])same=false;
        }
    }
    if(same)return;
    /* One swipe shifts two previously sampled curves. Check both keys
       before reuse in case a web edit changed the profile in the meantime. */
    int fresh=-1;
    if(cache&&count>=3&&pos==(cards.pos+1)%count&&key[0]==cards.source[1]&&key[1]==cards.source[2]){
        memmove(cards.line,cards.line+1,2*sizeof *cards.line);
        fresh=2;
    }else if(cache&&count>=3&&cards.pos==(pos+1)%count&&key[1]==cards.source[0]&&key[2]==cards.source[1]){
        memmove(cards.line+1,cards.line,2*sizeof *cards.line);
        fresh=0;
    }
    memcpy(cards.source,key,sizeof key);
    cards.count=count;cards.pos=pos;cards.tab=p_tab;
    cards.history[0]=0;
    for(int j=-1;cards.count>0&&j<=1;j++){
        if((fresh>=0&&fresh!=j+1)||(j&&cards.count<2))continue;
        int k=(cards.pos+j+cards.count)%cards.count;
        card_snapshot(&cards.line[j+1],history?k:idx[k],history,!j);
    }
    /* Align to full-frame bands so line antialiasing is identical at seams. */
    if(partial)dp_put(0,2*SC_BAND,479,344);
    else dp_all();
}
