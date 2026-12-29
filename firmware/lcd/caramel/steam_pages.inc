static lv_obj_t *pl_steam_zones[3];
static void pl_swipe_steam(lv_event_t *e){
    static int x,y;
    static bool tracking;
    lv_event_code_t c=lv_event_get_code(e);
    if(c!=LV_EVENT_PRESSED&&c!=LV_EVENT_PRESSING&&c!=LV_EVENT_RELEASED&&c!=LV_EVENT_PRESS_LOST)return;
    if(!lv_indev_active()||c==LV_EVENT_PRESS_LOST||hal_touch_count()>1){tracking=false;return;}
    lv_point_t p;lv_indev_get_point(lv_indev_active(),&p);
    if(c==LV_EVENT_PRESSED){x=p.x;y=p.y;tracking=true;}
    else if(c==LV_EVENT_RELEASED&&tracking){
        tracking=false;
        if(abs(p.x-x)>48&&2*abs(p.x-x)>3*abs(p.y-y))pl_steam_flip();
    }
}
static void pl_steam_swipes(lv_obj_t *f){
    for(int i=0;i<3;i++){
        lv_obj_t *z=pl_steam_zones[i]=dk_area(f,240,i==0?67:i==1?196:334,i==1?208:320,i==1?80:46,NULL,NULL);
        lv_obj_add_flag(z,LV_OBJ_FLAG_PRESS_LOCK);
        lv_obj_add_event_cb(z,pl_swipe_steam,LV_EVENT_ALL,NULL);
    }
}
