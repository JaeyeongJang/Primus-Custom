/* Format outside the LCD lock from Q. No HTML, user credentials or live
 * pointers in any handshake. All dynamic responses are served no-store. */
size_t fw_mirror_format(char *out, size_t cap, fw_mresp_t *rs)
{
    memset(rs, 0, sizeof *rs);
    if (!out || !cap) { rs->status = 503; return 0; }
    wb_t b = { out, cap, 0 };
    out[0] = 0;
    rs->status = 200;
    strcpy(rs->ctype, "application/json");
    switch (Q.kind) {
    case R_OFF:
    case R_SUBNET:
        rs->status = 403;
        strcpy(rs->ctype, "text/plain; charset=utf-8");
        put(&b, "같은 Wi-Fi에서 머신의 웹 연결을 확인하세요.");
        break;
    case R_FULL:
        rs->status = 429;
        strcpy(rs->ctype, "text/plain; charset=utf-8");
        put(&b, "이미 세 기기가 연결되어 있습니다. 다른 기기에서 로그아웃한 후 다시 시도하세요.");
        break;
    case R_ROOT:
    case R_SESSION:
    case R_COMPAT:
        if (Q.cookie[0])
            snprintf(rs->set_cookie, sizeof rs->set_cookie,
                     "nkm=%s; Path=/; Secure; HttpOnly; SameSite=Lax", Q.cookie);
        if (Q.kind == R_ROOT) {
            rs->status = 302;
            strcpy(rs->ctype, "text/plain");
            strcpy(rs->location, Q.csrf[0] ? "/a/primus.html" : "/a/check.html");
        } else if (Q.kind == R_COMPAT) {
            /* A cached 0.20 page reads these fields as text until its worker updates. */
            strcpy(rs->ctype, "text/plain");
            if (Q.csrf[0]) put(&b, "window.NK={dev:\"%s\",fw:\"%s\",csrf:\"%s\"}",
                               Q.device, NK_FW_VERSION, Q.csrf);
        } else if (Q.csrf[0]) {
#if defined(PL_DEVICE_HTTPS) && defined(ESP_PLATFORM)
            put(&b, "{\"wss\":1,\"dev\":\"%s\",\"fw\":\"%s\",\"csrf\":\"%s\"}",
                Q.device, NK_FW_VERSION, Q.csrf);
#else
            put(&b, "{\"dev\":\"%s\",\"fw\":\"%s\",\"csrf\":\"%s\"}",
                Q.device, NK_FW_VERSION, Q.csrf);
#endif
        } else put(&b, "{}");
        break;
    case R_PIN_OK:
        strcpy(rs->ctype, "text/plain");
        snprintf(rs->set_cookie, sizeof rs->set_cookie,
                 "nkw=%s; Path=/; Secure;%s HttpOnly; SameSite=Lax", Q.pcookie,
                 Q.remember ? " Max-Age=34560000;" : "");
        put(&b, "OK");
        break;
    case R_LOGOUT:
        strcpy(rs->ctype, "text/plain");
        strcpy(rs->set_cookie, "nkw=; Path=/; Secure; Max-Age=0; HttpOnly; SameSite=Lax");
        put(&b, "OK");
        break;
    case R_PIN_BAD:
    case R_PIN_LOCK:
        rs->status = Q.kind == R_PIN_LOCK ? 429 : 403;
        strcpy(rs->ctype, "text/plain");
        put(&b, "%s", Q.kind == R_PIN_LOCK ? "lock" : "bad");
        break;
    case R_AUTH:
        rs->status = 403;
        put(&b, "{\"err\":\"auth\"}");
        break;
    case R_PL_INFO:
    case R_PL_HISTORY:
        pl_format(&b);
        break;
    case R_PROF:
        put(&b, "%s", pjs);
        break;
    case R_SHOT:
        put(&b, "{\"from\":%d,\"n\":%d,\"hist_n\":%d,\"shot\":%lu,\"hz\":10",
            Q.from, Q.n, Q.hist_n, (unsigned long)Q.shots);
        put_arrs(&b);
        put(&b, "}");
        break;
#include "native/live.inc"
    case R_CTL:
        if(Q.pcookie[0]&&!strcmp(Q.c_cmd,"pair"))
            snprintf(rs->set_cookie,sizeof rs->set_cookie,
                     PL_CLIENT_COOKIE "%s; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=34560000",Q.pcookie);
        put(&b, "{\"ok\":%s,\"cmd\":\"%s\",\"code\":\"%s\",\"v\":%.0f,\"msg\":",
            Q.c_ok ? "true" : "false", Q.c_cmd, Q.c_code, (double)Q.c_v);
        put_js(&b, Q.c_msg);
        if(Q.c_ok&&!strcmp(Q.c_code,"accepted"))
            put(&b,",\"applied_ms\":%lu",(unsigned long)Q.applied_ms);
        if(Q.guard_id)put(&b,",\"guard\":\"%08lx\"",(unsigned long)Q.guard_id);
        pl_write_aux(&b);
        put(&b, "}");
        break;
    case R_CTL_DENY:
        rs->status = 403;
        put(&b, "{\"ok\":false,\"code\":\"%s\",\"msg\":", Q.c_code);
        put_js(&b, !strcmp(Q.c_code, "off") ?
               (Q.lang == 1 ? "Browser not approved." : "설정 → 웹 연결 → 허용된 기기를 확인하세요.") :
               !strcmp(Q.c_code, "auth") ? (Q.lang == 1 ? "The session ended." : "접속이 끝났습니다.") :
               (Q.lang == 1 ? "Refused." : "거절되었습니다."));
        put(&b, "}");
        break;
    case R_CTL_RATE:
        rs->status = 429;
        put(&b, "{\"ok\":false,\"code\":\"rate\",\"msg\":\"%s\"}",
            Q.lang == 1 ? "Too fast - try again." : "너무 빠릅니다. 다시 해 주세요.");
        break;
    case R_CTL_BAD:
        rs->status = 400;
        put(&b, "{\"ok\":false,\"code\":\"bad\"}");
        break;
    default:
        rs->status = 404;
        strcpy(rs->ctype, "text/plain");
        put(&b, "Not found");
        break;
    }
    return b.n;
}
