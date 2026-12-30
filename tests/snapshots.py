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
#include <math.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <stdarg.h>
#include <assert.h>
#include "ctrl.h"
#include "prefs.h"
#include "profiles.h"
#include "fw_mirror.h"
#include "pl_channel.h"
#include "local_web/profile_api.h"
uint32_t pl_settings_read(uint16_t *values) {
    for (int i=0;i<PL_SETTING_COUNT;i++)values[i]=i+1;
    return 1234;
}
enum { R_404, R_PL_INFO, R_PL_HISTORY };
static struct { int kind; } Q;
#define PJS_N 8192
static char *pjs;
prefs_t g_prefs;
mk_scale_rec_t g_scale_rec;
bool mk_scale_registered(void) { return true; }
int nk_mirror_viewers(void) { return 1; }
void *hal_psram_alloc(size_t n) { return calloc(1,n); }
void hal_psram_free(void *p) { free(p); }
bool ctrl_steam_running(void) { return false; }
unsigned pl_smart_targets(void) {return 1;}
static pl_shot_result_t review;
bool ctrl_smart_result(pl_shot_result_t *out) { *out=review;return review.id!=0; }
int ui_naoken_web_screen(void) { return 1; }
int hal_scale_link(char *k,int n,int *bat) { snprintf(k,n,"Bookoo"); *bat=75; return 2; }
int hal_scale_stage(int *e) { *e=0; return 6; }
bool hal_scale_sample(hal_scale_sample_t *s) { *s=(hal_scale_sample_t){.t=123,.seq=93,.tare_t=110,.g=0.1f}; return true; }
static uint32_t now=159;
uint32_t hal_millis(void) { return now; }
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
static int reads=0, writes=0, weight_reads=0, deletes=0;
static uint8_t disk[1200];
static size_t length;
static bool full, bound;
static uint8_t link_data[44];
bool ctrl_history_session(uint32_t v[3]){
    v[0]=1001;v[1]=22;v[2]=6000;return true;
}
void hal_log(const char *text,...) {}
int mk_hist_count(void) { return hn; }
void mk_hist_delete(int k) { assert(k==0);hn--; }
void mk_hist_clear(void) { hn=0; }
bool hal_store_remove(const char *key){
    if(!strncmp(key,"plid",4)){if(!strcmp(key,"plid11"))bound=false;return true;}
    assert(!strncmp(key,"plw",3));deletes++;
    if(!strcmp(key,"plw11"))length=0;
    return true;
}
bool hal_store_save(const char *key,const void *buf,size_t n) {
    if(!strncmp(key,"plid",4)){
        assert(n==sizeof link_data);memcpy(link_data,buf,n);bound=true;return true;
    }
    assert(!strcmp(key,"plw11")&&n<=sizeof disk);
    if(full)return false;
    writes++;length=n;memcpy(disk,buf,n);
    return true;
}
bool hal_store_load(const char *key,void *buf,size_t n) {
    if(!strncmp(key,"plid",4)){
        if(!bound||n!=sizeof link_data)return false;
        memcpy(buf,link_data,n);return true;
    }
    if(!strcmp(key,"plw11")){
        weight_reads++;
        if(!length||length!=n)return false;
        memcpy(buf,disk,n);
        return true;
    }
    reads++;
    assert(!strcmp(key,"hs11"));
    hs_file_t *h=buf; h->s.magic=SHOT_MAGIC; h->seq=118; return true;
}
#include "history.inc"
''' + between('static const char *qget(', 'static const char *cookie_value(') + '''
#include "monitor.inc"
''' + between('typedef struct { char *o; size_t cap, n; } wb_t;', 'static void put_arrs(') + r'''
#include "format.inc"
static ctrl_status_t s;
static void call(const char *p,const char *q) {
    fw_mreq_t r={0}; snprintf(r.path,sizeof r.path,"%s",p); snprintf(r.query,sizeof r.query,"%s",q);
    pl_capture(&r,&s,true);
    char out[FW_MIRROR_OUT]={0}; wb_t b={out,sizeof out,0};
    pl_format(&b);
    assert(b.n<sizeof out-1); puts(out);
}
int main(void) {
    const int32_t limits[]={INT32_MIN,-1,0,1,INT32_MAX};
    char digits[64];
    wb_t b={digits,sizeof digits,0};
    pl_row(&b,false,limits,sizeof limits/sizeof *limits);
    assert(!strcmp(digits,"[-2147483648,-1,0,1,2147483647]"));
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
    uint32_t slots[20],revisions[20];
    assert(!pl_history_index(slots,revisions,false)); /* no cold scan under load */
    assert(pl_history_index(slots,revisions,true)&&pl_history_index(slots,revisions,false));
    s.flow=2.7182818f;s.duty_gp=37.5f;s.stat_water_ml=10000001;
    g_prefs.flush_s=9;g_prefs.hot_water_ml=125;
    call("/info","");
    call("/info","pack=" PL_INFO_TAG);
    call("/info","pack=previous");
    call("/history","slot=11&from=320");
    call("/history","slot=19");
    assert(reads==1 && weight_reads==1);
    float w[480];
    uint8_t valid[60];memset(valid,255,sizeof valid);
    for(int i=0;i<480;i++)w[i]=(float)i/10;
    w[0]=-0.1f;w[10]=NAN;valid[2]&=~1u;w[479]=600;
    pl_history_stage(w,480,valid);
    call("/history","slot=11&from=0"); /* queued, no disk reads */
    assert(weight_reads==1);
    s.act=ACT_BREW;call("/history","slot=11&from=0");
    s.act=ACT_NONE;
    now+=4000;pl_history_flush();assert(!writes);
    now+=100;pl_history_flush();pl_history_flush();assert(writes==1 && length==992);
    assert(bound);
    memset(pl_links,0,sizeof pl_links); /* reboot */
    uint32_t ref[3]={0};
    uint32_t rev=pl_history_identity(11,H,119,ref);
    assert(ref[0]==1001&&ref[1]==22&&ref[2]==6000);
    ref[0]=0;H[0].p[10]--;
    assert(pl_history_identity(11,H,119,ref)!=rev&&!ref[0]);H[0].p[10]++;
    call("/history","slot=11&from=160");
    call("/history","slot=11&from=320");
    assert(weight_reads==4); /* write verification and two more pages */
    uint16_t out[480];
    assert(!pl_history_weights(11,&H[0],118,out,NULL));
    H[0].p[77]--;
    assert(!pl_history_weights(11,&H[0],119,out,NULL)); /* same number, different shot */
    H[0].p[77]++;
    disk[121]^=1;
    assert(!pl_history_weights(11,&H[0],119,out,NULL));
    disk[121]^=1;
    assert(pl_history_weights(11,&H[0],119,out,NULL));
    pl_history_stage(w,480,valid);pl_history_delete(0);
    now+=5000;pl_history_flush();
    assert(writes==1&&!length&&!pl_pending_count&&deletes==1);
    hn=1;full=true;pl_history_stage(w,480,valid);now+=5000;pl_history_flush();
    assert(pl_history_state()==0x101&&writes==1&&!length&&hn==1);
    assert(pl_history_weights(11,&H[0],119,out,NULL)&&out[1]==10);
    full=false;now+=1999;pl_history_flush();assert(writes==1);
    now++;pl_history_flush();assert(writes==2&&length==992&&!pl_history_state());
    now=UINT32_MAX-2000;pl_history_stage(w,480,valid);
    now+=4000;pl_history_flush();assert(writes==2);
    now+=101;pl_history_flush();assert(writes==3);
    pl_history_clear();assert(!length&&deletes==21);
    hn=1; strcpy(H[0].name,"스마트 추출");
    review=(pl_shot_result_t){.id=7,.origin_ms=32000,.stop_ms=29770,.drop_ms=5800,.state=1,
        .stop10=345,.comp100=150,.settled10=INT16_MIN,.seconds=30,.goal10=360,.major=1,.minor=0};
    strcpy(review.reason,"예측 정지");
    pl_history_stage(w,480,valid);
    call("/history","slot=11&from=0");
    pl_history_refresh();assert(pl_settling_slot==11);
    review.state=2;review.settled10=361;
    pl_history_refresh();assert(pl_settling_slot<0);
    now+=5000;pl_history_flush();assert(writes==4);
    call("/history","slot=11&from=0");
    disk[80]^=1;
    assert(!pl_history_weights(11,&H[0],119,out,NULL)); /* summary and grams bound together */
    review.state=1;review.settled10=INT16_MIN;
    pl_history_stage(w,480,valid);
    review.id++;review.state=2;review.settled10=400;
    pl_history_refresh();now+=5000;pl_history_flush();
    pl_shot_result_t old={0};
    assert(pl_history_weights(11,&H[0],119,out,&old)&&old.state==6&&old.settled10==INT16_MIN);
    /* No intervening LCD refresh, so #11 is still waiting on the scale
     * at the moment #12 displaces it. Each summary stays in its own slot. */
    review.state=PL_SETTLING;review.settled10=INT16_MIN;
    pl_history_stage(w,480,valid);
    hn=2;H[1]=H[0];Hslot[1]=11;Hseq[1]=119;
    Hslot[0]=12;Hseq[0]=120;review.id++;
    pl_history_stage(w,480,valid);
    assert(pl_pending_count==2&&pl_settling_slot==12);
    assert(pl_history_weights(11,&H[1],119,out,&old)&&old.id+1==review.id&&old.state==PL_INTERRUPTED);
    review.state=PL_STABLE;review.settled10=354;
    pl_history_refresh();
    assert(pl_history_weights(12,&H[0],120,out,&old)&&old.state==PL_STABLE&&old.settled10==354);
    pl_history_clear();
    hn=1;Hslot[0]=11;Hseq[0]=121;
    review.state=PL_SETTLING;review.settled10=INT16_MIN;
    pl_history_stage(w,480,valid);
    now+=5200;pl_history_flush();
    assert(!pl_pending_count&&pl_history_weights(11,&H[0],121,out,&old)&&old.state==PL_INTERRUPTED);
    Hseq[0]++;pl_history_stage(w,480,valid);Hseq[0]++;
    review.state=PL_STABLE;review.settled10=363;
    pl_history_refresh();assert(!pl_pending_count); /* reused during settling */
    assert(!pl_history_weights(11,&H[0],123,out,&old));
    memset(valid,0,sizeof valid);
    review.state=PL_NO_SCALE;review.stop10=review.settled10=INT16_MIN;
    pl_history_stage(w,480,valid);now+=5000;pl_history_flush();
    call("/history","slot=11&from=0");
    free(pjs);
}
''', encoding='utf8')
exe = root / 'build/test-snapshots'
subprocess.run(['gcc','-std=c11','-I',fw/'src/core','-I',fw.parent/'fw_common/src','-I',fw/'src/web','-I',root/'firmware',p,fw/'src/core/nk_sha256.c','-o',exe],check=True)
body = subprocess.check_output([exe]).decode()
assert 'must-not-be-returned' not in body
info,busy,cold,indexed,packed,previous,hot,empty,first,active,middle,last,settling,smart,unweighed = map(json.loads,body.splitlines())
assert settling=={'err':'settling'}
assert smart['smart_result']==dict(end='예측 정지',drop_ms=5800,local='1.0',finish=[30,360,29770,345,150,2,361])
assert smart['w']==first['w']
assert 'w' not in unweighed and unweighed['smart_result']['finish'][5:]==[0,-32768]
print('PASS consecutive shots, stalled result, slot reuse and smart shot without measured mass')
print('PASS stored smart summary, deferred settling, metadata integrity and interruption isolation')
assert 'slots' not in info and indexed['slots']==[0]*11+[119]+[0]*8
assert info['sm_goals']==1
assert info['settings_rev']==1234 and info['settings_v1']==list(range(1,24))
assert not info['mass_pending'] and not info['mass_retry']
import sys
sys.path.insert(0,str(root/'tools'))
from primus_version import VERSION
from pwa import info_schema
names, tag = info_schema()
assert len(packed['values']) == len(names.split())
expanded = {**packed, **dict(zip(names.split(), packed['values']))}
del expanded['values']
assert expanded == previous == indexed and indexed['duty_gp'] == 37.5
assert indexed['flush_s'] == 9 and indexed['hot_water_ml'] == 125
assert 'pack=' + tag in (fw/'web/primus.html').read_text()
assert tag in (fw/'src/web/monitor.inc').read_text()
sizes = [len(s.encode()) for s in body.splitlines()[3:5]]
assert sizes[1] < sizes[0]*.6, sizes
print('PASS /info full, packed and unknown schema, same values, bytes', sizes)
assert info['local_version']==VERSION
assert info['signal_ms']==159 and info['wifi_dbm']==-58
assert info['tare_g']==0.1 and info['tare_ms']==110 and info['frames']==93
assert info['paddle'] is None and info['battery']==75 and info['registered']=='저울 <테스트>' and info['age_ms']==36
assert busy['err']=='busy' and cold['seq']==118 and hot['seq']==119 and len(hot['points'])==160
assert hot['points'][-1]==[4790,65535,0,0,255] and empty['empty']
assert first['shot_session']==[1001,22,6000] and 'shot_session' not in middle
assert first['revision']==indexed['slot_rev'][11]==middle['revision']==last['revision']
print('PASS session identity on reboot and revision under slot reuse')
assert 'w' not in hot and active=={'err':'busy'}
assert len(first['w'])==len(middle['w'])==len(last['w'])==160
assert first['w'][0:2]==[0,10] and first['w'][10] is None and first['w'][16] is None
assert middle['w'][0]==1600 and last['w'][-1]==60000
print('PASS sparse weight storage, gap, queued read, idle flush, rollover, stale slot, delete, clear, full disk')
print('PASS C snapshot JSON, scale, invalid sensor, credential exclusion, idle-only disk reads, 480-point history')
