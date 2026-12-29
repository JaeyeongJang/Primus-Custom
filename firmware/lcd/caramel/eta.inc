/* Display only. Track the two heat-up sessions independently, including
 * time spent on other screens. A negative value means not enough data. */
typedef struct {
    struct {uint32_t ms; float a,b;} points[46];
    unsigned first,n;
    float goal;
    int seconds;
} pl_warm_window;
static pl_warm_window pl_coffee_eta,pl_steam_eta;
static float pl_remaining(float gap,float rise,float elapsed){
    if(gap<=0)return 0;
    return rise>=.3f?gap*elapsed/rise:INFINITY;
}
static void pl_warm_sample(pl_warm_window *w,uint32_t now,bool active,float goal,
                           float a,float b,float goal_a,float goal_b){
    if(!active){w->n=0;w->seconds=0;return;}
    unsigned last=(w->first+w->n+45)%46;
    uint32_t delta=now-w->points[last].ms;
    if(!w->n||w->goal!=goal||delta>6000){
        w->goal=goal;w->first=w->n=0;w->seconds=-1;
    }else if(delta<1000)return;
    while(w->n&&now-w->points[w->first].ms>45000){
        w->first=(w->first+1)%46;w->n--;
    }
    unsigned next=(w->first+w->n++)%46;
    w->points[next].ms=now;w->points[next].a=a;w->points[next].b=b;
    float elapsed=(now-w->points[w->first].ms)*.001f;
    if(elapsed<8)return;
    float left=fmaxf(pl_remaining(goal_a-a,a-w->points[w->first].a,elapsed),
                     pl_remaining(goal_b-b,b-w->points[w->first].b,elapsed));
    w->seconds=left>3600?-1:left<=0?0:(int)ceilf(left);
}
static void pl_warm_tick(const ctrl_status_t *s){
    uint32_t now=hal_millis();
    float t=g_prefs.brew_temp;
    bool valid=s->have_resp&&s->link_ok&&!s->err&&g_prefs.heat_on&&
        (s->state==MS_PREHEAT||s->state==MS_READY)&&s->t_hw>=5&&s->t_hw<=139&&
        s->t_gp>=5&&s->t_gp<=104&&s->t_st>=5&&s->t_st<=212;
    bool brew=valid&&s->state==MS_PREHEAT&&s->act==ACT_NONE&&s->tgt_hw>0&&s->tgt_gp>0;
    pl_warm_sample(&pl_coffee_eta,now,brew,t,s->t_hw,s->t_gp,fminf(99,t+6),t);
    /* Initial steam threshold is 175 C. Avoid restarting on the normal
     * temperature dip while the controller retains readiness down to 150. */
    static bool warm;
    warm=s->have_resp&&s->link_ok&&s->t_st<=(float)212&&s->t_st>=(warm?150:175);
    bool steam=valid&&!warm&&g_prefs.steam_on&&g_prefs.steam_power>0&&
        s->tgt_st>=175&&!ctrl_steam_running();
    pl_warm_sample(&pl_steam_eta,now,steam,175,s->t_st,0,175,0);
}
