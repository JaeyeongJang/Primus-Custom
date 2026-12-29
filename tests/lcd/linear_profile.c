/* Run the real step controller against the host's in-memory profiles. */
#include "core/ctrl.c"
#include <assert.h>

static void reset_linear_test(void)
{
    S.scale = false;
    mk_step = 0; mk_step_t0 = 0; mk_from = -1;
    mk_ec_armed = false; mk_ec_t = 0; mk_t_last = -1;
    mk_last_cend = false; mk_stop = NULL;
    t_now = 10000;
}

static bool setpoint_at(const profile_t *profile, int ms, float *value)
{
    t_now = 10000 + ms;
    uint8_t kind = 255;
    bool active = mk_steps_setpoint(profile, ms / 1000.f, &kind, value);
    if (active) assert(kind == profile->seg[0].kind);
    return active;
}

static void check_line(const profile_t *profile, int ms, float expected)
{
    float value = -1;
    assert(setpoint_at(profile, ms, &value));
    if (fabsf(value-expected) > .001f)
        fprintf(stderr, "at %d ms, requested %.2f, expected %.2f\n", ms, value, expected);
    assert(fabsf(value-expected) <= .001f);
}

void linear_profile_test(void)
{
    int i = mk_prof_new();
    assert(i >= 0 && !mk_prof_fixed(i));
    profile_t *p = &g_profiles[i];
    mk_steps_t s = {.linear=1, .kind=SEG_PRESSURE, .pmax=9, .wmax=40, .scale=1, .n=3,
        .tgt={3,9,6}, .dur={8,7,15}, .ramp={8,7,10}};
    assert(pl_linear_times(s.n,s.dur,s.ramp));
    mk_prof_set_steps(i,&s);
    mk_prof_set_name(i,"Diagonal");
    prefs_flush();
    memset(p,0,sizeof *p);
    mk_prof_load();
    assert(p->linear && p->nseg==3 && !strcmp(p->name,"Diagonal"));
    assert(profile_duration(p)==30);
    mk_steps_t read;
    mk_prof_get_steps(i,&read);
    assert(read.linear && read.dur[2]==15 && read.ramp[2]==10);
    for (int k=0;k<MK_FACTORY;k++) assert(!g_profiles[k].linear);
    reset_linear_test();
    check_line(p,0,0);
    check_line(p,4000,1.5f);
    check_line(p,8000,3);
    check_line(p,11500,6);
    check_line(p,15000,9);
    check_line(p,20000,7.5f);
    check_line(p,25000,6);
    check_line(p,29990,6);
    float value=-1;
    assert(!setpoint_at(p,30000,&value) && !mk_last_cend);
    puts("PASS linear pressure at 0, 4, 8, 11.5, 15, 20, 25 and 29.99 s, stop at 30 s after reload");

    s.kind=SEG_FLOW; s.pmax=6; s.tgt[1]=6; s.tgt[2]=0;
    mk_prof_set_steps(i,&s);
    reset_linear_test();
    check_line(p,15000,6);
    check_line(p,20000,3);
    check_line(p,25000,0);
    check_line(p,29990,0);
    assert(!setpoint_at(p,30000,&value));
    s.linear=0;
    mk_prof_set_steps(i,&s);
    prefs_flush();
    mk_prof_load();
    assert(!p->linear);
    reset_linear_test();
    check_line(p,15000,0);
    check_line(p,20000,0);
    puts("PASS linear flow targets through zero and legacy immediate pause");

    /* Direction, half-second guard and 250 ms debounce still apply while
       moving. An old profile with the same numbers must not end mid-ramp. */
    s.n=1; s.ec[0]=EC_FLOW; s.ev[0]=7; s.ehi[0]=0;
    for (int linear=0;linear<=1;linear++) {
        s.linear=linear;
        mk_prof_set_steps(i,&s);
        reset_linear_test();
        for (int ms=0;ms<750;ms+=10) assert(setpoint_at(p,ms,&value));
        assert(setpoint_at(p,750,&value)==!linear);
        assert(mk_last_cend==linear);
    }
    s.ehi[0]=1;
    mk_prof_set_steps(i,&s);
    reset_linear_test();
    for (int ms=0;ms<1000;ms+=10) assert(setpoint_at(p,ms,&value));
    s.ec[0]=EC_WEIGHT; s.ev[0]=36;
    mk_prof_set_steps(i,&s);
    reset_linear_test();
    S.scale=true; cm_done=true; S.weight=36;
    for(int ms=0;ms<650;ms+=10) assert(setpoint_at(p,ms,&value));
    assert(!setpoint_at(p,650,&value) && mk_last_cend);
    puts("PASS end conditions, direction, existing weight cutoff and legacy arming");

    s.n=2; s.ramp[0]=4;  /* Manual LCD edit no longer describes a linear program. */
    mk_prof_set_steps(i,&s);
    assert(!p->linear);
    assert(!pl_linear_times(0,s.dur,s.ramp));
    s.dur[0]=s.ramp[0]=1; s.dur[1]=119; s.ramp[1]=2.5f;
    assert(pl_linear_times(2,s.dur,s.ramp));
    s.dur[1]=119.5f;
    assert(!pl_linear_times(2,s.dur,s.ramp));
    s.dur[1]=119; s.ramp[1]=3.3f;
    assert(!pl_linear_times(2,s.dur,s.ramp));
    puts("PASS marker spacing, half seconds, 120 s cap, manual edit fallback");
}
