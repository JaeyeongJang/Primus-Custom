/* Preserve Naoken's bean file schema. Only the explicit check key applies a card. */
static bc_file_t pl_cards;
static bean_t pl_draft;
static bool pl_loaded;
static void pl_return(lv_event_t *e){(void)e;show(M_HOME);}
static void pl_title_line(const char *title){dial_base();dl_text(240,54,0,INK,&nkt20,title);}
static lv_obj_t *pl_note;
static bool pl_details;
static void pl_card_draw(void){
    dial_base();
    pl_heading(cur==M_BEANE?"원두 카드 편집":"원두 카드");
    int n=bn_count(),i=bn_nth(bn_show);
    if(cur==M_BEANE){
        dl_box(104,92,272,42,21,0x353230);
        for(int j=0;j<2;j++){
            int x=173+j*134;
            if(j==pl_details)dl_box(x-67,93,134,40,20,GOLD);
            dl_text(x,113,0,j==pl_details?NIGHT:INK,&nkt20,j?"원두 정보":"추출 설정");
        }
        dl_box(90,149,300,45,22,0x353230);
        pl_title(229,172,218,*be_d.name?be_d.name:"원두 이름",INK);
        dl_icon(&dm_edit20,364,172,GOLD);
        if(!pl_details){
            const char *title[]={"투입량","추출량","온도"};
            for(int j=0;j<3;j++){
                int x=123+117*j;
                dl_text(x,219,0,SAND,&nkt20,title[j]);
                neo(x,253,22,j==1?GOLD:INK,j==2?fmt("%.0f°C",(double)be_d.temp):fmt("%.1f g",(double)(j?be_d.out_g:be_d.dose)));
            }
            if(be_d.dose>0)neo(240,284,18,SAND,fmt("1 : %.2f",(double)(be_d.out_g/be_d.dose)));
            dl_box(93,304,294,1,0,0x51473a);
            dl_text(240,324,0,SAND,&nkt20,"선호 프로필");
            pl_title(240,351,253,bn_pref(&be_d),INK);
            pl_next(93,345,-1);pl_next(387,345,1);
        }else{
            dl_text(240,228,0,SAND,&nkt20,"분쇄도 메모");
            dl_box(91,252,298,55,24,0x353230);
            pl_title(224,279,231,*be_d.grind?be_d.grind:"메모 입력",GOLD);
            dl_icon(&dm_edit20,365,279,GOLD);
        }
        dot(240,408,33,GOLD);dl_icon(&dm_check,240,408,NIGHT);
        if(bn_sel>=0)dl_icon(&dm_trash,322,408,CORAL);
    }else{
        if(n<BEAN_MAX)dl_icon(&dm_plus,363,96,GOLD);
        if(i<0){
            dl_box(110,188,260,60,30,COCOA);
            dl_text(240,218,0,INK,&nkt20,"+ 원두 추가");
        }else{
            const bean_t *b=&PLBC.b[i];
            neo(240,98,18,SAND,fmt("%d / %d",bn_show+1,n));
            dl_box(64,132,352,222,21,0x322923);
            dl_box(64,132,352,79,21,0x62402e);
            dot(349,166,21,0xf4b775);
            for(int k=0;k<350;k++){
                int h=19+lroundf(15*sinf(k*.023f+1.5f));
                dl_box(65+k,209-h,1,h,0,0xa76846);
                h=13+lroundf(11*cosf(k*.034f+2));
                dl_box(65+k,211-h,1,h,0,0x7f4732);
            }
            pl_title(201,161,208,b->name,INK);
            neo(157,244,26,GOLD,fmt("%.1f g",(double)b->dose));
            stroke(212,244,251,244,2,INK);pl_next(249,244,1);
            neo(307,244,26,GOLD,fmt("%.1f g",(double)b->out_g));
            if(b->dose>0)dl_text(240,278,0,INK,&nkt20,fmt("1 : %.2f    ·    %.0f°C",(double)(b->out_g/b->dose),(double)b->temp));
            dl_box(94,301,292,1,0,0x564537);
            pl_title(240,327,297,bn_pref(b),SAND);
            if(n>1){pl_next(43,236,-1);pl_next(437,236,1);}
            dot(240,408,33,GOLD);dl_icon(&dm_check,240,408,NIGHT);
            keycap(322,408,32,5,true);
        }
    }
    keycap(158,408,32,3,true);
}
static void pl_card_open(void){
    if(!pl_loaded){
        PLBC_p=&pl_cards;be_d_p=&pl_draft;bc_load();pl_loaded=true;
        for(int i=0;i<BEAN_MAX;i++){
            bean_t *b=&PLBC.b[i];
            b->name[sizeof b->name-1]=0;b->grind[sizeof b->grind-1]=0;
            if(b->used)b->used=1;
        }
        if(g_prefs.bean_sel<BEAN_MAX&&PLBC.b[g_prefs.bean_sel].used)bn_show=bn_rank(g_prefs.bean_sel);
    }
    pl_details=false;vis(pl_note,false);show(M_BEANS);
}
static void pl_card_move(int d){
    int n=bn_count();if(n){bn_show=(bn_show+n+d)%n;dp_all();}
}
static void pl_card_swipe(lv_event_t *e){
    if(lv_event_get_code(e)!=LV_EVENT_CLICKED){pn_swipe(e,pl_card_move);return;}
    if(pn_swiped||!lv_indev_active())return;
    lv_point_t p;lv_indev_get_point(lv_indev_active(),&p);
    if(!bn_count())bean_edit(-1);
    else if(p.x<80||p.x>=400)pl_card_move(p.x<80?-1:1);
}
static const char *pl_name(const char *s){
    if(!*s)return "원두 이름을 입력하세요";
    snprintf(be_d.name,sizeof be_d.name,"%s",s);show(M_BEANE);return NULL;
}
static const char *pl_grind(const char *s){
    snprintf(be_d.grind,sizeof be_d.grind,"%s",s);show(M_BEANE);return NULL;
}
static void pl_delete_card(void){
    if(bn_sel<0)return;
    memset(&PLBC.b[bn_sel],0,sizeof be_d);
    if(g_prefs.bean_sel==bn_sel){g_prefs.bean_sel=0xff;prefs_save();}
    bc_save();bn_show=0;show(M_BEANS);
}
static bool pl_card_valid(bean_t *b){
    return b->name[0]&&b->temp>=70&&b->temp<=98&&b->out_g>=0&&b->out_g<=100&&b->dose>0&&b->dose<=100;
}
static void pl_card_key(lv_event_t *e){
    int k=(int)(intptr_t)lv_event_get_user_data(e);
    if(cur==M_BEANS){
        int i=bn_nth(bn_show);
        if(k==6){pl_return(NULL);return;}
        if(k==9&&bn_count()<BEAN_MAX){bean_edit(-1);return;}
        if(i<0)return;
        if(k==8)bean_edit(i);
        if(k==7){
            bean_t *b=&PLBC.b[i];
            if(!pl_card_valid(b)||b->pref==0xfe){ask("원두 카드","추출 설정을 확인하세요",NULL,NULL);return;}
            if(ctrl_status()->act!=ACT_NONE||ctrl_steam_running())return;
            if(b->pref<PROFILE_COUNT&&mk_prof_used(b->pref))prof_choose(b->pref);
            prefs_esp_set(b->temp);set_tw(b->out_g);g_prefs.bean_sel=i;prefs_save();show(M_HOME);
        }
        return;
    }
    if(k==10||k==11){pl_details=k==11;vis(pl_note,pl_details);dp_all();return;}
    if(pl_details&&(k==4||k==12))return;
    switch(k){
    case 0:text_open("원두 이름",be_d.name,32,pl_name,M_BEANE);break;
    case 1:num_open("투입량","g",1,100,.5f,1,be_d.dose,be_dose,NULL);break;
    case 2:num_open("추출량","g",0,100,.5f,1,be_d.out_g,be_out,NULL);break;
    case 3:num_open("온도","°C",70,98,1,0,be_d.temp,be_temp,NULL);break;
    case 12:{
        int n=mk_prof_count(),j=n;
        while(j>0&&be_d.pref!=0xff&&mk_prof_at(j-1)!=be_d.pref)j--;
        if(be_d.pref!=0xff&&j)j--;
        be_d.pref=j?mk_prof_at(j-1):0xff;dp_all();break;}
    case 4:{
        int n=mk_prof_count(),i=0;
        if(be_d.pref!=0xff){while(i<n&&mk_prof_at(i)!=be_d.pref)i++;i++;}
        be_d.pref=i<n?mk_prof_at(i):0xff;dp_all();break;}
    case 5:text_open("분쇄도 메모",be_d.grind,32,pl_grind,M_BEANE);break;
    case 6:show(M_BEANS);break;
    case 7:
        if(!pl_card_valid(&be_d)){ask("원두 카드","입력 내용을 확인해 주세요",NULL,NULL);return;}
        if(bn_sel<0){int i=0;while(i<BEAN_MAX&&PLBC.b[i].used)i++;if(i==BEAN_MAX)return;bn_sel=i;}
        be_d.used=1;PLBC.b[bn_sel]=be_d;bn_show=bn_rank(bn_sel);bc_save();show(M_BEANS);break;
    case 8:if(bn_sel>=0)ask("원두 카드","삭제할까요?",LV_SYMBOL_TRASH,pl_delete_card);break;
    }
}
static void pl_card_field(lv_event_t *e){
    static int y,delta;
    static bool moved;
    int j=(int)(intptr_t)lv_event_get_user_data(e);
    lv_event_code_t c=lv_event_get_code(e);
    if(cur!=M_BEANE||pl_details||!lv_indev_active())return;
    lv_point_t p;lv_indev_get_point(lv_indev_active(),&p);
    if(c==LV_EVENT_PRESSED){y=p.y;delta=0;moved=false;return;}
    if(c==LV_EVENT_PRESSING){
        int v=(y-p.y)/14;if(v==delta)return;
        moved=true;
        if(j==1)be_dose(fmaxf(1,fminf(100,be_d.dose+(v-delta)*.5f)));
        if(j==2)be_out(fmaxf(0,fminf(100,be_d.out_g+(v-delta)*.5f)));
        if(j==3)be_temp(fmaxf(70,fminf(98,be_d.temp+v-delta)));
        delta=v;dp_all();
    }else if(!moved&&c==LV_EVENT_CLICKED)pl_card_key(e);
}
static void pl_build_cards(void){
    for(int k=0;k<2;k++){
        lv_obj_t *f=dp_screen(k?M_BEANE:M_BEANS,pl_card_draw,NULL);
        for(int i=0;i<3;i++)dk_area(f,158+i*82,408,64,64,pl_card_key,(void*)(intptr_t)(i+6));
        if(k){
            for(int i=0;i<2;i++)dk_area(f,173+i*134,113,134,41,pl_card_key,(void*)(intptr_t)(10+i));
            dk_area(f,240,172,300,44,pl_card_key,NULL);
            for(int i=0;i<3;i++){
                lv_obj_t *o=dk_area(f,123+i*117,245,115,90,NULL,NULL);
                void *id=(void*)(intptr_t)(i+1);
                lv_obj_add_event_cb(o,pl_card_field,LV_EVENT_PRESSED,id);
                lv_obj_add_event_cb(o,pl_card_field,LV_EVENT_PRESSING,id);
                lv_obj_add_event_cb(o,pl_card_field,LV_EVENT_CLICKED,id);
            }
            pl_note=dk_area(f,240,279,298,56,pl_card_key,(void*)5);
            for(int i=0;i<2;i++)dk_area(f,153+i*174,344,173,55,pl_card_key,(void*)(intptr_t)(i?4:12));
        }else{
            dk_area(f,363,96,52,52,pl_card_key,(void*)9);
            lv_obj_t *o=dk_area(f,240,240,432,230,NULL,NULL);
            lv_obj_add_event_cb(o,pl_card_swipe,LV_EVENT_PRESSED,NULL);
            lv_obj_add_event_cb(o,pl_card_swipe,LV_EVENT_PRESSING,NULL);
            lv_obj_add_event_cb(o,pl_card_swipe,LV_EVENT_CLICKED,NULL);
        }
    }
    vis(pl_note,false);
}
