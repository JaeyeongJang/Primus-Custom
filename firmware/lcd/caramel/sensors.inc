static void sensor_row(int i,int y,bool live){
    unsigned c=i==0?GOLD:i==1?PL_MINT:CORAL;
    const char *label=i==1&&live?"그룹":pl_sensor_names[i];
    dl_box(71,y-20,338,40,14,PL_CARD);
    neo(92+neo_width(18,label)/2,y,18,INK,label);
    if(live)neo(295,y,117,c,fmt("%s°C",pl_reading(ctrl_status(),i)));
    pl_toggle_at(364,y,pl_sensors&(1<<i),c);
}
static void pl_temp_page(void){
    dial_base();pl_heading("온도 상세");
    for(int i=0;i<3;i++){
        int x=118+122*i;
        unsigned c=i==0?GOLD:i==1?PL_MINT:CORAL;
        neo(x,115,117,c,pl_sensor_names[i]);
        measure(x,151,31,113,pl_reading(ctrl_status(),i),"°C",INK,c);
        if(i)stroke(x-61,110,x-61,166,1,PL_EDGE);
        sensor_row(i,235+i*45,false);
    }
    neo(240,196,16,SAND,"홈 화면에 표시");
    pl_solo();
}
