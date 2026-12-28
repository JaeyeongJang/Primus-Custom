/* All four arcs use the initial quadrant for the entire press. Only preview
 * fields change during movement. The native setters run once on release. */
enum { EDGE_TEMP, EDGE_WEIGHT, EDGE_STEAM, EDGE_LIMIT };
static struct {int kind,x,y;uint32_t start;bool active,moved,flow;} edge;
static bool edge_ready(void){
    const ctrl_status_t *s=ctrl_status();
    return cur==M_HOME && !ask_o && !so_on && !g_nk_safe &&
        s->link_ok && s->have_resp && !s->err && s->act==ACT_NONE &&
        (s->state==MS_PREHEAT||s->state==MS_READY) &&
        !ctrl_steam_running() && !ctrl_machine_off_now() && ctrl_paddle_at_zero() &&
        update_status()->st==UPD_IDLE && hal_touch_count()<=1 &&
        (edge.kind!=EDGE_WEIGHT||!g_prefs.scale_off) && edge.flow==h_flow();
}
static void edge_hit(lv_event_t *e){
    lv_hit_test_info_t *h=lv_event_get_hit_test_info(e);
    int x=h->point->x-240,y=h->point->y-240,r=x*x+y*y;
    h->res=r>=205*205 && r<=246*246 && abs(x)>=9 && abs(y)>=9;
}
static void edge_reset(void){
    edge.active=false;hp.rim=false;hp.cell=-1;
    if(cur==M_HOME)dp_all();
}
static void edge_event(lv_event_t *e){
    lv_event_code_t c=lv_event_get_code(e);
    if(c!=LV_EVENT_PRESSED&&c!=LV_EVENT_PRESSING&&c!=LV_EVENT_RELEASED&&c!=LV_EVENT_PRESS_LOST)return;
    lv_indev_t *in=lv_indev_active();
    if(!in||c==LV_EVENT_PRESS_LOST){if(edge.active)edge_reset();return;}
    lv_point_t p;lv_indev_get_point(in,&p);
    int x=p.x-240,y=p.y-240;
    if(c==LV_EVENT_PRESSED){
        edge.kind=y<0?(x<0?EDGE_TEMP:EDGE_STEAM):(x<0?EDGE_LIMIT:EDGE_WEIGHT);
        edge.x=x;edge.y=y;edge.moved=false;edge.flow=h_flow();
        edge.start=hal_millis();edge.active=edge_ready();return;
    }
    if(!edge.active)return;
    int u=edge.x<0?-x:x,v=edge.y<0?-y:y;
    if(!edge_ready()||u< -35||v< -35||x*x+y*y<164*164){edge_reset();return;}
    if(!edge.moved && abs(x-edge.x)+abs(y-edge.y)<10){
        if(edge.kind==EDGE_STEAM&&hal_millis()-edge.start>=PL_STEAM_HOLD_MS){
            edge.active=false;
            steam_toggle();
        }else if(c==LV_EVENT_RELEASED){
            edge.active=false;
            if(edge.kind==EDGE_STEAM)hw_tap(2);
            if(edge.kind==EDGE_WEIGHT)ev_tw_edit(e); // existing weight shortcut
        }
        return;
    }
    edge.moved=true;
    float degrees=atan2f(v,u)*57.29578f;
    float f=fminf(1,fmaxf(0,(degrees-4)/82));
    float old=edge.kind==EDGE_LIMIT?hp.mx:edge.kind==EDGE_TEMP?hp.temp:
              edge.kind==EDGE_STEAM?hp.steam:hp.tw;
    bool first=hp.cell<0&&!hp.rim;
    float next;
    if(edge.kind==EDGE_LIMIT){
        hp.rim=true;
        hp.mx=next=edge.flow?fmaxf(1,roundf(18*(1-f))/2):fmaxf(1,roundf(12*(1-f)));
    }else{
        hp.cell=edge.kind;
        if(edge.kind==EDGE_TEMP)hp.temp=next=70+roundf(28*f);
        else if(edge.kind==EDGE_STEAM)hp.steam=next=1+roundf(6*f);
        else hp.tw=next=roundf(2*HOME_TW_TOP*(1-f))/2;
    }
    if(c==LV_EVENT_RELEASED){
        if(edge.kind==EDGE_LIMIT){
            if(edge.flow)set_maxf(hp.mx);else set_maxp(hp.mx);
            prefs_save();
        }else hw_end(edge.kind);
        edge_reset();
    }else if(first||old!=next)dp_all();
}
static void edge_build(lv_obj_t *f){
    lv_obj_t *o=dk_area(f,240,240,480,480,NULL,NULL);
    lv_obj_add_flag(o,LV_OBJ_FLAG_ADV_HITTEST|LV_OBJ_FLAG_PRESS_LOCK);
    lv_obj_add_event_cb(o,edge_hit,LV_EVENT_HIT_TEST,NULL);
    lv_obj_add_event_cb(o,edge_event,LV_EVENT_ALL,NULL);
}
