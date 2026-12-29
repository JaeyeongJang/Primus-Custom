"""Install the native Caramel skin after the shared Naoken adapter.
The browser's comparison tab keeps its original LVGL skin.
"""
from pathlib import Path
from caramel_assets import generate

ROOT = Path(__file__).resolve().parents[1]
SKIN = ROOT/'firmware/lcd/caramel'


def apply(fw):
    ui=fw/'src/ui'
    def edit(name,*changes):
        path=ui/name
        s=path.read_text()
        for key,value in changes:
            if isinstance(key,tuple):
                a=s.index(key[0])
                b=s.index(key[1],a+len(key[0]))
                s=s[:a]+value+s[b:]
            else:
                assert key in s,(name,key)
                s=s.replace(key,value)
        path.write_text(s)
    def fragment(name):
        return (SKIN/(name+'.inc')).read_text()

    edit('ui_naoken.c',('M_PLTHEME, M_N','M_PLTHEME, M_PLPICK, M_N'),
         ('"Themes" };','"Themes", "BrewPresets" };'),
         ('pl_build_themes, pl_build_aux','pl_build_themes, pl_picker_build, pl_build_aux'),
         ('id==M_PLSET || id==M_PLTHEME','id==M_PLSET || id==M_PLTHEME || id==M_PLPICK'))
    edit('ui_naoken_dial.inc',
         (('static void dl_frame(', '/* clock degrees'), ''),
         (('static void dl_tick(', '/* the round key: groove'), ''),
         (('/* a number inside the ticks:', 'typedef void (*dp_fn)(void);'), ''),
         (('static void dw_upd(', 'static void ev_dw('), ''),
         (('static void dn_draw(', 'static void dn_set('), ''),
         ('static void pl_side(', """#include "glyphs.h"
static void symbol(const dl_mask_t *m,int x,int y,unsigned c){dl_stamp(m,x+m->x,y+m->y,false,c);}
static void pl_side("""),
         (('    uint32_t bg=dl_c(on||down?', '\n}\nstatic void dl_wing'), """    unsigned bg=dl_c(on||down?D_AM:D_WIN);
    pl_disc(x,y,x==PL_MID?35:31,bg,dl_c(on?D_AM:D_LINE),1);
    unsigned c=dl_c(on||down?D_FACE:D_TXT);
    if(ic==&dm_back)symbol(&ci_back,x,y,c);
    else if(ic==&dm_check)symbol(&ci_check,x,y,c);
    else dl_icon(ic,x,y,c);"""),
         ('static uint32_t dl_c(int k) { return NK_DIAL[nk_th()][k]; }','''static const uint32_t pl_bases[]={0x141619,0x0b1c14,0x24121c,0xfff6e6,0x0a1730,0x1b142b,0x1b1410,0x191e10};
static const uint32_t pl_accents[]={0xecf1f5,0xb3f390,0xff98b6,0x9e4b23,0x8ebcff,0xcba5ff,0xffc283,0xd2ed7d};
static uint32_t dl_c(int k) {
    int t=nk_th();
    if(k==D_FACE)return pl_bases[t];
    if(k==D_AM||k==D_AMT||k==D_ACC)return pl_accents[t];
    if(t==3)switch(k){
        case D_WIN:return 0xf3e7d5;case D_LINE:return 0xd8c6af;case D_NED:return 0xa63e23;
        case D_SUB:case D_WSUB:return 0x735e50;case D_TXT:return 0x34241a;
    }
    else switch(k){
        case D_WIN:return t==6?0x322821:NK_DIAL[t][D_WIN];case D_LINE:return t==6?0x574638:NK_DIAL[t][D_LINE];
        case D_SUB:case D_WSUB:return 0xcebaa7;case D_TXT:return 0xfff5e4;
        case D_AM:case D_AMT:case D_ACC:return 0xffc283;case D_NED:return 0xff936e;
    }
    return NK_DIAL[nk_th()][k];
}'''))
    edit('lcd.inc',
         (('static void weight_chip(', '/* 190 °C'), ''),
         ('#include "glyphs.h"',''),
         ('NF(15);NF(18);NF(22);NF(26);NF(29);NF(48);NF(75);','NEO_SIZES'),
         (('    int lo=0,hi=n;', 'static void stroke('),fragment('glyphs')),
         (('static void dial_base(', 'static float pl_temp('),fragment('common')),
         (('static void keycap(int x,int y,int r,int kind,bool active){\n    unsigned c=', 'static void keys('),''),
         (('#define NIGHT ', '#define PL_MINT'),'#define NIGHT dl_c(D_FACE)\n'),
         ('0xa6d4c7','0xded392'),('0x216057','0x765820'),('nk_th()==6?amber:', 'nk_th()==6?dl_c(D_WIN):'),
         (('static void pl_steam_gauge','static int pl_boiler_arc'),''),
         (('static void pl_boiler_gauge','static void milk_smart'),
          'static void pl_next(int,int,int);\n'+fragment('eta')+fragment('face')+fragment('brew')))
    edit('touch.inc',
         (('static void pl_sensor_hit(', 'static int pl_sensor_parent'), ''),
         ('static void pl_build_home(void){',"""static void pl_profile_tap(lv_event_t *e){
    if(cur==M_HOME&&hv.pf&&!ask_o&&!so_on&&!g_nk_safe&&ctrl_status()->act==ACT_NONE)ev_h_prof(e);
}
static void pl_build_home(void){"""),
         ('    bw_o_cells=dk_area(', '    hot_at(f,366,123,111,72,pl_hide_timer);\n    bw_o_cells=dk_area('),
         ('milk_brewing,pl_bw_overlay', 'milk_brewing,NULL'),
         ('240,216,320,88,ev_bw_cells','240,265,356,128,ev_bw_cells'),
         ('    if(md_chg(&hd,4,pl_steam_arc(s)', '''    pl_warm_tick(s);
    if(md_chg(&hd,6,(uint32_t)pl_coffee_eta.seconds,NULL)&&!all)dp_put(125,49,355,81);
    int elapsed=ctrl_steam_display_s();
    uint32_t steam_display=elapsed<0?(uint32_t)pl_steam_eta.seconds:(ctrl_steam_running()?0x10000u:0x20000u)+(uint32_t)elapsed;
    if(md_chg(&hd,7,steam_display,NULL)&&!all)dp_put(290,172,431,216);
    if(md_chg(&hd,4,pl_steam_arc(s)'''),
         ('65,124,415,192','85,302,395,345'),
         ('PL_STEAM_HOLD_MS=1000','PL_STEAM_HOLD_MS=500'),
         ('pl_direction=0;\n        if(pl_cell','pl_direction=0;if(k==PL_NAME)dp_all();\n        if(pl_cell'),
         ('!g_prefs.scale_off)tw_toggle();','!g_prefs.scale_off){tw_toggle();pl_weight_paused=mk_dose()<=0;}'),
         (('    if(c==LV_EVENT_PRESSING&&!pl_g.held)', 'static lv_obj_t *pl_zone'),fragment('guide')),
         (('    pl_key(f,240,76','    edge_build(f);'),'''    pl_zone(f,117,176,146,92,PL_TEMP);
    pl_zone(f,363,176,146,92,PL_STEAM);
    pl_zone(f,117,265,146,82,PL_MODE);
    pl_zone(f,363,265,146,82,PL_TARGET);
    dk_area(f,240,111,276,42,pl_profile_tap,NULL);
    pl_zone(f,240,219,150,168,PL_NAME);
    dk_area(f,240,323,300,38,pl_sensor_open,NULL);
'''),
         ('148+i*91,70,90,54','147+i*93,87,93,48'),
         ('240,125,336,50,pl_manage','240,145,252,50,pl_manage'),
         ('240,230,370,151','240,242,260,138'),('29,225,52,86','56,225,98,164'),('451,225,52,86','424,225,98,164'),
         (('static void pl_glass(', 'static void pl_rim_hit'),fragment('input')),
         ('fabsf(a)>=12&&fabsf(a)<=87','a<=-12&&a>=-87'),
         (('    bw_rd[bw_rdn++]=hot_at','    pl_move_pour(bw_rd'),'''    bw_rd[bw_rdn++]=pl_zone(f,113,127,106,81,PL_BPRE);
    bw_rd[bw_rdn++]=dk_area(f,240,60,158,45,pick_open,NULL);
    bw_rd[bw_rdn++]=pl_key(f,348,60,23,ev_bw_edit);
    o=bw_rd[bw_rdn++]=dk_area(f,240,174,120,40,NULL,NULL);
    lv_obj_add_event_cb(o,ev_bw_scale,LV_EVENT_LONG_PRESSED,NULL);
    lv_obj_add_event_cb(o,ev_bw_tare,LV_EVENT_SHORT_CLICKED,NULL);
    o=bw_rd[bw_rdn++]=dk_area(f,240,265,448,128,NULL,NULL);
    lv_obj_add_flag(o,LV_OBJ_FLAG_PRESS_LOCK);
    lv_obj_add_event_cb(o,pl_cups,LV_EVENT_ALL,NULL);
'''))
    edit('touch.inc',('424,225,98,164,ev_pv_next,NULL','424,225,98,164,ev_p_step,(void*)(intptr_t)1'))
    edit('ui_naoken.c',(('    /* design 2026-12-22: no wrap','    prof_values();'),"""    int idx[PROFILE_COUNT];
    int n=p_tab==TAB_HIST?mk_hist_count():prof_shown(idx);
    if(n<2)return;
    if(p_tab==TAB_HIST)p_hk=(p_hk+d+n)%n;
    else{p_k=(p_k+d+n)%n;p_sync();}
"""))
    edit('touch.inc',
         (('static void pl_temp_page(', 'static void pl_sensor('),fragment('sensors')),
         ('235+45*i,282,42','235+45*i,338,42'),
         ('85,302,395,345','82,302,398,346'),
         ('240,323,300,38','240,326,312,37'))
    edit('rim.inc',(('        uint32_t hold=', '            edge.active=false;\n            if(edge.kind==EDGE_STEAM)hw_tap'),
         '        if(c==LV_EVENT_RELEASED||hal_millis()-edge.start>=PL_HOME_HOLD_MS){\n'),
         ('1+roundf(6*f)','fmaxf(1,roundf(7*f))'))
    edit('nk_lang_en.inc',
         ('"%s%s · %.0f g까지", "%s%s · to %.0f g"', '"%s · %.0f g까지", "%s · to %.0f g"'),
         ('"%s%s · %d초 뒤", "%s%s · in %d s"', '"%s · %d초 뒤", "%s · in %d s"'),
         ('"%s%s 준비", "%s%s next"', '"%s 준비", "%s next"'))
    edit('ui_naoken_brewing.inc',
         ('i = wv.w0 + (q.x - 80) * n / 320;',"""j = (int)floorf((q.x-240)/89.f+n/2.f);
    if (j<0 || j>=n || abs(q.x-(240+(2*j-n+1)*89/2))>=41 || hal_touch_count()>1) return;
    int i=wv.w0+j;"""),
         ('g_prefs.br_preset > 2 ? 0 : (g_prefs.br_preset + 3 + d) % 3','(g_prefs.br_preset + 3 + d) % 3'),
         (('    { lv_obj_t *z = dk_area(f, 240, TL_Y-4','    dk_area(f, 60, 189, 40, 72'),''),
         ('350, 127, 44, 44','350, 118, 44, 44'),('403,127,44,44','403,118,44,44'),
         (('static float bw_need(', 'static void brewing_values('), fragment('brew_state')+'\n'),
         (('    const ctrl_status_t *s = ctrl_status(); br_preset_t *p = bp(); float w; bool sc =', '    if (dk_back_tick(&BW_BACK))'),
          '    br_preset_t *p = bp();\n'),
         ('if (!bw_rim_on && fabsf(g_prefs.brew_temp', 'if (fabsf(g_prefs.brew_temp'),
         (('    bool rdy = bw_st == 0, run = bw_st == 1;', '    int w0 = rdy ?'), '    bool rdy = bw_st == 0;\n'),
         (('    uint32_t kp = md_hs(', 'static float bs_tmin;'),
          '    brew_cards(ctrl_status(), p, w0);\n}\n\n'),
         ('    const ctrl_status_t *s = ctrl_status(); br_preset_t *p = bp();\n    if (bw_edit >=',
          '    br_preset_t *p = bp();\n    if (bw_edit >='),
         (('    bs_reflow(p);\n    uint32_t kv = 0;', '\n}'),'''    bs_reflow(p);
    if (brew_layout_changed(-1, bw_edit)) dp_all();'''))
    edit('ui_naoken_list.inc',('(cur==M_DIAG?5:4)','5'),('(cur==M_DIAG?38:52)','(cur==M_DIAG?38:45)'))
    edit('scroll.inc',('cur==M_PLSET?112:cur==M_DIAG?131:114','cur==M_DIAG?131:111'),
         ('cur==M_PLSET?53:GL_H','GL_H'),('226:218','226:223'),('190:id==M_PLSET?212:208','190:226'))
    edit('themes.inc',('PL_SLIDER_Y=248','PL_SLIDER_Y=266'),
         (('    return pl_home_layout&&','\n}'),'    return true;'),
         ('static bool pl_layout_tab;', 'static int pl_layout_tab;'),
         ('테마 설정','커스터마이즈'))
    themes=ui/'themes.inc'
    shared=themes.read_text()
    themes.write_text(shared[:shared.index('static void pl_theme_tabs(')]+fragment('customize'))
    edit('ui_naoken.c',
         ('static lv_obj_t *bt_gauge;', 'static lv_obj_t *bt_gauge;\nstatic void pl_boot_refresh(int pm);'),
         ('if (bt_gauge) lv_arc_set_value(bt_gauge, (int16_t)bt_pm);',
          'if (bt_gauge) pl_boot_refresh(bt_pm);'),
         (('static lv_obj_t *bt_ver, *pp_fill', 'static void build_prep('),
          'static lv_obj_t *pp_fill, *pp_heat, *pp_bar, *pp_note;\n'),
         ('#include "lcd.inc"', '#include "lcd.inc"\n'+fragment('startup')))
    edit('ui_naoken_shot.inc',
         ('if (!all) dp_put(x0, y0, x1, y1);',"""if (!all) { dp_put(x0, y0, x1, y1); if ((i)==10 || (i)==11) dp_put(0,240,239,479); if ((i)==13) dp_put(240,240,479,479); }"""))
    edit('design.inc',
         ('    num_apply(v);\n}\nstatic void pl_num_toggle', '    if(N.set==set_tw)pl_weight_paused=false;\n    num_apply(v);\n}\nstatic void pl_num_toggle'),
         ('    if(bv.run && bn.ned>=184 && bn.ned<=268)dl_ray(bn.ned,212,238,GOLD,3);',''),
         (('    sweep(240,240,235,94,179,2,0x614d3c);','\n}\n\n/* Field taps'),"""    if(h&&md_vis(0,240,239,479)){
        int p=lroundf(82*fminf(1,fmaxf(0,strtof(bv.pv,NULL)/12)));
        int f=lroundf(82*fminf(1,fmaxf(0,strtof(bv.fv,NULL)/9)));
        sweep(240,240,228,94,176,4,PL_DIM);sweep(240,240,218,94,176,4,PL_DIM);
        if(p)sweep(240,240,228,94,94+p,4,PL_MINT);
        if(f)sweep(240,240,218,94,94+f,4,GOLD);
    }
    if(h&&bv.ws&&md_vis(240,240,479,479)){
        float target=b_goal(h,bv.run),g=strtof(bv.wv,NULL);
        int w=lroundf(82*fminf(1,fmaxf(0,g/(target>0?target:g>40?80:40))));
        sweep(240,240,228,4,86,4,PL_DIM);
        if(w)sweep(240,240,228,86-w,86,4,PL_GOLD);
    }"""),
         ('테마 설정','커스터마이즈'),('138+i*53','133+i*45'),('y+26,343','y+22,343'),
         ('    pl_solo();\n}\nstatic void pl_index_open','    dl_wing(DW_COM,false,&dm_back,false);dot(240,395,38,GOLD);symbol(&ci_home,240,395,NIGHT);\n}\nstatic void pl_index_open'),
         ('pl_move_solo(dk_wing(f,DW_COM,false,ev_to_home));','dk_wing(f,DW_COM,false,ev_to_home);pl_key(f,240,395,38,ev_to_home);'),
         ('pl_heading(N.title);','pl_heading(pl_limit_key()?"패들 설정":N.set==bs_ri_set?"램프업 시간":N.title);'),
         ('(steam?0xff9769:0xffcc78)','GOLD'),('on?0x24180f:INK','on?NIGHT:INK'),
         ('if(on)dl_frame(150,103,180,44,22,0xffe0af,1);',''),
         ('N.set==set_tw&&!pl_slider_active()', 'N.set==set_tw'),
         ('        pl_weight_text(125);','''        tile(240,125,180,44,22,N.v>0?GOLD:PL_CARD,PL_EDGE);
        neo(240,125,18,N.v>0?NIGHT:INK,N.v>0?"목표 끄기":"목표 켜기");
    }else if(N.back==M_BRSTEP||N.back==M_BREWING){
        tile(240,124,192,38,19,PL_CARD,PL_EDGE);
        neo(240,124,15,GOLD,N.back==M_BREWING||N.set==bs_tm_set?pl_preset_name():fmt("%s · %s",pl_preset_name(),pour_name(bw_edit)));'''),
         ('    if(!pl_heat_key())return;', '''    if(N.set==set_tw&&!g_prefs.scale_off){
        pl_weight_paused=N.v>0;
        num_apply(pl_weight_paused?0:g_prefs.tw_last>0?g_prefs.tw_last:36);return;
    }
    if(!pl_heat_key())return;'''),
         ('vis(pl_heat_area,pl_heat_key());','vis(pl_heat_area,pl_heat_key()||N.set==set_tw);'),
         ('vis(pl_num_classic[i],!slider);','vis(pl_num_classic[i],i==1||i==2||(i==4&&n_has_def));'),
         ('105,213,34','105,202,29'),('375,213,34','375,202,29'),
         ('pl_bar_area(f,260,384,80)','pl_bar_area(f,273,384,74)'),
         (('    }else if(N.set==set_tw){\n        int y=pl_slider_active()','\n    }\n}'),''),
         (('static void pl_glass_draw','static void pl_bs_fields'),''),
         ('dk_area(f,120,108,101,58,ev_bs_temp,NULL);','''pl_zone(f,125,111,101,74,PL_BPRE);
    lv_obj_t *rim=pl_zone(f,120,120,240,240,PL_BRIM);
    lv_obj_add_flag(rim,LV_OBJ_FLAG_ADV_HITTEST);
    lv_obj_add_event_cb(rim,pl_rim_hit,LV_EVENT_HIT_TEST,NULL);'''),
         ('pl_field(f,240,248,192,34,3)','pl_field(f,157,255,158,40,3)'))
    (ui/'sliders.inc').write_text((ui/'sliders.inc').read_text().split('static const char *pl_weight_value')[0]+fragment('ticks')+fragment('number'))
    # Only the middle of the page changes during a numeric drag. Keep the
    # original full refresh for opening editors and for scene changes.
    edit('ui_naoken_num.inc',
         ('    if (cur == M_NUM) page_values(M_NUM);', '''    if(cur==M_NUM){
        if(scene_ok(M_NUM))dp_put(32,96,447,352);
        else page_values(M_NUM);
    }'''))
    edit('design.inc',
         ('neo(240,62,29,dl_c(D_TXT),tr(title));','fit_label(240,65,26,266,INK,tr(title));'),
         (('static void pl_index_icon(', 'static void pl_index_open('),fragment('menu')),
         ('return NK_TH_NAME[nk_th()];','return nk_th()==6?"캐러멜":NK_TH_NAME[nk_th()];'),
         ('on?GOLD:pl_surface(0x4a4239)','on?control_color():PL_CARD'),
         ('dl_icon(&dm_power20,179,125,label);dl_text(256,125,0,label,&nkt20,t);','symbol(&ci_power,184,125,label);neo(254,125,18,label,t);'),
         ('N.v>0?GOLD:PL_CARD,PL_EDGE','N.v>0?PL_GOLD:PL_CARD,N.v>0?PL_GOLD:PL_EDGE'),
         ('neo(240,125,18,N.v>0?', 'symbol(&ci_power,184,125,N.v>0?NIGHT:SAND);neo(254,125,18,N.v>0?'),
         (('    if(pl_slider_active()){pl_slider_paint();return;}','static void pl_num_bar('),'    pl_slider_paint();\n}\n'))
    edit('ui_naoken.c',
         (('    *y = 226 - 19 * rows','static void menu(const char *title'),"""    int step=rows==6?42:49;
    *y=223+(2*(i/c)-rows+1)*step/2;
    *x=c==1?240:161+158*(i%2);*w=c==1?306:150;
}
static int menu_height(int n){int c=MENU_C(n);return (n+c-1)/c==6?34:41;}
static void menu_draw(void);
"""), ('w, 38, ev_menu','w, menu_height(n), ev_menu'))
    edit('ui_naoken_text.inc',
         (('static void tx_keydraw(', 'static void tx_upd('),'static void tx_page(void);\n'),
         ('90, 49, 390, 76','80, 40, 400, 136'),('82, 88, 397, 135','82, 80, 398, 136'))
    edit('ui_naoken_list.inc',
         ('static void gl_row(', 'static void caramel_row(lv_obj_t *,int);\nstatic void gl_row('),
         ('    lv_obj_t *n = lv_obj_get_child(r, 0), *v = lv_obj_get_child(r, 1);\n    const char *nt',
          '    if(cur!=M_DIAG){caramel_row(r,y+GL_H/2);return;}\n    lv_obj_t *n = lv_obj_get_child(r, 0), *v = lv_obj_get_child(r, 1);\n    const char *nt'),
         ('dl_t(240,336,0,D_SUB,gl_foot)','dl_t(240,348,0,D_SUB,gl_foot)'))
    edit('touch.inc',('155+170*i,130,153,98','155+170*i,143,154,100'))
    edit('design.inc',
         ('dl_t(76,y,1,D_TXT,titles[i]);','dl_box(71,y-20,338,40,14,PL_CARD);neo(92+neo_width(18,titles[i])/2,y,18,INK,titles[i]);'),
         (('        dl_t(401,y,2,!pi_w.end','\n    }'),'        dl_put_max(387,y,2,!pi_w.end&&i>1?SAND:GOLD,value,146);'),
         ('neo(x,310,strlen(b)>5?22:29,color,b);\n    neo(x,331,15,color,unit);','measure(x,320,27,111,b,unit,INK,color);'),
         ('dl_tc(240,33,D_AMT,status,214);','fit_label(240,43,17,194,bv.run?GOLD:PL_GOLD,status);'),
         ('pl_title(240,64,284,name,INK);','pl_title(240,76,284,name,INK);'),
         ('neo(240,98,29,INK,fmt("%s초",bv.big));','measure(240,111,37,246,bv.big,"s",INK,GOLD);'),
         ('dl_tc(240,129,D_SUB,bv.l2,278);','fit_label(240,143,14,246,SAND,bv.l2);'),
         ('pl_metric(bv.ws?125:172,bv.pv,"bar",INK);','pl_metric(bv.ws?122:181,bv.pv,"bar",PL_MINT);'),
         ('pl_metric(bv.ws?240:308,bv.fv','pl_metric(bv.ws?240:299,bv.fv'),
         (('            if(bv.ws){float goal=b_goal','\n        }'),"""            if(bv.ws){
                float goal=b_goal(h,bv.run);pl_metric(358,bv.wv,"g",PL_GOLD);
                if(bv.run&&goal>0)neo(358,346,14,PL_GOLD,fmt("목표 %g g",(double)goal));
            }
            for(int i=0;i<(bv.ws?2:1);i++)dl_box(bv.ws?181+118*i:240,309,1,22,0,PL_EDGE);"""),
         ('dot(PL_MID,PL_ACTION,PL_RADIUS,0x9b3c29);dl_box(PL_MID-11,PL_ACTION-11,22,22,5,0xfff4dc);','dot(240,395,38,CORAL);symbol(&ci_stop,240,395,NIGHT);'),
         ('if(h&&md_vis(0,240','if(bv.run&&h&&md_vis(0,240'),
         ('if(h&&bv.ws&&md_vis','if(bv.run&&h&&bv.ws&&md_vis'),
         ('target>0?target:g>40?80:40','target>0?target:fmaxf(40,ceilf(g/40)*40)'),
         ('md_vis(0,0,479,142)','md_vis(0,0,479,153)'))
    edit('ui_naoken_shot.inc',
         ('112, 83, 368, 116','111, 86, 369, 133'),
         ('49, 84, 431, 138','49, 84, 431, 154'),
         ('45, 10, 435, 84','45, 10, 435, 94'))
    edit('ui_naoken_list.inc',
         ('return list_box_k(id,title,sub,back,NULL,false,NULL,NULL,NULL);',"""if(id==M_WATER||id==M_SCALE||id==M_EXTRACT||id==M_CLEAN||id==M_SYSTEM)
        return list_box_k(id,title,sub,back,&dm_home,false,ev_to_home,NULL,NULL);
    return list_box_k(id,title,sub,back,NULL,false,NULL,NULL,NULL);"""))
    edit('ui_naoken_page.inc',
         ('static void gp_page(void) { gk_draw','static void dial_base(void);\nstatic void gp_page(void) { dial_base(); gk_draw'),
         ('    if(g->c) dl_round(',"""    if(g->c==&dm_home){
        pl_disc(240,395,38,dl_c(D_AM),dl_c(D_AM),1);symbol(&ci_home,240,395,dl_c(D_FACE));return;
    }
    if(g->c) dl_round("""))
    edit('design.inc',
         ('if(bv.run&&g_prefs.steam_on)pl_steam_gauge','if((bv.run||ctrl_steam_running())&&g_prefs.steam_on)pl_steam_gauge'),
         ('static void pl_shot_page(void){',fragment('chart')+'static void pl_shot_page(void){\n    dial_base();'),
         ('bool o=th_graph;th_graph=true;sc_chart_paint(s,h,bv.run);th_graph=o;', 'pl_plot(h,bv.run,((long_reason||bv.run)&&bv.l2[0])?184:163);'),
         ('fit_label(240,43,17,194','fit_label(240,44,17,194'),
         ('pl_title(240,76,284','pl_title(240,80,284'),
         ('measure(240,111,37,246,bv.big,"s",INK,GOLD);','''int elapsed=ctrl_steam_display_s();
        if(elapsed>=0){
            measure(157,123,37,132,bv.big,"s",INK,GOLD);
            stroke(240,110,240,136,1,PL_EDGE);
            symbol(&ci_steam,285,123,CORAL);
            neo(338,123,26,ctrl_steam_running()?CORAL:SAND,pl_clock_eta(elapsed));
        }else measure(240,123,37,246,bv.big,"s",INK,GOLD);'''),
         ('fit_label(240,143,14,246','fit_label(240,155,15,271'),
         ('md_vis(0,0,479,153)','md_vis(0,0,479,168)'))
    edit('ui_naoken_shot.inc',
         ('static void build_brew(void)', """static int pl_steam_arc(const ctrl_status_t *s);
static void pl_hide_timer(lv_event_t *e){
    (void)e;
    if(ctrl_dismiss_steam())dp_all();
}
static void build_brew(void)"""),
         ('    b_back = dk_back(f, DW_SHOT', '    hot_at(f,326,123,124,48,pl_hide_timer);\n    b_back = dk_back(f, DW_SHOT'),
         ('111, 86, 369, 133','86, 99, 391, 146'),
         ('    bv.run = run;', '''    int timer=ctrl_steam_display_s()+(ctrl_steam_running()?1000:0);
    if(md_chg(&bd,12,(uint32_t)timer,NULL)&&!all)dp_put(86,99,391,146);
    uint32_t gauge=(run||ctrl_steam_running())&&g_prefs.steam_on?
        1u+g_prefs.steam_power*100u+(uint32_t)pl_steam_arc(s):0;
    if(md_chg(&bd,2,gauge,NULL)&&!all)dp_put(240,0,479,239);
    bv.run = run;'''),
         ('49, 84, 431, 154','35, 84, 445, 290'),
         (('        float dur = run ? s->hist_n / 10.0f : h->dur_s, span = sc_span', '\n    }\n    if (all) dp_all();'),"""        float dur=h->dur_s,span=fmaxf(run?20:1,dur);
        int x=73+lroundf(334*dur/span);
        if(md_chg(&bd,5,(uint32_t)lroundf(span*10),NULL)){
            if(!all)dp_put(32,147,449,295);
            md_chg(&bd,6,x,NULL);
        }else if(md_chg(&bd,6,x,&a))dp_put((int)a-15,154,x+7,289);"""))
    lcd=ui/'lcd.inc'
    lcd.write_text(lcd.read_text().split('static void milk_smart(')[0]+fragment('pages'))
    # The scene and all its dirty rectangles already start with face_src.
    # Paint the ring after the cards, also on direct (no PSRAM) draws.
    edit('ui_naoken.c',
         ('    prep_tick(s);','    pl_warm_tick(s);\n    prep_tick(s);'),
         ('static void face_grad_fill(', 'static uint32_t dl_c(int);\nstatic void face_grad_fill('),
         ('NK_DIAL[nk_th()][D_FACE]', 'dl_c(D_FACE)'),
         (('    /* one 1 px column per x, a vertical gradient', '    PF_E(PF_FILL);'),
          '    /* Flat skin uses only chart strokes. */\n'),
         (', *v_theme,', ','),
         ('    v_theme = list_row(box, "테마 설정", ev_theme, NULL);',''),
         ('        set_text(v_theme, T.name);',''),
         ('static void ev_theme(lv_event_t *e){ (void)e;pl_theme_open(M_SYSTEM); }',''))
    edit('ui_naoken_draw.inc',
         (('static void md_arc(', 'static void md_disc('), ''),
         (('    /* the face darkens towards the rim:', '    PF_E(PF_FACE);'),
          '''    lv_draw_rect_dsc_t r;lv_draw_rect_dsc_init(&r);
    r.radius=LV_RADIUS_CIRCLE;r.bg_opa=LV_OPA_COVER;r.bg_color=lv_color_hex(md_c(0x201e1d));
    lv_area_t a={0,0,479,479};lv_draw_rect(md_l,&r,&a);
'''))
    edit('ui_naoken.c',
         (('typedef struct { uint32_t bg, bg2, card, line,', 'enum { M_HOME = 0,'), ''),
         (('static const theme_t *th_cur(void)', '/* ' + '-' * 60 + ' scene background'), ''))
    edit('ui_naoken_dial.inc',
         ('    int t=nk_th();','''    int t=nk_th();
    if(k==D_OKB)k=D_AM;
    if(k==D_OKF||k==D_ACF)k=D_FACE;
    if(k==D_KTOP||k==D_KDN)k=D_WIN;
    if(k==D_KIC)k=D_TXT;'''),
         ('static void dp_paint(int id) { dp_draw_f[id](); }','''static void dial_edge(void);
static void dp_paint(int id){
    if(md_l->draw_buf!=&sc_buf)dl_box(0,0,480,480,0,dl_c(D_FACE));
    dp_draw_f[id]();
    if(id!=M_HOME&&id!=M_BREWING&&id!=M_BRSTEP&&id!=M_BREW&&id!=M_CLOCK)
        dial_edge();
}'''),
         ('dl_put(x, y, al, dl_c(ck), dl_c(D_FACE), &nkt20, s);',
          'dl_text(x, y, al, dl_c(ck), &nkt20, s);'))
    edit('ui_naoken_list.inc',
         ('dl_put(x, y, al, col, dl_c(D_FACE), &nkt20, s);','dl_text(x,y,al,col,&nkt20,s);'),
         ('if(id==M_WATER||id==M_SCALE','if(id==M_WATER||id==M_SCHED||id==M_WIFI||id==M_SCALE'),
         ('static void caramel_row(', 'static void fit_label(int,int,int,int,uint32_t,const char *);\nstatic void caramel_row('),
         ('dl_tc(240,91,D_SUB,gl[cur].sub,324);','fit_label(240,91,16,305,dl_c(D_SUB),gl[cur].sub);'),
         ('dl_t(240,348,0,D_SUB,gl_foot);','fit_label(240,345,14,302,dl_c(D_SUB),gl_foot);'))
    edit('ui_naoken_page.inc',
         ('case M_AOFF:pl_heading("자동 꺼짐");break;', 'case M_AOFF:break; /* title drawn with slider */'),
         ('dl_box(97,100,286,1,0,dl_c(D_LINE)); gk_draw(&ov, ov_back); if (ov_fn) ov_fn();',
          '''if(!ov_fn)dl_box(97,100,286,1,0,dl_c(D_LINE));
    gk_draw(&ov,ov_back);if(ov_fn)ov_fn();dial_edge();'''))
    prof=ui/'ui_naoken_prof.inc'
    prof.write_text(prof.read_text().split('static void prof_values(void)')[0]+fragment('profiles'))
    edit('ui_naoken_run.inc',
         (('static void run_page(void)', 'static void run_over('),'static void run_page(void);\n'))
    edit('ui_naoken.c',
         (('static lv_obj_t *ao_k[6]', 'static void gb_line('),''),
         (('static void ao_values(void)', 'static void ev_ao_scr('),
          'static void idle_page(void),idle_controls(lv_obj_t *);\nstatic void ao_values(void){if(cur==M_AOFF)dp_all();}\n'),
         (('    lv_obj_t *f = gp_new(M_AOFF,', 'static void rebuild_all(void);'),'''    lv_obj_t *f=gp_new(M_AOFF,ev_ao_back,&dm_home,false,ev_to_home,&dm_check,ev_ao_back,idle_page);
    idle_controls(f);
}
'''))
    # A profile editor must retain the return path to its unsaved draft.
    edit('ui_naoken_preinf.inc',
         ('static void pi_values(void){if(cur==M_PREINF)dp_all();}', '''static void pi_values(void){
    if(cur!=M_PREINF)return;
    pl_sync_keys(pl_gp[M_PREINF],true,pi_mode==0&&pi_from==M_PLSET,false);
    dp_all();
}'''))
    edit('design.inc',
         ('dl_tc(240,94,D_SUB,pi_mode?"프로필 편집":g_profiles[g_prefs.profile].name,302);',
          'fit_label(240,93,16,300,SAND,pi_mode?"프로필 편집":g_profiles[g_prefs.profile].name);'),
         ('dl_put_max(387,y,2,!pi_w.end&&i>1?SAND:GOLD,value,146);',
          'row_label(387,y,true,146,!pi_w.end&&i>1?SAND:GOLD,value);'),
         ('    pl_solo();\n}\nstatic void pl_pi_row','''    if(pi_mode==0&&pi_from==M_PLSET){
        dl_wing(DW_COM,false,&dm_back,false);dot(240,395,38,GOLD);symbol(&ci_home,240,395,NIGHT);
    }else pl_solo();
}
static void pl_pi_row'''),
         ('pl_move_solo(dk_wing(f,DW_COM,false,ev_pi_back));','''pl_gp[M_PREINF].back=dk_wing(f,DW_COM,false,ev_pi_back);
    pl_gp[M_PREINF].mid=pl_key(f,240,395,38,ev_to_home);'''),
         ('dl_text(x,160,0,dl_c(on?D_OKF:D_SUB),&nkt20,','neo(x,160,18,on?NIGHT:SAND,'),
         ('dl_text(x,214,0,dl_c(lit?D_OKF:D_SUB),&nkt20,','neo(x,214,18,lit?NIGHT:SAND,'),
         ('dl_t(84,265,1,D_TXT,"보일러");','row_label(84,265,false,124,INK,"보일러");'),
         ('dl_t(392,265,2,D_SUB,"꺼짐");','row_label(392,265,true,124,SAND,"꺼짐");'),
         ('dl_t(84,313,1,D_TXT,"스팀");','row_label(84,313,false,64,INK,"스팀");'),
         ('dl_t(298,313,0,D_TXT,"예약");','neo(298,313,18,INK,"예약");'),
         ('dot(PL_MID,PL_ACTION,PL_RADIUS,GOLD);dl_icon(&dm_check,PL_MID,PL_ACTION,NIGHT);',
          'dot(PL_MID,PL_ACTION,38,GOLD);symbol(&ci_confirm,PL_MID,PL_ACTION,NIGHT);'),
         ('on?color:0x504b46','on?color:PL_EDGE'),('on?0x211e1c:0xccc4b7','on?NIGHT:SAND'))
    edit('ui_naoken.c',
         ('gp_new(M_INFO, ev_i_back, &dm_check, false, ev_i_back,','gp_new(M_INFO, ev_i_back, &dm_home, false, ev_to_home,'),
         (('static int pn_dy, pn_ax;', 'static void prof_choose(int i)\n{'),fragment('drag')),
         ('    if(n<2)return;\n    if(p_tab==TAB_HIST)p_hk=', '    if(n<2)return;\n    d%=n;if(!d)return;\n    if(p_tab==TAB_HIST)p_hk='))
    edit('ui_naoken_run.inc',
         ('static void run_over(void) { dn_draw(&run_n); }','static void run_over(void);'))
    edit('design.inc',
         ('    bool slider=pl_slider_active();\n    for(int i=0;i<5;i++)',"""    pl_sync_keys(pl_gp[M_NUM],true,settings_number(),false);
    bool slider=pl_slider_active();
    for(int i=0;i<5;i++)"""),
         ('pl_move_solo(dk_wing(f,DW_COM,false,ev_num_back));',"""pl_gp[M_NUM].back=dk_wing(f,DW_COM,false,ev_num_back);
    pl_gp[M_NUM].mid=pl_key(f,240,395,38,settings_number_home);"""))
    edit('ui_naoken.c',
         (('static void cl0(void)', 'static void ev_cl(lv_event_t *e)'), """static void alarm_level(float v){
    if(v>=0&&v<6)cl_set((int)v);
}
static void ev_cl_alarm(lv_event_t *e){
    (void)e;
    int index=0;
    while(index<5&&CL_L[index]<g_prefs.clean_alarm_l)index++;
    num_open("세척 알림","L",0,5,1,0,index,alarm_level,NULL);
}
"""),
         ('static void pi_flush(void);','static void idle_end(void);\nstatic void pi_flush(void);'),
         ('    cur = id;', '    if(cur==M_AOFF&&id!=M_AOFF)idle_end();\n    cur = id;'),
         ('    case M_RUN: update_run(s); break;', '    case M_AOFF:idle_tick();break;\n    case M_RUN: update_run(s); break;'))
    edit('ui_naoken_run.inc',
         ('90, 108, 390, 134','73, 110, 407, 144'),
         ('160, 154, 320, 212','130, 162, 350, 241'),
         ('80, 228, 400, 255','67, 259, 413, 293'),
         ('115, 276, 366, 284','111, 310, 369, 320'),
         ('70, 206, 410, 233','54, 206, 426, 242'),
         ('70, 238, 410, 265','60, 246, 420, 280'),
         (('    dn_set(&run_n.ned,', '\n}'), """    float part=run_kind==3?s->pressure/12.f:s->clean_left_s/300.f;
    int angle=ru.win?lroundf(360*fmaxf(0,fminf(1,part))):-1;
    int before=(int)run_n.ned;
    if(before!=angle&&before>=0&&angle>=0){
        for(int a=before<angle?before:angle;a<=(before>angle?before:angle);a+=5)dp_inv_ray(a);
        dp_inv_ray(before>angle?before:angle);
    }
    run_n.ned=angle;"""))
    with lcd.open('a') as out:
        out.write(fragment('autooff')+fragment('clean'))
    from lcd_cleanup import clean_caramel
    clean_caramel(ui)
    # Install optional Smart goals on the Caramel device path only.
    from smart_goals import with_goals, DEVICE
    model=fw/'src/core/mk_smart.c'
    model.write_text(with_goals(model.read_text(), DEVICE))
    edit('ui_naoken.c',
         ('static float run_dose(void) { return ctrl_shot_dose(); }',fragment('smart')),
         ('s->paddle_mode ? "" : pr->name','s->paddle_mode ? "" : pl_smart_shot ? "스마트 추출" : pr->name'),
         ('    last_act = s->act;', '    if(s->act!=ACT_BREW)pl_smart_shot=false;\n    last_act = s->act;'))
    edit('ui_naoken_shot.inc',
         ('if (run && !s->paddle_mode && !strcmp(t, "추출 중")', 'if (run && !pl_smart_shot && !s->paddle_mode && !strcmp(t, "추출 중")'),
         ('    if (!run && h && h->name[0]) L2_ADD', """    if (run && pl_smart_shot && !s->paddle_mode) {
        if(pl_targets==PL_BOTH_GOALS)snprintf(l2,n,"%.0f초 · %g g",(double)g_prefs.sm_s,(double)tg);
        else if(pl_targets==PL_TIME_GOAL)snprintf(l2,n,"%.0f초 도달 시 정지",(double)g_prefs.sm_s);
        else if(pl_targets==PL_WEIGHT_GOAL)snprintf(l2,n,"%g g 예측 정지",(double)tg);
        else snprintf(l2,n,"직접 정지");
        return;
    }
    if (!run && h && h->name[0]) L2_ADD"""))
    edit('pl_native.inc',
         ('"목표 시간 · 초"', '"목표 시간"'), ('"목표 무게 · g"', '"목표 무게"'),
         ('{ brew_screen_owned = true; show(M_BREW); }', """{
        pl_smart_shot=true;
        pl_smart_grams=pl_targets&PL_WEIGHT_GOAL ? g_prefs.sm_g : 0;
        brew_screen_owned=true; show(M_BREW);
    }"""))
    edit('touch.inc',
         (('unsigned pl_smart_targets(', 'static void pl_build_aux('),fragment('smart_start')),
         ('static void pl_build_aux(void){','static void pl_build_aux(void){\n    pl_load_goals();'))
    edit('design.inc',
         ('    }else if(pl_heat_key()){','    }else if(pl_goal_bit()){pl_goal_switch();\n    }else if(pl_heat_key()){'),
         ('    if(N.set==set_tw&&!g_prefs.scale_off){','    if(pl_goal_bit()){pl_goal_toggle();return;}\n    if(N.set==set_tw&&!g_prefs.scale_off){'),
         ('vis(pl_heat_area,pl_heat_key()||N.set==set_tw);','vis(pl_heat_area,pl_heat_key()||N.set==set_tw||pl_goal_bit());'),
         ('pl_heat_area=dk_area(f,240,125,180,44','pl_heat_area=dk_area(f,240,125,190,44'))
    edit('touch.inc',
         (('    dk_area(f,240,145,252,50,pl_manage', '    dk_wing(f,DW_COM,false,ev_p_back);'),'''    lv_obj_t *z=dk_area(f,240,218,476,200,NULL,NULL);
    lv_obj_add_flag(z,LV_OBJ_FLAG_PRESS_LOCK);
    lv_obj_add_event_cb(z,ev_p_swipe,LV_EVENT_ALL,NULL);
'''),
         ('mk_dose()+0.5f*delta','(pl_weight_paused?g_prefs.tw_last:mk_dose())+0.5f*delta'))
    edit('ui_naoken.c',('static float run_dose(void){','static bool pl_weight_paused;\nstatic float run_dose(void){'))
    edit('ui_naoken_home.inc',('else if (i == 1) set_tw(hp.tw);','''else if(i==1){
        if(g_prefs.target_weight>0){pl_weight_paused=false;set_tw(hp.tw);}
        else{
            if(hp.tw>0)g_prefs.tw_last=hp.tw;
            pl_weight_paused=hp.tw>0;
        }
    }'''))
    edit('design.inc',
         ('static lv_obj_t *pl_num_classic',fragment('steam_pages')+'static lv_obj_t *pl_num_classic'),
         ('    vis(pl_slider_area,slider);','    vis(pl_slider_area,slider);\n    for(int i=0;i<3;i++)vis(pl_steam_zones[i],pl_steam_editor());'),
         ('static void pl_num_controls(lv_obj_t *f){','static void pl_num_controls(lv_obj_t *f){\n    pl_steam_swipes(f);'),
         ('dial_base();pl_heading(pl_limit_key()?"패들 설정":N.set==bs_ri_set?"램프업 시간":N.title);','''dial_base();pl_heading(pl_limit_key()?"패들 설정":N.set==bs_ri_set?"램프업 시간":N.title);
    if(pl_steam_editor()){
        bool timed=N.set==pl_purge_edit;
        dl_box(timed?228:223,86,timed?6:16,6,3,timed?PL_DIM:CORAL);
        dl_box(timed?241:246,86,timed?16:6,6,3,timed?CORAL:PL_DIM);
        if(timed)neo(240,125,16,SAND,"웹에서 짧은 스팀을 누르면 적용됩니다");
    }'''))
    generate(ui)
