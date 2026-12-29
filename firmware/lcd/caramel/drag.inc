/* Translate the cached cards during a drag. Apply the selection once, on
 * release. The animation changes the paint offset only, never the selection. */
static void pl_manage(lv_event_t *e);
static void pl_card_offset(void *owner,int32_t dx){
    (void)owner;
    if(cur!=M_PROF||ask_o||so_on){cards.shift=0;return;}
    if(cards.shift==dx)return;
    cards.shift=dx;
    dp_put(0,2*SC_BAND,479,344);
}
static void pl_snap_card(int step){
    if(step){
        cards.shift+=276*step;
        p_step(step);
    }
    if(!cards.shift)return;
    lv_anim_t a;lv_anim_init(&a);
    lv_anim_set_var(&a,&cards);lv_anim_set_exec_cb(&a,pl_card_offset);
    lv_anim_set_values(&a,cards.shift,0);lv_anim_set_duration(&a,195);
    lv_anim_set_path_cb(&a,lv_anim_path_ease_out);lv_anim_start(&a);
}
static void ev_p_swipe(lv_event_t *e){
    static int x,y,base;
    static bool held;
    lv_event_code_t code=lv_event_get_code(e);
    if(code!=LV_EVENT_PRESSED&&code!=LV_EVENT_PRESSING&&code!=LV_EVENT_RELEASED&&code!=LV_EVENT_PRESS_LOST)return;
    if(cur!=M_PROF||!lv_indev_active()||hal_touch_count()>1||ask_o||so_on||code==LV_EVENT_PRESS_LOST){
        held=false;pl_card_offset(NULL,0);return;
    }
    lv_point_t p;lv_indev_get_point(lv_indev_active(),&p);
    if(code==LV_EVENT_PRESSED){
        lv_anim_delete(&cards,pl_card_offset);
        base=cards.shift;x=p.x;y=p.y;held=true;pn_swiped=false;return;
    }
    if(!held)return;
    int dx=p.x-x,dy=p.y-y;
    if(!pn_swiped&&dy<=-60&&-dy>2*abs(dx)&&p_tab!=TAB_HIST){
        held=false;pl_card_offset(NULL,0);po_open();return;
    }
    if(cards.count>1&&(pn_swiped||(abs(dx)>5&&abs(dx)>abs(dy)))){
        pn_swiped=true;
        int v=base+dx;
        pl_card_offset(NULL,v>276?276:v< -276?-276:v);
    }
    if(code!=LV_EVENT_RELEASED)return;
    held=false;
    if(pn_swiped||base)pl_snap_card(cards.shift>44?-1:cards.shift< -44?1:0);
    else if(abs(dx)<10&&abs(dy)<10){
        if(x>=110&&x<=370&&y<174)pl_manage(e);
        else if(cards.count>1&&(x<106||x>374))p_step(x<106?-1:1);
    }
}
