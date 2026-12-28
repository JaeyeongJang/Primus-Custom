"""Apply the local allowlisted request handler and LCD styling to the private build tree."""
from pathlib import Path
import re

def edit(root, fw, s, replace):
    a=s.index('    char cmd[8]; float v =')
    b=s.index('    if (c == UI_RM_BSET || c == UI_RM_BTMP)',a)
    s=s[:a]+(root/'firmware/commands.inc').read_text(encoding='utf8')+s[b:]
    a=s.index('    bool go = c == UI_RM_START')
    b=s.index('    if (c == UI_RM_PSET || c == UI_RM_PADD',a)
    s=s[:a]+'''    if (c == UI_RM_PSET) code = ui_naoken_remote(UI_RM_PSET,v,false,&why);
    else if (c == UI_RM_BSET) code = ui_naoken_remote(UI_RM_BSET,v,false,&why);
    else code = "bad";
'''+s[b:]
    s=replace(s,'if (v == on) return;', 'if (!v) ctl = false;\n    if (v == on) return;')
    s=replace(s,'MP.ctl = ctl ? 1 : 0;', 'MP.ctl = 0;')
    s=replace(s,'ctl = v; mp_save();','ctl = v;')
    s=replace(s,'pb->origin[0] && strcmp(pb->origin, org) && rq->client_ip != 0x7f000001u','strcmp(pb->origin, org)')
    # Keep the bundled Naoken legacy controls hidden. The dashboard reads permission from /info.
    s=s.replace('ctl && (se->uid == 0 || mp_find(se->uid) >= 0)', 'false')
    ui=fw/'src/ui'
    def patch(file, pairs):
        f=ui/file
        data=f.read_text(encoding='utf8')
        for old,new in pairs:
            data=replace(data, old, new)
        f.write_text(data,encoding='utf8')
    patch('ui_naoken.c',[
        ('static void mi_ctl_on(void)', '''void pl_show_receipt(int number)
{
    char line[24];
    snprintf(line,sizeof line,"WEB TEST  %03d",number);
    home_msg(line);
}
static void mi_ctl_on(void)'''),
        (r'연결된 계정이 웹에서\n목표 온도와 추출 시작·정지를\n조작할 수 있습니다. 허용할까요?',r'프로필 저장·선택과 저울 영점을\n웹에서 허용할까요?\n추출은 머신에서만 시작합니다.'),
        ('bool pdata = cmd == UI_RM_PSET;', 'bool pdata = cmd == UI_RM_PSET;\n    if (pdata && ask_o) RM_NO("popup", "확인 창이 열려 있습니다");')])
    patch('ui_naoken.c', [('static void rm_tick(const ctrl_status_t *s)\n{',
        (root/'firmware/actions.inc').read_text()+'\nstatic void rm_tick(const ctrl_status_t *s)\n{')])
    # Keep all eight choices. Slot 1 is the factory default, slot 3 now selects deep green.
    patch('ui_naoken.c', [
        ('{ "딥 그린", th1 }', '{ "딥 그린", th3 }'),
        ('{ "크림", th3 }', '{ "크림", th1 }'),
        ('if (h_msg_until && h_msg_txt[0]) return h_msg_txt;', 'if (!e && h_msg_until && h_msg_txt[0]) return h_msg_txt;')])
    patch('ui_naoken_draw.inc', [('return g_prefs.theme < NK_THEMES ? g_prefs.theme : 0;',
        'return g_prefs.theme == 1 ? TH_CREAM : g_prefs.theme == TH_CREAM ? 1 : g_prefs.theme < NK_THEMES ? g_prefs.theme : 0;')])
    f=ui/'nk_dial_theme.h'
    line=next(l for l in f.read_text(encoding='utf8').splitlines() if '/* 크림 */' in l)
    palette='fff7e9 253b37 d6cab5 b3a48e 55736a 655a4e d0dfd7 93aea2 273a35 e9bc72 85501e ffda92 bc472d 246452 ffffff 254f40 ffffff fffdf7 c7b79f e8ddc8 244b40 29493c 16615b 254638 524736 625242 e3d3bc 998a71 43685b 365749 74aaa0 a32617 d86b38'.split()
    assert len(palette)==len(re.findall('0x[0-9a-f]+',line))
    patch('nk_dial_theme.h',[(line,'    { '+', '.join('0x'+x for x in palette)+' },   /* 크림 */')])
    patch('ui_naoken_home.inc',[
      ('dl_frame(190, 56, 100, 24, 12, dl_c(D_LINE), 2); dl_t(240, 68, 0, D_TXT, h_flow() ? "유량" : "압력");',
       'dl_box(188, 55, 104, 26, 13, dl_c(D_WIN)); dl_text(240, 68, 0, dl_c(D_AMW), &nkt20, tr(h_flow() ? "유량" : "압력"));')])
    patch('ui_naoken_dial.inc',[
      ('int n = w->n(); dl_box(w->x, w->y, w->w, w->h, 16, dl_c(D_WIN));','int n = w->n(); bool cards = nk_th()==TH_CREAM && n==3; if (!cards) dl_box(w->x, w->y, w->w, w->h, 16, dl_c(D_WIN));'),
      ('if (i) dl_box(x0, w->y, 1, w->h, 0, dl_c(D_WLN));','if (cards) dl_box(x0+2,w->y,x1-x0-4,w->h,18,dl_c(D_WIN)); else if (i) dl_box(x0, w->y, 1, w->h, 0, dl_c(D_WLN));')])
    return s
