/* Every intermediate tick must be selectable. The two ends can be off
   grid (e.g. a pour starting at 00:11 or a half-second ramp limit). */
static void check_grid(float lo,float hi,float step,float gap,bool time,bool top){
    pl_ticks_t t=pl_ticks(lo,hi,step,gap,time,top);
    assert(t.count>=1&&t.count<=PL_MARKS&&t.value[0]==lo);
    assert(t.value[t.count-1]==hi);
    for(int i=1;i<t.count;i++){
        float v=t.value[i];
        assert(v>t.value[i-1]);
        if(i==t.count-1)continue;
        assert(fabsf(v/step-roundf(v/step))<.001f);
        assert(v>=gap&&(!top||v<=hi-1));
        if(i>=3)assert(fabsf((v-t.value[i-1])-(t.value[i-1]-t.value[i-2]))<.001f);
    }
}
static void check_ticks(void){
    for(int i=0;i<=600;i++)check_grid(i,600,5,0,true,false);
    for(int i=0;i<=2000;i++){
        check_grid(0,i*.5f,.5f,0,false,false);
        if(i>=5)check_grid(0,i*.5f,.5f,2.5f,false,false);
    }
    for(int i=1;i<=24;i++)check_grid(0,i*.5f,.1f,0,false,false);
    for(int i=28;i<=31;i++)check_grid(1,i,1,0,false,false);
    check_grid(.5f,10,.5f,0,false,true);
    check_grid(1,120,.5f,0,false,false);
    check_grid(0,300,10,0,false,false);
    check_grid(5,500,5,0,false,false);
    check_grid(5,40,.1f,0,false,false);
    check_grid(5,100,.5f,0,false,false);
    const int grids[][4]={{0,100,5,10},{10,100,50,10},{10,100,10,10},
        {1,12,10,1},{1,9,1,1},{1,7,10,1},{70,98,10,4},
        {0,5,10,1},{0,2,10,1},{15,60,10,5},{10,80,5,10},{0,30,10,5}};
    for(unsigned i=0;i<sizeof grids/sizeof *grids;i++){
        const int *r=grids[i];
        pl_ticks_t t=pl_ticks(r[0],r[1],r[2]/10.f,0,false,false);
        assert(t.count==(r[1]-r[0])/r[3]+1);
        for(int j=0;j<t.count;j++)assert(t.value[j]==r[0]+j*r[3]);
    }
    puts("PASS uniform tick intervals, selectable steps, pour times and ramp limits");
}
