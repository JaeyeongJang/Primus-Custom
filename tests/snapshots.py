"""Host-side test of the new C routes with Naoken's own structs, query parser and JSON writer."""
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
fw = root / 'build/diagnostic/naoken_fw'
src = (fw / 'src/web/nk_mirror.c').read_text(encoding='utf8')
def between(a, b):
    start = src.index(a)
    return src[start:src.index(b, start)]
p = root / 'build/route-test.c'
p.write_text(r'''
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <stdarg.h>
#include <assert.h>
#include "ctrl.h"
#include "prefs.h"
#include "profiles.h"
#include "fw_mirror.h"
enum { R_404, R_PL_INFO, R_PL_HISTORY };
static struct { int kind; } Q;
#define PJS_N 8192
static char *pjs;
prefs_t g_prefs;
mk_scale_rec_t g_scale_rec;
bool mk_scale_registered(void) { return true; }
bool nk_mirror_ctl(void) { return true; }
int nk_mirror_viewers(void) { return 1; }
void *hal_psram_alloc(size_t n) { return calloc(1,n); }
void hal_psram_free(void *p) { free(p); }
bool ctrl_steam_running(void) { return false; }
unsigned pl_smart_targets(void) {return 1;}
int ui_naoken_web_screen(void) { return 1; }
int hal_scale_link(char *k,int n,int *bat) { snprintf(k,n,"Bookoo"); *bat=75; return 2; }
int hal_scale_stage(int *e) { *e=0; return 6; }
bool hal_scale_sample(hal_scale_sample_t *s) { *s=(hal_scale_sample_t){.t=123,.seq=93,.tare_t=110,.g=0.1f}; return true; }
uint32_t hal_millis(void) { return 159; }
void hal_heap_internal(size_t *x,size_t *y,size_t *z) {}
size_t hal_psram_size(size_t *x,size_t *y) {return 0;}
int pl_wifi_rssi(void) { return -58; }
bool h_loaded=false, g_nk_safe=false;
static mk_shot_t arr[20], *H=arr;
static int hn=1, Hslot[20]={11};
static uint32_t Hseq[20]={119};
typedef struct { mk_shot_t s; uint32_t seq; } hs_file_t;
#define SHOT_MAGIC 123
static void hs_key(char *key,size_t n,int slot){snprintf(key,n,"hs%02d",slot);}
static int reads=0;
bool hal_store_load(const char *key,void *buf,size_t n) {
    reads++;
    assert(!strcmp(key,"hs11"));
    hs_file_t *h=buf; h->s.magic=SHOT_MAGIC; h->seq=118; return true;
}
#include "history.inc"
''' + between('static const char *qget(', 'static const char *cookie_value(') + '''
#include "monitor.inc"
''' + between('typedef struct { char *o; size_t cap, n; } wb_t;', '/* work log 594: the point arrays') + r'''
#include "format.inc"
static ctrl_status_t s;
static void call(const char *p,const char *q) {
    fw_mreq_t r={0}; snprintf(r.path,sizeof r.path,"%s",p); snprintf(r.query,sizeof r.query,"%s",q);
    pl_capture(&r,&s);
    char out[FW_MIRROR_OUT]={0}; wb_t b={out,sizeof out,0};
    pl_format(&b);
    assert(b.n<sizeof out-1); puts(out);
}
int main(void) {
    snprintf(g_scale_rec.name,sizeof g_scale_rec.name,"저울 <테스트>");
    strcpy(g_prefs.wifi_pw,"must-not-be-returned");
    g_scale_rec.model=1;
    s.act=ACT_BREW;s.state=MS_READY;s.paddle=NAN;
    call("/info","");
    call("/history","slot=11"); assert(!reads);
    s.act=ACT_NONE;
    call("/history","slot=11"); assert(reads==1);
    h_loaded=true; H[0].n=480; strcpy(H[0].name,"Test");
    for (int j=0;j<480;j++){H[0].t[j]=j*10;H[0].p[j]=65535;H[0].spk[j]=255;}
    call("/info","");
    call("/history","slot=11&from=320");
    call("/history","slot=19");
    assert(reads==1);
    free(pjs);
}
''', encoding='utf8')
exe = root / 'build/test-snapshots'
subprocess.run(['gcc','-std=c11','-I',fw/'src/core','-I',fw.parent/'fw_common/src','-I',root/'firmware',p,'-o',exe],check=True)
body = subprocess.check_output([exe]).decode()
assert 'must-not-be-returned' not in body
info,busy,cold,indexed,hot,empty = map(json.loads,body.splitlines())
assert 'slots' not in info and indexed['slots']==[0]*11+[119]+[0]*8
assert info['sm_goals']==1
assert info['tare_g']==0.1 and info['tare_ms']==110 and info['frames']==93
assert info['paddle'] is None and info['battery']==75 and info['registered']=='저울 <테스트>' and info['age_ms']==36
assert busy['err']=='busy' and cold['seq']==118 and hot['seq']==119 and len(hot['points'])==160
assert hot['points'][-1]==[4790,65535,0,0,255] and empty['empty']
print('PASS C snapshot JSON, scale, invalid sensor, credential exclusion, idle-only disk reads, 480-point history')
