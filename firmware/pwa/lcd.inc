// The root QR never contains a PIN. The second QR always uses HTTPS.
static bool pl_cert_page;
static void pl_qr_view(void)
{
    if (!nk_mirror_on()) { show(M_MIRROR); return; }
    char url[100]={0};
    int remaining=0;
    bool online=nk_mirror_addr()[0] && hal_wifi_status(NULL)==2;
    const char *digest=NULL;
#ifdef PL_DEVICE_HTTPS
    if (online && pl_cert_page) digest=pl_https_cert(url,sizeof url);
#endif
    bool ready=online && (pl_cert_page ? digest!=NULL :
                          nk_mirror_qr_local(url,sizeof url,&remaining));
    const char *title=!g_prefs.wifi_on?"Wi-Fi 꺼짐":
        hal_wifi_status(NULL)!=2?"Wi-Fi 연결 필요":
        !online?pl_https_status():!ready?"연결 준비 중":
        pl_cert_page?"인증서 · SHA-256":"웹 연결 · HTTPS";
    set_text(mi_state,title);
    vis(mi_box,ready);
    if (ready && strcmp(url,mi_last)) {
        snprintf(mi_last,sizeof mi_last,"%s",url);
        lv_qrcode_update(mi_qr,url,(uint32_t)strlen(url));
    }
    if (!ready) set_text(mi_url,"");
    else if (pl_cert_page) set_text(mi_url,digest);
    else set_text(mi_url,fmt("%s\nPIN %s",nk_mirror_addr(),nk_mirror_pin()));
}
