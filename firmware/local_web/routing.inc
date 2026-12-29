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
