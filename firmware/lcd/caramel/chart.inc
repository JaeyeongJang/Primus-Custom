/* Display only. Pressure and flow share the simulator's 0..12 graph. */
static void pl_plot(const mk_shot_t *h,bool run,int top){
    int n=h->n;
    float span=fmaxf(run?20:1,fmaxf(h->dur_s,n?h->t[n-1]*.01f:0));
    for(int i=0;i<=4;i++){
        int y=264-i*(264-top)/4;
        stroke(73,y,407,y,1,PL_EDGE);
        neo(54,y,14,SAND,fmt("%d",i*3));
        neo(73+334*i/4,279,14,SAND,fmt("%gs",(double)(roundf(span*i*2.5f)*.1f)));
    }
    for(int series=3;series>=0;series--){
        int lastX=-1,lastY=0;
        unsigned color=(series&1)?GOLD:PL_MINT;
        if(series>=2)color=tint(NIGHT,color,174);
        for(int i=0;i<n;i++){
            if(series>=2&&(!h->sp[i]||(h->spk[i]&1)!=(series==3?SEG_FLOW:SEG_PRESSURE))){
                lastX=-1;continue;
            }
            int v=series>=2?h->sp[i]:series?h->f[i]:h->p[i];
            int x=73+lroundf(334*h->t[i]*.01f/span),y=264-(264-top)*(v>1200?1200:v)/1200;
            if(lastX>=0&&md_vis(lastX-3,top-3,x+3,267)){
                if(series<2)stroke(lastX,lastY,x,y,3,color);
                else for(int a=lastX;a<x;){
                    int b=a+5-(a-73)%5;if(b>x)b=x;
                    if(!(((a-73)/5)&1))stroke(a,lastY+(y-lastY)*(a-lastX)/(x-lastX),b,lastY+(y-lastY)*(b-lastX)/(x-lastX),1,color);
                    a=b;
                }
            }
            lastX=x;lastY=y;
        }
        if(series<2&&lastX>=0)dot(lastX,lastY,4,color);
    }
}
