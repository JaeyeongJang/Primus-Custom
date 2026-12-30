/* Read one slot without invoking hist_load (which can migrate old files).
   The mirror task holds the normal LCD lock. Never write to flash from here. */
int pl_history_read(int slot, mk_shot_t *out, uint32_t *seq, bool idle)
{
    if (slot < 0 || slot >= MK_HIST_MAX || g_nk_safe) return -1;
    if (h_loaded && H) {
        for (int k = 0; k < hn; k++) {
            if (Hslot[k] == slot) {
                *out = H[k];
                *seq = Hseq[k];
                return 1;
            }
        }
        return 0;
    }
    if (!idle) return -1;
    hs_file_t *tmp = (hs_file_t *)hal_psram_alloc(sizeof *tmp);
    if (!tmp) return -1;
    char key[12];
    hs_key(key, sizeof key, slot);
    bool ok = hal_store_load(key, tmp, sizeof *tmp) && tmp->s.magic == SHOT_MAGIC;
    if (ok) { *out = tmp->s; *seq = tmp->seq; }
    hal_psram_free(tmp);
    return ok ? 1 : 0;
}

/* Optional session links are independent of hsXX and plwXX. Old firmware
 * and manual recovery can keep reading the exact same files. Only bind a
 * link to the native curve it was saved with, even after slot reuse. */
#include "nk_sig.h"
#include "ctrl.h"
typedef struct { uint32_t session[3]; uint8_t tag[32]; } pl_session_link_t;
static pl_session_link_t pl_links[MK_HIST_MAX];
static uint32_t pl_link_pending,pl_link_due;
static uint32_t pl_slot_revision[MK_HIST_MAX];
static void pl_link_tag(const mk_shot_t *s,uint32_t seq,pl_session_link_t *link){
    nk_sha256_t ctx;
    nk_sha256_init(&ctx);
    nk_sha256_update(&ctx,&seq,sizeof seq);
    nk_sha256_update(&ctx,link->session,sizeof link->session);
    nk_sha256_update(&ctx,s->name,sizeof s->name);
    nk_sha256_update(&ctx,&s->kind,sizeof s->kind);
    nk_sha256_update(&ctx,&s->n,sizeof s->n);
    nk_sha256_update(&ctx,&s->dur_s,sizeof s->dur_s);
    nk_sha256_update(&ctx,&s->final_g,sizeof s->final_g);
    nk_sha256_update(&ctx,&s->target_g,sizeof s->target_g);
    size_t n=s->n<=MK_HIST_PTS?s->n:0;
    nk_sha256_update(&ctx,s->t,n*2);
    nk_sha256_update(&ctx,s->p,n*2);
    nk_sha256_update(&ctx,s->f,n*2);
    nk_sha256_update(&ctx,s->sp,n*2);
    nk_sha256_update(&ctx,s->spk,n);
    nk_sha256_final(&ctx,link->tag);
}
static uint32_t pl_curve_revision(const mk_shot_t *s,uint32_t seq){
    pl_session_link_t key={0};
    pl_link_tag(s,seq,&key);
    uint32_t v;
    memcpy(&v,key.tag,sizeof v);
    return v?v:1u;
}
static void pl_link_key(char key[12],int slot){snprintf(key,12,"plid%02d",slot);}
uint32_t pl_history_identity(int slot,const mk_shot_t *s,uint32_t seq,uint32_t *out){
    uint32_t rev=pl_curve_revision(s,seq);
    if(out&&slot>=0&&slot<MK_HIST_MAX){
        pl_session_link_t link=pl_links[slot];
        char key[12];pl_link_key(key,slot);
        if(!link.session[0]&&!hal_store_load(key,&link,sizeof link))return rev;
        pl_session_link_t check=link;
        pl_link_tag(s,seq,&check);
        if(link.session[0]&&link.session[1]&&!memcmp(check.tag,link.tag,sizeof link.tag))
            memcpy(out,link.session,sizeof link.session);
    }
    return rev;
}
static void pl_link_stage(int slot){
    pl_slot_revision[slot]=0;
    pl_link_pending&=~(1u<<slot);
    pl_session_link_t *link=&pl_links[slot];
    memset(link,0,sizeof *link);
    if(!ctrl_history_session(link->session))return;
    pl_link_tag(&H[0],Hseq[0],link);
    pl_link_pending|=1u<<slot;
    pl_link_due=hal_millis()+500;
}
static void pl_link_flush(void){
    if(!pl_link_pending||(int32_t)(hal_millis()-pl_link_due)<0)return;
    for(int slot=0;slot<MK_HIST_MAX;slot++)if(pl_link_pending&(1u<<slot)){
        char key[12];pl_link_key(key,slot);
        pl_link_pending&=~(1u<<slot);
        if(!hal_store_save(key,&pl_links[slot],sizeof pl_links[slot]))
            hal_log("primus: session link unavailable after reboot (slot %d)",slot);
        pl_link_due=hal_millis()+500;
        return;
    }
}
/* Report just the occupied slots when the native history is already in RAM.
 * Cold boot deliberately falls back to the original idle-only slot reader. */
bool pl_history_index(uint32_t *slots,uint32_t *revisions,bool idle)
{
    if (!h_loaded || !H || g_nk_safe || hn < 0 || hn > MK_HIST_MAX) return false;
    memset(slots, 0, sizeof *slots * MK_HIST_MAX);
    memset(revisions, 0, sizeof *revisions * MK_HIST_MAX);
    for (int k = 0; k < hn; k++) {
        int i = Hslot[k];
        if (i < 0 || i >= MK_HIST_MAX || !Hseq[k] || slots[i]) return false;
        slots[i] = Hseq[k];
        if(!pl_slot_revision[i]){
            /* Cold archives may contain 20 full curves. Never hash them
             * for the first time while dispensing or steaming. */
            if(!idle)return false;
            pl_slot_revision[i]=pl_curve_revision(&H[k],Hseq[k]);
        }
        revisions[i]=pl_slot_revision[i];
    }
    return true;
}

/* Keep hs00..hs19 readable by previous releases. One optional companion
 * per slot has a digest and a centigram value at each native timestamp.
 * UINT16_MAX is a missing scale sample, never a zero. */
#include <stddef.h>
typedef struct {
    pl_shot_result_t result; /* optional prefix, only new smart records */
    uint8_t tag[32];
    uint16_t grams[MK_HIST_PTS];
} pl_masses_t;
_Static_assert(offsetof(pl_masses_t,tag)==120 && offsetof(pl_masses_t,grams)==152,
               "0.24 smart history layout changed; add a compatible reader first");
static pl_masses_t *pl_pending[MK_HIST_MAX];
static uint32_t pl_mass_due;
static unsigned pl_pending_count;
static uint8_t pl_retries[MK_HIST_MAX];
static uint32_t pl_retry_at[MK_HIST_MAX];
unsigned pl_history_state(void){
    unsigned delayed=0;
    for(int i=0;i<MK_HIST_MAX;i++)if(pl_retries[i])delayed++;
    return (delayed<<8)|pl_pending_count;
}
static int pl_settling_slot=-1;

static size_t pl_mass_size(int n) {
    return offsetof(pl_masses_t,grams)-offsetof(pl_masses_t,tag)+n*sizeof(uint16_t);
}
static void *pl_mass_payload(pl_masses_t *data) {
    return (uint8_t *)data+offsetof(pl_masses_t,tag);
}
static void pl_mass_key(char key[12], int slot) { snprintf(key,12,"plw%02d",slot); }
static void pl_mass_tag(const mk_shot_t *shot, uint32_t seq, const pl_masses_t *data, uint8_t tag[32])
{
    /* Bind to the values too. Deleting the latest shot can recycle a
     * sequence number. Do not depend on padding in a native struct. */
    nk_sha256_t ctx;
    nk_sha256_init(&ctx);
    nk_sha256_update(&ctx,&seq,sizeof seq);
#define PL_HASH(k) nk_sha256_update(&ctx,&shot->k,sizeof shot->k)
    PL_HASH(name); PL_HASH(kind); PL_HASH(n); PL_HASH(dur_s); PL_HASH(final_g); PL_HASH(target_g);
#undef PL_HASH
    size_t n=shot->n*sizeof(uint16_t);
    nk_sha256_update(&ctx,shot->t,n);
    nk_sha256_update(&ctx,shot->p,n);
    nk_sha256_update(&ctx,shot->f,n);
    nk_sha256_update(&ctx,shot->sp,n);
    nk_sha256_update(&ctx,shot->spk,shot->n);
    nk_sha256_update(&ctx,data->grams,n);
    if (data->result.id) nk_sha256_update(&ctx,&data->result,sizeof data->result);
    nk_sha256_final(&ctx,tag);
}
static void pl_mass_release(int slot)
{
    if (!pl_pending[slot]) return;
    if (pl_settling_slot==slot) pl_settling_slot=-1;
    hal_psram_free(pl_pending[slot]);
    pl_pending[slot]=NULL;
    pl_retries[slot]=0;
    pl_pending_count--;
}

/* Finalize a prior slot before a subsequent shot replaces the controller
 * snapshot, even when the LCD skipped its regular refresh. */
static void pl_settle_history(bool replaced)
{
    int slot=pl_settling_slot;
    if (slot<0 || !pl_pending[slot]) return;
    pl_masses_t *data=pl_pending[slot];
    pl_shot_result_t now, *old=&data->result;
    bool match=ctrl_smart_result(&now) && now.id==old->id && now.origin_ms==old->origin_ms &&
               now.stop_ms==old->stop_ms;
    if (match && now.state==PL_SETTLING && !replaced &&
        (int32_t)(hal_millis()-pl_mass_due)<1000) return;
    pl_settling_slot=-1;
    for (int k=0;k<hn;k++) if (Hslot[k]==slot && H[k].n<=MK_HIST_PTS) {
        uint8_t tag[32];
        pl_mass_tag(&H[k],Hseq[k],data,tag);
        if (memcmp(data->tag,tag,sizeof tag)) break;
        if (!match || now.state==PL_SETTLING) old->state=PL_INTERRUPTED;
        else { old->state=now.state; old->settled10=now.settled10; }
        pl_mass_tag(&H[k],Hseq[k],data,data->tag);
        return;
    }
    pl_mass_release(slot); /* deleted or reused, never rebind to another shot */
}

void pl_history_refresh(void)
{
    pl_settle_history(false);
}

void pl_history_stage(const float *weight, int count, const uint8_t *valid)
{
    if (g_nk_safe || !H || hn<1 || Hslot[0]<0 || Hslot[0]>=MK_HIST_MAX) return;
    pl_settle_history(true);
    int slot=Hslot[0];
    pl_mass_release(slot);
    pl_link_stage(slot);
    const mk_shot_t *s=&H[0];
    if (!weight || !valid || !s->n || s->n>MK_HIST_PTS || count<=0 || !memchr(s->name,0,sizeof s->name)) return;
    pl_masses_t *data=hal_psram_alloc(sizeof *data);
    if (!data) return;
    /* Even a mismatched, longer snapshot must never see uninitialised
     * memory when the slot is reused before its deferred write. */
    memset(data->grams,0xff,sizeof data->grams);
    int measured=0;
    for (int i=0;i<s->n;i++) {
        int index=s->t[i]/10;
        if (s->t[i]%10 || index>=count || !(valid[index/8]&(1u<<(index%8)))) continue;
        float g=weight[index];
        if (!isfinite(g) || g>600) continue;
        data->grams[i]=g<=0?0:(uint16_t)(g*100+0.5f);
        measured++;
    }
    memset(&data->result,0,sizeof data->result);
    if (!strcmp(s->name,"스마트 추출") && ctrl_smart_result(&data->result)) {
        if (data->result.state==PL_SETTLING) pl_settling_slot=slot;
    } else if (measured<2) { hal_psram_free(data); return; }
    pl_mass_tag(s,Hseq[0],data,data->tag);
    pl_pending[slot]=data;
    pl_pending_count++;
    pl_mass_due=hal_millis()+4100; /* allow the post-stop scale trace to finish */
}

/* The LCD calls this only while idle. One file per pass, even if several
 * shots completed back-to-back with the steam valve open. No poll writes. */
void pl_history_flush(void)
{
    if (g_nk_safe) return;
    if (!pl_pending_count || (int32_t)(hal_millis()-pl_mass_due)<0) {pl_link_flush();return;}
    pl_history_refresh();
    for (int k=0;k<hn;k++) {
        int slot=Hslot[k];
        if (slot<0 || slot>=MK_HIST_MAX || !pl_pending[slot]) continue;
        char key[12];
        pl_mass_key(key,slot);
        pl_masses_t *data=pl_pending[slot];
        if (slot==pl_settling_slot) continue;
        if(pl_retries[slot] && (int32_t)(hal_millis()-pl_retry_at[slot])<0) continue;
        bool smart=data->result.id!=0;
        size_t size=pl_mass_size(H[k].n)+(smart?offsetof(pl_masses_t,tag):0);
        const void *bytes=smart?(const void *)data:pl_mass_payload(data);
        // Keep the RAM copy until the exact bytes are readable. Back off
        // per slot so a full filesystem cannot starve newer shots.
        void *check=H[k].n<=MK_HIST_PTS?hal_psram_alloc(size):NULL;
        bool ok=check&&hal_store_save(key,bytes,size)&&hal_store_load(key,check,size)
            && !memcmp(check,bytes,size);
        if(check)hal_psram_free(check);
        if(ok)pl_mass_release(slot);
        else{
            if(!pl_retries[slot])hal_log("primus: retrying weight history (slot %d)",slot);
            if(pl_retries[slot]<6)pl_retries[slot]++;
            pl_retry_at[slot]=hal_millis()+(1000u<<pl_retries[slot]);
        }
        pl_mass_due=hal_millis()+500;
        return;
    }
}

bool pl_history_weights(int slot, const mk_shot_t *s, uint32_t seq, uint16_t *out, pl_shot_result_t *result)
{
    if (g_nk_safe || slot<0 || slot>=MK_HIST_MAX || !s->n || s->n>MK_HIST_PTS || !memchr(s->name,0,sizeof s->name)) return false;
    pl_masses_t *data=pl_pending[slot];
    if (!data) {
        char key[12];
        pl_mass_key(key,slot);
        data=hal_psram_alloc(sizeof *data);
        if (!data) return false;
        size_t n=pl_mass_size(s->n);
        if (strcmp(s->name,"스마트 추출") || !hal_store_load(key,data,n+offsetof(pl_masses_t,tag))) {
            memset(&data->result,0,sizeof data->result);
            if (!hal_store_load(key,pl_mass_payload(data),n)) { hal_psram_free(data); return false; }
        }
    }
    uint8_t tag[32];
    pl_mass_tag(s,seq,data,tag);
    bool ok=!memcmp(tag,data->tag,sizeof tag);
    if (ok) {
        memcpy(out,data->grams,sizeof(uint16_t)*s->n);
        if (result && data->result.id && memchr(data->result.reason,0,sizeof data->result.reason))
            *result=data->result;
        /* A valid smart summary is useful even with no BLE samples. It
         * must not advertise a measured curve and suppress JSON recovery. */
        int measured=0;
        for (int i=0;i<s->n && measured<2;i++) if (out[i]!=UINT16_MAX) measured++;
        ok=measured>=2;
    }
    if (!pl_pending[slot]) hal_psram_free(data);
    return ok;
}
static void pl_mass_remove(int slot)
{
    if (slot<0 || slot>=MK_HIST_MAX || g_nk_safe) return;
    pl_mass_release(slot);
    char key[12];
    pl_mass_key(key,slot);
    hal_store_remove(key);
    pl_slot_revision[slot]=0;
    pl_link_pending&=~(1u<<slot);
    memset(&pl_links[slot],0,sizeof pl_links[slot]);
    pl_link_key(key,slot);hal_store_remove(key);
}
void pl_history_delete(int k)
{
    if (k<0 || k>=mk_hist_count()) return;
    int slot=Hslot[k];
    mk_hist_delete(k);
    pl_mass_remove(slot);
}
void pl_history_clear(void)
{
    mk_hist_clear();
    for (int slot=0;slot<MK_HIST_MAX;slot++) pl_mass_remove(slot);
}
