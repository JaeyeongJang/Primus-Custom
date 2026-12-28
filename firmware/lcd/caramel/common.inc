/* Match the Canvas wash with an integer lookup. Only touch the dirty clip. */
static uint32_t tint(uint32_t base,uint32_t color,int alpha){
    uint32_t rgb=0;
    for(int k=0;k<=16;k+=8)
        rgb|=((((base>>k)&255)*(255-alpha)+((color>>k)&255)*alpha+127)/255)<<k;
    return rgb;
}
static void dial_base(void){
    unsigned bg=dl_c(D_FACE);
    dx_t d;
    if(md_l->draw_buf&&md_l->draw_buf->header.cf==LV_COLOR_FORMAT_RGB565&&dx_open(&d,0,0,479,479)){
        static uint16_t colors[256][4];
        static unsigned last=~0u;
        if(bg!=last){
            last=bg;
            for(int i=0;i<256;i++){
                int a=lroundf(14*fmaxf(0,1-sqrtf(i*512.f)/288));
                unsigned c=tint(bg,0xffffff,a);
                for(int j=0;j<4;j++){
                    int r=(c>>16)+j*2,g=((c>>8)&255)+j,b=(c&255)+j*2;
                    colors[i][j]=((r>255?31:r>>3)<<11)|((g>255?63:g>>2)<<5)|(b>255?31:b>>3);
                }
            }
        }
        for(int y=d.c.y1;y<=d.c.y2;y++){
            uint16_t *p=dx_at(&d,d.c.x1,y);
            int yy=(y-167)*(y-167);
            for(int x=d.c.x1;x<=d.c.x2;x++){
                int i=(yy+(x-240)*(x-240))>>9;
                *p++=colors[i>255?255:i][((x^y)&1)*2+(y&1)];
            }
        }
    }else dl_box(0,0,480,480,0,bg);
    if(cur!=M_HOME&&cur!=M_BREWING&&cur!=M_BRSTEP&&cur!=M_BREW&&cur!=M_CLOCK)
        sweep(240,240,229,0,360,1,dl_c(D_LINE));
}
static int neo_width(int size,const char *s){
    int w=0;
    const unsigned char *p=(const unsigned char *)s;
    while(*p){
        unsigned code=*p++;
        if(code>=192){
            int n=code<224?1:code<240?2:3;code&=63u>>n;
            while(n--&&(*p&192)==128)code=(code<<6)|(*p++&63);
        }
        const neo_glyph *g=neo_find(size,code);
        if(!g)return -1;
        w+=g->adv;
    }
    return w;
}
static void fit_label(int x,int y,int size,int max,uint32_t c,const char *s){
    for(int i=size;i>=14;i--){
        int w=neo_width(i,s);
        if(w>=0&&w<=max){neo(x,y,i,c,s);return;}
    }
    dl_tc(x,y,c==INK?D_TXT:c==GOLD?D_AMT:D_SUB,s,max);
}
static void measure(int x,int y,int size,int max,const char *num,const char *unit,unsigned c,unsigned u){
    int w=0,uw=0,us=0;
    for(;size>=14;size--){
        us=(size*43+99)/100;if(us<14)us=14;
        uw=*unit?neo_width(us,unit):0;w=neo_width(size,num);
        if(w>=0&&uw>=0&&w+(uw?uw+5:0)<=max)break;
    }
    if(size<14){dl_tc(x,y,D_TXT,fmt("%s %s",num,unit),max);return;}
    int left=x-(w+(uw?uw+5:0))/2;
    neo(left+w/2,y,size,c,num);
    if(uw)neo(left+w+5+uw/2,y+(size*14+50)/100,us,u,unit);
}
static void keycap(int x,int y,int r,int kind,bool active){
    bool stop=(kind==1&&ctrl_status()->act==ACT_HOTWATER)||(kind==2&&ctrl_status()->act==ACT_FLUSH);
    bool play=kind==0;
    unsigned bg=stop?CORAL:play?(active?GOLD:0x57463a):dl_c(D_WIN);
    const dl_mask_t *ic=stop?&ci_stop:play?&ci_play:kind==1?&ci_cup:kind==2?&ci_flush:kind==4?&ci_settings:&ci_edit;
    if(r==33)r=31;
    if(play)r=38;
    pl_disc(x,y,r,bg,stop||play?bg:dl_c(D_LINE),1);
    symbol(ic,x-play,y,stop||play?(active?NIGHT:SAND):INK);
}
static void pl_title(int x,int y,int max,const char *s,unsigned c){fit_label(x,y,24,max,c,s);}
