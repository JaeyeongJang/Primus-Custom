/* Preserve Naoken's bean file schema. Only the explicit check key applies a card. */
static bc_file_t pl_cards;
static bean_t pl_draft;
static bool pl_loaded;
static void pl_return(lv_event_t *e){(void)e;show(M_HOME);}
static void pl_title_line(const char *title){dial_base();dl_text(240,54,0,INK,&nkt20,title);}
static void pl_card_draw(void){
    pl_title_line("원두 카드");
    int n=bn_count(),i=bn_nth(bn_show);
    if(cur==M_BEANE){
        const char *names[]={"원두 이름","투입량","추출량","온도","프로필","분쇄도 메모"};
        for(int j=0;j<6;j++){
            int y=104+43*j;
            const char *v=j==0?be_d.name:j==1?fmt("%.1f g",(double)be_d.dose):j==2?fmt("%.1f g",(double)be_d.out_g):
                j==3?fmt("%.0f°C",(double)be_d.temp):j==4?bn_pref(&be_d):be_d.grind;
            dl_text(135,y,0,SAND,&nkt20,names[j]);
            pl_title(288,y,191,*v?v:"—",GOLD);
        }
        dot(240,389,34,GOLD);dl_icon(&dm_check,240,389,NIGHT);
        if(bn_sel>=0)dl_icon(&dm_trash,322,389,CORAL);
    }else{
        if(n<BEAN_MAX)dl_icon(&dm_plus,363,88,GOLD);
        if(i<0)dl_text(240,215,0,INK,&nkt20,"+ 원두 추가");
        else{
            const bean_t *b=&PLBC.b[i];
            neo(240,93,18,SAND,fmt("%d / %d",bn_show+1,n));
            pl_title(240,146,303,b->name,INK);
            dl_text(240,201,0,GOLD,&nkt20,fmt("%.1f g → %.1f g · %.0f°C",(double)b->dose,(double)b->out_g,(double)b->temp));
            pl_title(240,248,324,bn_pref(b),SAND);
            pl_title(240,294,314,b->grind,SAND);
            if(n>1){dl_icon(&dm_left,48,210,GOLD);dl_icon(&dm_right,432,210,GOLD);}
            dot(240,389,34,GOLD);dl_icon(&dm_check,240,389,NIGHT);
            keycap(322,389,32,5,true);
        }
    }
    keycap(158,389,32,3,true);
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
    show(M_BEANS);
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
    switch(k){
    case 0:text_open("원두 이름",be_d.name,32,pl_name,M_BEANE);break;
    case 1:num_open("투입량","g",1,100,.5f,1,be_d.dose,be_dose,NULL);break;
    case 2:num_open("추출량","g",0,100,.5f,1,be_d.out_g,be_out,NULL);break;
    case 3:num_open("온도","°C",70,98,1,0,be_d.temp,be_temp,NULL);break;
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
static void pl_build_cards(void){
    for(int k=0;k<2;k++){
        lv_obj_t *f=dp_screen(k?M_BEANE:M_BEANS,pl_card_draw,NULL);
        for(int i=0;i<3;i++)dk_area(f,158+i*82,389,66,66,pl_card_key,(void*)(intptr_t)(i+6));
        if(k){
            for(int j=0;j<6;j++)dk_area(f,240,104+j*43,315,41,pl_card_key,(void*)(intptr_t)j);
        }else{
            dk_area(f,363,88,52,52,pl_card_key,(void*)9);
            lv_obj_t *o=dk_area(f,240,219,408,199,NULL,NULL);
            lv_obj_add_event_cb(o,pl_card_swipe,LV_EVENT_PRESSED,NULL);
            lv_obj_add_event_cb(o,pl_card_swipe,LV_EVENT_PRESSING,NULL);
            lv_obj_add_event_cb(o,pl_card_swipe,LV_EVENT_CLICKED,NULL);
        }
    }
}
