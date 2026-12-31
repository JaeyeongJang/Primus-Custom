/* PC-only adapter for recorded sensor replay and a closed-loop hydraulic bench.
 * Exercise the generated firmware's planner and driver at the controller tick. */
#include SMART_SOURCE
#include <assert.h>
#include <stdio.h>

void response_test(void)
{
    pressure_reset(); ml_reset(); op_reset(); pl_smart_reset();
    t_now=20000; sm_on=true; sm_drop=false;
    S.pump_out=0; S.paddle_mode=false;
    int ms,scale_ms,adc,age,last=0;
    float display,board,control,filtered,w,T,W;
    assert(scanf("%f%f",&T,&W)==2 && mk_smart_begin(&SM,t_now,t_now,T,W));
    while(scanf("%d%d%f%f%f%f%d%d%f",&ms,&adc,&filtered,&board,&control,&display,&age,&scale_ms,&w)==9){
        assert(ms==last+STEP_MS); last=ms;
        t_now=20000+ms;
        pressure_sample(adc);
        S.pressure=filtered; S.flow=control; S.weight=w;
        fd.init=true; fd.out=display; fd.last_ms=t_now; fd.t_pulse=t_now-age;
        R.flow=board;
        int code=mk_smart_step(&SM,t_now,20000+scale_ms,w,filtered,pl_model_flow());
        sm_drop=SM.w_step>=.3f;
        S.setpoint=SM.flow;
        S.pump_out=code==1?pl_smart_drive(S.setpoint,SM.cap):0;
        assert(!ML.fail && S.pump_out<=100 && SM.cap<=9);
        assert(fmaxf(pressure_bar_raw(),filtered)<SM.cap || !S.pump_out);
        printf("T %u %.4f %.4f %d %d %.4f\n",S.pump_out,S.setpoint,SM.cap,pl_drive_stage,code,SM.stop_comp);
        fflush(stdout);
        if(code!=1) break;
    }
}
