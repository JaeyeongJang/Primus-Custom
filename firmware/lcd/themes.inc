/* Per-screen choices are independent of the native palette and of machine prefs. */
enum { PL_SLIDER_X=72, PL_SLIDER_W=336, PL_SLIDER_Y=248 };
static uint8_t pl_home_layout;
static bool pl_layout_tab;
static int pl_theme_parent=M_PLSET;
static lv_obj_t *pl_colors[NK_THEMES],*pl_layouts[3];

static bool pl_limit_key(void){return N.set==set_maxp||N.set==set_maxf;}
static bool pl_slider_active(void){
    return pl_home_layout&&(N.set==set_brew_temp||N.set==set_steam||pl_limit_key()||N.set==set_tw);
}
// Reuse the 0.16 key so the user's previous choice survives the update.
static void pl_layout_load(void){
    uint8_t value=0;
    if(g_nk_safe||!hal_store_load("pl-steam-ui",&value,1)||value>1)value=0;
    pl_home_layout=value;
}
static void pl_layout_select(int value){
    if(value==pl_home_layout||g_nk_safe)return;
    uint8_t choice=value;
    if(!hal_store_save("pl-steam-ui",&choice,1)){
        ask("테마 설정","화면 설정을 저장하지 못했습니다",NULL,NULL);
        return;
    }
    pl_home_layout=choice;
    dp_all();
}

static void pl_theme_tabs(bool layout){
    pl_layout_tab=layout;
    for(int i=0;i<NK_THEMES;i++)vis(pl_colors[i],!layout);
    for(int i=0;i<3;i++)vis(pl_layouts[i],layout);
}
static void pl_theme_open(int parent){
    pl_theme_parent=parent;
    pl_theme_tabs(false);
    show(M_PLTHEME);
}
static void pl_theme_back(lv_event_t *e){(void)e;show(pl_theme_parent);}
static void pl_theme_tab_click(lv_event_t *e){
    pl_theme_tabs((intptr_t)lv_event_get_user_data(e)!=0);
    dp_all();
}
static void pl_theme_pick(lv_event_t *e){
    if(cur!=M_PLTHEME||rb_note||ask_o||so_on||g_nk_safe||hal_touch_count()>1)return;
    int i=(intptr_t)lv_event_get_user_data(e);
    if(pl_layout_tab){
        if(i==2)pl_sensor_open(e);
        else if(i==0||i==1)pl_layout_select(i);
    }else if(i>=0&&i<NK_THEMES){
        /* Inverse of nk_th(): existing devices store the legacy theme IDs. */
        static const uint8_t stored[NK_THEMES]={0,3,2,6,4,5,1,7};
        th_set(stored[i]);
    }
}
static void pl_theme_check(int x,int y){
    dot(x,y,10,GOLD);
    stroke(x-4,y,x-1,y+3,2,NIGHT);
    stroke(x-1,y+3,x+5,y-4,2,NIGHT);
}
static void pl_theme_colors(void){
    for(int i=0;i<NK_THEMES;i++){
        int x=157+166*(i%2),y=171+51*(i/2);
        bool chosen=i==nk_th();
        dl_box(x-79,y-22,158,44,22,pl_surface(0x302c29));
        if(chosen)dl_frame(x-79,y-22,158,44,22,GOLD,2);
        dot(x-55,y,13,dl_c(D_LINE));
        dot(x-55,y,12,NK_DIAL[i][D_FACE]);
        dot(x-52,y-3,5,NK_DIAL[i][D_AM]);
        neo(x-2,y,18,chosen?GOLD:INK,NK_TH_NAME[i]);
        if(chosen)pl_theme_check(x+56,y);
    }
}
static void pl_theme_layouts(void){
    neo(240,167,18,SAND,"온도 · 스팀 · 압력/유량 · 무게");
    for(int i=0;i<2;i++){
        int x=155+170*i;
        bool selected=i==pl_home_layout;
        uint32_t c=selected?GOLD:SAND;
        dl_box(x-80,189,160,94,20,pl_surface(0x302c29));
        if(selected){
            dl_frame(x-80,189,160,94,20,GOLD,2);
            pl_theme_check(x+58,208);
        }
        if(i){
            dl_box(x-42,218,84,6,3,dl_c(D_LINE));
            dl_box(x-42,218,54,6,3,c);
            dot(x+12,221,9,c);
        }else{
            for(int j=-1;j<=1;j+=2){
                int a=x+j*32;
                dot(a,221,11,c);
                stroke(a-4,221,a+4,221,2,NIGHT);
                if(j>0)stroke(a,217,a,225,2,NIGHT);
            }
            neo(x,221,18,c,"5");
        }
        neo(x,257,18,c,i?"B  슬라이더형":"A  버튼형");
    }
    dl_box(93,300,294,48,24,pl_surface(0x302c29));
    neo(184,324,18,INK,"홈 온도 표시");
    int count=!!(pl_sensors&1)+!!(pl_sensors&2)+!!(pl_sensors&4);
    neo(311,324,18,GOLD,fmt("%d개",count));
    pl_next(361,324,1);
}
static void pl_theme_page(void){
    dial_base();pl_heading("테마 설정");
    dl_box(97,91,286,48,24,pl_surface(0x34312f));
    dl_box(100+140*pl_layout_tab,94,140,42,21,GOLD);
    neo(170,115,18,pl_layout_tab?INK:NIGHT,"테마 색상");
    neo(310,115,18,pl_layout_tab?NIGHT:INK,"화면 구성");
    if(pl_layout_tab)pl_theme_layouts();else pl_theme_colors();
    pl_solo();
}
static void pl_build_themes(void){
    pl_layout_load();
    lv_obj_t *f=dp_screen(M_PLTHEME,pl_theme_page,NULL);
    for(int i=0;i<2;i++){
        dk_area(f,170+140*i,115,140,48,pl_theme_tab_click,(void*)(intptr_t)i);
        pl_layouts[i]=dk_area(f,155+170*i,236,160,94,pl_theme_pick,(void*)(intptr_t)i);
    }
    pl_layouts[2]=dk_area(f,240,324,294,48,pl_theme_pick,(void*)(intptr_t)2);
    for(int i=0;i<NK_THEMES;i++)
        pl_colors[i]=dk_area(f,157+166*(i%2),171+51*(i/2),158,44,pl_theme_pick,(void*)(intptr_t)i);
    pl_move_solo(dk_wing(f,DW_COM,false,pl_theme_back));
    pl_theme_tabs(pl_layout_tab);
}
