// Read-only, credit-based live stream. One bounded cursor advances one sample.
// Both transports run on the same httpd task. Never retain Q or the shared
// output buffer across frames, and never hold the LCD mutex for TLS I/O.
extern "C" bool pl_stream_accept(fw_mreq_t *);
namespace primus {
struct Viewer {
    uint32_t ip;
    char cookie[sizeof mrq.cookie];
};
static void forgetViewer(void *ctx) {
    if (ctx) mbedtls_platform_zeroize(ctx,sizeof(Viewer));
    free(ctx);
}

static esp_err_t openStream(httpd_req_t *r) {
    const int fd=httpd_req_to_sockfd(r);
    char origin[64], authority[48], expected[64];
    snprintf(expected,sizeof expected,"https://%s",host);
    // IDF 4.4 performs the Upgrade before calling the GET handler. Refuse
    // ordinary GETs and untrusted upgrades before installing any context.
    if (r->sess_ctx || strcmp(r->uri,"/stream") ||
        httpd_ws_get_fd_info(r->handle,fd)!=HTTPD_WS_CLIENT_WEBSOCKET ||
        httpd_req_get_hdr_value_str(r,"Host",authority,sizeof authority)!=ESP_OK ||
        strcasecmp(authority,host) ||
        httpd_req_get_hdr_value_str(r,"Origin",origin,sizeof origin)!=ESP_OK ||
        strcasecmp(origin,expected)) return ESP_FAIL;
    sockaddr_storage peer={};
    socklen_t len=sizeof peer;
    if (getpeername(fd,reinterpret_cast<sockaddr *>(&peer),&len)!=0) return ESP_FAIL;
    memset(&mrq,0,sizeof mrq);
    if (peer.ss_family==AF_INET)
        mrq.client_ip=ntohl(reinterpret_cast<sockaddr_in *>(&peer)->sin_addr.s_addr);
    else if (peer.ss_family==AF_INET6) {
        const auto &a=reinterpret_cast<sockaddr_in6 *>(&peer)->sin6_addr;
        if (a.un.u32_addr[0] || a.un.u32_addr[1] || ntohl(a.un.u32_addr[2])!=0xffff)
            return ESP_FAIL;
        mrq.client_ip=ntohl(a.un.u32_addr[3]);
    } else return ESP_FAIL;
    if (!mrq.client_ip ||
        httpd_req_get_hdr_value_str(r,"Cookie",mrq.cookie,sizeof mrq.cookie)!=ESP_OK ||
        !mx || xSemaphoreTakeRecursive(mx,pdMS_TO_TICKS(60))!=pdTRUE) return ESP_FAIL;
    bool ok=pl_stream_accept(&mrq);
    nkp_unlock();
    if (!ok) return ESP_FAIL;
    auto *viewer=static_cast<Viewer *>(calloc(1,sizeof(Viewer)));
    if (!viewer) return ESP_FAIL;
    viewer->ip=mrq.client_ip;
    memcpy(viewer->cookie,mrq.cookie,sizeof viewer->cookie);
    r->sess_ctx=viewer;
    r->free_ctx=forgetViewer;
    const int one=1;
    setsockopt(fd,IPPROTO_TCP,TCP_NODELAY,&one,sizeof one);
    return ESP_OK;
}

// Only the two dashboard cursor forms and the connection check are legal.
// No URLs, credentials, arbitrary query strings or commands on this channel.
static bool cursor(const char *s) {
    if (!strcmp(s,"-")) return true;
    for (const char *key : {"from=","&drive=","&di=","&tail=","&wi=","&wb="}) {
        size_t n=strlen(key);
        if (strncmp(s,key,n)) {
            if (!strcmp(key,"&tail=")) continue;
            if (!strcmp(key,"&wi=") && !*s) return true;
            return false;
        }
        s+=n;
        size_t digits=strspn(s,"0123456789");
        if (!digits || digits>10) return false;
        s+=digits;
    }
    return !*s;
}

static esp_err_t stream(httpd_req_t *r) {
    if (r->method==HTTP_GET) return openStream(r);
    const auto *viewer=static_cast<const Viewer *>(r->sess_ctx);
    if (!viewer || !mout) return ESP_FAIL;
    char input[113]={};
    httpd_ws_frame_t packet={};
    packet.payload=reinterpret_cast<uint8_t *>(input);
    if (httpd_ws_recv_frame(r,&packet,sizeof input-1)!=ESP_OK ||
        packet.type!=HTTPD_WS_TYPE_TEXT || !packet.final || !packet.len ||
        packet.len!=strlen(input) || !cursor(input)) return ESP_FAIL;
    memset(&mrq,0,sizeof mrq);
    mrq.client_ip=viewer->ip;
    memcpy(mrq.cookie,viewer->cookie,sizeof mrq.cookie);
    strcpy(mrq.method,"GET");
    strcpy(mrq.path,"/live");
    snprintf(mrq.query,sizeof mrq.query,"pack=1%s%s",input[0]=='-'?"":"&",input[0]=='-'?"":input);

    const uint32_t start=millis();
    uint32_t acquired;
    int status=503;
    size_t size=0;
    constexpr size_t prefix=40;
    char *body=mout+prefix;
    if (mx && xSemaphoreTakeRecursive(mx,pdMS_TO_TICKS(60))==pdTRUE) {
        acquired=millis();
        fw_mirror_take(&mrq); // subnet, session lifetime, current permissions and ticket
        nkp_unlock();
        fw_mresp_t response={};
        size=fw_mirror_format(body,FW_MIRROR_OUT-prefix-1,&response);
        status=response.status;
        if (status==200 && (!size || size>=FW_MIRROR_OUT-prefix-2 || body[size-1]!='}'))
            return ESP_FAIL;
    } else acquired=millis();
    if (status!=200) {
        if (status!=403 && status!=503) return ESP_FAIL;
        memcpy(body,"null",4);
        size=4;
    }
    int n=snprintf(mout,prefix,"[%d,%lu,%lu,",status,(unsigned long)(acquired-start),
                   (unsigned long)(millis()-acquired));
    if (n<=0 || size_t(n)>=prefix) return ESP_FAIL;
    // Keep the JSON in place, including long catch-up batches. The small
    // header can overlap its final position within the reserved prefix.
    memmove(body-n,mout,n);
    body[size]=']';
    httpd_ws_frame_t reply={};
    reply.type=HTTPD_WS_TYPE_TEXT;
    reply.payload=reinterpret_cast<uint8_t *>(body-n);
    reply.len=n+size+1;
    return httpd_ws_send_frame(r,&reply);
}
}
