"""Compile the firmware's command gate with a fake LCD and count dispatcher entries."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
src = (root/'build/diagnostic/naoken_fw/src/web/nk_mirror.c').read_text()
fields = (root/'firmware/local_web/fields.inc').read_text()
assert fields in src
gate = (root/'firmware/commands.inc').read_text()
assert gate in src
tare_check = next(line for line in src.splitlines() if 'const bool tare_request=' in line)
profiles = (root/'firmware/local_web/profiles.inc').read_text()
writable = profiles[profiles.index('static bool pl_action_writable('):profiles.index('static bool pl_writable(')]
post = src[src.index('void fw_mirror_take_post'):].split('\n}',1)[0]
assert 'ui_naoken_remote(' not in src and 'rm_do(' not in src
assert post.count('pl_save_') == 2
assert 'pl_save_espresso((int)v, psq, &why)' in post
assert 'pl_save_brewing((int)v, bsq, &why)' in post
test = root/'build/gate.c'
test.write_text(r'''
#include <assert.h>
#include <stdio.h>
#include <stdbool.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
enum {ACT_NONE, ACT_BREW, ACT_FLUSH, ACT_HOTWATER, MS_STANDBY, R_CTL, R_CTL_BAD, R_CTL_DENY, UI_RM_PSET, UI_RM_BSET};
typedef struct {int act,err,link_ok,state;} ctrl_status_t;
ctrl_status_t machine={0,0,1};
#define ctrl_status() (&machine)
int screen=1,receipt,dispatch;
#define ui_naoken_web_screen() screen
#define ui_naoken_web_sleep() 0
int steaming,zeroing,bw_st;
#define ctrl_steam_running() steaming
#define ctrl_auto_zero_wait() zeroing
#define pl_screen_reason() NULL
#define cur screen
#define M_HOME 1
#define pl_control_page() (screen>=1 && screen<=4)
#define hal_touch_count() 0
#define ctrl_machine_off_now() 0
struct {int st;} update;
#define update_status() (&update)
#define UPD_IDLE 0
uint32_t ui_naoken_touch_ms,now=5000;
bool pl_unchanged(bool espresso,int slot,const char *p){
    return slot==(espresso?3:2) && !strncmp(p,"000000aa",8);
}
void pl_show_receipt(int v){receipt=v;}
''' + writable + r'''
const char *pl_local_action(const char *cmd,int slot,const char **why){
    if(!pl_action_writable(why,!strcmp(cmd,"tare") && slot==0))return "locked";
    dispatch++;
    if (!strcmp(cmd,"tare")) return slot==0?NULL:"bad";
    if (!strcmp(cmd,"atare")) return slot==0||slot==1?NULL:"bad";
    if (!strcmp(cmd,"pick")) return slot==3?NULL:"bad";
    if (!strcmp(cmd,"preset")) return slot==2?NULL:"bad";
    assert(0);
    return "bad";
}
struct {int kind,c_ok,c_v;char c_cmd[8],c_code[16],c_msg[96];} Q;
''' + fields + '''
void test(const char *body){
    bool printable=true;
    memset(&Q,0,sizeof Q);receipt=dispatch=0;
''' + tare_check + '\n' + gate + r'''
    dispatch=espresso?UI_RM_PSET:UI_RM_BSET;
}
int main(void){
    const char *probe="{\"cmd\":\"probe\",\"pl\":9,\"key\":\"shot\",\"v\":321}";
    test(probe);
    assert(receipt==321 && !dispatch && Q.c_ok && !strcmp(Q.c_msg,"shot"));
    const char *more[]={"shot","stop","steam","soff","purge","hot","flush","heat","hoff","sheat","shoff","brew","tare"};
    for(unsigned i=0;i<sizeof more/sizeof *more;i++){
        char request[96];
        snprintf(request,sizeof request,"{\"pl\":9,\"cmd\":\"probe\",\"key\":\"%s\",\"v\":123}",more[i]);
        test(request);assert(receipt==123 && !dispatch && Q.c_ok && !strcmp(Q.c_msg,more[i]));
    }
    const char *keys[]={"start","stop","heat","steam","bgo","bstop","moff","temp","prof","scale"};
    char req[100];
    for(int i=0;i<10;i++){
        snprintf(req,sizeof req,"{\"cmd\":\"%s\",\"v\":1,\"pl\":9}",keys[i]);
        test(req); assert(!receipt && !dispatch && Q.kind==R_CTL_BAD);
    }
    test("{\"cmd\":\"pset\",\"pl\":9,\"v\":8,\"nh\":\"41\"}"); assert(dispatch==UI_RM_PSET);
    test("{\"cmd\":\"bset\",\"pl\":9,\"v\":2,\"bt\":92,\"bp\":\"40,0,4\"}"); assert(dispatch==UI_RM_BSET);
    for(int i=0;i<10;i++){
        snprintf(req,sizeof req,"{\"pl\":12,\"cmd\":\"%s\",\"v\":1}",keys[i]);
        test(req); assert(!receipt && !dispatch && Q.kind==R_CTL_BAD);
    }
    test("{\"pl\":12,\"cmd\":\"pick\",\"v\":3}");assert(dispatch==1&&Q.c_ok&&Q.c_v==3);
    test("{\"pl\":12,\"cmd\":\"preset\",\"v\":2}");assert(dispatch==1&&Q.c_ok&&Q.c_v==2);
    test("{\"pl\":12,\"cmd\":\"pick\",\"v\":3,\"cmd\":\"start\"}");assert(!dispatch);
    test("{\"pl\":9,\"cmd\":\"tare\",\"v\":0}");assert(!dispatch);
    const char *tare="{\"pl\":12,\"cmd\":\"tare\",\"v\":0}";
    test(tare);assert(dispatch==1&&Q.c_ok&&!strcmp(Q.c_code,"sent"));
    test("{\"pl\":12,\"cmd\":\"pick\",\"v\":3,\"rev\":\"000000aa\"}");
    assert(dispatch==1 && Q.c_ok);
    test("{\"pl\":12,\"cmd\":\"preset\",\"v\":2,\"rev\":\"000000bb\"}");
    assert(!dispatch && !strcmp(Q.c_code,"conflict"));
    test("{\"pl\":12,\"cmd\":\"tare\",\"v\":0,\"rev\":\"000000aa\"}");
    assert(!dispatch && Q.kind==R_CTL_BAD);
    const char *automatic="{\"pl\":12,\"cmd\":\"atare\",\"v\":1}";
    test(automatic);assert(dispatch==1&&Q.c_ok&&!strcmp(Q.c_code,"saved"));
    test("{\"pl\":12,\"cmd\":\"atare\",\"v\":2}");assert(!dispatch);
    test("{\"pl\":12,\"cmd\":\"atare\",\"v\":-1}");assert(!dispatch);
    test("{\"pl\":9,\"cmd\":\"atare\",\"v\":1}");assert(!dispatch);
    test("{\"pl\":12,\"cmd\":\"atare\",\"v\":1,\"rev\":\"000000aa\"}");assert(!dispatch);
    steaming=1;
    test(tare);assert(dispatch==1&&Q.c_ok);
    for(int i=ACT_FLUSH;i<=ACT_HOTWATER;i++){
        machine.act=i;
        test(tare);assert(dispatch==1&&Q.c_ok);
        test(automatic);assert(!dispatch);
        test(probe);assert(!receipt&&!dispatch);
    }
    zeroing=1;test(tare);assert(!dispatch);
    zeroing=steaming=0;
    machine.act=ACT_NONE;
    for(screen=2;screen<=4;screen++){
        test(tare);assert(dispatch==1&&Q.c_ok);
        test(automatic);assert(!dispatch);
        test(probe);assert(!receipt&&!dispatch);
    }
    test(tare);assert(!dispatch);
    screen=3;bw_st=1;test(tare);assert(!dispatch);
    screen=1;bw_st=0;
    machine.act=1;test(automatic);assert(!dispatch);
    machine.act=1;test(tare);assert(!dispatch);
    machine.act=1;test(probe);assert(!receipt&&!dispatch);
    machine.act=0;screen=2;test(probe);assert(!receipt&&!dispatch);
    screen=1;ui_naoken_touch_ms=4900;test(probe);assert(!receipt&&!dispatch);
    puts("PASS firmware command gate, LCD receipt, action rejection, busy and touch lock");
}
''')
subprocess.run(['cc','-std=c11',test,'-o',test.with_suffix('')],check=True)
subprocess.run([test.with_suffix('')],check=True)
