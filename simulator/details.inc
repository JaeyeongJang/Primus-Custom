static int pl_slider_x(float v){
 return PL_SLIDER_X+lroundf(PL_SLIDER_W*(v-N.min)/(N.max-N.min));
}
static void pl_slider_paint(void){
 int x=pl_slider_x(N.v),y=PL_SLIDER_Y;
 if(pl_special_value())neo(240,205,29,INK,"꺼짐");
 else{
  int u=N.set==set_maxf?52:N.set==set_maxp?34:21;
  int w=neo(240-(u+10)/2,205,48,INK,num_txt(N.v));
  neo(245+w/2,216,18,SAND,N.unit);
 }
 dl_box(68,y-4,344,8,4,pl_surface(0x504b43));
 dl_box(68,y-4,x-64,8,4,GOLD);
 int step=N.set==set_tw?10:N.set==set_brew_temp?4:1;
 for(int i=N.min;i<=N.max;i+=step){
  int a=pl_slider_x(i);
  stroke(a,y+19,a,y+25,2,SAND);
  neo(a,305,18,fabsf(i-N.v)<.01f?GOLD:SAND,fmt("%d",i));
  if(i<N.max&&step>1)stroke(pl_slider_x(i+step/2),y+19,pl_slider_x(i+step/2),y+22,1,SAND);
 }
 dot(x,y,19,dl_c(D_FACE));dot(x,y,15,GOLD);dot(x,y,5,NIGHT);
 const ctrl_status_t *s=ctrl_status();
 if(N.set==set_steam)neo(240,343,18,SAND,fmt("스팀 온도  %s°C",pl_steam_valid(s)?pl_reading(s,2):"—"));
 if(N.set==set_brew_temp)neo(240,343,18,SAND,pl_heat_text(s));
 pl_solo();
}
