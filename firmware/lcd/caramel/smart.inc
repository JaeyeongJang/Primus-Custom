/* The two user switches live outside the native settings record. Invalid or
   missing data always restores both goals. Do not save while dragging. */
enum { PL_TIME_GOAL=1, PL_WEIGHT_GOAL=2, PL_BOTH_GOALS=3 };
static unsigned pl_targets=PL_BOTH_GOALS;
unsigned pl_smart_targets(void){return pl_targets;}
static bool pl_smart_shot;
static float pl_smart_grams;
void pl_smart_select(unsigned mask);

static uint8_t pl_goal_record(unsigned mask){
    return 0xa0|((mask^PL_BOTH_GOALS)<<2)|mask;
}
static void pl_load_goals(void){
    uint8_t value=0;
    pl_targets=hal_store_load("pl-smart",&value,1) && value==pl_goal_record(value&PL_BOTH_GOALS)
        ? value&PL_BOTH_GOALS : PL_BOTH_GOALS;
}
static float run_dose(void){
    return pl_smart_shot&&!ctrl_status()->paddle_mode ? pl_smart_grams : ctrl_shot_dose();
}
