"""Apply the local LCD actions and their UI prerequisites."""
import re

def apply_local(fw, replace):
    ui=fw/'src/ui'
    def patch(file, pairs):
        f=ui/file
        data=f.read_text(encoding='utf8')
        for old,new in pairs:
            data=replace(data, old, new)
        f.write_text(data,encoding='utf8')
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
