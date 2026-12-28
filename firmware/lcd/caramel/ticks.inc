/* Shared by the LCD and simulator. Compute in tenths so fractional steps
   never drift or lose a label in the middle of a rail. */
enum { PL_MARKS=14 };
typedef struct { int count; float value[PL_MARKS]; } pl_ticks_t;
static pl_ticks_t pl_ticks(float min,float max,float step,float gap,bool clock_mode,bool top_word){
    pl_ticks_t ticks={1,{min}};
    int lo=lroundf(10*min),hi=lroundf(10*max),span=hi-lo;
    if(span<=0)return ticks;
    int unit=lroundf(10*step),floor_value=lroundf(10*gap);
    if(unit<1)unit=1;
    static const int intervals[]={1,2,5,10,20,50,100,200,500,1000,2000,5000,10000};
    static const int times[]={50,100,150,300,600,1200,1500,3000,6000};
    const int *steps=clock_mode?times:intervals;
    int n=clock_mode?sizeof times/sizeof *times:sizeof intervals/sizeof *intervals;
    int slots=clock_mode?5:span<=120?12:10;
    int pitch=span;
    for(int i=0;i<n;i++){
        if(steps[i]*slots>=span&&steps[i]%unit==0){
            pitch=steps[i];
            break;
        }
    }
    bool heat=lo==700&&hi==980;
    if(heat)pitch=40;
    /* The first usable ramp after Off is 2.5 s. Anchor at that value
       when possible, leaving no tick inside the forbidden interval. */
    int start=heat?lo+pitch:(lo/pitch+1)*pitch;
    if(floor_value>lo&&floor_value>=pitch)start=floor_value;
    int left=clock_mode?51:lo<=50?16:23;
    int right=clock_mode?51:hi>=1000?30:hi>120?23:17;
    for(int v=start;v<hi&&ticks.count<PL_MARKS-1;v+=pitch){
        if(v<floor_value||(top_word&&v>hi-10))continue;
        /* Only an off-grid endpoint can crowd the first or last label.
           Interior labels are never culled based on the previous pixel. */
        if((v-lo)*336<left*span||(hi-v)*336<right*span)continue;
        ticks.value[ticks.count++]=v/10.f;
    }
    ticks.value[ticks.count++]=max;
    return ticks;
}
