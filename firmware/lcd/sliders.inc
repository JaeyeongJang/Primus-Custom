/* Shared value editor for the four home settings. The normal number editor
 * remains in charge of snapping, manual targets and saving on exit. */
static bool pl_heat_key(void){return N.set==set_brew_temp||N.set==set_steam;}
static bool pl_special_value(void){
    return N.set==set_tw&&N.v==0;
}
static const char *pl_heat_text(const ctrl_status_t *s){
    return fmt("보일러 %s°C   ·   그룹 %s°C",pl_reading(s,0),pl_reading(s,1));
}
static const char *pl_weight_value(void){
    float w;
    if(g_prefs.scale_off)return "저울 꺼짐";
    if(!mk_scale_weight(&w)||!isfinite(w))return "저울 없음";
    return fmt("현재 무게  %.1f g",(double)w);
}
static void pl_weight_text(int y){neo(240,y,18,SAND,pl_weight_value());}
static int pl_slider_x(float value){
    return PL_SLIDER_X+lroundf(PL_SLIDER_W*(value-N.min)/(N.max-N.min));
}
static void pl_slider_mark(int v){
    int x=pl_slider_x(v);
    bool selected=fabsf(N.v-v)<0.01f;
    if(!selected)dot(x,PL_SLIDER_Y,2,v<N.v?0x9a4e32:0xaaa093);
    neo(x,284,18,selected?CORAL:SAND,fmt("%d",v));
}
static void pl_slider_paint(void){
    const ctrl_status_t *s=ctrl_status();
    const char *value=num_txt(N.v);
    if(pl_special_value())neo(240,193,29,CORAL,value);
    else{
        int unit_w=N.set==set_maxf?50:N.set==set_maxp?32:N.set==set_tw?12:20;
        int x=240-(unit_w+8)/2;
        int width=neo(x,193,48,CORAL,value);
        neo(x+width/2+8+unit_w/2,203,18,INK,N.unit);
    }
    int thumb=pl_slider_x(N.v);
    enum {left=PL_SLIDER_X,y=PL_SLIDER_Y};
    dl_box(left-5,y-5,PL_SLIDER_W+10,10,5,nk_th()==6?0x534b43:dl_c(D_LINE));
    dl_box(left-5,y-5,thumb-left+10,10,5,CORAL);
    if(N.set==set_steam){
        for(int i=1;i<=7;i++)pl_slider_mark(i);
    }else if(N.set==set_brew_temp){
        for(int i=70;i<=98;i+=4)pl_slider_mark(i);
    }else if(N.set==set_tw){
        neo(240,125,18,SAND,"0.5 g 단위");
        for(int i=0;i<=100;i+=10)pl_slider_mark(i);
    }else if(N.set==set_maxp){
        for(int i=1;i<=12;i++)pl_slider_mark(i);
    }else{
        for(int i=1;i<=9;i++)pl_slider_mark(i);
    }
    dot(thumb,y,17,nk_th()==6?0x191919:dl_c(D_FACE));
    dot(thumb,y,14,CORAL);
    dot(thumb,y,8,nk_th()==6?INK:dl_c(D_FACE));

    if(N.set==set_steam){
        for(int i=0;i<3;i++){
            int x=147+i*6;
            stroke(x,328,x+2,332,2,CORAL);
            stroke(x+2,332,x,337,2,CORAL);
            stroke(x,337,x+2,341,2,CORAL);
        }
        neo(208,334,18,SAND,"스팀 온도");
        neo(298,333,22,INK,pl_steam_valid(s)?fmt("%s°C",pl_reading(s,2)):"—");
    }else if(N.set==set_brew_temp)neo(240,334,18,SAND,pl_heat_text(s));
    else if(N.set==set_tw)pl_weight_text(334);
    else neo(240,334,18,SAND,N.set==set_maxp?"1 bar 단위":"0.1 mL/s 단위");
    pl_solo();
}
