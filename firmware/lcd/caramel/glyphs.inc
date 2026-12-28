    /* Full faces start with printable ASCII. Numeric faces have a shorter
       punctuation prefix. Verify the key before taking either shortcut. */
    if(c>=32&&c<=126){
        int i=(int)c-32;
        if(i<n&&a[i].code==c)return a+i;
    }
    int lo=0,hi=n;
    while(lo<hi){int m=(lo+hi)/2;if(a[m].code<c)lo=m+1;else hi=m;}
    return lo<n&&a[lo].code==c?a+lo:NULL;
}

/* RGB565, with exactly the signed rounding used by dl_stamp. Cache only
   the flat background. Overlays still blend against each underlying pixel. */
static uint16_t neo_blend(unsigned bg,unsigned fg,int a){
    int r=bg>>11,g=bg>>5&63,b=bg&31;
    int dr=(int)(fg>>11)-r,dg=(int)(fg>>5&63)-g,db=(int)(fg&31)-b;
    r+=(dr*a+(dr>=0?7:-7))/15;
    g+=(dg*a+(dg>=0?7:-7))/15;
    b+=(db*a+(db>=0?7:-7))/15;
    return (uint16_t)(r<<11|g<<5|b);
}
static inline void neo_pixel(uint16_t *p,int a,const uint16_t *pal){
    if(!a)return;
    if(a==15||*p==pal[0])*p=pal[a];
    else *p=neo_blend(*p,pal[15],a);
}
static void neo_stamp(const neo_glyph *g,int x,int y,uint16_t *pal,bool *ready){
    dx_t d;
    if(!dx_open(&d,x,y,x+g->w-1,y+g->h-1))return;
    if(!*ready){
        pal[0]=*dx_at(&d,d.c.x1,d.c.y1);
        for(int i=1;i<15;i++)pal[i]=neo_blend(pal[0],pal[15],i);
        *ready=true;
    }
    /* Read from the beginning even for partial redraws. The last literal
       can be referenced across rows. No expanded glyph or heap allocation. */
    int row=g->w/2,last=0,i=0;
    const uint8_t *tags=g->data,*lit=tags+(row*g->h+3)/4;
    for(int py=y;py<=d.c.y2;py++){
        int end=i+row;
        for(int px=x;i<end;i++,px+=2){
            int tag=(tags[i>>2]>>(2*(i&3)))&3;
            if(!tag)continue;
            if(tag==3)last=*lit++;
            if(py<d.c.y1||px+1<d.c.x1||px>d.c.x2)continue;
            int pair=tag==1?255:last;
            if(px>=d.c.x1)neo_pixel(dx_at(&d,px,py),pair>>4,pal);
            if(px<d.c.x2)neo_pixel(dx_at(&d,px+1,py),pair&15,pal);
        }
    }
}
static int neo(int x,int y,int size,unsigned color,const char *s){
    const neo_glyph *g[64];int n=0,w=0;
    const unsigned char *p=(const unsigned char*)s;
    while(*p&&n<64){
        unsigned code=*p++;
        if(code>=192){
            unsigned bytes=code<224?1:code<240?2:3;code&=63u>>bytes;
            while(bytes--&&(*p&192)==128)code=(code<<6)|(*p++&63);
        }
        g[n]=neo_find(size,code);
        if(!g[n]){dl_text(x,y,0,color,&nkt20,s);return dl_w(&nkt20,s);}
        w+=g[n++]->adv;
    }
    int left=x-w/2;
    uint16_t pal[16];bool ready=false;
    pal[15]=(uint16_t)(((color>>19)&31)<<11|((color>>10)&63)<<5|((color>>3)&31));
    for(int i=0;i<n;i++){
        neo_stamp(g[i],left+g[i]->x,y+g[i]->y,pal,&ready);
        left+=g[i]->adv;
    }
    return w;
}
