enum { PL_COLORS, PL_LAYOUT, PL_STARTUP };
static lv_obj_t *pl_startups[3];
static void pl_theme_tabs(int tab){
    pl_layout_tab=tab;
    for(int i=0;i<NK_THEMES;i++)vis(pl_colors[i],tab==PL_COLORS);
    for(int i=0;i<3;i++){
        vis(pl_layouts[i],tab==PL_LAYOUT);
        vis(pl_startups[i],tab==PL_STARTUP);
    }
}
static void pl_theme_open(int parent){
    pl_theme_parent=parent;
    pl_theme_tabs(PL_COLORS);
    show(M_PLTHEME);
}
static void pl_theme_back(lv_event_t *e){(void)e;show(pl_theme_parent);}
static void pl_theme_tab_click(lv_event_t *e){
    pl_theme_tabs((intptr_t)lv_event_get_user_data(e));
    dp_all();
}
static void pl_theme_pick(lv_event_t *e){
    if(cur!=M_PLTHEME||rb_note||ask_o||so_on||g_nk_safe||hal_touch_count()>1)return;
    int i=(intptr_t)lv_event_get_user_data(e);
    if(pl_layout_tab==PL_STARTUP&&i>=0&&i<3){
        if(i==pl_boot_style)return;
        uint8_t choice=i;
        if(!hal_store_save(PL_BOOT_KEY,&choice,1)){
            ask("커스터마이즈","화면 설정을 저장하지 못했습니다",NULL,NULL);
            return;
        }
        pl_boot_style=choice;
        dp_all();
    }else if(pl_layout_tab==PL_COLORS&&i>=0&&i<NK_THEMES){
        /* Inverse of nk_th(): existing devices store the legacy theme IDs. */
        static const uint8_t stored[NK_THEMES]={0,3,2,6,4,5,1,7};
        th_set(stored[i]);
    }
}
static void pl_theme_colors(void){
    for(int i=0;i<NK_THEMES;i++){
        int x=111+86*(i%4),y=194+88*(i/4);
        bool chosen=i==nk_th();
        tile(x,y,80,80,17,PL_CARD,chosen?GOLD:PL_EDGE);
        dot(x,y-12,20,pl_bases[i]);dot(x,y-12,14,pl_accents[i]);
        const char *names[]={"모노","포레스트","와인","크림","네이비","라일락","캐러멜","올리브"};
        neo(x,y+20,16,chosen?GOLD:INK,names[i]);
        if(chosen)symbol(&ci_check,x,y-12,pl_bases[i]);
    }
}
static void pl_theme_layouts(void){
    neo(240,164,17,SAND,"홈에 표시할 온도");
    for(int i=0;i<3;i++)sensor_row(i,212+i*45,true);
}
static void pl_theme_startups(void){
    const char *names[]={"A 시그니처","B 에스프레소","C 다이얼"};
    for(int i=0;i<3;i++){
        int x=118+122*i;
        bool selected=pl_boot_style==i;
        tile(x,225,112,144,19,selected?tint(PL_CARD,GOLD,25):PL_CARD,selected?GOLD:PL_EDGE);
        dot(x,209,44,NIGHT);
        if(i==0){
            sweep(x,209,39,270,528,2,GOLD);
            neo(x,204,19,INK,"WPM");
            stroke(x-16,220,x+16,220,2,GOLD);
        }else if(i==1){
            sweep(x+18,211,8,270,450,2,INK);
            sweep(x,205,18,0,180,3,INK);
            stroke(x-18,205,x+18,205,3,INK);
            stroke(x-20,229,x+20,229,2,INK);
            symbol(&ci_steam,x,191,GOLD);
            stroke(x-9,212,x+9,212,5,GOLD);
        }else{
            for(int j=0;j<=20;j++){
                float a=(j-10)*0.23f;
                stroke(x+31*sinf(a),209-31*cosf(a),x+36*sinf(a),209-36*cosf(a),2,j<15?GOLD:PL_EDGE);
            }
            neo(x,211,18,INK,"72%");
        }
        neo(x,273,15,selected?GOLD:INK,names[i]);
    }
    neo(240,326,17,SAND,"다음 부팅부터 적용됩니다");
}
static void pl_theme_page(void){
    dial_base();pl_heading("커스터마이즈");
    const char *tabs[]={"테마 색상","화면 구성","시작 화면"};
    tile(240,115,318,48,24,PL_CARD,PL_EDGE);
    dl_box(84+104*pl_layout_tab,94,104,42,21,GOLD);
    for(int i=0;i<3;i++)neo(136+104*i,115,16,i==pl_layout_tab?NIGHT:INK,tabs[i]);
    if(pl_layout_tab==PL_STARTUP)pl_theme_startups();
    else if(pl_layout_tab==PL_LAYOUT)pl_theme_layouts();
    else pl_theme_colors();
    dl_wing(DW_COM,false,&dm_back,false);dot(240,395,38,GOLD);symbol(&ci_home,240,395,NIGHT);
}
static void pl_build_themes(void){
    pl_layout_load();
    lv_obj_t *f=dp_screen(M_PLTHEME,pl_theme_page,NULL);
    for(int i=0;i<3;i++){
        pl_startups[i]=dk_area(f,118+122*i,225,112,144,pl_theme_pick,(void*)(intptr_t)i);
        dk_area(f,136+104*i,115,104,48,pl_theme_tab_click,(void*)(intptr_t)i);
    }
    for(int i=0;i<3;i++)pl_layouts[i]=dk_area(f,240,212+45*i,338,40,pl_sensor,(void*)(intptr_t)i);
    for(int i=0;i<NK_THEMES;i++)
        pl_colors[i]=dk_area(f,111+86*(i%4),194+88*(i/4),80,80,pl_theme_pick,(void*)(intptr_t)i);
    dk_wing(f,DW_COM,false,pl_theme_back);pl_key(f,240,395,38,ev_to_home);
    pl_theme_tabs(PL_COLORS);
}
