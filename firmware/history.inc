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

/* Report just the occupied slots when the native history is already in RAM.
 * Cold boot deliberately falls back to the original idle-only slot reader. */
bool pl_history_index(uint32_t *slots)
{
    if (!h_loaded || !H || g_nk_safe || hn < 0 || hn > MK_HIST_MAX) return false;
    memset(slots, 0, sizeof *slots * MK_HIST_MAX);
    for (int k = 0; k < hn; k++) {
        int i = Hslot[k];
        if (i < 0 || i >= MK_HIST_MAX || !Hseq[k] || slots[i]) return false;
        slots[i] = Hseq[k];
    }
    return true;
}

/* Keep hs00..hs19 readable by previous releases. One optional companion
 * per slot has a digest and a centigram value at each native timestamp.
 * UINT16_MAX is a missing scale sample, never a zero. */
#include "nk_sig.h"
#include "ctrl.h"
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
    if (g_nk_safe || !pl_pending_count || (int32_t)(hal_millis()-pl_mass_due)<0) return;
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
