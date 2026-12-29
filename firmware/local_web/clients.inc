/* A trusted browser needs both the ordinary PIN session and its own
 * host-only cookie. Only an LCD confirmation can modify the grant list.
 * No session, IP, PIN, plain cookie or user's name is stored in this file. */
#define PL_CLIENT_KEY "pl_clients1"
#define PL_PAIR_MS 120000u
#define PL_CLIENT_COOKIE "__Host-plc="
typedef struct {
    uint32_t version;
    char identity[33];
    uint8_t count, paused, reserved;
    grant_t item[PL_CLIENTS];
} grants_t;
static grants_t grants;
static bool bound;
#include "client_store.inc"
static const char *cookie_value(const char *,const char *);

static void drop_actions(ses_t *s)
{
    memset(s->tickets,0,sizeof s->tickets);
    s->steam_id=s->water_id=0;
}

static const char *issuer_id(void)
{
#ifdef PL_DEVICE_HTTPS
    return pl_https_root_id();
#elif defined(PL_PRIVATE_ISSUER)
    return PL_PRIVATE_ISSUER;
#else
    return NULL;
#endif
}

/* A certificate identifies the machine, never a browser. Bind the registry
 * to that identity and to the generation of the existing PIN secret. */
static void clients_load(void)
{
    grants_t saved={0};
    bound=false;
    memset(&grants,0,sizeof grants);
    client_hold=false;
    client_unreadable=!client_restore(&saved);
    client_issue=client_unreadable?PL_CLIENT_READ:PL_CLIENT_OK;
    if(client_unreadable){hal_log("primus: device list read failed");return;}
    grants=saved;
}

static void clients_bind(void)
{
    const char *root=issuer_id();
    bound=false;
    if(client_unreadable||!root||!*root||!dev_ok)return;
    wp_load();
    char context[112],identity[33];
    int n=snprintf(context,sizeof context,"primus-ctl1|%s|%s",dev_id,root);
    if(n<=0||n>=(int)sizeof context)return;
    mac16(WP.W,sizeof WP.W,context,identity);
    if(!ct_eq(grants.identity,identity,32)){
        memset(&grants,0,sizeof grants);
        grants.version=1;
        memcpy(grants.identity,identity,sizeof identity);
    }
    bound=true;
}

/* A failed revocation must not leave starts enabled for this boot.
 * Clearing tickets cannot cause a pending command to execute on resume. */
static void client_pause_on_error(void)
{
    client_hold=true;
    for(int i=0;i<NK_MIRROR_MAX;i++)drop_actions(&ses[i]);
}

static void client_proof(const char *cookie,char out[33])
{
    char message[48];
    snprintf(message,sizeof message,"browser1|%.32s",cookie);
    mac16(WP.W,sizeof WP.W,message,out);
}

static unsigned saved_index(uint32_t id)
{
    for(unsigned i=0;i<grants.count;i++)if(grants.item[i].id==id)return i;
    return PL_CLIENTS;
}

static bool pending(const ses_t *s)
{
    return s->used&&s->request.id&&hal_millis()-s->requested_ms<PL_PAIR_MS;
}

/* An ID is a UI handle. Always require the matching browser proof as well,
 * including when an expired or removed ID is reused by a later request. */
static bool requested(const ses_t *s)
{
    return pending(s)&&s->client==s->request.id&&ct_eq(s->proof,s->request.proof,32);
}
static bool registered(const ses_t *s)
{
    if(!s||!s->client||!bound)return false;
    unsigned i=saved_index(s->client);
    return i<grants.count&&ct_eq(s->proof,grants.item[i].proof,32);
}

/* This runs only after the IP and the short-lived session token match.
 * Cache proof verification until a cookie or the grant list changes. */
static void client_present(ses_t *s,const fw_mreq_t *rq)
{
    const char *token=cookie_value(rq->cookie,PL_CLIENT_COOKIE);
    if(token&&s->browser[0]&&ct_eq(token,s->browser,32))return;
    if(s->browser[0])drop_actions(s);
    s->browser[0]=s->proof[0]=0;s->client=0;
    if(!token||!bound)return;
    memcpy(s->browser,token,32);s->browser[32]=0;
    client_proof(s->browser,s->proof);
    for(unsigned i=0;i<grants.count;i++)
        if(ct_eq(s->proof,grants.item[i].proof,32))s->client=grants.item[i].id;
    if(pending(s)&&ct_eq(s->proof,s->request.proof,32))s->client=s->request.id;
}

bool nk_mirror_ctl(void)
{
    return on&&bound&&grants.count&&!nk_mirror_paused();
}

static bool client_allowed(const ses_t *s)
{
    return nk_mirror_ctl()&&registered(s);
}

bool nk_mirror_ctl_set(bool allowed)
{
    client_issue=client_unreadable?PL_CLIENT_READ:PL_CLIENT_EXPIRED;
    if(!on||(allowed&&!bound)||!grants.count)return false;
    grants_t changed=grants;
    changed.paused=!allowed;
    if((client_hold||changed.paused!=grants.paused)&&!clients_save(&changed)){
        if(!allowed)client_pause_on_error();
        return false;
    }
    client_issue=PL_CLIENT_OK;
    client_hold=false;
    if(!allowed)for(int i=0;i<NK_MIRROR_MAX;i++)drop_actions(&ses[i]);
    return true;
}

unsigned nk_mirror_saved(void){return grants.count;}
unsigned nk_mirror_code(uint32_t id){return id?1000u+id%9000u:0;}

unsigned nk_mirror_devices(pl_device_t out[PL_DEVICE_ROWS])
{
    unsigned count=0;
    for(int i=0;i<NK_MIRROR_MAX;i++){
        const ses_t *s=&ses[i];
        if(requested(s))
            out[count++]=(pl_device_t){s->request.id,s->request.model,true};
    }
    for(unsigned i=0;i<grants.count;i++)
        out[count++]=(pl_device_t){grants.item[i].id,grants.item[i].model,false};
    return count;
}

/* Generated by a logged-in browser's explicit request. A pending record
 * lives in RAM for two minutes and can never authorize any operation. */
static bool client_request(ses_t *s,unsigned model,char cookie[33])
{
    if(!bound||!model||model>PL_MODELS||registered(s)||requested(s))return false;
    uint32_t id=hal_random_u32();
    for(;;id++){
        if(!id)continue;
        bool used=false;
        for(unsigned i=0;i<grants.count;i++)
            used|=nk_mirror_code(grants.item[i].id)==nk_mirror_code(id);
        for(int i=0;i<NK_MIRROR_MAX;i++)
            used|=pending(&ses[i])&&nk_mirror_code(ses[i].request.id)==nk_mirror_code(id);
        if(!used)break;
    }
    uint8_t raw[16];rnd(raw,sizeof raw);hexs(cookie,raw,sizeof raw);
    s->request=(grant_t){.id=id,.model=model};
    client_proof(cookie,s->request.proof);
    s->requested_ms=hal_millis();
    return true;
}

/* Only the LCD calls this function. Confirm the original record ID, not
 * the row number, which can change while a confirmation dialog is open. */
bool nk_mirror_device_change(uint32_t id,bool approve)
{
    client_issue=client_unreadable?PL_CLIENT_READ:PL_CLIENT_EXPIRED;
    if(!id||client_unreadable)return false;
    grants_t changed=grants;
    if(approve){
        if(!on||!bound)return false;
        if(grants.count>=PL_CLIENTS){client_issue=PL_CLIENT_FULL;return false;}
        for(int i=0;i<NK_MIRROR_MAX;i++){
            ses_t *s=&ses[i];
            if(!requested(s)||s->client!=id)continue;
            if(!changed.count)changed.paused=false;
            changed.item[changed.count++]=s->request;
            if(!clients_save(&changed))return false;
            s->request.id=0;
            drop_actions(s);
            return true;
        }
        return false;
    }
    unsigned i=saved_index(id);
    if(i>=grants.count)return false;
    --changed.count;
    memmove(&changed.item[i],&changed.item[i+1],(changed.count-i)*sizeof(grant_t));
    memset(&changed.item[changed.count],0,sizeof(grant_t));
    if(!clients_save(&changed)){client_pause_on_error();return false;}
    if(!grants.count)client_hold=false;
    for(int k=0;k<NK_MIRROR_MAX;k++){
        ses_t *s=&ses[k];
        if(s->client!=id)continue;
        s->client=0;s->browser[0]=s->proof[0]=0;
        drop_actions(s);
    }
    return true;
}
