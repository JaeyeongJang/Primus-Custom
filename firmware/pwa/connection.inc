/* One local web page. Enrollment is available only with the device's own CA. */
static lv_obj_t *mi_st, *mi_on, *mi_off, *mi_adr, *mi_acl, *mi_pinv;
static lv_obj_t *mi_add, *mi_pin, *mi_ctl, *mi_state, *mi_box, *mi_qr, *mi_url;
static lv_obj_t *mi_manage,*mi_list,*mi_empty,*mi_sub;
static lv_obj_t *mi_rows[PL_DEVICE_ROWS],*mi_commands[PL_DEVICE_ROWS];
static bool mi_devices;
static pl_device_t mi_shown[PL_DEVICE_ROWS],mi_choice;
static char mi_last[100];
#ifdef PL_DEVICE_HTTPS
static lv_obj_t *mi_cert;
#else
static const char *pl_https_status(void) { return "HTTPS 연결 준비 중"; }
#endif
#include "pl_qr.inc"

static void mi_values(void);
static const char *mi_name(pl_device_t d)
{
    static const char *const names[]={"웹","iPad","iPhone","Android","Windows","Mac","Linux","웹"};
    return fmt("%s · %d",names[d.model],(int)nk_mirror_code(d.id));
}
static void mi_access_error(bool revoke)
{
    const char *reason;
    switch(nk_mirror_client_issue()){
    case PL_CLIENT_EXPIRED:
        ask("기기 관리","요청이 만료되었거나 변경되었습니다.\n목록을 다시 확인하세요.",NULL,NULL);
        return;
    case PL_CLIENT_FULL:
        ask("기기 관리","등록 가능한 기기가 가득 찼습니다.",NULL,NULL);
        return;
    case PL_CLIENT_READ: reason="기기 목록 읽기 실패";break;
    case PL_CLIENT_MIGRATE: reason="기존 목록 이전 실패";break;
    case PL_CLIENT_VERIFY: reason="기기 목록 저장 확인 실패";break;
    default: reason="기기 목록 저장 실패";break;
    }
    ask("기기 관리",fmt("%s\n%s",reason,revoke?
        "이번 부팅 중 원격 조작을 막았습니다.\n재시작 전 웹 연결을 끄세요.":
        "저장 공간과 목록을 확인하세요."),NULL,NULL);
}
static void mi_change(void)
{
    if(!nk_mirror_device_change(mi_choice.id,mi_choice.pending))
        mi_access_error(!mi_choice.pending);
    mi_values();
}
static void ev_mi_device(lv_event_t *e)
{
    int i=(int)(intptr_t)lv_event_get_user_data(e);
    mi_choice=mi_shown[i];
    if(!mi_choice.id)return;
    if(mi_choice.pending&&nk_mirror_saved()>=PL_CLIENTS){
        ask("허용된 기기","등록 가능한 기기가 가득 찼습니다.\n사용하지 않는 기기를 삭제하세요.",NULL,NULL);
    }else if(mi_choice.pending){
        ask("조작 허용",fmt("%s\n웹의 승인 번호와 같나요?\n이 기기의 원격 조작을 허용합니다.\n뜨거운 물과 증기에 주의하세요.",mi_name(mi_choice)),
            LV_SYMBOL_OK,mi_change);
    }else{
        ask("기기 삭제",fmt("%s\n이 기기의 조작 권한을 삭제할까요?\n다시 사용하려면 승인이 필요합니다.",mi_name(mi_choice)),
            LV_SYMBOL_TRASH,mi_change);
    }
}
static void mi_list_values(void)
{
    pl_device_t rows[PL_DEVICE_ROWS]={0};
    unsigned n=nk_mirror_devices(rows),saved=nk_mirror_saved();
    set_text(mi_state,"허용된 기기");
    set_text(mi_sub,nk_mirror_client_issue()==PL_CLIENT_READ?"기기 목록 읽기 실패":
        fmt("등록 %d / %d   ·   승인 대기 %d",(int)saved,PL_CLIENTS,(int)(n-saved)));
    vis(mi_list,n>0);vis(mi_empty,n==0);
    if(!n)set_text(mi_empty,nk_mirror_client_issue()==PL_CLIENT_READ?
        "원격 조작이 중지되었습니다.\n저장 상태를 확인하세요.":
        "등록된 기기가 없습니다.\n웹 홈의 머신 제어에서\n조작 요청을 누르세요.");
    if(ask_o||hal_touch_count())return;
    bool added=n&&rows[0].pending&&rows[0].id!=mi_shown[0].id;
    for(unsigned i=0;i<PL_DEVICE_ROWS;i++){
        pl_device_t d=rows[i];
        if(mi_rows[i]&&mi_shown[i].id==d.id&&mi_shown[i].pending==d.pending)continue;
        mi_shown[i]=d;
        if(!d.id){vis(mi_rows[i],false);continue;}
        if(!mi_rows[i]){
            lv_obj_t *row=gb_new(mi_list,147,22+47*i,294,41,"",ev_mi_device,(void *)(intptr_t)i);
            mi_rows[i]=row;
            lv_obj_set_ext_click_area(row,0);
            lv_obj_set_style_radius(row,12,0);
            lv_obj_align(lv_obj_get_child(row,0),LV_ALIGN_LEFT_MID,16,0);
            mi_commands[i]=label(row,&nkt20,lv_color_hex(dl_c(D_WARN)),"");
            lv_obj_align(mi_commands[i],LV_ALIGN_RIGHT_MID,-16,0);
        }
        vis(mi_rows[i],true);
        gb_on(mi_rows[i],d.pending);
        set_text(lv_obj_get_child(mi_rows[i],0),mi_name(d));
        gt_col(mi_commands[i],d.pending?D_OKF:D_WARN);
        set_text(mi_commands[i],d.pending?"허용":"삭제");
    }
    if(added)lv_obj_scroll_to_y(mi_list,0,LV_ANIM_OFF);
}

static void mi_values(void)
{
    if (cur == M_APP) {
        vis(mi_sub,mi_devices);
        vis(mi_url,!mi_devices);
        if(mi_devices){vis(mi_box,false);mi_list_values();}
        else{vis(mi_list,false);vis(mi_empty,false);pl_qr_view();}
        return;
    }
    bool enabled = nk_mirror_on();
    const char *net = !g_prefs.wifi_on ? "Wi-Fi 꺼짐" :
                      hal_wifi_status(NULL) != 2 ? "Wi-Fi 연결 필요" : NULL;
    set_text(mi_st, !enabled ? "꺼져 있습니다" : net ? net :
             fmt("%s · %s %d", tr("켜져 있습니다"), tr("보는 중"), nk_mirror_viewers()));
    gb_on(mi_on, enabled);
    gb_on(mi_off, !enabled);
    vis(mi_adr, enabled);
    vis(mi_acl, enabled);
    vis(mi_pinv, enabled);
    vis(mi_add, enabled);
    vis(mi_pin, enabled);
    vis(mi_ctl, enabled);
    vis(mi_manage, enabled||nk_mirror_saved());
#ifdef PL_DEVICE_HTTPS
    vis(mi_cert, enabled);
#endif
    if (enabled) {
        set_text(mi_adr, nk_mirror_addr()[0] ? fmt("https://%s", nk_mirror_addr()) : pl_https_status());
        set_text(mi_pinv, nk_mirror_pin());
        gb_on(mi_ctl, nk_mirror_ctl());
    } else set_text(mi_pinv, "-");
}

static void mi_pin_new(void) { if(!nk_mirror_pin_new())mi_access_error(true); mi_values(); }
static void ev_mi_pin(lv_event_t *e)
{
    (void)e;
    if (nk_mirror_on())
        ask("새 PIN", "모든 브라우저에서 로그아웃되고\n허용된 기기 목록이 지워집니다.\n새 PIN을 만들까요?", LV_SYMBOL_OK, mi_pin_new);
}
static void ev_mi_on(lv_event_t *e) { (void)e; nk_mirror_set(true); mi_values(); }
static void ev_mi_off(lv_event_t *e) { (void)e; nk_mirror_set(false); mi_last[0] = 0; mi_values(); }
static void ev_mi_back(lv_event_t *e) { (void)e; show(M_MIRROR); }
static void ev_mi_add(lv_event_t *e)
{
    (void)e;
    if (nk_mirror_on()) { mi_devices=false; pl_cert_page = false; show(M_APP); }
}
#ifdef PL_DEVICE_HTTPS
static void ev_mi_cert(lv_event_t *e)
{
    (void)e;
    if (nk_mirror_on()) { mi_devices=false; pl_cert_page = true; show(M_APP); }
}
#endif

void pl_show_receipt(int number)
{
    char line[24];
    snprintf(line, sizeof line, "WEB TEST  %03d", number);
    home_msg(line);
}

static void ev_mi_manage(lv_event_t *e)
{
    (void)e;mi_devices=true;pl_cert_page=false;
    show(M_APP);lv_obj_scroll_to_y(mi_list,0,LV_ANIM_OFF);
}
static void mi_ctl_save(bool enabled)
{
    if(!nk_mirror_ctl_set(enabled))mi_access_error(!enabled);
    mi_values();
}
static void mi_ctl_on(void) { mi_ctl_save(true); }
static void ev_mi_ctl(lv_event_t *e)
{
    (void)e;
    if(!nk_mirror_saved()){ev_mi_manage(NULL);return;}
    if(nk_mirror_ctl()){mi_ctl_save(false);return;}
    ask("원격 조작 허용","등록한 기기의 원격 조작을\n다시 허용할까요?\n뜨거운 물과 증기에 주의하세요.",LV_SYMBOL_OK,mi_ctl_on);
}
static void mi_rim_paint(void) { pl_heading("웹 연결"); }
static lv_obj_t *web_button(lv_obj_t *page, int x, int y, int w, const char *label, lv_event_cb_t cb)
{
    lv_obj_t *btn = gb_new(page, x, y, w, 38, label, cb, NULL);
    gb_line(btn);
    return btn;
}
static void build_mirror(void)
{
    memset(mi_rows,0,sizeof mi_rows);
    memset(mi_commands,0,sizeof mi_commands);
    memset(mi_shown,0,sizeof mi_shown);
    mi_devices=false;
    lv_obj_t *g = gp_new(M_MIRROR, ev_to_menu, &dm_home, false, ev_to_home, NULL, NULL, mi_rim_paint);
    mi_st = gt_label(g, 240, 104, 320, D_SUB, "");
    mi_on = web_button(g, 182, 144, 108, "켜기", ev_mi_on);
    mi_off = web_button(g, 298, 144, 108, "끄기", ev_mi_off);
    mi_adr = gt_label(g, 240, 182, 0, D_SUB, "");
    mi_acl = gt_label(g, 240, 206, 0, D_SUB, "웹 접속 PIN");
    mi_pinv = gt_label(g, 240, 230, 0, D_TXT, "");
#ifdef PL_DEVICE_HTTPS
    mi_cert = web_button(g, 132, 268, 104, "인증서", ev_mi_cert);
    mi_add = web_button(g, 240, 268, 104, "웹 QR", ev_mi_add);
    mi_pin = web_button(g, 348, 268, 104, "새 PIN", ev_mi_pin);
#else
    mi_add = web_button(g, 182, 268, 108, "웹 QR", ev_mi_add);
    mi_pin = web_button(g, 298, 268, 108, "새 PIN", ev_mi_pin);
#endif
    mi_ctl = web_button(g, 166, 315, 140, "원격 조작", ev_mi_ctl);
    mi_manage = web_button(g, 314, 315, 140, "허용된 기기", ev_mi_manage);
    lv_obj_t *f = gp_new(M_APP, ev_mi_back, &dm_home, false, ev_to_home, NULL, NULL, NULL);
    mi_state = gt_label(f, 240, 47, 270, D_TXT, "");
    mi_sub=gt_label(f,240,85,310,D_SUB,"");
    mi_empty=gt_label(f,240,192,320,D_SUB,"");
    mi_list=plain(f);
    lv_obj_set_size(mi_list,304,234);
    lv_obj_align(mi_list,LV_ALIGN_TOP_MID,4,108);
    lv_obj_add_flag(mi_list,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_scroll_dir(mi_list,LV_DIR_VER);
    lv_obj_set_scrollbar_mode(mi_list,LV_SCROLLBAR_MODE_AUTO);
    lv_obj_set_style_width(mi_list,3,LV_PART_SCROLLBAR);
    lv_obj_set_style_bg_opa(mi_list,LV_OPA_60,LV_PART_SCROLLBAR);
    lv_obj_set_style_bg_color(mi_list,lv_color_hex(dl_c(D_SUB)),LV_PART_SCROLLBAR);
    mi_box = plain(f);
    lv_obj_set_size(mi_box, 182, 182);
    lv_obj_align(mi_box, LV_ALIGN_TOP_MID, 0, 70);
    lv_obj_set_style_bg_color(mi_box, lv_color_white(), 0);
    lv_obj_set_style_bg_opa(mi_box, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(mi_box, 10, 0);
    /* A palette rebuild constructs the new pages before retiring the old
       ones. Keep the QR pixels together with their cached URL. */
    if (mi_qr) lv_obj_set_parent(mi_qr, mi_box);
    else {
        mi_qr = lv_qrcode_create(mi_box);
        lv_qrcode_set_size(mi_qr, 156);
        lv_qrcode_set_dark_color(mi_qr, lv_color_black());
        lv_qrcode_set_light_color(mi_qr, lv_color_white());
        mi_last[0] = 0;
    }
    lv_obj_center(mi_qr);
    mi_url = gt_label(f, 240, 269, 340, D_SUB, "");
    lv_obj_set_style_text_line_space(mi_url, 0, 0);
}
