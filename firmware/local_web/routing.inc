/* A Web Clip may fetch a size-specific icon outside /a/ without a session.
 * Only exact icon names are aliases. Still require the normal LAN checks. */
static const char *pl_touch_icon(const char *path)
{
    if (!strncmp(path,"/a/",3)) path+=2;
    if (!strcmp(path,"/icon-512.png")) return "/a/icon-512.png";
    if (!strcmp(path,"/icon-192.png")) return "/a/icon-192.png";
    if (strncmp(path,"/apple-touch-icon",17)) return nullptr;
    const char *suffix=path+17;
    const char *asset="/a/apple-touch-icon.png";
    if (!strncmp(suffix,"-152x152",8)) { asset="/a/apple-touch-icon-152x152.png"; suffix+=8; }
    else if (!strncmp(suffix,"-167x167",8)) { asset="/a/apple-touch-icon-167x167.png"; suffix+=8; }
    else if (!strncmp(suffix,"-180x180",8)) suffix+=8;
    else if (!strncmp(suffix,"-192x192",8)) { asset="/a/icon-192.png"; suffix+=8; }
    else if (!strncmp(suffix,"-512x512",8)) { asset="/a/icon-512.png"; suffix+=8; }
    else if (!strncmp(suffix,"-76x76",6)) { asset="/a/apple-touch-icon-152x152.png"; suffix+=6; }
    else if (!strncmp(suffix,"-120x120",8)) suffix+=8;
    return (!strcmp(suffix,".png")||!strcmp(suffix,"-precomposed.png")) ? asset : nullptr;
}

/* Cached 0.20 pages used fetch('/', {cache:'no-store', redirect:'error'}).
 * Only give that fetch the old text handshake. A normal navigation, including
 * an unfamiliar browser or a generic HTTP client, must get the new 302. */
static bool pl_old_session_fetch(httpd_req_t *r)
{
    char accept[8], mode[16];
    if (httpd_req_get_hdr_value_str(r, "Accept", accept, sizeof accept) != ESP_OK ||
        strcmp(accept, "*/*")) return false;
    if (httpd_req_get_hdr_value_str(r, "Sec-Fetch-Mode", mode, sizeof mode) == ESP_OK)
        return !strcmp(mode, "cors") || !strcmp(mode, "same-origin");
    // Safari versions before Fetch Metadata still send no-cache for no-store.
    char cache[48];
    return httpd_req_get_hdr_value_str(r, "Cache-Control", cache, sizeof cache) == ESP_OK &&
           (strstr(cache, "no-cache") || strstr(cache, "no-store"));
}
