"""Run the ESP registry branch with a temporary filesystem and a full mock NVS."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

root = Path(__file__).resolve().parents[1]
core = root / 'build/diagnostic/naoken_fw/src/core'
web = root / 'firmware/local_web'
server = (web/'server.c').read_text()
clients = (web/'clients.inc').read_text()
grant = server[server.index('typedef struct { uint32_t id;'):server.index('} grant_t;')+len('} grant_t;')]
decl = clients[clients.index('#define PL_CLIENT_KEY'):clients.index('static bool bound;')]
test = r'''
#include <assert.h>
#include <string.h>
#include <fcntl.h>
#include <stdio.h>
#include <errno.h>
#include <unistd.h>
#include <sys/stat.h>
#include "nk_mirror.h"
#include "nk_sig.h"
#define ESP_PLATFORM 1
typedef int nvs_handle_t;
typedef int esp_err_t;
enum {ESP_OK=0, ESP_ERR_NVS_NOT_FOUND=5, NVS_READONLY, NVS_READWRITE};
static int present, erase_fails, read_fails, erases, commits, fail_at, renames;
static uint8_t old[240],dev_code[16]={1,7};
static int nvs_open(const char *ns,int mode,int *h){
    assert(!strcmp(ns,"naoken")); *h=mode; return read_fails?-1:0;
}
static int nvs_get_blob(int h,const char *key,void *out,size_t *n){
    assert(h==NVS_READONLY&&!strcmp(key,"pl_clients1")&&*n==sizeof old);
    if(!present)return ESP_ERR_NVS_NOT_FOUND;
    memcpy(out,old,sizeof old); return 0;
}
static int nvs_erase_key(int h,const char *key){
    assert(h==NVS_READWRITE&&!strcmp(key,"pl_clients1")); erases++;
    return erase_fails?-1:0;
}
static int nvs_commit(int h){assert(h==NVS_READWRITE);present=0;commits++;return 0;}
static void nvs_close(int h){(void)h;}
/* Intentionally no nvs_set_blob. New edits cannot allocate in NVS. */
static const char *fw_name(void){return "naoken";}
static bool ct_eq(const char *a,const char *b,size_t n){return !memcmp(a,b,n);}
static const char *local(const char *path){
    assert(!strncmp(path,"/littlefs/naoken/pl_clients2",strlen("/littlefs/naoken/pl_clients2")));
    return path+strlen("/littlefs/");
}
static int publish(const char *a,const char *b){
    if(++renames==fail_at){errno=ENOSPC;return -1;}
    return rename(local(a),local(b));
}
#define open(path,...) open(local(path),__VA_ARGS__)
#define rename(a,b) publish(a,b)
#define unlink(path) unlink(local(path))
''' + grant + '\n' + decl + r'''
#include "client_store.inc"
#undef open
#undef rename
#undef unlink

static const char *file="naoken/pl_clients2";
static bool boot(void){
    memset(&grants,0,sizeof grants);
    client_hold=client_legacy=false;
    client_unreadable=!client_restore(&grants);
    return !client_unreadable;
}
static void add(grants_t *store,unsigned i){
    grant_t *g=&store->item[store->count++];
    g->id=i; g->model=i%PL_MODELS+1;
    snprintf(g->proof,sizeof g->proof,"%032x",i);
}
int main(void){
    assert(!mkdir("naoken",0700));
    assert(boot()&&grants.version==1&&!grants.count);
    assert(!nk_mirror_paused());
    char ident[]="0123456789abcdef0123456789abcdef";
    memcpy(grants.identity,ident,sizeof ident);
    add(&grants,11);memcpy(old,&grants,sizeof old);present=1;
    assert(boot()&&client_legacy&&grants.count==1&&!renames&&!erases);
    grants_t two=grants;add(&two,22);
    fail_at=1;
    assert(!clients_save(&two)&&!erases&&access(file,F_OK)!=0&&boot()&&grants.count==1);
    erase_fails=1;
    assert(!clients_save(&two)&&client_issue==PL_CLIENT_MIGRATE&&erases==1&&present);
    assert(!access(file,F_OK)&&boot()&&grants.count==1&&client_legacy);
    erase_fails=0;fail_at=renames+2; /* loss after migration, before new list */
    assert(!clients_save(&two)&&!present&&commits==1&&boot()&&grants.count==1&&!client_legacy);
    for(int i=2;i<=5;i++){
        grants_t next=grants;add(&next,i*11);
        assert(clients_save(&next)&&boot()&&!client_legacy&&!memcmp(&next,&grants,sizeof grants));
    }
    grants_t removed=grants;
    removed.item[1]=removed.item[4];memset(&removed.item[4],0,sizeof(grant_t));
    removed.count--;removed.paused=1;fail_at=renames+1;
    assert(!clients_save(&removed)&&grants.count==5&&boot()&&grants.item[1].id==22);
    assert(access("naoken/pl_clients2.tmp",F_OK)!=0);
    assert(clients_save(&removed)&&boot()&&nk_mirror_paused()&&grants.count==4);
    for(int i=0;i<4;i++)assert(grants.item[i].id!=22);
    assert(erases==2&&commits==1);
    read_fails=1;
    assert(!boot()&&!clients_save(&two)&&!clients_clear()&&client_issue==PL_CLIENT_READ);
    read_fails=0;
    assert(boot()&&grants.count==4);
    /* If an old firmware enrolled a different browser, it takes precedence
       over the old V2 file. No stale permission survives the next edit. */
    present=1;
    assert(boot()&&grants.count==1&&client_legacy&&clients_save(&two)&&boot());
    assert(!memcmp(&grants,&two,sizeof two));
    FILE *f=fopen(file,"r+b");assert(f);int c=fgetc(f);rewind(f);fputc(c^1,f);fclose(f);
    assert(!boot()&&!clients_save(&two));
    assert(!truncate(file,12)&&!boot());
    assert(clients_clear()&&boot()&&!grants.count);
    present=1;memset(old,0,sizeof old);
    assert(boot()&&grants.version==1&&grants.count==0&&clients_save(&two)&&boot()&&grants.count==2);
    puts("PASS ESP V1 migration with full NVS, durable grants, verified rename, failed removal, reboot, corrupt file");
}
'''
with TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    for header in ['fw_app.h', 'nvs.h']:
        (tmp/header).write_text('')
    source = tmp/'test.c'
    source.write_text(test)
    subprocess.run(['gcc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-I', tmp, '-I', web,
                    '-I', core, '-I', core.parents[2]/'fw_common/src', source, core/'nk_sha256.c',
                    '-o', tmp/'test'], check=True)
    subprocess.run([tmp/'test'], cwd=tmp, check=True)
