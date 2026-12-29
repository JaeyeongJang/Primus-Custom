/* The V1 NVS blob needs room for a second complete blob even to remove
 * one device. Migrate on the first LCD edit, never during an HTTP poll.
 * A machine running 0.23 recognises only the legacy key. After migration a
 * downgrade must require fresh LCD approval instead of reviving old grants. */
#define PL_DEVICE_FILE "pl_clients2"
_Static_assert(sizeof(grants_t)==240,"0.23 browser registry ABI");
typedef struct { grants_t value; uint8_t tag[32]; } client_file_t;
static bool client_legacy, client_unreadable, client_hold;
static pl_client_issue_t client_issue;
pl_client_issue_t nk_mirror_client_issue(void) { return client_issue; }
bool nk_mirror_paused(void) { return client_hold || grants.paused; }

#if defined(ESP_PLATFORM) || defined(ARDUINO_ARCH_ESP32)
#include "nvs.h"
#include "fw_app.h"
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>

/* Return 0 only when absent. An I/O error must never look like a new machine. */
static int client_v1_read(grants_t *out)
{
    nvs_handle_t h;
    esp_err_t e=nvs_open("naoken",NVS_READONLY,&h);
    if(e==ESP_ERR_NVS_NOT_FOUND)return 0;
    if(e!=ESP_OK)return -1;
    size_t n=sizeof *out;
    e=nvs_get_blob(h,PL_CLIENT_KEY,out,&n);
    nvs_close(h);
    if(e==ESP_ERR_NVS_NOT_FOUND)return 0;
    return e==ESP_OK&&n==sizeof *out?1:-1;
}
static bool client_v1_retire(void)
{
    nvs_handle_t h;
    if(nvs_open("naoken",NVS_READWRITE,&h)!=ESP_OK)return false;
    esp_err_t e=nvs_erase_key(h,PL_CLIENT_KEY);
    if(e==ESP_OK)e=nvs_commit(h);
    nvs_close(h);
    grants_t check;
    return (e==ESP_OK||e==ESP_ERR_NVS_NOT_FOUND)&&client_v1_read(&check)==0;
}

/* Same mount and per-firmware folder as hal_store_load. Its generic save
 * removes the old file before rename. Use LittleFS replace-by-rename here. */
static bool client_path(char path[80],bool temp)
{
    int n=snprintf(path,80,"/littlefs/%s/" PL_DEVICE_FILE "%s",fw_name(),temp?".tmp":"");
    return n>0&&n<80;
}
static int client_file_read(client_file_t *out,bool temp)
{
    char path[80];
    if(!client_path(path,temp))return -1;
    int fd=open(path,O_RDONLY);
    if(fd<0)return errno==ENOENT?0:-1;
    uint8_t extra;
    bool ok=read(fd,out,sizeof *out)==sizeof *out && read(fd,&extra,1)==0;
    return close(fd)==0&&ok?1:-1;
}
static bool client_file_write(const client_file_t *record)
{
    char path[80],tmp[80];
    if(!client_path(path,false)||!client_path(tmp,true))return false;
    int fd=open(tmp,O_WRONLY|O_CREAT|O_TRUNC,0600);
    if(fd<0)return false;
    bool ok=write(fd,record,sizeof *record)==sizeof *record;
    if(close(fd))ok=false;
    client_file_t check;
    if(ok){
        ok=client_file_read(&check,true)==1&&!memcmp(&check,record,sizeof check);
        if(!ok)client_issue=PL_CLIENT_VERIFY;
    }
    if(ok&&rename(tmp,path)==0)return true;
    unlink(tmp);
    return false;
}
#else
/* The portable simulator has no mounted VFS or per-key NVS erase.
 * Replace only the simulator's legacy value with a short sentinel. */
static int client_v1_read(grants_t *out)
{
    return hal_nvs_nk_read(PL_CLIENT_KEY,out,sizeof *out)?1:0;
}
static bool client_v1_retire(void)
{
    const uint8_t marker=0;
    return hal_nvs_nk_write(PL_CLIENT_KEY,&marker,sizeof marker);
}
static int client_file_read(client_file_t *out,bool temp)
{
    (void)temp;
    return hal_store_load(PL_DEVICE_FILE,out,sizeof *out)?1:0;
}
static bool client_file_write(const client_file_t *record)
{
    return hal_store_save(PL_DEVICE_FILE,record,sizeof *record);
}
#endif

static bool client_commit(const grants_t *next)
{
    client_file_t record,check;
    memcpy(&record.value,next,sizeof *next);
    nk_hmac_sha256(dev_code,sizeof dev_code,&record.value,sizeof record.value,record.tag);
    client_issue=PL_CLIENT_WRITE;
    if(!client_file_write(&record))return false;
    if(client_file_read(&check,false)!=1||memcmp(&check,&record,sizeof record)){
        client_issue=PL_CLIENT_VERIFY;
        return false;
    }
    client_issue=PL_CLIENT_OK;
    return true;
}

static bool client_valid(const grants_t *list)
{
    if(list->version!=1||list->count>PL_CLIENTS||list->paused>1||list->identity[32])return false;
    for(unsigned i=0;i<list->count;i++){
        const grant_t *g=&list->item[i];
        if(!g->id||!g->model||g->model>PL_MODELS||g->proof[32]||
           strspn(g->proof,"0123456789abcdef")!=32)return false;
        for(unsigned j=0;j<i;j++)if(list->item[j].id==g->id)return false;
    }
    return true;
}

static bool client_restore(grants_t *out)
{
    int legacy=client_v1_read(out);
    client_legacy=legacy>0;
    if(legacy<0)return false;
    if(legacy){
        /* 0.23 wrote an all-zero record after explicit PIN rotation. */
        grants_t blank={0};
        if(!memcmp(&blank,out,sizeof blank))out->version=1;
        return client_valid(out);
    }
    client_file_t file;
    int found=client_file_read(&file,false);
    if(!found){out->version=1;return true;}
    if(found<0)return false;
    uint8_t tag[32];
    nk_hmac_sha256(dev_code,sizeof dev_code,&file.value,sizeof file.value,tag);
    if(!ct_eq((const char *)tag,(const char *)file.tag,sizeof tag)||!client_valid(&file.value))return false;
    *out=file.value;
    return true;
}

static bool clients_save(const grants_t *next)
{
    if(client_unreadable){client_issue=PL_CLIENT_READ;return false;}
    if(client_legacy){
        /* Either side of a power loss has the SAME list until the old key
         * is gone. No new permission can be present in an uncommitted copy. */
        if(!client_commit(&grants))return false;
        if(!client_v1_retire()){client_issue=PL_CLIENT_MIGRATE;return false;}
        client_legacy=false;
    }
    if(!client_commit(next))return false;
    grants=*next;
    return true;
}

/* Only the physical "new PIN" confirmation authorizes throwing away
 * an unreadable list. Do not overwrite a temporarily unavailable NVS. */
static bool clients_clear(void)
{
    grants_t empty={.version=1};
    if(!client_unreadable)return clients_save(&empty);
    grants_t old;
    int legacy=client_v1_read(&old);
    if(legacy<0){client_issue=PL_CLIENT_READ;return false;}
    if(!client_commit(&empty))return false;
    if(legacy&&!client_v1_retire()){client_issue=PL_CLIENT_MIGRATE;return false;}
    client_legacy=client_unreadable=false;
    grants=empty;
    return true;
}
