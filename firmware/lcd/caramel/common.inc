static uint32_t tint(uint32_t base,uint32_t color,int alpha){
    uint32_t rgb=0;
    for(int k=0;k<=16;k+=8)
        rgb|=((((base>>k)&255)*(255-alpha)+((color>>k)&255)*alpha+127)/255)<<k;
    return rgb;
}
/* The scene starts as a copy of the flat theme face. A direct LVGL
   repaint (no PSRAM) gets the same base from dp_paint. */
static void dial_base(void){}
static void dial_edge(void){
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
    if(!md_vis(0,y-size,479,y+size))return;
    for(int i=size;i>=14;i--){
        int w=neo_width(i,s);
        if(w>=0&&w<=max){neo(x,y,i,c,s);return;}
    }
    dl_tc(x,y,c==INK?D_TXT:c==GOLD?D_AMT:D_SUB,s,max);
}
/* Keep the same Neo weight even when a long label needs to shrink. */
static void row_label(int x,int y,bool right,int max,unsigned c,const char *s){
    for(int size=18;size>=14;size--){
        if(size==17)continue;  /* regular face reserved for secondary text */
        int w=neo_width(size,s);
        if(w>=0&&w<=max){neo(x+(right?-w:w)/2,y,size,c,s);return;}
    }
    dl_put_max(x,y,right?2:1,c,s,max);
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
    const dl_mask_t *ic=stop?&ci_stop:play?&ci_play:kind==1?&ci_hotWater:kind==2?&ci_flush:kind==4?&ci_settings:&ci_edit;
    if(r==33)r=31;
    if(play)r=38;
    pl_disc(x,y,r,bg,stop||play?bg:dl_c(D_LINE),1);
    symbol(ic,x-play,y,stop||play?(active?NIGHT:SAND):INK);
}
static void pl_title(int x,int y,int max,const char *s,unsigned c){fit_label(x,y,24,max,c,s);}
