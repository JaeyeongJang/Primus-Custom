"""Wasm indirect calls need an exact signature, including unsupported hardware."""
import re,sys
from pathlib import Path
api=Path('../fw_common/sim_port/fw_dll_api.h').read_text().split('} fw_host_t;')[0]
fields=re.findall(r'^ +([\w *]+?)\s*\(\*(\w+)\)\(([^)]*)\);',api,re.M)
assert len(fields)>70 and fields[-1][1]=='mirror_serve'
with Path(sys.argv[1],'ports.h').open('w') as h:
 for t,k,a in fields:
  print(f'static {t} stub_{k}({a}){{'+('' if t.strip()=='void' else 'return 0;')+'}',file=h)
 print('static fw_host_t host={.abi=FW_DLL_ABI,',file=h)
 for _,k,_ in fields:print(f'.{k}=stub_{k},',file=h)
 print('};',file=h)

# Keep the clean detail concept local to this browser build.
import shutil
ui=Path(sys.argv[1])/'ui'
shutil.copytree('src/ui',ui,dirs_exist_ok=True)
def sub(name,old,new):
 p=ui/(name+'.inc')
 s=p.read_text()
 assert old in s,old
 p.write_text(s.replace(old,new))
sub('themes','PL_SLIDER_Y=248','PL_SLIDER_Y=266')
sub('rim','hp.steam=next=1+roundf(6*f);',
    'hp.steam=next=sim_next?fmaxf(1,roundf(7*f)):1+roundf(6*f);')
sub('design','pl_heading(N.title);','pl_heading(pl_limit_key()?"패들 설정":N.title);')
sub('design','(steam?0xff9769:0xffcc78)','GOLD')
sub('design','uint32_t label=on?0x24180f:INK;','uint32_t label=on?NIGHT:INK;')
sub('design','if(on)dl_frame(150,103,180,44,22,0xffe0af,1);','')
sub('design','N.set==set_tw&&!pl_slider_active()','N.set==set_tw')
sub('design','pl_weight_text(125);','''uint32_t fg=N.v>0?NIGHT:INK;
        dl_box(150,103,180,44,22,N.v>0?GOLD:pl_surface(0x4a4239));
        dl_icon(&dm_power20,179,125,fg);
        neo(256,125,18,fg,N.v>0?"목표 끄기":"목표 켜기");''')
sub('design','if(!pl_heat_key())return;', '''if(N.set==set_tw){
        bool off=N.v>0;
        num_apply(off?0:g_prefs.tw_last>0?g_prefs.tw_last:36);
        remember_pause(off);
        return;
    }
    if(!pl_heat_key())return;''')
sub('design','vis(pl_heat_area,pl_heat_key());','vis(pl_heat_area,pl_heat_key()||N.set==set_tw);')
sub('design','pl_bar_area(f,260,384,80)','pl_bar_area(f,283,384,82)')
sub('design','pl_slider_active()?334:276','pl_slider_active()?343:276')
sub('design','60,316,420,352','60,322,420,361')
sub('design','''    }else if(N.set==set_tw){
        int y=pl_slider_active()?334:125;
        dp_chg(&dirty,2,md_hs(pl_weight_value()),90,y-17,390,y+17);''','')
p=ui/'sliders.inc'
p.write_text(p.read_text().split('static const char *pl_weight_value')[0]+Path(__file__).with_name('details.inc').read_text())

# Only the browser copy offers runs with optional goals. Keep the original
# smart algorithm for paired goals and retain its sensor and time checks.
model=Path('src/core/mk_smart.c').read_text()
def replace_once(s,old,new):
 assert s.count(old)==1,old
 return s.replace(old,new)
model=replace_once(model, 'if (w >= W || (cp > 0 && w + cp >= W)) STOP(2);',
                   'if ((sim_goals & 2) && (w >= W || (cp > 0 && w + cp >= W))) STOP(2);')
model=replace_once(model, '    /* common terms */', '''
    if (sim_goals >= 0 && sim_goals != 3) {
        if ((sim_goals & 1) && el >= T * 1000) STOP(7);
        s->flow = 1.5;
        s->cap = el < 5000 ? 3.0 : 9.0;
        return s->state;
    }
    /* common terms */''')
model=replace_once(model,'s->flow = clampf_(W / T, 0.5, 1.5);',
                   's->flow = sim_goals >= 0 && sim_goals != 3 ? 1.5 : clampf_(W / T, 0.5, 1.5);')
(ui.parent/'sim_smart.c').write_text('extern int sim_goals;\n'+model)
# Keep the history record and both LCDs consistent for the simulated shot.
p=ui/'ui_naoken.c'
s=replace_once(p.read_text(),'static float run_dose(void) { return ctrl_shot_dose(); }',
               '''static float run_dose(void) {
    if(sim_goals>=0&&!ctrl_status()->paddle_mode)return sim_goals&2 ? g_prefs.sm_g : 0;
    return ctrl_shot_dose();
}''')
s=replace_once(s,'s->paddle_mode ? "" : pr->name','s->paddle_mode ? "" : sim_goals>=0 ? "스마트 추출" : pr->name')
s=replace_once(s,'ev_b_again(lv_event_t *e) { (void)e;',
               'ev_b_again(lv_event_t *e) { (void)e; sim_goals=-1;')
p.write_text(s)

# Five rows on the new canvas. The LVGL hit test and fling use the same step.
sub('ui_naoken_list','#define GL_N (cur==M_DIAG?5:4)',
    '#define GL_N ((cur==M_DIAG||sim_next)?5:4)')
sub('ui_naoken_list','#define GL_H (cur==M_DIAG?38:52)',
    '#define GL_H (cur==M_DIAG?38:sim_next?45:52)')
sub('scroll','cur==M_PLSET?53:GL_H','cur==M_PLSET&&!sim_next?53:GL_H')
sub('scroll','return cur==M_PLSET?112:cur==M_DIAG?131:114;',
    'return cur==M_DIAG?131:sim_next?111:cur==M_PLSET?112:114;')
# One LVGL hit surface serves both skins. gl_pick clips to the current viewport.
sub('scroll','id==M_DIAG?226:218,id==M_DIAG?328:380,',
    'id==M_DIAG?226:223,id==M_DIAG?328:380,')
sub('scroll','id==M_DIAG?190:id==M_PLSET?212:208,NULL,NULL);',
    'id==M_DIAG?190:226,NULL,NULL);')
# All four value cells on the new face share the home hold threshold.
# Keep the longer steam gesture on the classic face.
sub('touch','kind==PL_STEAM?PL_STEAM_HOLD_MS:PL_HOME_HOLD_MS',
    '!sim_next&&kind==PL_STEAM?PL_STEAM_HOLD_MS:PL_HOME_HOLD_MS')
# On the new face an unmoved rim hold opens the same editor as a tap.
sub('rim','if(edge.kind!=EDGE_TEMP&&hal_millis()-edge.start>=hold){',
    'if(!sim_next&&edge.kind!=EDGE_TEMP&&hal_millis()-edge.start>=hold){')
sub('rim','}else if(c==LV_EVENT_RELEASED){',
    '}else if(c==LV_EVENT_RELEASED||(sim_next&&hal_millis()-edge.start>=PL_HOME_HOLD_MS)){')
# Share the native sensor preference checks with the layout tab.
sub('touch','''static void pl_sensor(lv_event_t *e){
    int bit=1<<(intptr_t)lv_event_get_user_data(e);''','''static void sim_sensor_bit(int bit);
static void pl_sensor(lv_event_t *e){
    sim_sensor_bit(1<<(intptr_t)lv_event_get_user_data(e));
}
static void sim_sensor_bit(int bit){''')
sub('touch','mk_dose()+0.5f*delta',
    '(sim_next&&sim_weight_paused?g_prefs.tw_last:mk_dose())+0.5f*delta')
sub('ui_naoken_more','clock_wanted(s) && idle >= CLK_IDLE_MS',
    'clock_wanted(s) && (preview_pending || idle >= CLK_IDLE_MS)')
# Keep the outermost keys clear of the circular inset. LVGL hit testing
# and the browser renderer both read this one keypad geometry.
sub('ui_naoken_text','static const int n[3] = { 10, 9, 7 }, y0[3]',
    '''if (sim_next && k >= 0 && k < 26) {
        int row = k < 10 ? 0 : k < 19 ? 1 : 2;
        int first = row == 0 ? 0 : row == 1 ? 10 : 19;
        int count = row == 0 ? 10 : row == 1 ? 9 : 7;
        int pitch = row == 0 ? 40 : 42;
        *x = 240 - count * pitch / 2 + (k - first) * pitch + 2;
        *y = 151 + 46 * row;
        *w = pitch - 4;
        return true;
    }
    static const int n[3] = { 10, 9, 7 }, y0[3]''')
# The native profile store has 32 payload bytes in addition to the editor's
# 24 character limit. Leave an oversized name in the editor for correction.
sub('ui_naoken_more','    if (mk_prof_name_used(b, e_prof))',
    '''    if (sim_next && strlen(b) >= sizeof g_profiles[0].name)
        return "이름은 32바이트 이내 · 한글 10자까지";
    if (mk_prof_name_used(b, e_prof))''')

# Keep the exact discrete choices from each menu behind the shared editor.
p=ui/'ui_naoken.c'
s=replace_once(p.read_text(),'static void ev_ex_react(lv_event_t *e) {', '''
static void sim_reaction(float v){react_set((int)v);}
static void ev_ex_react(lv_event_t *e) {
    if(sim_next){num_open("펌프 반응 속도","",0,2,1,0,g_prefs.pump_react,sim_reaction,NULL);return;}
''')
s=replace_once(s,'static void set_tw(float v)\n{',
               'static void set_tw(float v)\n{\n    remember_pause(0);')
s=replace_once(s,'g_prefs.tw_last = g_prefs.target_weight; set_tw(0);',
               'g_prefs.tw_last = g_prefs.target_weight; set_tw(0); remember_pause(1);')
s=replace_once(s,'static void ev_cl_alarm(lv_event_t *e) {', '''
static void sim_alarm(float v){g_prefs.clean_alarm_l=CL_L[(int)v];}
static void ev_cl_alarm(lv_event_t *e) {
    if(sim_next){
        int i=0;while(i<5&&CL_L[i]!=g_prefs.clean_alarm_l)i++;
        num_open("세척 알림","L",0,5,1,0,i,sim_alarm,NULL);return;
    }
''')
p.write_text(s)
# Theme/language changes recreate every LVGL object, including the duplicate.
s=replace_once(s,'set_text(v_theme, T.name);',
               'set_text(v_theme, T.name); vis(lv_obj_get_parent(v_theme),!sim_next);')
p.write_text(s)
