// Compile the exact ESP32 header predicate without a board or network.
#include <cassert>
#include <cstdio>
#include <cstring>
struct httpd_req_t { const char *accept, *mode, *cache; };
constexpr int ESP_OK = 0;
static int httpd_req_get_hdr_value_str(httpd_req_t *r, const char *k, char *out, size_t n)
{
    const char *v = !strcmp(k,"Accept") ? r->accept : !strcmp(k,"Sec-Fetch-Mode") ? r->mode : r->cache;
    return v && snprintf(out,n,"%s",v) < (int)n ? ESP_OK : -1;
}
#include "pl_routing.inc"

int main()
{
    httpd_req_t r = {"text/html,application/xhtml+xml", "navigate", "no-cache"};
    assert(!pl_old_session_fetch(&r));
    r.accept = "*/*";
    assert(!pl_old_session_fetch(&r));
    r.mode = nullptr;
    r.cache = nullptr;
    assert(!pl_old_session_fetch(&r));
    r.mode = "cors";
    assert(pl_old_session_fetch(&r));
    r.mode = "same-origin";
    assert(pl_old_session_fetch(&r));
    r.mode = nullptr;
    r.cache = "no-cache";
    assert(pl_old_session_fetch(&r));
    r.accept = "text/html";
    assert(!pl_old_session_fetch(&r));
    assert(!strcmp(pl_touch_icon("/apple-touch-icon.png"),"/a/apple-touch-icon.png"));
    assert(!strcmp(pl_touch_icon("/apple-touch-icon-152x152-precomposed.png"),"/a/apple-touch-icon-152x152.png"));
    assert(!strcmp(pl_touch_icon("/apple-touch-icon-167x167.png"),"/a/apple-touch-icon-167x167.png"));
    assert(!strcmp(pl_touch_icon("/a/apple-touch-icon-180x180.png"),"/a/apple-touch-icon.png"));
    assert(!strcmp(pl_touch_icon("/apple-touch-icon-512x512.png"),"/a/icon-512.png"));
    assert(!strcmp(pl_touch_icon("/a/icon-512.png"),"/a/icon-512.png"));
    assert(!pl_touch_icon("/a/apple-touch-icon-167x167.png.old")&&!pl_touch_icon("/live")&&!pl_touch_icon("/ctl"));
    puts("PASS root routing for Safari, Chromium, generic clients and cached PWA fetches");
}
