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
sub('design','pl_heading(N.title);','pl_heading(pl_limit_key()?"패들 설정":N.title);')
sub('design','(steam?0xff9769:0xffcc78)','GOLD')
sub('design','uint32_t label=on?0x24180f:INK;','uint32_t label=on?NIGHT:INK;')
sub('design','if(on)dl_frame(150,103,180,44,22,0xffe0af,1);','')
sub('design','N.set==set_tw&&!pl_slider_active()','N.set==set_tw')
sub('design','pl_weight_text(125);','''uint32_t fg=N.v>0?NIGHT:INK;
        dl_box(150,103,180,44,22,N.v>0?GOLD:pl_surface(0x4a4239));
        dl_icon(&dm_power20,179,125,fg);
        neo(256,125,18,fg,N.v>0?"목표 끄기":"목표 켜기");''')
sub('design','if(!pl_heat_key())return;', '''if(N.set==set_tw){num_apply(N.v>0?0:g_prefs.tw_last>0?g_prefs.tw_last:36);return;}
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
