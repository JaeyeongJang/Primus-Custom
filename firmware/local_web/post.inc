/* A profile POST does not produce a profile snapshot. The serialized HTTP
 * worker can reuse that same aligned PSRAM allocation during validation. */
_Static_assert(sizeof(pl_espresso_t) <= PJS_N, "espresso scratch");
_Static_assert(sizeof(pl_brewing_t) <= PJS_N, "brewing scratch");

void fw_mirror_take_post(const fw_mreq_t *rq, const fw_mpost_t *pb)
{
    if (!begin_request(rq) || strcmp(rq->method, "POST") ||
        strcmp(rq->path, "/ctl") || !pb) return;
    ses_t *se = ses_of(rq);
    char org[40];
    snprintf(org, sizeof org, "https://%s", addr);
    const char *bad = !se ? "auth" : !ctl ? "off" :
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
    if (se->cmd_ms && now - se->cmd_ms < RM_GAP_MS) { Q.kind = R_CTL_RATE; return; }
    se->cmd_ms = now ? now : 1u;
    const char *body = pb->body;
    bool printable = pb->len && pb->len <= FW_MIRROR_BODY && !body[pb->len];
    for (size_t i = 0; i < pb->len && printable; i++)
        if ((unsigned char)body[i] < 0x20 || (unsigned char)body[i] > 0x7e) printable = false;
#include "commands.inc"
    const char *why = NULL, *code;
    if (!pjs) pjs = hal_psram_alloc(PJS_N);
    if (!pjs) { Q.kind = R_CTL_BAD; return; }
    if (espresso) {
        pl_espresso_t *psq = (pl_espresso_t *)pjs;
        if (!read_espresso(&fields, psq)) { Q.kind = R_CTL_BAD; return; }
        code = pl_save_espresso((int)v, psq, &why);
    } else {
        pl_brewing_t *bsq = (pl_brewing_t *)pjs;
        if (!read_brewing(&fields, bsq)) { Q.kind = R_CTL_BAD; return; }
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
