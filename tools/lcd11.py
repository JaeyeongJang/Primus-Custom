"""Presentation-only overrides for the pinned Naoken + Local 0.10 UI."""
def apply_design(root, fw):
    ui = fw / 'src/ui'
    for name in ('design.inc','controls.inc','scroll.inc','rim.inc','themes.inc','sliders.inc'):
        (ui/name).write_bytes((root/'firmware/lcd'/name).read_bytes())
    def patch(name, changes):
        path = ui / ('ui_naoken_'+name+'.inc' if name else 'ui_naoken.c')
        text = path.read_text()
        for old, new in changes:
            if isinstance(old,tuple):
                i=text.index(old[0])
                j=text.index(old[1],i+len(old[0]))
                text=text[:i]+new+text[j:]
            else:
                assert old in text, (name,old)
                text=text.replace(old,new)
        path.write_text(text)

    patch('',[
        ('#include "ui_naoken_dial.inc"', '''#include "controls.inc"
#include "ui_naoken_dial.inc"'''),
        ('M_PLTEMP, M_N','M_PLTEMP, M_PLSET, M_PLTHEME, M_N'),
        ('"Temperature" };','"Temperature", "SettingsIndex", "Themes" };'),
        ('#include "ui_naoken_page.inc"','''static void pl_num_sync(void);
static void pl_num_page(void), pl_num_controls(lv_obj_t *), pl_shot_page(void), pl_pi_controls(void);
static void pl_heading(const char *), pl_switch(int,int,bool);
#include "ui_naoken_page.inc"'''),
        ('#include "touch.inc"', '#include "touch.inc"\n#include "design.inc"'),
        ('pl_build_home, pl_build_aux','pl_build_home, pl_build_index, pl_build_themes, pl_build_aux'),
        ('id = menu_id();','id = M_PLSET;'),
        ('rebuild_all(); show(M_SYSTEM);','rebuild_all(); show(cur==M_PLTHEME?M_PLTHEME:M_SYSTEM);'),
        (('static void th0(void)', '/* 언어 (Naoken, user'),"""static void pl_theme_open(int parent);
static void ev_theme(lv_event_t *e){ (void)e;pl_theme_open(M_SYSTEM); }
"""),
        ('list_row(box, "화면 테마", ev_theme','list_row(box, "테마 설정", ev_theme'),
        ('ev_to_menu(lv_event_t *e) { ev_to_home(e); }','ev_to_menu(lv_event_t *e) { ev_to_set(e); }'),
        ('if (pi_mode == 0) { pi_flush(); show(M_HOME); }','if (pi_mode == 0) { pi_flush(); show(pi_from==M_PLSET?M_PLSET:M_HOME); }'),
        ('"Confirm new firmware"','tr("새 펌웨어 확인")'),('"Press 1 · 2 · 3 in order"','tr("1 · 2 · 3 순서로 누르세요")'),
        ('"Wrong order"','tr("순서를 확인하세요")'),
        (r'"Power off before confirming\nto go back to the old firmware"',r'tr("확정 전에 전원을 끄면\\n이전 펌웨어로 돌아갑니다")'.replace('\\\\','\\')),
        ('"Next: %d"', '"다음 · %d"'),
        ('dl_t(240, 76, 0, D_SUB, menu_title);','pl_heading(menu_title);'),
        ('dl_box(140, y + 18, 200, 1, 0, dl_c(D_LINE))','dl_box(108, y + 18, 264, 1, 0, dl_c(D_LINE))'),
        ('if (id == cur) gl_upd();','if (id == cur) gl_upd();\n    if (id==M_PLSET || id==M_PLTHEME) dp_all();'),
    ])
    patch('dial',[
        (('/* work log 755: a word at a scale', '/* the standard dial:'), ''),
        (('/* work log 691: a scale number', 'static void dl_dial_n('), ''),
        (('/* home: four pieces of one ring', 'static int dk_id('), ''),
        (('static void dw_draw(', 'static void dw_upd('), ''),
        (('/* tabs: words in a row', '/* the letters that change most'), ''),
        (('static void dl_rim(void)','static void dl_tick'), 'static void dl_rim(void) {}\n'),
        (('    md_disc(240, cy, 2 * r + 3','\n}'),'''    md_disc(240, cy, 2*r, face, false);'''),
        (('static void dk_put(int id)', 'static void ev_dk_look'),'''static void dk_put(int id){
    (void)id;
    if(ov_o)md_inv(ov_o,122,346,358,458);
    else dp_put(122,346,358,458);
}
static void pl_side(int k,bool right,const dl_mask_t *ic,bool on,int x,int y){
    if(!ic)return;
    if(!md_vis(x-34,y-34,x+34,y+34))return;
    bool down=dk_down==dk_id(k,right);
    uint32_t bg=dl_c(on||down?D_AM:D_KTOP);
    pl_disc(x,y,32,bg,dl_c(on?D_AM:D_LINE),1);
    dl_icon(ic,x,y,dl_c(on||down?D_OKF:D_KIC));
}
static void dl_wing(int k,bool right,const dl_mask_t *ic,bool on){
    pl_side(k,right,ic,on,right?PL_RIGHT:PL_LEFT,PL_ROW);
}
static void pl_solo(void){pl_side(DW_COM,false,&dm_back,false,PL_MID,PL_SOLO);}
static void pl_pour_back(void){pl_side(DW_COM,false,&dm_back,false,PL_LEFT,PL_POUR_ROW);}
'''),
        (('    lv_hit_test_info_t *h = lv_event_get_hit_test_info(e); int k', '\n}'),'''    lv_hit_test_info_t *h=lv_event_get_hit_test_info(e);
    lv_area_t a;lv_obj_get_coords(lv_event_get_target(e),&a);
    int x=h->point->x-a.x1-34,y=h->point->y-a.y1-34;
    h->res=x*x+y*y<=34*34;'''),
        (('    const dl_mask_t *w = DW[k].w;', '    lv_obj_add_flag(o, LV_OBJ_FLAG_CLICKABLE);'),'''    lv_obj_t *o=plain(f);
    lv_obj_set_size(o,68,68);lv_obj_align(o,LV_ALIGN_TOP_LEFT,(r?PL_RIGHT:PL_LEFT)-34,PL_ROW-34);
'''),
        ('major ? 212 : 221, 231, dl_c(major ? D_TXT : D_SUB), major ? 3 : 2','major ? 216 : 224, 232, dl_c(major ? D_AMT : D_SUB), major ? 2 : 1'),
        ('dl_ray(deg, 209, 235, dl_c(D_NED), 6);','dl_ray(deg, 214, 235, dl_c(D_NED), 3);'),
    ])
    patch('page',[
        ('    dl_round(383, 38, dl_c(!g->c','    if(g->c) dl_round(383, 38, dl_c(!g->c'),
        ('dl_rim(); gk_draw', 'dl_box(97,100,286,1,0,dl_c(D_LINE)); gk_draw'),
    ])
    patch('list',[
        (('static int mn_last;', 'static int mn_of('), ''),
        ('    int m = mn_of(cur); if (m >= 0) mn_last = m;\n',''),
        ('    bool m = mn_of(id) >= 0;\n',''),
        (('/* ui_naoken_list.inc', 'static const struct { int id;'), """#define GL_N (cur==M_DIAG?5:4)
#define GL_H (cur==M_DIAG?38:52)
"""),
        ('int page; bool own;', 'int offset;'),
        ('gl_n, gl_pg;', 'gl_n;'),
        ('gl_r[GL_N]','gl_r[6]'),
        ('return mn_of(cur) >= 0 ? 118 : 88;', 'return cur==M_DIAG?88:65;'),
        (('static void gl_rows(void)', 'static uint32_t gl_col'), '#include "scroll.inc"\n'),
        ('int cy = y + 18','int cy = y + GL_H/2'),
        ('    if (vt[0]) dl_put_max',"""    if(!gl_dim(n)&&(!strcmp(vt,tr("켬"))||!strcmp(vt,tr("끔"))))
        pl_switch(xr-27,cy,!strcmp(vt,tr("켬")));
    else if (vt[0]) dl_put_max"""),
        (('static void gl_page(void)', 'static void gl_upd(void)'),"""static void gl_page(void){
    gl_rows();
    pl_heading(gl[cur].title);
    if(gl[cur].sub[0])dl_tc(240,91,D_SUB,gl[cur].sub,324);
    lv_area_t clip;
    if(gl_clip(&clip)){
        int y=gl_y0();
        for(int i=0;i<=GL_N;i++)if(gl_r[i])gl_row(gl_r[i],y+GL_H*i);
        gl_track();
        md_l->_clip_area=clip;
    }
    if(cur==M_SCHED&&gl_foot[0])dl_t(240,336,0,D_SUB,gl_foot);
}
"""),
        (('    const gpage_t *g = &gp[cur];','    bool all = md_chg'), ''),
        ('gl_cnt(), gl_pg, gl[cur].page','gl_cnt(), gl_n, gl[cur].offset'),
        ('i < GL_N; i++) if (gl_r[i])','i <= GL_N; i++) if (gl_r[i])'),
        ('if (all) dp_put(80, 60, 400, 344);','if (all) dp_all();'),
        (('static void gl_turn(int d)', 'static lv_obj_t *list_box_k'), ''),
        (('    gl[id].own = ', '    if (!gl[id].title)'), ''),
        (('    if (m) {\n        dp_rim[id]', '    lv_obj_t *box = plain(f);'),'    gl_touch(f,id);\n'),
        ('gl[id].page = 0','gl[id].offset = 0'),
        ('return list_box_k(id, title, sub, back, m ? &dm_home : &dm_check, false, m ? ev_to_home : back, NULL, ev_gl_next);','return list_box_k(id,title,sub,back,NULL,false,NULL,NULL,NULL);'),
    ])
    patch('',[
        ('static int menu_id(void);\n',''),
        (('static void ao0(void)', 'static void ev_ao_k('), ''),
        (('/* what the profiles chart shows', 'static int prof_shown(int *idx)   /* the list'), ''),
        ('gl[M_PORD].page = nk / GL_N;', 'gl_reveal(M_PORD,nk);'),
        ('gl[M_PORD].page = po_sel > 0 ? po_sel / GL_N : 0;', 'gl[M_PORD].offset=0; if(po_sel>0)gl_reveal(M_PORD,po_sel);'),
        ('위 여섯 줄은 누르는 동안 동작','진단은 0.5초간 길게 누르세요'),
    ])
    patch('num',[
        (('static dneedle_t nn =', 'static float snapf('), ''),
        (('static float n_frac(', 'static void num_scale('), ''),
        (('static void n_page(void)', 'static void ev_num_minus'),'''static void num_values(void){ if(cur==M_NUM){pl_num_sync();dp_all();} }
'''),
        (('    lv_obj_t *f = dp_screen(M_NUM,','\n}'),'''    lv_obj_t *f=dp_screen(M_NUM,pl_num_page,NULL);
    pl_num_controls(f);'''),
    ])
    patch('preinf',[(('static void pi_page(void)', 'static void build_preinf(void)'),'''static void pi_values(void){if(cur==M_PREINF)dp_all();}
'''),(('    lv_obj_t *f = dp_screen(M_PREINF,','\n}'),'    pl_pi_controls();')])
    patch('shot',[
        ('{ int hw = b_hw(bv.l1, l1); BV_TXT', '{ BV_TXT'),
        ('{ int hw = b_hw(bv.l2, l2); BV_TXT', '{ BV_TXT'),
        ('hot_at(f, 240, 374,', 'hot_at(f, PL_MID, PL_ACTION,'),
        (('static void b_page(void)', 'static bool b_top_line'), ''),
        ('dp_screen(M_BREW, b_page, b_over)', 'dp_screen(M_BREW, pl_shot_page, NULL)'),
        ('240 - hw, 16, 240 + hw, 39','45, 10, 435, 84'),
        ('240 - hw, 116, 240 + hw, 139','49, 84, 431, 138'),
        ('dp_put(170, 56, 310, 98)','dp_put(112, 83, 368, 116)'),
        ('100, 305, 194, 328','66, 294, 187, 345'),('194, 305, 286, 328','187, 294, 293, 345'),
        ('286, 305, 380, 328','293, 294, 479, 479'),('140, 305, 230, 328','80, 294, 240, 345'),
        ('250, 305, 350, 328','240, 294, 400, 345'),
    ])
    patch('',[
        ('static void pl_num_page(void)', '''static void pl_edit_cells(void), pl_edit_fields(lv_obj_t *), pl_bs_page(void), pl_bs_fields(lv_obj_t *);
static void pl_timer_page(void), pl_timer_fields(lv_obj_t *), pl_pour_page(void);
static void pl_toggle_at(int,int,bool,uint32_t), pl_next(int,int,int);
static void pl_num_page(void)'''),
        ('dw_obj(f, &EW);','pl_edit_fields(f);'),
        ('"Coffee"', '"P R I M U S"'),
    ])
    patch('edit',[
        ('    dw_draw(&EW);','    pl_edit_cells();'),
        (('    dl_t(240, 326,','    dl_wing(DW_COM,'),''),
        (('    if (md_chg(&ed_d, 0,','\n}'),'    dp_all();')
    ])
    patch('brewing',[
        (('static void ev_bs_tab(', 'static void ev_bs_tl('), ''),
        (('static void bs_page(void)', 'static void ev_bs_add'), ''),
        ('dp_screen(M_BRSTEP, bs_page, bs_over)','dp_screen(M_BRSTEP, pl_bs_page, NULL)'),
        (('    dp_rim[M_BRSTEP] = &BW_RIM;', '    { lv_obj_t *z = dk_area(f, 240, 316'), '    pl_bs_fields(f);\n'),
        ('dk_area(f, 352, 276, 52, 40, ev_bs_del, NULL);','dk_area(f, 350, 127, 44, 44, ev_bs_del, NULL);'),
        ('dk_wing(f, DW_COM, true, ev_bs_add);','dk_area(f, 403,127,44,44,ev_bs_add,NULL);'),
        ('    if (md_chg(&sd, 1, md_hs(l1)', '    all=true;\n    if (md_chg(&sd, 1, md_hs(l1)'),
    ])
    patch('sched',[
        (('static void ev_se_tab(', 'static void ev_se_day('), ''),
        (('static void se_page(void)','static void build_sched(void)'), ''),
        (('    lv_obj_t *f = dp_screen(M_SCHEDE,','\n}'),'    pl_timer_fields(dp_screen(M_SCHEDE,pl_timer_page,NULL));'),
        (('static void schede_values(void)\n{','\n}'),'static void schede_values(void)\n{\n    dp_all();'),
    ])
    patch('run',[
        ('if (run_kind != 2) dl_dial_n(0, run_kind == 3 ? 2 : 1);','if (ru.win && run_kind != 2) dl_dial_n(0, run_kind == 3 ? 2 : 1);'),
        ('dl_t(240, 89, 0, D_SUB, ru.title);\n        dl_icon(m','pl_heading(ru.title);\n        dl_icon(m'),
        ('dl_tc(240, 251, D_SUB, ru.sub, 340);','dl_tc(240, 255, D_SUB, ru.sub, 340);\n        if(run_kind==3&&(run_st==30||run_st==31))dl_tc(240,303,D_WARN,"물 전용 · 세정제 사용 금지",334);')
    ])
    patch('text',[('dl_box(x, y, w, 42, 8, bg);','dl_box(x, y, w, 42, 14, bg);')])
    patch('',[
        ('dl_icon(&dm_logo_coffee, 240, 198, dl_c(D_SUB));','dl_t(240,192,0,D_SUB,"L O C A L");'),
        ('lv_obj_set_style_arc_width(bt_gauge, 6,','lv_obj_set_style_arc_width(bt_gauge, 3,'),
        ('gt_label(ask_o, 240, 80, 0, D_SUB, title)', 'gt_label(ask_o, 240, 69, 295, D_AMT, title)'),
        ('lv_obj_align(ask_text, LV_ALIGN_CENTER, 0, 200 - 240);', 'lv_obj_align(ask_text, LV_ALIGN_CENTER, 0, -21);'),
        ('gt_label(f, 240, 72, 0, D_TXT, "자동 꺼짐");',''),
        ('gt_label(f, 240, 72, 0, D_TXT, "펌웨어 정보");',''),
        ('gt_label(f, 240, 76, 0, D_SUB, "패들 보정");',''),
        ('gt_label(f, 240, 76, 0, D_SUB, "이전 펌웨어로");',''),
        ('gt_label(f, 240, 46, 0, D_TXT, "펌웨어 복구");',''),
        ('d_step = gt_label(f, 240, 74,','d_step = gt_label(f, 240, 86,'),
        ('gt_label(g, 240, 104, 220,','gt_label(g, 240, 104, 320,'),
        ('lv_obj_set_size(pp_bar, 280, 8);','lv_obj_set_size(pp_bar, 302, 5);'),
    ])
    patch('page',[
        ('if (gp[cur].more) gp[cur].more();','''if (gp[cur].more) gp[cur].more();
    switch(cur){
        case M_AOFF:pl_heading("자동 꺼짐");break;
        case M_INFO:pl_heading("펌웨어 정보");break;
        case M_PAD:pl_heading("패들 보정");break;
        case M_PREV:pl_heading("이전 펌웨어로");break;
        case M_DFU:pl_heading("펌웨어 복구");break;
        default:break;
    }'''),
    ])
    patch('shot',[
        ('snprintf(b, sizeof b, "%d", b_secs(s, h, run))','snprintf(b,sizeof b,"%.1f",run?s->hist_n/10.0:h?h->dur_s:0.0)'),
        ('dp_screen(M_BREW, pl_shot_page, NULL)','dp_screen(M_BREW, pl_shot_page, pl_shot_over)'),
        ('static bool b_run(void)', 'static void pl_shot_over(void);\nstatic bool b_run(void)'),
        ('dn_set(&bn.ned, b_deg(fm ? ctrl_flow_disp() : s->pressure))','dn_set(&bn.ned,184+84*fminf(1,fmaxf(0,(fm?ctrl_flow_disp():s->pressure)/lim)))'),
    ])

    # Place native dialogs, editors and the running state on the same action arc.
    for name in ('page','run','edit','text'):
        patch(name,[
            ('dl_round(383, 38,', 'dl_round(PL_ACTION, PL_RADIUS,'),
            (', 240, 383, dl_c(', ', PL_MID, PL_ACTION, dl_c('),
        ])
    for name in ('','page','run','more'):
        patch(name,[('240, 383, 84, 84,','PL_MID, PL_ACTION, 84, 84,')])
    for name in ('run','text'):
        patch(name,[('200, 343, 280, 423','198, PL_ACTION-42, 282, PL_ACTION+42')])
    patch('page',[
        ('static gpage_t gp[M_N];','''static gpage_t gp[M_N];
static pl_controls_t pl_gp[M_N];
static void pl_gp_sync(int id){
    const gpage_t *g=&gp[id];
    pl_sync_keys(pl_gp[id],!g->nb,g->c!=NULL,g->r!=NULL);
    if(cur==id)dp_put(122,343,358,444);
}'''),
        ('    dl_wing(DW_COM, false, back ?', '''    if(back && !g->c && !g->r){pl_solo();return;}
    dl_wing(DW_COM, false, back ?'''),
        (('    dk_wing(f, DW_COM, false, back);','    return f;'),'''    pl_gp[id].back=dk_wing(f,DW_COM,false,back);
    pl_gp[id].right=dk_wing(f,DW_COM,true,rc);
    pl_gp[id].mid=dk_area(f,PL_MID,PL_ACTION,84,84,cc,NULL);
    pl_gp_sync(id);
'''),
        (('    if (g->c != c || g->acc', '\n}'),'''    if(g->c==c && g->acc==acc && g->dim==dim && g->r==r)return;
    g->c=c;g->acc=acc;g->dim=dim;g->r=r;
    pl_gp_sync(id);'''),
        ('gp[id].nb = nb; if (cur == id) dk_put(dk_id(DW_COM, false));','gp[id].nb = nb; pl_gp_sync(id);'),
        ('lv_obj_add_event_cb(b, back, LV_EVENT_CLICKED, bu);','if(!c)pl_move_solo(b); lv_obj_add_event_cb(b, back, LV_EVENT_CLICKED, bu);')
    ])
    patch('run',[
        ('static md_dirty_t ru_d;', 'static pl_controls_t pl_run_keys;\nstatic md_dirty_t ru_d;'),
        ('    dl_wing(DW_COM, false, &dm_back, false);','    if(!ru.c && !ru.r){pl_solo();return;}\n    dl_wing(DW_COM, false, &dm_back, false);'),
        (('    dk_back(f, DW_COM, &RUN_BACK);','\n}'),'''    pl_run_keys.back=dk_back(f,DW_COM,&RUN_BACK);
    pl_run_keys.right=dk_wing(f,DW_COM,true,ev_run_next);
    pl_run_keys.mid=dk_area(f,PL_MID,PL_ACTION,84,84,ev_run_mid,NULL);'''),
        ('{ ru_d.set = 1; dp_all(); }','{ pl_sync_keys(pl_run_keys,true,ru.c!=NULL,ru.r!=NULL); ru_d.set = 1; dp_all(); }'),
    ])
    # The timeline and its incremental redraw bounds move with the pour controls.
    patch('brewing',[
        ('#define TL_Y 320','#define TL_Y 332'),
        ('md_vis(40, 270, 440, 350)','md_vis(40, TL_Y-50, 440, TL_Y+30)'),
        ('dl_box(50, 293, 380,','dl_box(50, TL_Y-27, 380,'),
        ('dl_t(x, 336,','dl_t(x, TL_Y+16,'),
        ('+ 3, 324))','+ 3, TL_Y+4))'),
        ('+ 2, 324))','+ 2, TL_Y+4))'),
        ('290, b + 4, 325','TL_Y-30, b + 4, TL_Y+5'),
        ('240, 316, 370, 60, ev_bs_tl','240, TL_Y-4, 370, 60, ev_bs_tl'),
        ('dk_back(f, DW_COM, &BS_BACK);','pl_move_pour(dk_back(f, DW_COM, &BS_BACK));'),
        ('240, 383, 84, 84, ev_bs_ok','PL_MID, PL_POUR_ACTION, 84, 84, ev_bs_ok')
    ])

    # The home tile and power editor arm the heater only. Leave delivery
    # to the physical steam switch and Naoken's controller.
    for name in ('', 'more'):
        patch(name,[('ctrl_heat_set(!g_prefs.heat_on);',
                     'g_prefs.steam_on = false; ctrl_heat_set(!g_prefs.heat_on);')])
    patch('',[
        # Adjusting a target on the LCD must not enable a heater on touch-down.
        ('g_prefs.brew_temp, set_temp_heat, NULL)', 'g_prefs.brew_temp, set_brew_temp, NULL)'),
        ('num_open("패들 최대 유량", "mL/s", 1.0f, NK_PAD_FMAX, 0.5f, 1, g_prefs.max_flow, set_maxf, NULL); num_top(tr("최대"));',
         'num_open("패들 유량", "mL/s", 1.0f, 9.0f, 0.1f, 1, g_prefs.max_flow, set_maxf, NULL);'),
        ('hi = flow ? NK_PAD_FMAX : 12.0f,   /* 748: 9.5 = 최대 */ st = flow ? 0.5f : 1.0f',
         'hi = flow ? 9.0f : 12.0f, st = flow ? 0.1f : 1.0f'),
        ('return g_prefs.steam_on ? "스팀 전용" : "머신 대기";','return "머신 대기";'),
        ('prefs_save(); page_values(M_HOME);\n}\nstatic void steam_toggle(void)',
         'prefs_save(); page_values(cur);\n}\nstatic void steam_toggle(void)'),
        (('static void steam_toggle(void)', 'static void tw_toggle(void)'),r'''static void steam_toggle(void)
{
    const ctrl_status_t *s = ctrl_status();
    if ((cur != M_HOME && cur != M_SMART && cur != M_BREWING && cur != M_BREW && !(cur == M_NUM && N.set == set_steam)) ||
        ask_o || so_on || g_nk_safe || ctrl_machine_off_now() || s->act != ACT_NONE ||
        update_status()->st != UPD_IDLE) return;
    if (!g_prefs.steam_on) {
        if (!g_prefs.heat_on) {
            ask("스팀 설정", "왼쪽 목표 온도에서\n가열을 먼저 켜 주세요", NULL, NULL);
            return;
        }
        if (!s->link_ok || !s->have_resp || s->err || !ctrl_paddle_at_zero() ||
            (s->state != MS_PREHEAT && s->state != MS_READY)) return;
    }
    g_prefs.steam_on = !g_prefs.steam_on;
    prefs_save();
    page_values(cur);
}
'''),
        ('if (value_press(e)) num_open("스팀 세기",', '(void)e; num_open("스팀 설정",'),
        ('    else steam_toggle();\n}', '}'),
        ('case M_BREW: update_brew(s); break;\n    case M_RUN: update_run(s); break;\n    case M_SCREG: update_screg(); break;',
         '''case M_BREW: update_brew(s); pl_steam_tick(s); break;
    case M_NUM: pl_detail_tick(s); break;
    case M_RUN: update_run(s); break;
    case M_SCREG: update_screg(); break;''')
    ])
    # Leave space for the steam rings beside the live flow legend.
    patch('',[
        ('sc_word(418, 131, GF, "mL/s");','sc_word(402, 131, GF, "mL/s");'),
        ('md_vis(SC_X1 - 7, 122, SC_X1 + 53, 140)','md_vis(SC_X1 - 30, 122, SC_X1 + 53, 140)')
    ])
