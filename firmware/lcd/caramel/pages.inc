static void milk_smart(void){
    dial_base();neo(240,65,26,INK,"스마트 추출");
    for(int i=0;i<2;i++){
        int x=155+170*i;unsigned c=i?PL_GOLD:GOLD;
        dl_box(x-77,93,154,100,21,PL_CARD);
        bool on=pl_targets&(1u<<i);
        neo(x,118,117,on?c:SAND,i?"목표 무게":"목표 시간");
        if(!on)neo(x,162,19,SAND,"설정 안 함");
        else measure(x,162,37,140,i?fmt("%.1f",(double)g_prefs.sm_g):fmt("%.0f",(double)g_prefs.sm_s),i?"g":"s",INK,c);
    }
    if(pl_targets==PL_BOTH_GOALS){
        float fd=0,end=0;int hold=0;bool full=false;
        bool plan=mk_smart_plan(g_prefs.sm_s,g_prefs.sm_g,&fd,&end,&hold,&full)&&full;
        fit_label(240,225,16,330,SAND,plan?fmt("첫 방울 %.1f초 · 예상 %.1f초",(double)fd,(double)end):"목표 경로 · 기록 수집 중");
        stroke(90,279,390,279,1,PL_EDGE);
        for(int i=0;i<300;i+=11)stroke(90+i,279-32*i/300,95+i,279-32*(i+5)/300,2,GOLD);
        dot(390,247,4,PL_GOLD);
    }else{
        const char *stop=pl_targets==PL_TIME_GOAL?"시간 도달 시 정지":
            pl_targets==PL_WEIGHT_GOAL?"무게에 맞춰 예측 정지":"직접 정지";
        neo(240,232,19,pl_targets?INK:CORAL,stop);
        neo(240,268,15,SAND,"목표 유량 1.5 mL/s  ·  최대 120초");
    }
    pl_scale(322);
    float grams;keys(false,pl_ready()&&mk_scale_weight(&grams),false);
}
static void milk_clock(void){
    dial_base();int64_t now=0;hal_clock(&now);int sec=now%60;
    for(int j=0;j<60;j++){
        dl_ray(6*j,j%5?214:207,220,j%5?PL_DIM:INK,2);
        if(!(j%10))neo(dl_px(191,6*j),dl_py(191,6*j),16,SAND,fmt("%02d",j));
    }
    sweep(240,240,226,270,270+6*sec,2,GOLD);
    dot(dl_px(226,6*sec),dl_py(226,6*sec),4,GOLD);
    neo(240,95,15,GOLD,"P R I M U S");
    fit_label(240,146,20,300,SAND,ck.date);
    neo(240,224,76,INK,ck.time);
    symbol(&ci_heat,174,301,GOLD);neo(253,301,19,GOLD,fmt("그룹  %s",ck.temp));
    fit_label(240,343,16,302,SAND,ck.sub[0]?ck.sub:ck.next);
    if(cur==M_AOFF){neo(240,381,16,GOLD,"시계 체험 · 터치하면 종료");return;}
    neo(240,381,16,ck.warn?CORAL:SAND,ck.warn?"수위 확인":"가열 꺼짐");
}
static void tx_page(void){
    dial_base();
    char t[140];tx_text(t,sizeof t);
    int length=tx_len();
    if(tx_ascii){int i=0;for(;i<length&&i<64;i++)t[i]='*';t[i]=0;}
    bool warn=tx_warn;
    fit_label(240,56,warn?20:25,258,warn?CORAL:INK,warn?tx_msg:tr(tx_title));
    tile(240,108,314,54,18,PL_CARD,warn?CORAL:PL_EDGE);
    stroke(317,98,317,118,1,PL_EDGE);
    neo(355,108,14,warn?CORAL:SAND,fmt("%d / %d",length,tx_max));
    const char *entry=t;
    int width;
    while(true){
        width=neo_width(20,entry);
        if(width<0)width=dl_w(&nkt20,entry);
        if(!*entry||width<=201)break;
        tx_get(&entry);
    }
    neo(100+width/2,108,20,INK,entry);
    stroke(103+width,97,103+width,119,2,warn?CORAL:GOLD);
    for(int k=0;k<=33;k++){
        int x,y,w;
        if((k>25&&k<30)||!tx_rect(k,&x,&y,&w)||!md_vis(x,y,x+w,y+42))continue;
        bool active=tx_hot==k||(k==30&&tx_mode%2),ctrl=k>=30;
        unsigned c=active?NIGHT:ctrl?GOLD:INK;
        dl_box(x,y+1,w,40,ctrl?18:11,active?GOLD:ctrl?tint(NIGHT,GOLD,32):PL_CARD);
        if(k==30){symbol(&ci_shift,x+w/2,y+21,c);continue;}
        char u[8]={0};
        if(!ctrl){uint32_t code=tx_code(k);if(code)u[tx_put(u,code)]=0;}
        const char *label=k==31?(tx_mode==2||tx_mode==3?"한":"EN"):k==32?(tx_mode>=4?(tx_ascii?"abc":"한"):"123"):k==33?"공백":u;
        neo(x+w/2,y+21,ctrl?16:20,c,label);
    }
    pl_side(DW_COM,false,&dm_back,false,159,383);
    pl_disc(321,383,31,PL_CARD,PL_EDGE,1);symbol(&ci_erase,321,383,INK);
    dot(240,395,38,length?GOLD:PL_DIM);symbol(&ci_confirm,240,395,length?NIGHT:SAND);
}
static void menu_draw(void){
    pl_heading(menu_title);
    for(int i=0;i<menu_n;i++){
        int x,y,w;menu_at(menu_n,i,&x,&y,&w);
        int h=menu_height(menu_n);
        dl_box(x-w/2,y-h/2,w,h,14,PL_CARD);
        const char *t=menu_items[i].t;
        fit_label(x,y,18,w-32,strstr(t,"삭제")||strstr(t,"초기화")?CORAL:INK,tr(t));
    }
}
static void caramel_row(lv_obj_t *row,int cy){
    if(!md_vis(70,cy-21,410,cy+21))return;
    lv_obj_t *n=lv_obj_get_child(row,0),*v=lv_obj_get_child(row,1);
    const char *name=lv_label_get_text(n),*val=lv_label_get_text(v);
    bool more=lv_obj_has_flag(v,LV_OBJ_FLAG_USER_2);
    bool toggle=!gl_dim(n)&&(!strcmp(val,tr("켬"))||!strcmp(val,tr("끔")));
    int right=more?367:387;
    int width=toggle?46:neo_width(18,val);
    if(width<0)width=dl_w(&nkt20,val);
    if(width>148)width=148;
    dl_box(71,cy-20,338,40,14,PL_CARD);
    row_label(92,cy,false,right-92-width-10,gl_dim(n)?SAND:INK,name);
    if(toggle)pl_toggle_at(right-23,cy,!strcmp(val,tr("켬")),GOLD);
    else if(val[0])row_label(right,cy,true,width,gl_dim(n)||lv_obj_has_flag(v,LV_OBJ_FLAG_USER_3)?SAND:GOLD,val);
    if(more)symbol(&ci_smallnext,386,cy,SAND);
}
