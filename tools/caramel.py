"""Install the native Caramel skin after the shared Naoken adapter.
The browser's comparison tab keeps its original LVGL skin.
"""
from pathlib import Path
from io import BytesIO
import sys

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
    edit('ui_naoken_dial.inc',('static uint32_t dl_c(int k) { return NK_DIAL[nk_th()][k]; }','''static uint32_t dl_c(int k) {
    if(nk_th()==6)switch(k){
        case D_FACE:return 0x1b1410;case D_WIN:return 0x30261f;case D_LINE:return 0x604c3c;
        case D_SUB:case D_WSUB:return 0xcebaa7;case D_TXT:return 0xfff5e4;
        case D_AM:case D_AMT:case D_ACC:return 0xffc283;case D_NED:return 0xff936e;
    }
    return NK_DIAL[nk_th()][k];
}'''))
    edit('lcd.inc',('0xa6d4c7','0xded392'),('nk_th()==6?amber:', 'nk_th()==6?dl_c(D_WIN):'),
         ('0x936a43','dl_c(D_LINE)'),('0x211d1a','NIGHT'),
         (('static void pl_steam_gauge','static int pl_boiler_arc'),''),
         (('static void pl_boiler_gauge','static void milk_smart'),
          'static void pl_next(int,int,int);\n'+fragment('face')+fragment('brew')))
    edit('touch.inc',
         ('static void pl_build_home(void){',"""static void pl_profile_tap(lv_event_t *e){
    if(cur==M_HOME&&hv.pf&&!ask_o&&!so_on&&!g_nk_safe&&ctrl_status()->act==ACT_NONE)ev_h_prof(e);
}
static void pl_build_home(void){"""),
         ('240,216,320,88,ev_bw_cells','240,265,356,128,ev_bw_cells'),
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
         (('static void pl_glass(', 'static void pl_rim_hit'),fragment('input')+'static void pl_bw_overlay(void){}\n'),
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
    edit('rim.inc',(('        uint32_t hold=', '            edge.active=false;\n            if(edge.kind==EDGE_STEAM)hw_tap'),
         '        if(c==LV_EVENT_RELEASED||hal_millis()-edge.start>=PL_HOME_HOLD_MS){\n'),
         ('1+roundf(6*f)','fmaxf(1,roundf(7*f))'))
    edit('ui_naoken_brewing.inc',
         ('i = wv.w0 + (q.x - 80) * n / 320;',"""j = (int)floorf((q.x-240)/89.f+n/2.f);
    if (j<0 || j>=n || abs(q.x-(240+(2*j-n+1)*89/2))>=41 || hal_touch_count()>1) return;
    int i=wv.w0+j;"""),
         ('g_prefs.br_preset > 2 ? 0 : (g_prefs.br_preset + 3 + d) % 3','(g_prefs.br_preset + 3 + d) % 3'),
         (('    { lv_obj_t *z = dk_area(f, 240, TL_Y-4','    dk_area(f, 60, 189, 40, 72'),''),
         ('350, 127, 44, 44','350, 118, 44, 44'),('403,127,44,44','403,118,44,44'),
         ('dp_put(80 + 320 * j / n, 172, 80 + 320 * (j + 1) / n - 1, 231)','dp_put(58,268,422,282)'),
         ('dp_put(160, 104, 320, 154)','dp_put(77,95,401,183)'),
         ('dp_put(240 - hw, (y) - 12, 240 + hw, (y) + 13)','dp_put(65,32,415,185)'),
         ('    if (all) dp_all();\n}', '''    if (!all && md_chg(&wd,6,md_hs(fmt("%.0f",(double)s->t_gp)),NULL)) dp_put(310,95,424,150);
    if (all) dp_all();
}'''))
    edit('ui_naoken_list.inc',('(cur==M_DIAG?5:4)','5'),('(cur==M_DIAG?38:52)','(cur==M_DIAG?38:45)'))
    edit('scroll.inc',('cur==M_PLSET?112:cur==M_DIAG?131:114','cur==M_DIAG?131:111'),
         ('cur==M_PLSET?53:GL_H','GL_H'),('226:218','226:223'),('190:id==M_PLSET?212:208','190:226'))
    edit('themes.inc',('PL_SLIDER_Y=248','PL_SLIDER_Y=266'),
         (('    return pl_home_layout&&','\n}'),'    return true;'),
         ('vis(pl_layouts[i],layout)','vis(pl_layouts[i],layout&&i==2)'),
         (('static void pl_theme_colors','static void pl_theme_page'),'''static void pl_theme_colors(void){
    for(int i=0;i<NK_THEMES;i++){
        int x=111+86*(i%4),y=194+88*(i/4);
        bool chosen=i==nk_th();
        tile(x,y,80,80,17,PL_CARD,chosen?GOLD:PL_EDGE);
        dot(x,y-10,16,i==6?0xffc283:NK_DIAL[i][D_AM]);
        neo(x,y+21,15,chosen?GOLD:INK,i==6?"캐러멜":NK_TH_NAME[i]);
        if(chosen)pl_theme_check(x+24,y-23);
    }
}
static void pl_theme_layouts(void){
    neo(240,187,18,INK,"온도 · 스팀 · 압력/유량 · 무게");
    stroke(130,219,350,219,6,PL_DIM);stroke(130,219,269,219,6,GOLD);
    dot(269,219,13,GOLD);dot(269,219,5,NIGHT);
    neo(240,252,18,SAND,"슬라이더");
    tile(240,312,292,48,24,PL_CARD,PL_EDGE);
    neo(216,312,18,INK,"홈 온도 표시");pl_next(355,312,1);
}
'''), ('240,324,294','240,312,294'),
         ('157+166*(i%2),171+51*(i/2),158,44','111+86*(i%4),194+88*(i/4),80,80'),
         ('테마 설정','커스터마이즈'),
         ('    pl_solo();','    dl_wing(DW_COM,false,&dm_back,false);dot(240,395,38,GOLD);dl_icon(&dm_home,240,395,NIGHT);'),
         ('pl_move_solo(dk_wing(f,DW_COM,false,pl_theme_back));','dk_wing(f,DW_COM,false,pl_theme_back);pl_key(f,240,395,38,ev_to_home);'))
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
         ('    pl_solo();\n}\nstatic void pl_index_open','    dl_wing(DW_COM,false,&dm_back,false);dot(240,395,38,GOLD);dl_icon(&dm_home,240,395,NIGHT);\n}\nstatic void pl_index_open'),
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
         (('static void pl_pour_page','static void pl_bs_fields'),'static void pl_pour_page(void){milk_brewing();}\n'),
         ('dk_area(f,120,108,101,58,ev_bs_temp,NULL);','''pl_zone(f,125,111,101,74,PL_BPRE);
    lv_obj_t *rim=pl_zone(f,120,120,240,240,PL_BRIM);
    lv_obj_add_flag(rim,LV_OBJ_FLAG_ADV_HITTEST);
    lv_obj_add_event_cb(rim,pl_rim_hit,LV_EVENT_HIT_TEST,NULL);'''),
         ('pl_field(f,240,248,192,34,3)','pl_field(f,157,255,158,40,3)'))
    (ui/'sliders.inc').write_text((ui/'sliders.inc').read_text().split('static const char *pl_weight_value')[0]+fragment('number'))
    masks(ui)


def masks(ui):
    from fontTools.ttLib import TTFont
    from PIL import ImageFont
    # Reuse the Naoken mask encoder. The font input and output remain local.
    sys.path.insert(0,str(ROOT/'firmware/lcd'))
    from font import generate
    sys.path.pop(0)
    extra='커스터마이즈 캐러멜 슬라이더 보일러 그룹헤드 스팀 온도 압력 유량 패들 목표 프리셋 연동 적심 차 회 주입량 총 램프업 시간 예상 약 동안 붓기 경과 누적 미연결 꺼짐 사용 안 함 뒤로 가기 기본값 시작 고정 불가 끔 임시 편집 프리인퓨전 히스토리 프로필 즐겨찾기 스마트 추출 브루잉 단계 이동 손을 떼면 선택돼요 원하는 방향으로 미세요 저장된 없습니다 아직 기록이 없어요 설정 표시 + - / ° ·'
    def load_face(size):
        src={15:'bRg',18:'cBd',22:'dEb',26:'cBd',29:'dEb',48:'eHv',75:'eHv'}[size]
        f=TTFont(ROOT/'fonts'/(src+'.woff2'))
        stream=BytesIO()
        f.flavor=None
        f.save(stream)
        stream.seek(0)
        return ImageFont.truetype(stream,size*4)
    generate(ui/'glyphs.h',load_face,extra)
