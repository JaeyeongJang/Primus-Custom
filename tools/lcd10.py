"""Integrate the KD360X LCD with the extracted Naoken UI. No controller edits."""

def apply_lcd(root, fw):
    ui = fw/'src/ui'
    for name in ('lcd.inc','glyphs.h','touch.inc','cards.inc'):
        (ui/name).write_bytes((root/'firmware/lcd'/name).read_bytes())

    def splice(s, start, end, replacement):
        a=s.index(start)
        b=s.index(end,a)
        return s[:a]+replacement+s[b:]

    more=ui/'ui_naoken_more.inc'
    s=more.read_text()
    def block(a,b):
        i=s.index(a)
        return s[i:s.index(b,i)]
    # Native card storage and smart-start preconditions, separated from obsolete widgets.
    legacy=block('typedef struct { uint8_t used; char name[100]', 'static const char *bn_date')
    legacy+=block('static void bean_edit(int i)', 'static void ev_bn_add')
    legacy+=block('static void be_dose(float v)', 'static void bean_apply(')
    legacy+=block('static void sm_set_g(float v)', '/* the page as on the reference web simulator: targets')
    (ui/'pl_native.inc').write_text(legacy.replace('BC','PLBC'))
    s=splice(s,'    static md_dirty_t d;   /* only what changed: the hand','\n}', '''    static uint32_t last;
    int64_t ct = 0;
    hal_clock(&ct);
    uint32_t k = md_hs(ck.date)^md_hs(ck.time)^md_hs(ck.next)^md_hs(ck.temp)^(uint32_t)ct^(ck.warn?0x80000000u:0);
    if(k!=last){ last=k;dp_all(); }''')
    more.write_text(s)
    prof=ui/'ui_naoken_prof.inc'
    s=prof.read_text()
    s=splice(s,'    /* 2026-12-26 [사용자 제공 "즐겨찾기 프로필 히스토리','\n}', '    dp_all();')
    prof.write_text(s)
    brew=ui/'ui_naoken_brewing.inc'
    s=brew.read_text()
    s=s.replace('static lv_obj_t *bw_rd[8];','static lv_obj_t *pl_back,*pl_mid,*bw_rd[18];')
    s=splice(s,'        WV_T(1, wv.l0,','    } else {\n        for (int i = 0; i < bw_rdn;', '''        vis(pl_back,false); vis(pl_mid,false);
        wv.can=bw_can_start(); wv.fl=s->act==ACT_FLUSH;
        uint32_t info=md_hs(l1)^kv^(uint32_t)p->temp<<16^(wv.can<<2)^wv.fl;
        if(md_chg(&wd,4,info,NULL))all=true;
        if(md_chg(&wd,1,md_hs(l0),NULL)&&!all)dp_put(180,147,300,195);
''')
    s=s.replace('vis(bw_o_cells, run);','vis(bw_o_cells, run);vis(pl_back,true);vis(pl_mid,true);')
    brew.write_text(s)
    # Keep all eight themes. Default to warm dark amber for the native running
    # screens and editors too, without replacing their layout or input handlers.
    theme=ui/'nk_dial_theme.h'
    colors="""1c1a19 2c2825 141211 605041 564839 d9cbb6 d9cbb6 94795e fff4dc
              f0d193 f0d193 f0d193 f1956a f0d193 211d1a f0d193 211d1a 483729
              291f19 30271f fff4dc f1f2e6 efd194 fff5dc d9ceba 716150 fff5dc
              a3917d 514c43 574635 785b3c ff9378 f1956a""".split()
    data=theme.read_text()
    old=next(line for line in data.splitlines() if '/* 앰버 */' in line)
    assert len(colors)==old.count('0x')
    theme.write_text(data.replace(old,'    { '+', '.join('0x'+x for x in colors)+' },   /* 앰버 */'))
    draw=ui/'ui_naoken_draw.inc'
    draw.write_text(draw.read_text().replace('g_prefs.theme == 1 ? TH_CREAM :',
        'g_prefs.theme == 1 ? 6 : g_prefs.theme == 6 ? TH_CREAM :'))
    main=ui/'ui_naoken.c'
    s=main.read_text().replace('{ "크림", th1 }','{ "크림", th6 }').replace('{ "앰버", th6 }','{ "앰버", th1 }')
    s=s.replace('M_PORD, M_N };','M_PORD, M_PLTEMP, M_N };').replace('"ProfileOrder" };','"ProfileOrder", "Temperature" };')
    s=s.replace('#include "ui_naoken_ring.inc"', '#include "pl_native.inc"\n#include "lcd.inc"\n#include "cards.inc"\n#include "touch.inc"\n#include "ui_naoken_ring.inc"')
    s=s.replace('case M_HOME: update_home(s); break;', '''case M_HOME: pl_home_update(s); break;
    case M_SMART: case M_PLTEMP: pl_aux_update(); break;''')
    s=s.replace('case M_PROF: prof_values(); break;', 'case M_PROF: prof_values(); break;\n    case M_BEANS: case M_BEANE: dp_all(); break;')
    a=s.index('static void (*const BUILD_ALL[]')
    b=s.index('};',a)
    builds=s[a:b].replace('build_home,','pl_build_home, pl_build_aux, pl_build_cards,').replace('build_prof,','pl_build_prof,').replace('build_clock,','pl_build_clock,').replace('build_brewing,','pl_build_brew,')
    s=s[:a]+builds+s[b:]
    s=s.replace('case M_PROF: {\n        /* work log 122',"""case M_PROF: {
        static bool flushing;
        if(flushing!=(s->act==ACT_FLUSH)){flushing=s->act==ACT_FLUSH;dp_put(283,345,360,422);}
        /* work log 122""")
    main.write_text(s)
