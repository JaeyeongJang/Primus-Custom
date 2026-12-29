/* Reuse the boot loader's monotonic progress. No timers, decoded images or
   scene cache: the first frame precedes font unpacking and page creation. */
#define PL_BOOT_KEY "pl-boot-ui"
enum { PL_SIGNATURE, PL_ESPRESSO, PL_DIAL };
static uint8_t pl_boot_style;
static int pl_boot_pm;

static int pl_boot_level(int pm){
    if(pl_boot_style==PL_SIGNATURE)return pm*360/1000;
    return pm/10;
}
static void pl_boot_refresh(int pm){
    int before=pl_boot_level(pl_boot_pm),after=pl_boot_level(pm);
    pl_boot_pm=pm;
    if(before==after)return;
    if(pl_boot_style==PL_ESPRESSO){
        /* Only the moving top and the crema change. */
        lv_area_t liquid={150,285-LV_MAX(before,after),318,LV_MIN(284,295-LV_MIN(before,after))};
        lv_obj_invalidate_area(bt_gauge,&liquid);
        return;
    }
    bool dial=pl_boot_style==PL_DIAL;
    if(dial){
        lv_area_t digits={94,173,385,294};
        lv_obj_invalidate_area(bt_gauge,&digits);
    }
    /* A normal refresh moves at most 22 degrees. Include the old marker,
       the new one and the small arc between them, also across 12 o'clock. */
    float a=dial?before*2.72f-136:before,b=dial?after*2.72f-136:after;
    if(b<a||b-a>23){lv_obj_invalidate(bt_gauge);return;}
    int radius=dial?195:223,pad=dial?24:12;
    int x=dl_px(radius,a),y=dl_py(radius,a),u=dl_px(radius,b),v=dl_py(radius,b);
    lv_area_t segment={LV_MIN(x,u)-pad,LV_MIN(y,v)-pad,LV_MAX(x,u)+pad,LV_MAX(y,v)+pad};
    lv_obj_invalidate_area(bt_gauge,&segment);
}
static void pl_signature(int degrees){
    sweep(240,240,223,0,360,3,PL_EDGE);
    sweep(240,240,223,270,270+degrees,3,GOLD);
    dot(lroundf(dl_px(223,degrees)),lroundf(dl_py(223,degrees)),5,GOLD);
    if(md_vis(80,155,400,329)){
        neo(240,220,88,INK,"WPM");
        neo(240,297,29,GOLD,"P R I M U S");
    }
}
static int pl_cup_width(int dy){
    const int depth3=118*118*118;
    return 92-(66*dy*dy*dy+depth3/2)/depth3;
}
static void pl_espresso(int level){
    sweep(240,240,223,0,360,1,PL_EDGE);
    if(md_vis(180,60,280,164)){
        for(int i=-1;i<=1;i++){
            int x=241+32*i,y=66+20*abs(i),h=i?62:80;
            int px=x,py=y;
            for(int j=1;j<=16;j++){
                int u=x-lroundf(6*sinf(j*0.3926991f)),v=y+j*h/16;
                stroke(px,py,u,v,5,i?tint(NIGHT,GOLD,164):GOLD);
                px=u;py=v;
            }
        }
    }
    /* A curved cup with a flat bottom. Fill clipped RGB565 spans directly,
       keeping the crema inside the rim even at 100%. */
    dx_t d;
    if(level&&dx_open(&d,146,285-level,322,284)){
        uint16_t foam=lv_color_to_u16(lv_color_hex(GOLD));
        uint16_t coffee=lv_color_to_u16(lv_color_hex(tint(NIGHT,GOLD,142)));
        for(int y=d.c.y1;y<=d.c.y2;y++){
            int w=pl_cup_width(y-171)-10;
            int left=LV_MAX(234-w,d.c.x1),right=LV_MIN(234+w,d.c.x2);
            if(right<left)continue;
            uint16_t *p=dx_at(&d,left,y),color=y<295-level?foam:coffee;
            for(int x=left;x<=right;x++)*p++=color;
        }
    }
    if(!md_vis(106,165,376,390))return;
    if(md_vis(300,170,376,257)){
        sweep(337,209,29,238,439,6,INK);
        stroke(342,237,307,245,6,INK);
    }
    stroke(142,173,326,173,6,INK);
    for(int side=-1;side<=1;side+=2){
        int x=234+side*92,y=173;
        for(int j=1;j<=14;j++){
            int v=173+118*j/14,u=234+side*pl_cup_width(v-173);
            stroke(x,y,u,v,6,INK);x=u;y=v;
        }
    }
    stroke(208,291,260,291,6,INK);
    if(md_vis(107,285,365,391)){
        for(int j=-7;j<7;j++)
            stroke(234+18*j,305-j*j/3,252+18*j,305-(j+1)*(j+1)/3,5,INK);
        stroke(195,308,273,308,5,INK);
        neo(240,365,26,INK,"P R I M U S");
    }
}
static void pl_dial(int percent){
    sweep(240,240,223,0,360,1,PL_EDGE);
    sweep(240,240,184,134,406,2,PL_EDGE);
    if(md_vis(0,0,90,479)||md_vis(390,0,479,479)||md_vis(0,0,479,155)||md_vis(0,310,479,479)){
        for(int i=0;i<=80;i++){
            bool major=i%10==0;
            dl_ray(i*3.4f-136,major?191:200,210,percent&&i*100<=percent*80?GOLD:PL_EDGE,major?4:2);
        }
        float a=percent*2.72f-136;
        dot(lroundf(dl_px(184,a)),lroundf(dl_py(184,a)),6,CORAL);
    }
    neo(240,142,21,GOLD,"P R I M U S");
    char digits[4];snprintf(digits,sizeof digits,"%d",percent);
    int w=neo(218,231,75,INK,digits);
    neo(241+w/2,245,29,GOLD,"%");
    neo(240,304,19,SAND,"시스템 시작 중");
    stroke(163,374,193,374,2,PL_EDGE);
    stroke(287,374,317,374,2,PL_EDGE);
    neo(240,374,17,INK,"KD360X");
}
static void ev_bt_logo(lv_event_t *e){
    md_l=lv_event_get_layer(e);
    int level=pl_boot_level(pl_boot_pm);
    if(pl_boot_style==PL_DIAL)pl_dial(level);
    else if(pl_boot_style==PL_ESPRESSO)pl_espresso(level);
    else pl_signature(level);
}
static void build_boot(void){
    if(g_nk_safe||!hal_store_load(PL_BOOT_KEY,&pl_boot_style,1)||pl_boot_style>PL_DIAL)
        pl_boot_style=PL_SIGNATURE;
    pl_boot_pm=0;
    lv_obj_t *f=new_screen(M_BOOT);
    lv_obj_set_style_bg_color(f,lv_color_hex(NIGHT),0);
    bt_gauge=plain(f);
    lv_obj_set_size(bt_gauge,480,480);
    lv_obj_center(bt_gauge);
    lv_obj_remove_flag(bt_gauge,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_add_event_cb(bt_gauge,ev_bt_logo,LV_EVENT_DRAW_MAIN,NULL);
}
