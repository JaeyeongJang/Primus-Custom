// Only the public root is available over HTTP, while its LCD page is visible.
// Neither endpoint receives a device identifier or key from the browser.
namespace primus {
static httpd_handle_t enrollment;
static uint32_t localIp, netmask, retryServer, retryEnrollment;
static std::atomic<bool> showing(false);

static esp_err_t sendRoot(httpd_req_t *r) {
    sockaddr_storage peer={};
    socklen_t len=sizeof peer;
    if (!showing.load() || strcmp(r->uri,"/primus.cer") ||
        getpeername(httpd_req_to_sockfd(r),reinterpret_cast<sockaddr *>(&peer),&len)!=0)
        return ESP_FAIL;
    uint32_t ip=0;
    if (peer.ss_family==AF_INET) {
        ip=ntohl(reinterpret_cast<sockaddr_in *>(&peer)->sin_addr.s_addr);
    } else if (peer.ss_family==AF_INET6) {
        auto &a=reinterpret_cast<sockaddr_in6 *>(&peer)->sin6_addr;
        if (a.un.u32_addr[0] || a.un.u32_addr[1] ||
            ntohl(a.un.u32_addr[2])!=0xffff) return ESP_FAIL;
        ip=ntohl(a.un.u32_addr[3]);
    }
    if (!ip || !netmask || (ip&netmask)!=(localIp&netmask)) return ESP_FAIL;
    httpd_resp_set_type(r,"application/x-x509-ca-cert");
    httpd_resp_set_hdr(r,"Cache-Control","no-store");
    httpd_resp_set_hdr(r,"X-Content-Type-Options","nosniff");
    httpd_resp_set_hdr(r,"Connection","close");
    return httpd_resp_send(r,reinterpret_cast<const char *>(id->root),id->rootLen);
}

static void closeEnrollment() {
    showing.store(false);
    if (enrollment) { httpd_stop(enrollment); enrollment=nullptr; }
}

static bool openEnrollment() {
    if (enrollment) return true;
    if (retryEnrollment && int32_t(millis()-retryEnrollment)<0) return false;
    retryEnrollment=millis()+3000;
    if (!hal_wifi_ip(&localIp,&netmask)) return false;
    httpd_config_t c=HTTPD_DEFAULT_CONFIG();
    c.server_port=80;
    c.ctrl_port=32770;
    c.max_open_sockets=1;
    c.lru_purge_enable=true;
    c.recv_wait_timeout=1;
    c.send_wait_timeout=1;
    static const httpd_uri_t route={"/primus.cer",HTTP_GET,sendRoot,nullptr};
    if (httpd_start(&enrollment,&c)!=ESP_OK) { enrollment=nullptr; return false; }
    if (httpd_register_uri_handler(enrollment,&route)!=ESP_OK) {
        closeEnrollment();
        return false;
    }
    retryEnrollment=0;
    showing.store(true);
    return true;
}

static void stopMirror() {
    closeEnrollment();
    if (msrv) { httpd_ssl_stop(msrv); msrv=nullptr; }
    if (mdnsUp) { mdns_free(); mdnsUp=false; }
    retryServer=0;
    status="HTTPS 준비 중";
}

static int failStart(const char *message) {
    stopMirror();
    retryServer=millis()+10000;
    status=message;
    return 0;
}
}

extern "C" const char *pl_https_status(void) { return primus::status; }
extern "C" const char *pl_https_host(void) { return primus::host; }
// A read-only identity lookup must never open the certificate download port.
extern "C" const char *pl_https_root_id(void) {
    return primus::phase.load()==primus::Ready ? primus::fingerprint : nullptr;
}
extern "C" bool pl_https_prepare(const char *owner) { return primus::identityReady(owner); }
extern "C" bool pl_https_expired(void) {
    using namespace primus;
    return phase.load()==Ready && time(nullptr)>=time_t(id->expires);
}
extern "C" void pl_https_hide_cert(void) { primus::closeEnrollment(); }
extern "C" const char *pl_https_cert(char *url,size_t cap) {
    using namespace primus;
    if (!msrv || phase.load()!=Ready || !openEnrollment()) return nullptr;
    snprintf(url,cap,"http://%u.%u.%u.%u/primus.cer",localIp>>24,(localIp>>16)&255,(localIp>>8)&255,localIp&255);
    return fingerprint;
}

extern "C" int hal_mirror_serve(bool on) {
    using namespace primus;
    if (!on) { stopMirror(); return 0; }
    if (msrv) return 443;
    if (phase.load()!=Ready || (retryServer && int32_t(millis()-retryServer)<0)) return 0;
    if (!mout) mout=static_cast<char *>(ps_malloc(FW_MIRROR_OUT));
    if (!mpbp) mpbp=static_cast<fw_mpost_t *>(ps_malloc(sizeof(fw_mpost_t)));
    if (!mout || !mpbp) return failStart("HTTPS 메모리 부족");
    if (mdns_init()!=ESP_OK) return failStart("mDNS 시작 실패");
    mdnsUp=true;
    if (mdns_hostname_set(node)!=ESP_OK) return failStart("mDNS 주소 실패");

    // IDF 4.4 uses cacert_pem for the server certificate. mbedTLS accepts DER.
    httpd_ssl_config_t tls=HTTPD_SSL_CONFIG_DEFAULT();
    tls.cacert_pem=id->leaf;
    tls.cacert_len=id->leafLen;
    tls.prvtkey_pem=id->key;
    tls.prvtkey_len=id->keyLen;
    tls.port_secure=443;
    tls.httpd.stack_size=12288;
    tls.httpd.ctrl_port=32769;
    tls.httpd.max_open_sockets=2;
    tls.httpd.lru_purge_enable=true;
    tls.httpd.recv_wait_timeout=2;
    tls.httpd.send_wait_timeout=2;
    tls.httpd.uri_match_fn=httpd_uri_match_wildcard;
    if (httpd_ssl_start(&msrv,&tls)!=ESP_OK) {
        msrv=nullptr;
        return failStart("HTTPS 시작 실패");
    }
    // Exact WebSocket match must precede the wildcard station route.
    static const httpd_uri_t streamRoute={"/stream",HTTP_GET,primus::stream,nullptr,true,false,nullptr};
    static const httpd_uri_t getRoute={"/*",HTTP_GET,mirror_any,nullptr};
    static const httpd_uri_t iconHead={"/*",HTTP_HEAD,mirror_any,nullptr};
    static const httpd_uri_t postRoute={"/ctl",HTTP_POST,mirror_any,nullptr};
    if (httpd_register_uri_handler(msrv,&streamRoute)!=ESP_OK ||
        httpd_register_uri_handler(msrv,&getRoute)!=ESP_OK ||
        httpd_register_uri_handler(msrv,&iconHead)!=ESP_OK ||
        httpd_register_uri_handler(msrv,&postRoute)!=ESP_OK) return failStart("HTTPS 연결 실패");
    primus::status="HTTPS";
    return 443;
}
