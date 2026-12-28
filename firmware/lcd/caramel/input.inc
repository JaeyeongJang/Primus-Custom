/* This separate screen cannot forward a confirmation to the brew start key. */
static void pick_open(lv_event_t *e){
    (void)e;if(cur!=M_BREWING||bw_st||ctrl_status()->act!=ACT_NONE)return;
    pl_pick=g_prefs.br_preset<3?g_prefs.br_preset:0;show(M_PLPICK);
}
static void pick_back(lv_event_t *e){(void)e;show(M_BREWING);}
static void pick_commit(lv_event_t *e){
    if(cur!=M_PLPICK||bw_st||ask_o||so_on||g_nk_safe||ctrl_status()->act!=ACT_NONE||hal_touch_count()>1)return;
    bw_pre_go(pl_pick-g_prefs.br_preset);pick_back(e);
}
static void pick_move(lv_event_t *e){
    lv_event_code_t code=lv_event_get_code(e);
    if(code!=LV_EVENT_PRESSED&&code!=LV_EVENT_PRESSING&&code!=LV_EVENT_PRESS_LOST&&code!=LV_EVENT_RELEASED)return;
    if(!lv_indev_active())return;
    static int x,y;static bool valid;
    lv_point_t p;lv_indev_get_point(lv_indev_active(),&p);
    if(code==LV_EVENT_PRESSED){x=p.x;y=p.y;valid=true;return;}
    if(code==LV_EVENT_PRESS_LOST||hal_touch_count()>1)valid=false;
    if(!valid||code!=LV_EVENT_RELEASED||cur!=M_PLPICK)return;
    valid=false;
    if(abs(p.y-y)>40&&abs(p.x-x)<abs(p.y-y))return;
    int d=abs(p.x-x)>40?(p.x<x?1:-1):x<105?-1:x>375?1:0;
    if(d){pl_pick=(pl_pick+3+d)%3;dp_all();}
    else if(abs(p.x-x)<10&&abs(p.y-y)<10)pick_commit(e);
}
static void pl_picker_build(void){
    lv_obj_t *f=dp_screen(M_PLPICK,pl_picker_page,NULL);
    lv_obj_t *z=dk_area(f,240,216,480,198,NULL,NULL);
    lv_obj_add_flag(z,LV_OBJ_FLAG_PRESS_LOCK);lv_obj_add_event_cb(z,pick_move,LV_EVENT_ALL,NULL);
    pl_move_pour(dk_wing(f,DW_COM,false,pick_back));
    pl_key(f,240,417,38,pick_commit);
}
static void pl_cups(lv_event_t *e){
    static int x,y,j,first,axis;
    lv_event_code_t code=lv_event_get_code(e);
    if(code!=LV_EVENT_PRESSED&&code!=LV_EVENT_PRESSING&&code!=LV_EVENT_RELEASED&&code!=LV_EVENT_PRESS_LOST)return;
    lv_indev_t *in=lv_indev_active();lv_point_t p;
    if(!in||code==LV_EVENT_PRESS_LOST||bw_st||cur!=M_BREWING||ask_o||so_on||hal_touch_count()>1){
        pl_drag_index=-1;axis=-1;return;
    }
    lv_indev_get_point(in,&p);
    if(code==LV_EVENT_PRESSED){
        x=p.x;y=p.y;first=bw_view();axis=0;
        j=floorf((x-240)/89.f+ww_n()/2.f);return;
    }
    if(axis<0||first!=bw_view())return;
    int dx=p.x-x,dy=y-p.y;
    bool inside=j>=0&&j<ww_n();
    if(!axis&&(abs(dx)>7||abs(dy)>7))axis=abs(dx)>abs(dy)?1:2;
    if(axis==2&&inside){
        int g=bw_g_step(bp()->g[first+j],lroundf(dy/12.f));
        if(pl_drag_index<0||g!=pl_drag_grams){
            pl_drag_grams=g;pl_drag_index=first+j;dp_put(55,90,425,362);
        }
    }
    if(code!=LV_EVENT_RELEASED)return;
    if(axis==2&&inside){
        int d=lroundf((pl_drag_grams-bp()->g[first+j])/5);
        pl_drag_index=-1;
        if(d){ww_step(j,d);ww_end(j);}
        page_values(cur);dp_all();
    }else if(axis==1&&abs(dx)>32)bw_shift(dx<0?1:-1);
    else if(!axis){if(inside)ww_tap(j);else bw_shift(j<0?-1:1);}
}
