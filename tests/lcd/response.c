/* PC plant. The controller sees virtual sensor data, never the future target.
 * A duty-dependent pump curve feeds a compliant volume behind resistance R.
 * Not calibrated to a specific machine. Test the drive, not the stop time. */
#include RESPONSE_SOURCE
#ifdef PL_RESPONSE_BASE
/* The baseline predates the extra telemetry. No HTTP on this bench. */
uint32_t ctrl_board_ms(void){return t_now;}
int ctrl_steam_elapsed_s(void){return -1;}
int ctrl_steam_display_s(void){return -1;}
bool ctrl_dismiss_steam(void){return false;}
bool ctrl_repeat_smart(void){return false;}
bool ctrl_smart_result(pl_shot_result_t *out){return false;}
bool ctrl_history_session(uint32_t session[3]){return false;}
int ctrl_purge_ds(void){return 15;}
bool ctrl_purge_save(int ds){abort();}
bool ctrl_web_water_ready(void){return false;}
bool ctrl_web_shot_ready(void){return false;}
uint32_t ctrl_web_water_start(bool hot){abort();}
void ctrl_web_water_live(uint32_t id){abort();}
void ctrl_web_water_end(void){abort();}
bool ctrl_web_guard(bool water,uint32_t id,bool release){abort();}
void ctrl_web_aux(pl_aux_t *a){abort();}
void ctrl_web_water_aux(pl_aux_t *a){abort();}
bool ctrl_web_end_aux(const pl_aux_t *request){abort();}
bool ctrl_web_steam_ready(void){return false;}
uint32_t ctrl_web_steam(bool purge){abort();}
void ctrl_web_steam_live(uint32_t id){abort();}
void ctrl_web_steam_end(void){abort();}
void ctrl_wand_read(pl_wand_batch_t *b,uint32_t boot,uint32_t from){abort();}
void ctrl_drive_read(pl_drive_batch_t *b, uint32_t id, uint32_t from){abort();}
#endif
#include <assert.h>
#include <stdio.h>
void response_test(void)
{
    const char *mode = getenv("MODE");
    bool smart = !strcmp(mode,"smart"), brew = !strcmp(mode,"brew");
    bool profile = !strcmp(mode,"profile"), manual = !strcmp(mode,"pressure");
    float resistance = atof(getenv("DRAG"));
    float p=0, q=0, mass=0, wet=0, vol=0, target=0;
    unsigned pass=0, idx=0;
    t_now=20000;
    pressure_reset(); ml_reset(); op_reset();
    g_prefs.pump_react=2;
    S.paddle_mode=manual||!strcmp(mode,"flow");
    S.pump_out=0;
    pad_open=manual;
    if(smart){pl_smart_reset(); assert(mk_smart_begin(&SM,t_now,t_now,30,36));}
    wl_loaded=true; bd_k=2;
    for (unsigned i=0; scanf("%f",&target)==1; i++) {
        for (int j=0;j<5;j++) {
            t_now+=20;
            float r = brew ? .085f : resistance*(1.75f+3.35f*fminf(1,wet/9));
            float want = brew ? S.pump_out/2.2f : clampf((S.pump_out-3.1f*p)*.5f,0,7);
            q += .20f*(want-q);
            p = brew ? q*r : fmaxf(0,p+.02f*(q-p/r)/.36f);
            vol+=q*.02f;
            float out=brew?q:p/r;
            wet+=out*.02f; mass+=out*.02f*(brew?1:fminf(1,wet/6));
            if ((i*5+j)%5!=0) pressure_sample(lroundf((p+3.0246f)/.008f));
            S.pressure=pressure_bar();
            if (j==0 || j==3) {
                R.flow=q/FD_K;
                R.flow_cnt=(uint16_t)(vol/FD_ML_PULSE);
                resp_fields();flow_on_resp(t_now);
            }
            uint8_t cmd;
            if(smart) {
                int result=mk_smart_step(&SM,t_now,20000+(i+1)*100-80,mass,S.pressure,S.flow);
                if(result!=1){fprintf(stderr,"model stop %d\n",result);assert(result==2);return;}
                sm_drop=SM.w_step>=.3f; S.setpoint=SM.flow;
                cmd=pl_smart_drive(S.setpoint,SM.cap);
                target=S.setpoint; /* effective target after Smart pressure compensation */
            }else if(profile)cmd=pump_pres_drive(target,true);
            else if(manual){S.paddle=target/9;cmd=pad_pres_183(target,.02f);}
            else if(brew) {
                if(target>0){
                    if(!BD.on)br_bloom=pass++==0;
                    assert(S.pressure<2); cmd=br_drive(target);
                }else{if(BD.on)br_drive_end(); cmd=0;}
            }else cmd=flow_drive(target,9);
            S.pump_out=cmd;
            assert(!ML.fail && cmd<=100 && p<12 && isfinite(q));
            if(j==4)printf("%.1f,%.3f,%u,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.2f,%d,%u\n",
                ++idx*.1,target,cmd,pressure_bar_raw(),R.flow,S.pressure,ctrl_flow_disp(),mass,S.flow,smart?SM.cap:0,pressure_last_adc(),R.flow_cnt);
        }
    }
    assert(!smart);
}
