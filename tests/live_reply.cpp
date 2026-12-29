// PC test for the mirror response writer. The IDF transport is stubbed.
#include <cassert>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <string>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>

using esp_err_t=int;
constexpr int ESP_OK=0, ESP_FAIL=-1, FW_MIRROR_OUT=12288;
struct httpd_req_t {
    std::string wire;
    int chunk=FW_MIRROR_OUT,calls=0;
    bool fallback=false;
};
static int httpd_req_to_sockfd(httpd_req_t *){return -1;}
static int httpd_send(httpd_req_t *r,const char *buf,size_t n){
    ++r->calls;
    int written=std::min(r->chunk,(int)n);
    if(written>0)r->wire.append(buf,written);
    return written;
}
static int httpd_resp_send(httpd_req_t *r,const char *buf,size_t n){
    r->fallback=true;
    r->wire.assign(buf,n);
    return ESP_OK;
}
#include "../firmware/pwa/live.inc"
int main(){
    char out[FW_MIRROR_OUT];
    for(int chunk:{1,15,FW_MIRROR_OUT}){
        httpd_req_t r;
        r.chunk=chunk;
        std::string data=u8"{\"prof\":\"커피\",\"flow\":4.6}";
        memcpy(out,data.data(),data.size());
        assert(pl_json_reply(&r,out,data.size(),138,2)==ESP_OK);
        assert(!r.fallback);
        assert(r.wire=="HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "+
            std::to_string(data.size())+"\r\nCache-Control: no-store\r\nX-Frame-Options: DENY\r\n"
            "Server-Timing: lcd;dur=138, app;dur=2\r\n\r\n"+data);
        if(chunk==FW_MIRROR_OUT)assert(r.calls==1);
    }
    httpd_req_t r;
    memset(out,'x',sizeof out);
    assert(pl_json_reply(&r,out,sizeof out,0,0)==ESP_OK&&r.fallback);
    assert(r.wire==std::string(sizeof out,'x'));
    r.chunk=0;
    assert(pl_json_reply(&r,out,5,0,0)==ESP_FAIL&&r.calls==1);
    puts("PASS one TLS send, short writes, UTF-8 length, headers, full-buffer fallback, closed socket");
}
