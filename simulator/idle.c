// WebAssembly only. Expire the controller's normal idle timer without
// advancing the whole thermal model or running intervening schedules.
#include "ctrl.c"
void sim_expire_idle(void){
    t_autooff = hal_millis() - (uint32_t)g_prefs.auto_off_min * 60000u;
}
