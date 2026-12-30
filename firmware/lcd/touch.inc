/* All coordinates in panel pixels. Motor/heat decisions stay with Naoken. */
static void pl_hit(lv_event_t *e){
    lv_hit_test_info_t *h=lv_event_get_hit_test_info(e);
    lv_area_t a;lv_obj_get_coords(lv_event_get_target(e),&a);
    int x=h->point->x-(a.x1+a.x2+1)/2,y=h->point->y-(a.y1+a.y2+1)/2;
    int r=(a.x2-a.x1+1)/2;
    h->res=x*x+y*y<=r*r;
}
static lv_obj_t *pl_key(lv_obj_t *f,int x,int y,int r,lv_event_cb_t cb){
    lv_obj_t *o=dk_area(f,x,y,2*r,2*r,cb,NULL);
    lv_obj_add_flag(o,LV_OBJ_FLAG_ADV_HITTEST);
    lv_obj_add_event_cb(o,pl_hit,LV_EVENT_HIT_TEST,NULL);
    return o;
}
static void pl_return(lv_event_t *e){(void)e;show(M_HOME);}
static void pl_home_update(const ctrl_status_t *s){
    if(cur!=M_HOME)return;
    if(h_msg_until&&(int32_t)(hal_millis()-h_msg_until)>0){h_msg_until=0;h_msg_txt[0]=0;}
    uint32_t col;int font;
    const char *line=home_line(s,&col,&font),*state=home_state_txt(s);
    snprintf(hv.l1,sizeof hv.l1,"%s",tr(state?state:state_ko(s)));
    hv.pf=!line;
    snprintf(hv.l2,sizeof hv.l2,"%s",line?tr(line):g_profiles[g_prefs.profile].name);
    hv.can=home_can_start(s);hv.act=s->act;
    nk_pi_t pi;mk_prof_get_pi(g_prefs.profile,&pi);
    uint32_t mode=md_hs(fmt("%u,%u,%u,%u,%u,%u,%u,%d,%d,%d,%d,%d,%d",
        (unsigned)hv.act,(unsigned)hv.can,(unsigned)pi.end,(unsigned)pl_direction,
        (unsigned)h_flow(),(unsigned)g_prefs.heat_on,(unsigned)g_prefs.steam_on,
        (int)lroundf(o1_max()*10),(int)g_prefs.brew_temp,
        g_prefs.steam_power,(int)(mk_dose()*2),pl_sensors,g_prefs.scale_off));
    mode^=md_hs(hv.l1)^md_hs(hv.l2);
    bool all=md_chg(&hd,0,mode,NULL);
    if(md_chg(&hd,4,pl_steam_arc(s),NULL)&&!all)dp_put(245,0,479,236);
    if(md_chg(&hd,5,pl_boiler_arc(s),NULL)&&!all)dp_put(0,0,234,234);
    uint32_t temperatures=0;
    for(int i=0;i<3;i++)if(pl_sensors&(1<<i))temperatures=temperatures*211+md_hs(pl_reading(s,i));
    float w=0;
    uint32_t weight=mk_scale_weight(&w)&&isfinite(w)?md_hs(fmt("%.1f",(double)w)):0;
    if(md_chg(&hd,1,temperatures,NULL)&&!all)dp_put(65,124,415,192);
    if(md_chg(&hd,2,weight,NULL)&&!all)dp_put(169,246,311,299);
    if(md_chg(&hd,3,(uint32_t)lroundf(o1_paddle()*25),NULL)&&!all)dp_put(0,236,244,479);
    if(all)dp_all();
}
static void pl_show_pi(void){
    pi_from=cur;pi_mode=0;pi_dirty=false;mk_prof_get_pi(g_prefs.profile,&pi_w);
    if(pi_w.end)pi_last=pi_w.end;
    show(M_PREINF);
}
static void pl_toggle_pi(void){
    static uint8_t saved[PROFILE_COUNT];
    unsigned id=g_prefs.profile;
    if(id>=PROFILE_COUNT)return;
    nk_pi_t pi;mk_prof_get_pi(id,&pi);
    if(pi.end){saved[id]=pi.end;pi.end=0;}
    else pi.end=saved[id]?saved[id]:1;
    mk_prof_set_pi(id,&pi);
    home_msg(pi.end?"프리인퓨전 켜짐":"프리인퓨전 꺼짐");
}
enum {PL_STEAM_HOLD_MS=1000,PL_HOME_HOLD_MS=500};
#include "rim.inc"
enum {PL_TEMP,PL_STEAM,PL_NAME,PL_MODE,PL_TARGET,PL_BPRE,PL_BRIM};
static struct {uint32_t start;int x,y,kind,delta,page;bool moved,held,alive;} pl_g;
static int pl_cell(int kind){
    return kind==PL_TEMP?EDGE_TEMP:kind==PL_STEAM?EDGE_STEAM:
           kind==PL_MODE?EDGE_LIMIT:kind==PL_TARGET?EDGE_WEIGHT:-1;
}
static void pl_value_gesture(int kind,int dx,int dy,unsigned elapsed,bool released){
    int cell=pl_cell(kind);
    if(pl_g.held)return;
    if(!pl_g.moved&&elapsed>=(kind==PL_STEAM?PL_STEAM_HOLD_MS:PL_HOME_HOLD_MS)){
        pl_g.held=true;
        if(kind==PL_TEMP)heat_toggle();
        else if(kind==PL_STEAM)steam_toggle();
        else if(kind==PL_MODE&&pl_home_ready())mode_toggle();
        else if(kind==PL_TARGET&&pl_home_ready()&&!g_prefs.scale_off)tw_toggle();
        return;
    }
    if(pl_g.moved&&abs(dy)>=abs(dx)&&pl_home_ready()&&
       (kind!=PL_TARGET||!g_prefs.scale_off)){
        int step=kind==PL_TEMP?12:kind==PL_STEAM?18:kind==PL_TARGET?4:h_flow()?5:12;
        int delta=-dy/step;
        if(delta!=pl_g.delta){
            if(cell==EDGE_LIMIT){
                int scale=h_flow()?10:1;
                hp.mx=fminf(h_range(),fmaxf(1,(lroundf(o1_max()*scale)+delta)/(float)scale));
                hp.rim=true;
            }else{
                hp.cell=cell;
                if(cell==EDGE_WEIGHT)hp.tw=fminf(HOME_TW_TOP,fmaxf(0,mk_dose()+0.5f*delta));
                else if(cell==EDGE_TEMP)hp.temp=fminf(98,fmaxf(70,g_prefs.brew_temp+delta));
                else hp.steam=fminf(7,fmaxf(1,g_prefs.steam_power+delta));
            }
            pl_g.delta=delta;
            pl_preview_dirty(cell);
        }
    }
    if(!released)return;
    if(hp.cell==cell||(cell==EDGE_LIMIT&&hp.rim)){
        if(pl_home_ready()&&(cell!=EDGE_WEIGHT||!g_prefs.scale_off)){
            if(cell==EDGE_LIMIT)pl_limit_save();else hw_end(cell);
        }
        hp.cell=-1;hp.rim=false;pl_preview_dirty(cell);
    }else if(!pl_g.moved){
        if(kind==PL_MODE)ev_h_mode(NULL);
        else if(kind==PL_STEAM&&(ctrl_steam_running()||ctrl_dismiss_steam()))dp_all();
        else hw_tap(cell);
    }
}
static void pl_gesture(lv_event_t *e){
    lv_event_code_t code=lv_event_get_code(e);
    if(code!=LV_EVENT_PRESSED&&code!=LV_EVENT_PRESSING&&code!=LV_EVENT_RELEASED&&code!=LV_EVENT_PRESS_LOST)return;
    lv_indev_t *dev=lv_indev_active();if(!dev)return;
    lv_point_t p;lv_indev_get_point(dev,&p);
    lv_event_code_t c=lv_event_get_code(e);int k=(int)(intptr_t)lv_event_get_user_data(e);
    if(c==LV_EVENT_PRESSED){
        memset(&pl_g,0,sizeof pl_g);pl_g.x=p.x;pl_g.y=p.y;pl_g.start=hal_millis();
        pl_g.kind=k;pl_g.page=cur;pl_g.alive=true;return;
    }
    if(!pl_g.alive||k!=pl_g.kind)return;
    if(c==LV_EVENT_PRESS_LOST||pl_g.page!=cur||ask_o||so_on||hal_touch_count()>1||
       (pl_cell(k)>=0&&ctrl_status()->act!=ACT_NONE)||
       (cur==M_BREWING&&bw_st!=0)){
        pl_g.alive=false;hp.cell=-1;hp.rim=false;pl_direction=0;
        if(pl_cell(k)>=0)pl_preview_dirty(pl_cell(k));
        return;
    }
    int dx=p.x-pl_g.x,dy=p.y-pl_g.y;
    unsigned elapsed=hal_millis()-pl_g.start;
    if(pl_cell(k)>=0){
        if(abs(dx)>=6||abs(dy)>=6)pl_g.moved=true;
        bool released=c==LV_EVENT_RELEASED;
        if(released)pl_g.alive=false;
        pl_value_gesture(k,dx,dy,elapsed,released);
        return;
    }
    if(abs(dx)>10||abs(dy)>10)pl_g.moved=true;
    if(c==LV_EVENT_PRESSING&&!pl_g.held){
        if(k==PL_NAME&&elapsed>=420){
            int d=abs(dx)<42&&abs(dy)<42?0:abs(dx)>abs(dy)?(dx<0?1:2):(dy<0?0:3);
            if(d!=pl_direction){pl_direction=d;pl_home_update(ctrl_status());}
        }
    }
    if(c!=LV_EVENT_RELEASED)return;
    pl_g.alive=false;
    if(pl_g.held)return;
    if(k==PL_BPRE){
        if(abs(dx)>40)bw_pre_go(dx<0?1:-1);
        else if(!pl_g.moved)bw_pre_go(1);
        return;
    }
    if(k==PL_BRIM){
        float a=atan2f(p.x-240,240-p.y)*57.29578f;
        if(pl_g.x<240){
            if(a<=-12&&a>=-87&&pl_g.moved&&abs(dx)+abs(dy)>=15)bw_tmp(fminf(98,fmaxf(70,roundf(70+(a+86)/2.5f))));
            else if(!pl_g.moved)ev_bw_temp(NULL);
        }else if(a>=10&&a<=87){
            int dest=a<36?0:a<60?1:2;
            if(g_prefs.br_preset<=2)bw_pre_go(dest-g_prefs.br_preset);
            else bw_pre_go(dest+1);
        }
        page_values(cur);return;
    }
    if(k==PL_NAME){
        int d=pl_direction;pl_direction=0;
        if(!pl_g.moved&&elapsed<420&&hv.pf){ev_h_prof(NULL);return;}
        if(!hv.pf||ctrl_status()->act!=ACT_NONE||ctrl_steam_running())return;
        if(d==1)pl_toggle_pi();
        if(d==2)show(M_SMART);
        if(d==3)home_edge_open();
        if(cur==M_HOME)pl_home_update(ctrl_status());
        return;
    }
}
static lv_obj_t *pl_zone(lv_obj_t *f,int x,int y,int w,int h,int k){
    lv_obj_t *o=dk_area(f,x,y,w,h,NULL,NULL);
    lv_obj_add_flag(o,LV_OBJ_FLAG_PRESS_LOCK);
    lv_obj_add_event_cb(o,pl_gesture,LV_EVENT_ALL,(void*)(intptr_t)k);
    return o;
}
static void pl_sensor_hit(lv_event_t *e){
    lv_hit_test_info_t *h=lv_event_get_hit_test_info(e);
    int n=pl_sensor_count(),dx=abs(h->point->x-240);
    h->res=dx<50||(n>1&&h->point->y>=143&&dx<(n==3?140:108));
}
static int pl_sensor_parent=M_HOME;
static void pl_sensor_open(lv_event_t *e){
    (void)e;pl_sensor_parent=cur==M_PLTHEME?M_PLTHEME:M_HOME;show(M_PLTEMP);
}
static void pl_sensor_back(lv_event_t *e){(void)e;show(pl_sensor_parent);}
static void pl_build_home(void){
    lv_obj_t *f=dp_screen(M_HOME,milk_home,NULL);
    lv_obj_add_flag(f,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_add_event_cb(f,ev_h_face,LV_EVENT_CLICKED,NULL);
    hp.cell=-1;hp.rim=false;
    pl_key(f,240,76,32,ev_h_set);
    pl_zone(f,122,112,134,81,PL_TEMP);
    pl_zone(f,357,112,128,81,PL_STEAM);
    lv_obj_t *sensors=dk_area(f,240,159,280,62,pl_sensor_open,NULL);
    lv_obj_add_flag(sensors,LV_OBJ_FLAG_ADV_HITTEST);
    lv_obj_add_event_cb(sensors,pl_sensor_hit,LV_EVENT_HIT_TEST,NULL);
    pl_zone(f,240,216,338,49,PL_NAME);
    pl_zone(f,99,283,142,74,PL_MODE);
    lv_obj_t *o=dk_area(f,240,272,108,48,NULL,NULL);
    lv_obj_add_event_cb(o,ev_h_tare,LV_EVENT_SHORT_CLICKED,NULL);
    lv_obj_add_event_cb(o,ev_h_set_hold,LV_EVENT_LONG_PRESSED,NULL);
    pl_zone(f,377,280,122,78,PL_TARGET);
    edge_build(f);
    dk_flush_ev(pl_key(f,PL_LEFT,PL_ROW,33,NULL),ACT_HOTWATER);
    pl_key(f,PL_MID,PL_ACTION,PL_RADIUS,ev_h_play);
    dk_flush_ev(pl_key(f,PL_RIGHT,PL_ROW,33,NULL),ACT_FLUSH);
}
static void pl_temp_page(void){
    dial_base();pl_heading("온도 상세");
    const unsigned tint[]={GOLD,PL_MINT,CORAL};
    for(int i=0;i<3;i++){
        int x=118+i*122,y=235+i*45;
        thermo(x,104);
        dl_text(x,135,0,SAND,&nkt20,pl_sensor_names[i]);
        neo(x,169,29,tint[i],pl_reading(ctrl_status(),i));
        neo(x+41,174,15,tint[i],"°C");
        if(i<2)dl_box(x+60,111,1,68,0,0x554b42);
        dl_box(99,y-20,282,41,21,pl_surface(0x342f2c));
        dl_text(137,y,1,INK,&nkt20,pl_sensor_names[i]);
        pl_toggle_at(342,y,pl_sensors&(1<<i),tint[i]);
    }
    dl_box(70,188,340,1,0,0x544a41);
    dl_text(240,202,0,SAND,&nkt20,"메인 화면 표시");
    pl_solo();
}
static void pl_sensor(lv_event_t *e){
    int bit=1<<(intptr_t)lv_event_get_user_data(e);
    if(pl_sensors==bit){ask("온도","하나 이상 선택하세요",NULL,NULL);return;}
    if(g_nk_safe)return;
    uint8_t next=pl_sensors^bit;
    if(!hal_store_save("pl-temp",&next,1)){
        ask("온도","화면 설정을 저장하지 못했습니다",NULL,NULL);return;
    }
    pl_sensors=next;
    dp_all();
}
unsigned pl_smart_targets(void){return 3;} /* Original skin always uses both. */
static void pl_smart_go(lv_event_t *e){
    if(!pl_ready()||ctrl_key_masked()){ask("스마트 추출","예열 · 패들 원위치 확인",NULL,NULL);return;}
    ev_sm_go(e);
}
static void pl_build_aux(void){
    if(!hal_store_load("pl-temp",&pl_sensors,1)||pl_sensors<1||pl_sensors>7)pl_sensors=1;
    lv_obj_t *f=dp_screen(M_PLTEMP,pl_temp_page,NULL);
    for(int i=0;i<3;i++)dk_area(f,240,235+45*i,282,42,pl_sensor,(void*)(intptr_t)i);
    pl_move_solo(dk_wing(f,DW_COM,false,pl_sensor_back));
    f=dp_screen(M_SMART,milk_smart,NULL);
    for(int i=0;i<2;i++)dk_area(f,155+170*i,130,153,98,ev_sm,(void*)(intptr_t)i);
    dk_area(f,240,322,105,39,ev_h_tare,NULL);
    dk_wing(f,DW_COM,false,pl_return);pl_key(f,PL_MID,PL_ACTION,PL_RADIUS,pl_smart_go);
    dk_flush_ev(pl_key(f,PL_RIGHT,PL_ROW,33,NULL),ACT_FLUSH);
}
static void pl_aux_update(void){
    static uint32_t last;
    const ctrl_status_t *s=ctrl_status();
    float g=0;bool scale=mk_scale_weight(&g);
    uint32_t h=md_hs(fmt("%d/%d/%d/%d/%.1f/%.1f/%.1f/%.0f/%.0f/%.0f",cur,s->act,pl_ready(),scale,
        (double)g,(double)g_prefs.sm_g,(double)g_prefs.sm_s,(double)s->t_hw,(double)s->t_gp,(double)s->t_st));
    if(last!=h){last=h;dp_all();}
}
static void pl_build_clock(void){
    lv_obj_t *f=dp_screen(M_CLOCK,milk_clock,NULL);
    lv_obj_add_flag(f,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_add_event_cb(f,ev_clock_touch,LV_EVENT_PRESSED,NULL);
}
static void pl_fav(void){ev_pm_fav(NULL);}
static void pl_edit(void){ev_pm_edit(NULL);}
static void pl_new(void){ev_pm_new(NULL);}
static void pl_delete(void){ev_pm_del(NULL);}
static void pl_prof_pi(void){
    int i=p_cur();if(i<0)return;
    if(i!=g_prefs.profile)prof_choose(i);
    pl_show_pi();
}
static void pl_manage(lv_event_t *e){
    static const menu_item_t list[]={
        {"즐겨찾기",pl_fav},{"편집",pl_edit},{"프리인퓨전",pl_prof_pi},{"새 프로필",pl_new},{"삭제",pl_delete}
    };
    pn_swiped=false;
    if(p_tab==TAB_HIST){ev_p_menu(e);return;}
    if(p_cur()<0){pl_new();return;}
    menu("프로필 관리",list,5);
}
static void pl_build_prof(void){
    lv_obj_t *f=dp_screen(M_PROF,milk_profile,NULL);
    for(int i=0;i<3;i++)dk_area(f,148+i*91,70,90,54,ev_p_tab,(void*)(intptr_t)i);
    dk_area(f,240,125,336,50,pl_manage,NULL);
    lv_obj_t *z=dk_area(f,240,230,370,151,NULL,NULL);
    lv_obj_add_event_cb(z,ev_p_swipe,LV_EVENT_PRESSED,NULL);
    lv_obj_add_event_cb(z,ev_p_swipe,LV_EVENT_PRESSING,NULL);
    dk_area(f,29,225,52,86,ev_p_step,(void*)(intptr_t)-1);
    dk_area(f,451,225,52,86,ev_pv_next,NULL);
    dk_wing(f,DW_COM,false,ev_p_back);
    pl_key(f,PL_MID,PL_ACTION,PL_RADIUS,ev_p_play);
    dk_flush_ev(pl_key(f,PL_RIGHT,PL_ROW,33,NULL),ACT_FLUSH);
}
static void pl_bw_back(lv_event_t *e){(void)e;if(!bw_st)bw_leave();}
static void pl_glass(lv_event_t *e){
    (void)e;
    lv_indev_t *in=lv_indev_active();if(!in||bw_st)return;
    lv_point_t p;lv_indev_get_point(in,&p);
    int n=ww_n(),x=p.x-240+40*n;
    if(x>=0&&x<80*n)ww_tap(x/80);
}
static void pl_bw_overlay(void){if(wv.st&&wn.ned>=0)dl_ray(wn.ned,219,235,GOLD,3);}
static void pl_rim_hit(lv_event_t *e){
    lv_hit_test_info_t *h=lv_event_get_hit_test_info(e);
    int x=h->point->x-240,y=240-h->point->y;
    float a=atan2f(x,y)*57.29578f;
    h->res=x*x+y*y>=205*205&&fabsf(a)>=12&&fabsf(a)<=87;
}
static void pl_build_brew(void){
    lv_obj_t *f=dp_screen(M_BREWING,milk_brewing,pl_bw_overlay);
    bw_rdn=0;
    lv_obj_t *o=bw_rd[bw_rdn++]=pl_zone(f,240,120,480,240,PL_BRIM);
    lv_obj_add_flag(o,LV_OBJ_FLAG_ADV_HITTEST);
    lv_obj_add_event_cb(o,pl_rim_hit,LV_EVENT_HIT_TEST,NULL);
    bw_rd[bw_rdn++]=hot_at(f,113,134,110,61,ev_bw_temp);
    bw_rd[bw_rdn++]=pl_zone(f,366,123,110,49,PL_BPRE);
    bw_rd[bw_rdn++]=dk_area(f,366,169,100,41,ev_bw_edit,NULL);
    o=bw_rd[bw_rdn++]=dk_area(f,240,171,126,46,NULL,NULL);
    lv_obj_add_event_cb(o,ev_bw_scale,LV_EVENT_LONG_PRESSED,NULL);
    lv_obj_add_event_cb(o,ev_bw_tare,LV_EVENT_SHORT_CLICKED,NULL);
    bw_rd[bw_rdn++]=dk_area(f,240,241,320,78,pl_glass,NULL);
    for(int i=-1;i<=1;i+=2)bw_rd[bw_rdn++]=dk_area(f,240+i*193,241,60,75,ev_bw_shift,(void*)(intptr_t)i);
    o=bw_rd[bw_rdn++]=dk_area(f,240,TL_Y-4,380,56,NULL,NULL);
    lv_obj_add_event_cb(o,ev_bw_tlsw,LV_EVENT_PRESSED,NULL);
    lv_obj_add_event_cb(o,ev_bw_tlsw,LV_EVENT_PRESSING,NULL);
    pl_move_pour(bw_rd[bw_rdn++]=dk_wing(f,DW_COM,false,pl_bw_back));
    bw_rd[bw_rdn++]=pl_key(f,PL_MID,PL_POUR_ACTION,PL_RADIUS,ev_bw_mid);
    dk_flush_ev(bw_rd[bw_rdn++]=pl_key(f,PL_RIGHT,PL_POUR_ROW,33,NULL),ACT_FLUSH);
    /* Preserve the native stop hold on the same center as the start key. */
    bw_o_cells=dk_area(f,240,216,320,88,ev_bw_cells,NULL);
    pl_back=dk_back(f,DW_COM,&BW_BACK);pl_move_pour(pl_back);
    pl_mid=dk_area(f,PL_MID,PL_POUR_ACTION,84,84,ev_bw_mid,NULL);
    lv_obj_add_event_cb(pl_mid,ev_bw_hold,LV_EVENT_ALL,NULL);
}

/* Exclude credentials, pairing, schedules, calibration, live heater state,
 * maintenance counters and selected slots. No raw prefs_t crosses the wire. */
uint32_t pl_settings_read(uint16_t *values){
#ifdef PL_BOOT_KEY
    const prefs_t *p=&g_prefs;
    uint16_t fields[]={
        p->theme,pl_boot_style,pl_sensors,p->brightness,pl_targets,
        lroundf(p->sm_s),lroundf(p->sm_g*2),ctrl_purge_ds(),p->tare_start,
        p->flush_s,p->hot_water_ml,p->clean_alarm_l,p->auto_off_min,
        p->auto_off_heat,p->aoff_screen,p->ws_predict,p->pump_react,
        p->steam_power,p->ctrl_mode,lroundf(p->max_pres),lroundf(p->max_flow*10),
        lroundf(prefs_esp_target()),lroundf(p->target_weight*2)
    };
    _Static_assert(sizeof fields==PL_SETTING_COUNT*sizeof *values,"settings layout");
    memcpy(values,fields,sizeof fields);
    return pl_revision(2166136261u,fields,sizeof fields);
#else
    return 0;
#endif
}
bool pl_settings_apply(const uint16_t *v,uint32_t expected){
#ifdef PL_BOOT_KEY
    const char *why=NULL;
    uint16_t old[PL_SETTING_COUNT];
    if(!expected||pl_settings_read(old)!=expected||!pl_writable(&why)||
       !pl_ready_to_select(&why)||g_prefs.heat_on||g_prefs.steam_on||rb_note)return false;
    const uint16_t lo[]={0,0,1,10,0,15,20,5,0,1,0,10,0,0,0,0,0,1,0,1,10,70,0};
    const uint16_t hi[]={7,2,7,100,3,60,160,30,1,20,300,150,120,1,1,1,2,7,1,12,90,98,200};
    for(int i=0;i<PL_SETTING_COUNT;i++)if(v[i]<lo[i]||v[i]>hi[i])return false;
    if(v[3]%5||v[10]%10||
       !(v[11]==10||v[11]==25||v[11]==50||v[11]==75||v[11]==100||v[11]==150)||
       !(v[12]==0||v[12]==10||v[12]==20||v[12]==30||v[12]==60||v[12]==120))return false;
    prefs_t previous=g_prefs;
    uint8_t boot=v[1],sensors=v[2],goals=pl_goal_record(v[4]);
    if((old[1]!=boot&&!hal_store_save(PL_BOOT_KEY,&boot,1))||
       (old[2]!=sensors&&!hal_store_save("pl-temp",&sensors,1))||
       (old[4]!=v[4]&&!hal_store_save("pl-smart",&goals,1))||
       !ctrl_purge_save(v[7]))goto rollback;
    prefs_t *p=&g_prefs;
    p->theme=v[0];p->brightness=v[3];p->sm_s=v[5];p->sm_g=v[6]*.5f;
    p->tare_start=v[8];p->flush_s=v[9];p->hot_water_ml=v[10];p->clean_alarm_l=v[11];
    p->auto_off_min=v[12];p->auto_off_heat=v[13];p->aoff_screen=v[14];
    p->ws_predict=v[15];p->pump_react=v[16];p->steam_power=v[17];p->ctrl_mode=v[18];
    p->max_pres=v[19];p->max_flow=v[20]*.1f;p->brew_temp=v[21];p->target_weight=v[22]*.5f;
    if(p->target_weight>0)p->tw_last=p->target_weight;
    prefs_save();prefs_flush();
    prefs_t check;
    if(!hal_store_load("prefs",&check,sizeof check)||memcmp(&check,p,sizeof check)){
        g_prefs=previous;prefs_save();prefs_flush();goto rollback;
    }
    pl_sensors=sensors;pl_boot_style=boot;pl_targets=v[4];pl_weight_paused=false;
    hal_backlight(p->brightness);
    if(old[0]!=v[0])rebuild_noted("화면 테마 적용 중…");
    else dp_all();
    return true;
rollback:
    if(old[1]!=boot)hal_store_save(PL_BOOT_KEY,&pl_boot_style,1);
    if(old[2]!=sensors)hal_store_save("pl-temp",&pl_sensors,1);
    goals=pl_goal_record(pl_targets);
    if(old[4]!=v[4])hal_store_save("pl-smart",&goals,1);
    ctrl_purge_save(old[7]);
#endif
    return false;
}

void pl_heat_times(int *brew,int *steam){
#ifdef PL_BOOT_KEY
    *brew=pl_coffee_eta.seconds;
    *steam=pl_steam_eta.seconds;
#else
    *brew=*steam=0;
#endif
}
