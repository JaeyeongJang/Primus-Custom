static int idle_drag=-1;
static int idle_index(void){
    for(int i=0;i<6;i++)if(AO_MIN[i]==g_prefs.auto_off_min)return i;
    return -1;
}
static bool idle_can_preview(void){
    const ctrl_status_t *s=ctrl_status();
    return cur==M_AOFF&&g_prefs.auto_off_heat&&g_prefs.auto_off_min&&
        !ask_o&&!so_on&&!g_nk_safe&&s->link_ok&&!s->err&&s->act==ACT_NONE&&
        ctrl_paddle_at_zero()&&!ctrl_steam_running();
}
static void idle_page(void){
    neo(240,55,25,INK,"자동 꺼짐");
    int pos=idle_drag>=0?idle_drag:idle_index();
    int v=pos>=0?AO_MIN[pos]:g_prefs.auto_off_min;
    if(v)measure(240,108,40,152,fmt("%d",v),"분",INK,GOLD);
    else neo(240,108,26,SAND,"해제");
    for(int d=-1;d<=1;d+=2){
        int x=240+105*d;
        pl_disc(x,105,21,PL_CARD,PL_EDGE,1);
        symbol(d<0?&ci_smallminus:&ci_smallplus,x,105,(pos+d<0||pos+d>5)?SAND:INK);
    }
    int x=92+(296*pos+2)/5;
    stroke(92,154,388,154,8,PL_DIM);
    if(pos>0)stroke(92,154,x,154,8,GOLD);
    for(int i=0;i<6;i++){
        int at=92+(296*i+2)/5;
        dot(at,154,2,i<pos?NIGHT:SAND);
        neo(at,185,15,i==pos?GOLD:SAND,i?fmt("%d",AO_MIN[i]):"해제");
    }
    if(pos>=0){dot(x,154,17,NIGHT);dot(x,154,14,GOLD);dot(x,154,6,NIGHT);}
    bool heat=g_prefs.auto_off_heat;
    for(int i=0;i<2;i++){
        bool on=heat==!i;
        int cx=161+i*158,w=i?145:157;
        dl_box(cx-w/2,212,w,42,18,on?GOLD:PL_CARD);
        neo(cx,233,18,on?NIGHT:INK,i?"머신 끄기":"가열만 끄기");
    }
    if(heat){
        dl_box(90,263,300,41,18,PL_CARD);
        row_label(115,283,false,200,INK,"화면 끄기");
        pl_switch(341,283,g_prefs.aoff_screen);
        tile(240,331,226,37,18,PL_CARD,PL_EDGE);
        symbol(&ci_time,157,331,v?GOLD:SAND);
        neo(254,331,16,v?GOLD:SAND,!v?"시간을 먼저 선택":g_prefs.aoff_screen?"화면 끄기 체험":"대기 시계 체험");
    }
}
/* A child of the settings screen, never the actual sleep or power state. */
static lv_obj_t *idle_layer;
static uint32_t idle_since;
static void idle_end(void){idle_drag=-1;vis(idle_layer,false);}
static void idle_dismiss(lv_event_t *e){(void)e;idle_end();}
static void idle_draw(lv_event_t *e){
    md_l=lv_event_get_layer(e);
    dl_box(0,0,480,480,0,g_prefs.aoff_screen?0:NIGHT);
    if(!g_prefs.aoff_screen)milk_clock();
    else neo(240,381,16,0x978777,"화면 끄기 체험 · 터치하면 종료");
}
static void idle_preview(lv_event_t *e){
    (void)e;
    if(!idle_can_preview())return;
    idle_since=hal_millis();
    if(!g_prefs.aoff_screen)clock_values();
    vis(idle_layer,true);
}
static void idle_tick(void){
    if(!idle_layer||lv_obj_has_flag(idle_layer,LV_OBJ_FLAG_HIDDEN))return;
    if(!idle_can_preview()||hal_millis()-idle_since>=10000u){idle_end();return;}
    if(!g_prefs.aoff_screen)clock_values();
}
/* Commit once on release using the original six time choices. */
static void idle_adjust(lv_event_t *e){
    lv_event_code_t code=lv_event_get_code(e);
    if(cur!=M_AOFF||ask_o||so_on||hal_touch_count()>1||code==LV_EVENT_PRESS_LOST){
        if(idle_drag>=0){idle_drag=-1;if(cur==M_AOFF)dp_all();}
        return;
    }
    int dir=(intptr_t)lv_event_get_user_data(e);
    int i=idle_index()+dir;
    if(!dir){
        lv_indev_t *in=lv_indev_active();if(!in)return;
        lv_point_t p;lv_indev_get_point(in,&p);
        if(p.y<128||p.y>208){
            if(idle_drag>=0){idle_drag=-1;dp_all();}
            return;
        }
        i=lroundf((p.x-92)*5.f/296);
        if(i<0)i=0;
        if(i>5)i=5;
        if(code!=LV_EVENT_RELEASED){
            if(idle_drag!=i){idle_drag=i;dp_put(59,83,421,204);dp_put(124,311,356,350);}
            return;
        }
        idle_drag=-1;
    }
    if(i>=0&&i<6&&i!=idle_index())ao_min(i);
}
static void idle_controls(lv_obj_t *f){
    for(int i=0;i<2;i++){
        dk_area(f,135+210*i,105,50,46,idle_adjust,(void *)(intptr_t)(i?1:-1));
        dk_area(f,161+158*i,233,i?145:157,42,ev_ao_way,(void *)(intptr_t)(1+i));
    }
    lv_obj_t *bar=dk_area(f,240,166,354,72,NULL,NULL);
    lv_obj_add_flag(bar,LV_OBJ_FLAG_PRESS_LOCK);
    lv_obj_add_event_cb(bar,idle_adjust,LV_EVENT_PRESSED,NULL);
    lv_obj_add_event_cb(bar,idle_adjust,LV_EVENT_PRESSING,NULL);
    lv_obj_add_event_cb(bar,idle_adjust,LV_EVENT_PRESS_LOST,NULL);
    lv_obj_add_event_cb(bar,idle_adjust,LV_EVENT_RELEASED,NULL);
    dk_area(f,240,283,300,41,ev_ao_scr,NULL);
    dk_area(f,240,331,226,37,idle_preview,NULL);
    idle_layer=plain(f);lv_obj_set_size(idle_layer,480,480);lv_obj_center(idle_layer);
    lv_obj_add_flag(idle_layer,LV_OBJ_FLAG_CLICKABLE|LV_OBJ_FLAG_HIDDEN);
    lv_obj_add_event_cb(idle_layer,idle_draw,LV_EVENT_DRAW_MAIN,NULL);
    lv_obj_add_event_cb(idle_layer,idle_dismiss,LV_EVENT_CLICKED,NULL);
}
