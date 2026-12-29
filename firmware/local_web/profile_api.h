/* Local reads plus two typed profile writes. No general command dispatcher. */
#include "../core/profiles.h"

typedef struct {
    bool has_pi, has_st, has_name;
    nk_pi_t pi;
    mk_steps_t st;
    char name[33];
} pl_espresso_t;
#define UI_BR_POURS 13
typedef struct {
    int n, temp;
    float g[UI_BR_POURS], s[UI_BR_POURS], f[UI_BR_POURS], ri[UI_BR_POURS];
} pl_brewing_t;

float ui_naoken_prof_peak(int i, bool *flow);
float ui_naoken_prof_goal(int i);
int ui_naoken_web_screen(void);
int ui_naoken_web_sleep(void);
void ui_naoken_brew_json(char *out, int cap, bool control);
const char *pl_start_reason(void);
const char *pl_save_espresso(int slot, pl_espresso_t *profile, const char **why);
const char *pl_save_brewing(int slot, const pl_brewing_t *profile, const char **why);
const char *pl_local_action(const char *cmd, int slot, const char **why);
void pl_show_receipt(int number);
