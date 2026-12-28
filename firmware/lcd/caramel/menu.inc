static void pl_index(void){
    dial_base();pl_heading("설정");
    gl_rows();
    const dl_mask_t *icons[]={&ci_drop,&ci_cup,&ci_scale,&ci_pressure,&ci_time,&ci_flush,&ci_theme,&ci_settings,&ci_wifi};
    lv_area_t clip;
    if(gl_clip(&clip)){
        for(int i=0;i<pl_index_count();i++){
            int y=133+i*45-gl[cur].offset;
            if(y<86||y>=358)continue;
            dl_box(71,y-20,338,40,14,PL_CARD);
            symbol(icons[i],94,y,GOLD);
            if(i==2&&g_prefs.scale_off)stroke(85,y-9,103,y+9,2,CORAL);
            const char *v=pl_summary(i);
            int w=neo_width(17,v);
            neo(116+neo_width(17,pl_titles[i])/2,y,17,INK,pl_titles[i]);
            if(w>0&&w<=124)neo(367-w/2,y,17,SAND,v);
            else dl_put_max(367,y,2,SAND,v,122);
            pl_next(389,y,1);
        }
        gl_track();md_l->_clip_area=clip;
    }
    dl_wing(DW_COM,false,&dm_back,false);dot(240,395,38,GOLD);symbol(&ci_home,240,395,NIGHT);
}
