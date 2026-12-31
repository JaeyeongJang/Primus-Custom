/* A profile POST does not produce a profile snapshot. The serialized HTTP
 * worker can reuse that same aligned PSRAM allocation during validation. */
_Static_assert(sizeof(pl_espresso_t) <= PJS_N, "espresso scratch");
_Static_assert(sizeof(pl_brewing_t) <= PJS_N, "brewing scratch");

/* Share the existing PSRAM buffer used by the detail JSON writer. The UI
 * lock keeps GET, validation, replacement and selection on a single snapshot. */
static mk_steps_t *pl_steps(int i)
{
    static mk_steps_t *st;
    if (!st) st = (mk_steps_t *)hal_psram_alloc(sizeof *st);
    if (st) mk_prof_get_steps(i, st);
    return st;
}

static uint32_t pl_espresso_rev(int i, const mk_steps_t *st)
{
    const char *name = g_profiles[i].name;
    nk_pi_t pi = {0};
    mk_prof_get_pi(i, &pi);
    uint32_t rev = pl_revision(2166136261u, name, strlen(name));
    const float fields[] = {pi.end, pi.method, pi.pres, pi.flow, pi.time, pi.ml, pi.wait};
    rev = pl_revision(rev, fields, sizeof fields);
    return pl_revision(rev, st, sizeof *st);
}

/* At most one revision calculation per active profile/drive. A browser
 * first opened after completion must not attribute a newly edited preset
 * to an old trace. Do not expose a revision for paddle or smart drives. */
static void pl_capture_profile(void)
{
    static uint32_t last, origin, revision;
    static int slot=-1;
    const pl_drive_batch_t *d=&Q.drive;
    if (!d->id || d->brew || d->smart || !d->n) return;
    if (d->running && d->rows[d->n-1].mode==2 &&
        (last!=d->id || origin!=d->origin_ms || slot!=g_prefs.profile)) {
        int i=g_prefs.profile;
        if (i<0 || i>=PROFILE_COUNT) return;
        const mk_steps_t *st=pl_steps(i);
        if (!st) return;
        revision=pl_espresso_rev(i,st);
        last=d->id; origin=d->origin_ms; slot=i;
    }
    if (last==d->id && origin==d->origin_ms && slot==g_prefs.profile) {
        Q.profile_slot=(unsigned)slot;
        Q.profile_rev=revision;
        Q.have_profile=true;
    }
}

static bool pl_unchanged(bool espresso, int i, const char *p)
{
    if (i < 0 || i >= (espresso ? PROFILE_COUNT : 3)) return false;
    uint32_t rev;
    if (espresso) {
        if (!mk_prof_used(i)) return false;
        const mk_steps_t *st = pl_steps(i);
        if (!st) return false;
        rev = pl_espresso_rev(i, st);
    } else rev = pl_brew_rev(i);
    char expected[10];
    snprintf(expected, sizeof expected, "%08lx\"", (unsigned long)rev);
    return !strncmp(p, expected, 9);
}

void fw_mirror_take_post(const fw_mreq_t *rq, const fw_mpost_t *pb)
{
    if (!begin_request(rq) || strcmp(rq->method, "POST") ||
        strcmp(rq->path, "/ctl") || !pb) return;
    ses_t *se = ses_of(rq);
    char org[40];
    snprintf(org, sizeof org, "https://%s", addr);
    const char *body = pb->body;
    bool printable = pb->len && pb->len <= FW_MIRROR_BODY && !body[pb->len];
    for (size_t i = 0; i < pb->len && printable; i++)
        if ((unsigned char)body[i] < 0x20 || (unsigned char)body[i] > 0x7e) printable = false;
    /* One exact, non-actuating envelope may ask for LCD approval. No
     * command path below is reachable with a registration request. */
    static const char pair_prefix[]="{\"pl\":24,\"cmd\":\"pair\",\"v\":";
    const size_t n=sizeof pair_prefix-1;
    bool pair=printable&&pb->len==n+2&&!memcmp(body,pair_prefix,n)&&
        body[n]>='1'&&body[n]<='0'+PL_MODELS&&body[n+1]=='}';
    const char *bad = !se ? "auth" : !pair&&!client_allowed(se) ? "off" :
        strlen(pb->csrf) != 32 || !ct_eq(pb->csrf, se->csrf, 32) ? "csrf" :
        strcmp(pb->origin, org) ? "origin" :
        strncmp(pb->ctype, "application/json", 16) ||
        (pb->ctype[16] && pb->ctype[16] != ';') ? "ctype" : NULL;
    if (bad) {
        Q.kind = R_CTL_DENY;
        snprintf(Q.c_code, sizeof Q.c_code, "%s", bad);
        nk_log("primus: local command refused (%s)", bad);
        return;
    }
    uint32_t now = hal_millis();
    if(pair){
        if(se->cmd_ms&&now-se->cmd_ms<RM_GAP_MS){Q.kind=R_CTL_RATE;return;}
        if(!client_request(se,body[n]-'0',Q.pcookie)){
            Q.kind=R_CTL_DENY;strcpy(Q.c_code,"changed");return;
        }
        se->cmd_ms=now?now:1u;
        Q.kind=R_CTL;Q.c_ok=true;Q.c_v=nk_mirror_code(se->request.id);
        strcpy(Q.c_cmd,"pair");strcpy(Q.c_code,"pending");
        return;
    }
    static const char restore[]="{\"pl\":27,\"cmd\":\"settings\",\"v\":[";
    if(printable&&!strncmp(body,restore,sizeof restore-1)){
        if(se->cmd_ms&&now-se->cmd_ms<RM_GAP_MS){Q.kind=R_CTL_RATE;return;}
        Q.kind=R_CTL_BAD;
        const char *p=body+sizeof restore-1;
        uint16_t settings[PL_SETTING_COUNT];
        for(int i=0;i<PL_SETTING_COUNT;i++){
            unsigned v=0;
            if(*p<'0'||*p>'9')return;
            while(*p>='0'&&*p<='9'){
                v=v*10+(*p++-'0');
                if(v>300)return;
            }
            if(*p++!=(i==PL_SETTING_COUNT-1?']':','))return;
            settings[i]=v;
        }
        if(strncmp(p,",\"rev\":",7))return;
        p+=7;
        uint32_t rev=0;
        while(*p>='0'&&*p<='9'){
            unsigned n=*p++-'0';
            if(rev>(UINT32_MAX-n)/10)return;
            rev=rev*10+n;
        }
        if(!rev||strcmp(p,"}"))return;
        se->cmd_ms=now?now:1u;
        Q.kind=R_CTL;Q.c_ok=pl_settings_apply(settings,rev);
        strcpy(Q.c_cmd,"settings");strcpy(Q.c_code,Q.c_ok?"saved":"changed");
        if(Q.c_ok)for(int j=0;j<NK_MIRROR_MAX;j++)memset(ses[j].tickets,0,sizeof ses[j].tickets);
        return;
    }
    // A live read never prolongs steam or water. As for starts, require
    // approval, origin, CSRF and the exact request shape. No action queue.
    if(printable && !strncmp(body,"{\"pl\":27,",9)){
        for(int water=0;water<2;water++)for(int end=0;end<2;end++){
            uint32_t id=water?se->water_id:se->steam_id;
            char expected[80];
            const char *cmd=end?"release":"keep";
            snprintf(expected,sizeof expected,"{\"pl\":27,\"cmd\":\"%s\",\"v\":%d,\"rev\":\"%08lx\"}",cmd,water,(unsigned long)id);
            if(strcmp(expected,body))continue;
            Q.kind=R_CTL;Q.c_ok=ctrl_web_guard(water,id,end);
            strcpy(Q.c_cmd,cmd);strcpy(Q.c_code,Q.c_ok?"ok":"changed");
            return;
        }
        Q.kind=R_CTL_BAD;return;
    }
    // Motion has its own exact envelope. Never dispatch legacy receipt tests.
    // Do not queue or replay starts. Stops bypass the ordinary write cooldown.
    if(printable && !strncmp(body,"{\"pl\":23,",9)){
        /* A late second tap cannot start a new cycle or stop a different one.
         * It may stop only the named, still-active dose, even during cooldown. */
        if(!strncmp(body+9,"\"cmd\":\"end",10)){
            pl_aux_t active;
            static const char purge_stop[]="\"cmd\":\"endpurge\"";
            if(!strncmp(body+9,purge_stop,sizeof purge_stop-1))ctrl_web_aux(&active);
            else ctrl_web_water_aux(&active);
            const char *cmd=active.op==8?"endpurge":active.op==32?"endflush":"endhot";
            char expected[80];
            snprintf(expected,sizeof expected,"{\"pl\":23,\"cmd\":\"%s\",\"v\":0,\"rev\":\"%08lx\"}",cmd,(unsigned long)active.id);
            if(!active.op||strcmp(body,expected)||!ctrl_web_end_aux(&active)){
                Q.kind=R_CTL_DENY;strcpy(Q.c_code,"changed");return;
            }
            for(int j=0;j<NK_MIRROR_MAX;j++)memset(ses[j].tickets,0,sizeof ses[j].tickets);
            if(active.op==8)se->wand_ms=now?now:1u;else se->pump_ms=now?now:1u;
            Q.kind=R_CTL;Q.c_ok=true;
            Q.applied_ms=hal_millis();
            strcpy(Q.c_cmd,cmd);strcpy(Q.c_code,"accepted");
            return;
        }
        static const char *const names[]={"shot","stop","steam","purge","soff","flush","hot","heat","sheat","hoff","shoff","brewoff","smart","brew"};
        for(unsigned i=0;i<sizeof names/sizeof *names;i++){
            unsigned op=1u<<i;
            bool stop=op==2||op==16||op==2048;
            bool start=op==PL_OP_PROFILE||op==PL_OP_SMART||op==PL_OP_BREW;
            /* Independent repeat protection for the pump and steam wand. */
            uint32_t *last=(op==4||op==8||op==16)?&se->wand_ms:
                (start||op==32||op==64||op==2048)?&se->pump_ms:&se->cmd_ms;
            char expected[80];
            for(int k=0;k<2;k++){
                uint32_t id=stop?0:se->tickets[k].id;
                snprintf(expected,sizeof expected,"{\"pl\":23,\"cmd\":\"%s\",\"v\":0,\"rev\":\"%08lx\"}",names[i],(unsigned long)id);
                if(strcmp(body,expected))continue;
                if(!stop&&(!id||now-se->tickets[k].issued>2500u||
                   (start&&se->tickets[k].plan!=pl_start_plan())||
                   se->tickets[k].profile!=g_prefs.profile||!(se->tickets[k].ops&op)||
                   (*last&&now-*last<RM_GAP_MS)||(se->cmd_ms&&now-se->cmd_ms<RM_GAP_MS))){
                    Q.kind=R_CTL_DENY;strcpy(Q.c_code,"busy");return;
                }
                for(int j=0;j<NK_MIRROR_MAX;j++)memset(ses[j].tickets,0,sizeof ses[j].tickets);
                *last=now?now:1u;
                Q.kind=R_CTL;Q.c_v=0;Q.c_ok=pl_operate(op,(op==32||op==64)?&se->water_id:&se->steam_id);
                Q.applied_ms=hal_millis();
                if(Q.c_ok&&(op==4||op==8||op==32||op==64))
                    Q.guard_id=op>=32?se->water_id:se->steam_id;
                if(Q.c_ok&&op==8)ctrl_web_aux(&Q.aux);
                if(Q.c_ok&&(op==32||op==64))ctrl_web_water_aux(&Q.aux);
                strcpy(Q.c_cmd,names[i]);strcpy(Q.c_code,Q.c_ok?"accepted":"busy");
                Q.c_msg[0]=0;
                return;
            }
        }
        Q.kind=R_CTL_BAD;return;
    }
    const bool tare_request=printable&&!strcmp(body,"{\"pl\":12,\"cmd\":\"tare\",\"v\":0}");
    uint32_t *last=tare_request?&se->tare_ms:&se->cmd_ms;
    if (*last && now - *last < RM_GAP_MS) { Q.kind = R_CTL_RATE; return; }
    *last = now ? now : 1u;
#include "commands.inc"
    const char *why = NULL, *code;
    if (!pjs) pjs = hal_psram_alloc(PJS_N);
    if (!pjs) { Q.kind = R_CTL_BAD; return; }
    if (revision && !pl_unchanged(espresso, (int)v, fields.text[K_REV - K_CMD])) {
        code = "conflict";
        why = "머신의 프로필이 변경되었습니다. 다시 읽어 주세요.";
    } else if (espresso) {
        pl_espresso_t *psq = (pl_espresso_t *)pjs;
        if (!read_espresso(&fields, psq)) { Q.kind = R_CTL_BAD; return; }
        psq->create = create;
        psq->select = transfer;
        code = pl_save_espresso((int)v, psq, &why);
    } else {
        pl_brewing_t *bsq = (pl_brewing_t *)pjs;
        if (!read_brewing(&fields, bsq)) { Q.kind = R_CTL_BAD; return; }
        bsq->select = transfer;
        code = pl_save_brewing((int)v, bsq, &why);
    }
    Q.c_v = v;
    Q.kind = R_CTL;
    Q.c_ok = !code;
    snprintf(Q.c_cmd, sizeof Q.c_cmd, "%s", cmd);
    snprintf(Q.c_code, sizeof Q.c_code, "%s", code ? code : "ok");
    const char *msg = espresso ? "프로필을 저장했습니다" : "프리셋을 저장했습니다";
    snprintf(Q.c_msg, sizeof Q.c_msg, "%s", tr(!code ? msg : why ? why : "할 수 없습니다"));
    nk_log("primus: %s %d %s", cmd, (int)v, Q.c_code);
}
