// The mirror's httpd task serializes requests and owns mout. Keep JSON
// headers and body together so small TLS records don't wait on separate ACKs.
// httpd_send dispatches through the IDF HTTPS session's TLS send override.
static esp_err_t pl_json_reply(httpd_req_t *r, char *body, size_t size,
                               uint32_t wait, uint32_t work) {
    char header[224];
    int n=snprintf(header,sizeof header,
        "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
        "Content-Length: %u\r\nCache-Control: no-store\r\nX-Frame-Options: DENY\r\n"
        "Server-Timing: lcd;dur=%lu, app;dur=%lu\r\n\r\n",
        (unsigned)size,(unsigned long)wait,(unsigned long)work);
    if(n<=0 || (size_t)n>=sizeof header || size>FW_MIRROR_OUT-(size_t)n)
        return httpd_resp_send(r,body,size);
    memmove(body+n,body,size);
    memcpy(body,header,n);
    const int one=1;
    setsockopt(httpd_req_to_sockfd(r),IPPROTO_TCP,TCP_NODELAY,&one,sizeof one);
    size_t left=size+n;
    while(left){
        int wrote=httpd_send(r,body,left);
        if(wrote<=0 || (size_t)wrote>left)return ESP_FAIL;
        body+=wrote;
        left-=wrote;
    }
    return ESP_OK;
}
