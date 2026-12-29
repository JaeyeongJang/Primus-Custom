#include "mk_smart.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
void pl_smart_select(unsigned);
bool ref_begin(mk_smart_t *,int32_t,int32_t,float,float);
void ref_plan_set(mk_smart_t *,uint32_t,uint32_t,uint32_t);
int ref_step(mk_smart_t *,int32_t,int32_t,float,float,float);

static void paired(void){
    mk_smart_t s,ref;
    const float seconds[]={15,30,60}, grams[]={10,36,79.5,80};
    for(int i=0;i<3;i++)for(int j=0;j<4;j++)for(int k=0;k<4;k++){
        uint32_t plan=k&1 ? (5u<<27)|(1200u<<15)|6500u : 0;
        assert(mk_smart_begin(&s,0,0,seconds[i],grams[j]));
        assert(ref_begin(&ref,0,0,seconds[i],grams[j]));
        mk_smart_plan_set(&s,plan,1350,0);
        ref_plan_set(&ref,plan,1350,0);
        assert(s.goal_mask==3);
        ref.goal_mask=3;
        assert(!memcmp(&s,&ref,sizeof s));
        bool tapered=false;
        for(int t=100;t<=120000;t+=100){
            float w=fmaxf(0,t-4500)*(k&2?.002f:.0008f);
            int r=mk_smart_step(&s,t,t,w,6,1.6f);
            assert(r==ref_step(&ref,t,t,w,6,1.6f));
            /* All branches before the paired taper must match. The same
               sample stream must always yield exactly the same stop code. */
            if(!tapered && r==1 && s.need_rate!=ref.need_rate){
                assert(t>(seconds[i]-3)*1000 && t<seconds[i]*1000 && grams[j]-w>3);
                assert(s.need_rate>ref.need_rate && s.need_rate-ref.need_rate<=.351);
                tapered=true;
            }
            if(r==2){assert(s.stop_comp>=0 && s.stop_comp<=2);ref.stop_comp=s.stop_comp;}
            if(!tapered)assert(!memcmp(&s,&ref,sizeof s));
            assert(s.cap>=1 && s.cap<=9 && s.flow>=0 && s.flow<=6);
            if(r!=1)break;
        }
    }
}
int main(void){
    paired(); // no selection yet
    for(unsigned mask=0;mask<4;mask++){
        mk_smart_t s;
        pl_smart_select(mask);
        assert(!mk_smart_begin(&s,501,0,15,36));
        assert(mk_smart_begin(&s,0,0,15,36));
        assert(mk_smart_step(&s,501,0,0,1,1)==3);
        assert(mk_smart_begin(&s,0,0,15,36));
        assert(mk_smart_step(&s,100,100,10,1,1)==4);
        assert(mk_smart_begin(&s,0,0,15,36));
        for(int t=100;t<=15000;t+=100)
            assert(mk_smart_step(&s,t,t,0,0,0)==(t<15000?1:5));
        if(mask==3){paired();continue;}
        // A disabled weight must not end a timed shot. A disabled time
        // must not end a weight shot. Auto tare initializes the model twice.
        for(int pass=0;pass<2;pass++){
            assert(mk_smart_begin(&s,0,0,15,mask==2?36:10));
            mk_smart_plan_set(&s,0,0,0);
            assert(s.flow==1.5f);
            int t=0, r=1;
            while(r==1 && t<120000){
                t+=100;
                r=mk_smart_step(&s,t,t,t*.001f,6,1.5f);
                if(r==1)assert(s.flow==1.5f);
            }
            if(mask==0)assert(t==120000 && r==6);
            if(mask==1)assert(t==15000 && r==7);
            if(mask==2)assert(t>=34000 && t<=36000 && r==2);
            assert(!s.flow);
        }
    }
    puts("PASS optional Smart targets, scale age, input jump, stall, 120s limit, paired stop parity");
}
