/* Browser-only virtual peer. The simulator has no sockets. Run registration
 * through the same C handlers as a browser, then wait for a real LCD tap.
 * No token is exposed to JS. The only command this peer can send is pair. */
static fw_mreq_t demo_peer={.client_ip=0xc000020b};
static fw_mresp_t demo_reply;
static char demo_body[384];

static bool demo_get(const char *path,const char *query)
{
    strcpy(demo_peer.method,"GET");
    snprintf(demo_peer.path,sizeof demo_peer.path,"%s",path);
    snprintf(demo_peer.query,sizeof demo_peer.query,"%s",query);
    fw_mirror_take(&demo_peer);
    fw_mirror_format(demo_body,sizeof demo_body,&demo_reply);
    return demo_reply.status==200;
}

static bool demo_cookie(bool append)
{
    size_t len=strcspn(demo_reply.set_cookie,";");
    size_t pos=append?strlen(demo_peer.cookie):0;
    if(!len||pos+len+3>sizeof demo_peer.cookie)return false;
    if(append){demo_peer.cookie[pos++]=';';demo_peer.cookie[pos++]=' ';}
    memcpy(demo_peer.cookie+pos,demo_reply.set_cookie,len);
    demo_peer.cookie[pos+len]=0;
    return true;
}

API(requestDevice) int request_device(void)
{
    if(!view_num(136,0)||view_num(137,0)||nk_mirror_saved()>=PL_CLIENTS)return 0;
    // Only the simulated Wi-Fi and RAM/localStorage HAL are in use here.
    g_prefs.wifi_on=true;
    hal_wifi_power(true);
    wifi=true;
    nk_mirror_tick();
    if(!nk_mirror_addr()[0])return 0;
    if(demo_peer.cookie[0])demo_get("/logout","");
    demo_peer.cookie[0]=0;
    char query[32];
    snprintf(query,sizeof query,"v=%s&r=0",nk_mirror_pin());
    if(!demo_get("/pin",query)||!demo_cookie(false)||!demo_get("/session","")||!demo_cookie(false))return 0;
    const char *csrf=strstr(demo_body,"\"csrf\":\"");
    if(!csrf||strlen(csrf)<40)return 0;
    fw_mpost_t post={0};
    memcpy(post.csrf,csrf+8,32);
    snprintf(post.origin,sizeof post.origin,"https://%s",nk_mirror_addr());
    strcpy(post.ctype,"application/json");
    post.len=snprintf(post.body,sizeof post.body,"{\"pl\":24,\"cmd\":\"pair\",\"v\":%u}",1+nk_mirror_saved());
    strcpy(demo_peer.method,"POST");
    strcpy(demo_peer.path,"/ctl");
    fw_mirror_take_post(&demo_peer,&post);
    fw_mirror_format(demo_body,sizeof demo_body,&demo_reply);
    if(demo_reply.status!=200||!demo_cookie(true)||!demo_get("/session","")||!view_num(137,0))return 0;
    if(cur==M_MIRROR)ev_mi_manage(NULL);
    mi_values();
    dirty=1;
    return 1;
}
