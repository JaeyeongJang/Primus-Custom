/* Host only. The scene buffer is the same RGB565 image copied to the LCD.
   Count requested areas before LVGL coalesces flushes, not hardware bus traffic. */
#include <time.h>
static unsigned repaint_calls, repaint_pixels;
extern lv_result_t __real_lv_obj_invalidate_area(const lv_obj_t *, const lv_area_t *);
lv_result_t __wrap_lv_obj_invalidate_area(const lv_obj_t *obj, const lv_area_t *a)
{
    if (obj == dp_obj[M_BREW] && a) {
        repaint_calls++;
        repaint_pixels+=(a->x2-a->x1+1)*(a->y2-a->y1+1);
    }
    return __real_lv_obj_invalidate_area(obj,a);
}

static int perf_steam_time=-1;
static bool perf_steam;
int __wrap_ctrl_steam_display_s(void) { return perf_steam_time; }
bool __wrap_ctrl_steam_running(void) { return perf_steam; }

static int performance_lcd(ctrl_status_t *s)
{
    static uint16_t partial[SC_PX];
    unsigned failed=0;
    for (int mode=0; mode<5; mode++) {
        const bool stress=mode==4;
        const int count=stress?CTRL_HIST:360;
        s->act=ACT_BREW;
        s->paddle_mode=mode==1||mode==2;
        g_prefs.ctrl_mode=mode==2?CTRL_FLOW:CTRL_PRESSURE;
        g_prefs.max_flow=7;
        pl_smart_shot=mode==3;
        no_sample=mode==2;
        s->scale=!no_sample;
        s->hist_n=0;
        s->weight=fake_g=0;
        s->pressure=perf_flow=0;
        ts+=1000;
        show(M_HOME);show(M_BREW);page_values(cur);dp_all();
        assert(cur==M_BREW && scene_ok(cur) && bv.ws==!no_sample);
        repaint_calls=repaint_pixels=0;
        double elapsed=0;
        unsigned frames=0, bad=0;
        uint32_t hash=2166136261u;
        for (int i=0; i<count; i++) {
            ts+=100;
            const float t=i*.1f;
            const float delta=1.f-cosf(.75f*t);
            s->hist_n=i+1;
            s->brew_s=t;
            s->hist_p[i]=s->pressure=fminf(9.f,t*1.3f)-.35f*delta;
            s->hist_f[i]=s->flow=fminf(3.f,t*1.2f)-.5f*delta;
            fake_flow[i]=(uint16_t)lroundf(s->flow*100);
            perf_flow=.01f*fake_flow[i];
            s->hist_w[i]=s->weight=fake_g=fmaxf(0,(t-4)*1.23f);
            s->hist_sp[i]=mode==2?3.f:fminf(9.f,2+t);
            s->hist_spk[i]=mode==2?SEG_FLOW:SEG_PRESSURE;
            if (stress) {
                // Fast, large jumps, PI, BLE loss/recovery, steam during
                // extraction, a retained then dismissed steam timer.
                s->phase=i<23?PH_PREINF_FILL:i<45?PH_PREINF_SOAK:PH_MAIN;
                perf_steam=i>=117&&i<430;
                perf_steam_time=i<117||i>=726?-1:perf_steam?(i-117)/10:31;
                s->t_st=175-15*sinf(t);
                no_sample=i>=250&&i<327;
                s->scale=!no_sample;
                s->hist_p[i]=s->pressure=(i*31%121)/10.f;
                s->hist_f[i]=s->flow=(i*13%91)/10.f;
                fake_flow[i]=(uint16_t)lroundf(s->flow*100);
                perf_flow=.01f*fake_flow[i];
                s->hist_w[i]=s->weight=fake_g=t*2.3f;
                s->hist_spk[i]=(i/90)%2?SEG_FLOW:SEG_PRESSURE;
                s->hist_sp[i]=i<45?0.f:(i/10)%5+4.f;
            }
            const clock_t start=clock();
            page_values(cur);
            elapsed+=(double)(clock()-start)/CLOCKS_PER_SEC;
            // Check the entire frame, including the former end of the growing curve.
            memcpy(partial,sc_mem,sizeof partial);
            unsigned calls=repaint_calls, pixels=repaint_pixels;
            dp_all();
            repaint_calls=calls;repaint_pixels=pixels;
            if (memcmp(partial,sc_mem,sizeof partial)) {
                if (bad<2) {
                    int left=480, top=480, right=0, bottom=0, n=0;
                    for (int j=0;j<SC_PX;j++) if(partial[j]!=sc_mem[j]) {
                        int x=j%480,y=j/480;
                        if (x<left) left=x;
                        if (x>right) right=x;
                        if (y<top) top=y;
                        if (y>bottom) bottom=y;
                        n++;
                    }
                    fprintf(stderr,"mode=%d step=%d: %d pixels (%d,%d)-(%d,%d)\n",mode,i,n,left,top,right,bottom);
                }
                bad++;
            }
            for(int j=0;j<SC_PX;j++) hash=(hash^sc_mem[j])*16777619u;
            memcpy(sc_mem,partial,sizeof partial);
            frames++;
        }
        printf("mode=%d frames=%u calls=%u pixels=%u cpu_ms=%.2f mismatch=%u full=%08x\n",
            mode,frames,repaint_calls,repaint_pixels,elapsed*1000,bad,hash);
        fflush(stdout);
        assert(repaint_pixels && repaint_calls);
        failed+=bad;
    }
    return failed?1:0;
}
