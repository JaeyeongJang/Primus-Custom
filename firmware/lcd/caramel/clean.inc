/* Caramel 11 maintenance(). Rendering only. Keep RUN_BACK and both
   native action handlers, including their hold and interlock checks. */
static void run_page(void){
    pl_heading(ru.title);
    if(ru.win){
        fit_label(240,127,20,326,run_water()?GOLD:SAND,ru.t);
        tile(240,201,240,92,25,PL_CARD,PL_EDGE);
        measure(240,200,52,211,ru.val,ru.unit,INK,GOLD);
        fit_label(240,278,17,340,SAND,ru.sub);
        if(run_kind==3)for(int i=0;i<10;i++)
            dl_box(113+26*i,312,20,7,4,i<ru.rd?GOLD:i==ru.rd?INK:PL_DIM);
    }else{
        bool done=run_st==3||run_st==14||run_st==26||run_st==33;
        bool warn=run_st==4||run_st==34;
        unsigned c=warn?CORAL:GOLD;
        const dl_mask_t *icons[]={&ci_cleanflush,&ci_cleansteam,&ci_cleandrop,&ci_cleanrepeat};
        dot(240,150,40,tint(NIGHT,c,30));
        symbol(done?&ci_cleancheck:warn?&ci_cleanstop:icons[run_kind],240,150,c);
        fit_label(240,224,21,366,warn?CORAL:INK,ru.t);
        fit_label(240,263,17,350,SAND,ru.sub);
        if(run_kind==3&&(run_st==30||run_st==31)){
            dl_box(110,291,260,37,18,tint(NIGHT,CORAL,22));
            neo(240,309,16,CORAL,"물 전용 · 세정제 사용 금지");
        }
    }
    if(!ru.c&&!ru.r){pl_solo();return;}
    dl_wing(DW_COM,false,&dm_back,false);
    if(ru.r){
        pl_disc(321,383,31,PL_CARD,PL_EDGE,1);
        symbol(ru.r==&dm_again?&ci_repeat:&ci_next,321,383,INK);
    }
    if(ru.c){
        const dl_mask_t *mid=ru.c==&dm_stop?&ci_stop:ru.c==&dm_pause?&ci_pause:
            ru.c==&dm_play?&ci_play:ru.c==&dm_next?&ci_cleannext:&ci_confirm;
        dot(240,395,38,ru.dim?PL_DIM:ru.c==&dm_stop?CORAL:GOLD);
        symbol(mid,240-(ru.c==&dm_play),395,ru.dim?SAND:NIGHT);
    }
}
/* Keep frequently changing pressure off the scene bitmap. */
static void run_over(void){
    if(!ru.win)return;
    bool flush=run_kind==3;
    const ctrl_status_t *s=ctrl_status();
    float part=flush?s->pressure/12.f:s->clean_left_s/300.f;
    int deg=lroundf(360*fmaxf(0,fminf(1,part)));
    sweep(240,240,224,0,360,3,PL_DIM);
    if(deg)sweep(240,240,224,270,270+deg,4,flush?PL_MINT:GOLD);
}
