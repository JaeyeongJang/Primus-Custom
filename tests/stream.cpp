// Run the station adapter itself with an in-memory IDF transport.
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <initializer_list>
#include <string>
#include "fw_mirror.h"
using esp_err_t=int;
using socklen_t=unsigned;
constexpr int ESP_OK=0, ESP_FAIL=-1, HTTP_GET=1, HTTPD_WS_CLIENT_WEBSOCKET=2,
    HTTPD_WS_TYPE_TEXT=1, AF_INET=2, AF_INET6=10, IPPROTO_TCP=6, TCP_NODELAY=1, pdTRUE=1;
struct sockaddr {int ss_family; struct {uint32_t s_addr;} sin_addr;
    struct {struct {uint32_t u32_addr[4];} un;} sin6_addr;};
using sockaddr_storage=sockaddr;
using sockaddr_in=sockaddr;
using sockaddr_in6=sockaddr;
static uint32_t ntohl(uint32_t n){return n;}
static int getpeername(int,sockaddr *p,socklen_t *){
    p->ss_family=AF_INET;p->sin_addr.s_addr=123;return 0;
}
static void setsockopt(int,int,int,const int *,size_t){}
static void mbedtls_platform_zeroize(void *p,size_t n){memset(p,0,n);}
struct httpd_req_t {
    int method=HTTP_GET,handle=1;
    const char *uri="/stream",*origin="https://primus.local",*authority="primus.local",*cookie="nkm=session";
    void *sess_ctx=nullptr;
    void (*free_ctx)(void *)=nullptr;
};
struct httpd_ws_frame_t {int type; bool final; uint8_t *payload; size_t len;};
static int httpd_req_to_sockfd(httpd_req_t *){return 1;}
static int httpd_ws_get_fd_info(int handle,int){return handle?HTTPD_WS_CLIENT_WEBSOCKET:0;}
static int httpd_req_get_hdr_value_str(httpd_req_t *r,const char *k,char *s,size_t n){
    auto v=!strcmp(k,"Host")?r->authority:!strcmp(k,"Origin")?r->origin:r->cookie;
    return v && snprintf(s,n,"%s",v)<(int)n?ESP_OK:ESP_FAIL;
}
namespace primus {static const char host[]="primus.local";}
static std::string input,output,body_text="{\"v\":[1,2]}";
static unsigned lock_time,format_time=3;
static bool mx=true,locked=false,busy=false;
static unsigned ticks,reads;
static int status=200;
static int pdMS_TO_TICKS(int n){return n;}
static unsigned millis(){return ticks;}
static int xSemaphoreTakeRecursive(bool,int n){
    assert(!locked);
    if(busy){ticks+=n;return 0;}
    ticks+=lock_time;locked=true;return 1;
}
static void nkp_unlock(){assert(locked);locked=false;}
static int httpd_ws_recv_frame(httpd_req_t *,httpd_ws_frame_t *p,size_t n){
    if(input.size()>n)return ESP_FAIL;
    p->len=input.size();p->type=HTTPD_WS_TYPE_TEXT;p->final=true;
    memcpy(p->payload,input.data(),p->len);return ESP_OK;
}
static int httpd_ws_send_frame(httpd_req_t *,httpd_ws_frame_t *p){
    assert(!locked);output.assign((char *)p->payload,p->len);return ESP_OK;
}
static fw_mreq_t mrq;
static char buf[FW_MIRROR_OUT],*mout=buf;
extern "C" bool pl_stream_accept(fw_mreq_t *q){
    assert(locked);return !strcmp(q->cookie,"nkm=session")&&q->client_ip==123;
}
void fw_mirror_take(const fw_mreq_t *q){
    assert(locked && q->client_ip==123 && !strcmp(q->cookie,"nkm=session"));
    assert(!strcmp(q->method,"GET") && !strcmp(q->path,"/live"));
    assert(q->query==(input=="-"?"pack=1":"pack=1&"+input));
    ++reads;
}
size_t fw_mirror_format(char *body,size_t size,fw_mresp_t *rs){
    assert(!locked);rs->status=status;ticks+=format_time;
    return snprintf(body,size,"%s",body_text.c_str());
}
#include "stream.inc"

int main(){
    using primus::stream;
    httpd_req_t r;
    for(int i=0;i<5;++i){
        httpd_req_t bad;
        if(i==0)bad.origin="https://example.com";
        if(i==1)bad.authority="example.com";
        if(i==2)bad.cookie=nullptr;
        if(i==3)bad.cookie="nkm=expired";
        if(i==4)bad.handle=0;
        assert(stream(&bad)==ESP_FAIL && !bad.sess_ctx && !locked);
    }
    assert(stream(&r)==ESP_OK && r.sess_ctx);
    r.method=0;
    for(auto v:{"", "/ctl","stop","from=-1","from=1&drive=0&di=0&cmd=shot","from=0&drive=1&di=2&wi=0"}){
        input=v;assert(stream(&r)==ESP_FAIL);
    }
    assert(reads==0 && output.empty());
    for(auto v:{"-","from=1&drive=7&di=2","from=0&drive=7&di=2&tail=7&wi=4&wb=4294967295"}){
        input=v;assert(stream(&r)==ESP_OK && output=="[200,0,3,{\"v\":[1,2]}]");
    }
    busy=true;
    assert(stream(&r)==ESP_OK && output=="[503,60,0,null]" && reads==3);
    busy=false;status=403;
    assert(stream(&r)==ESP_OK && output=="[403,0,3,null]" && reads==4);
    // Long timings make the relocated prefix overlap its source. A
    // nearly full snapshot must survive unchanged, overflow must not send.
    status=200;
    lock_time=1000000000u;
    format_time=3000000000u;
    body_text="{\"tail\":\""+std::string(FW_MIRROR_OUT-54,'x')+"\"}";
    assert(stream(&r)==ESP_OK && output=="[200,1000000000,3000000000,"+body_text+"]");
    body_text.assign(FW_MIRROR_OUT,'z');
    output.clear();
    assert(stream(&r)==ESP_FAIL && output.empty() && !locked);
    r.free_ctx(r.sess_ctx);
    puts("PASS WSS upgrade, origin, cookie, cursor allowlist, lock timeout, expired session and frame encoding");
}
