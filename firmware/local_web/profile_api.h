/* Local reads and typed profile writes. No general command dispatcher. */
#include "../core/profiles.h"

typedef struct {
    bool has_pi, has_st, has_name, create, select;
    nk_pi_t pi;
    mk_steps_t st;
    char name[33];
} pl_espresso_t;
#define UI_BR_POURS 13
typedef struct {
    uint32_t rev;
    int cur, st, index, n;
    bool pour;
    float elapsed, grams, left[UI_BR_POURS];
    char end[96];
} pl_brew_live_t;
void pl_brew_snapshot(pl_brew_live_t *out);
typedef struct {
    bool select;
    int n, temp;
    float g[UI_BR_POURS], s[UI_BR_POURS], f[UI_BR_POURS], ri[UI_BR_POURS];
} pl_brewing_t;

float ui_naoken_prof_peak(int i, bool *flow);
float ui_naoken_prof_goal(int i);
int ui_naoken_web_screen(void);
int ui_naoken_web_sleep(void);
void ui_naoken_brew_json(char *out, int cap, bool control);
const char *pl_start_reason(void);
/* A change detector for compare-and-save, never an authentication token. */
static inline uint32_t pl_revision(uint32_t rev, const void *data, size_t len)
{
    const uint8_t *p = (const uint8_t *)data;
    while (len--) rev = (rev ^ *p++) * 16777619u;
    return rev;
}
uint32_t pl_brew_rev(int slot);
const char *pl_save_espresso(int slot, pl_espresso_t *profile, const char **why);
const char *pl_save_brewing(int slot, const pl_brewing_t *profile, const char **why);
enum { PL_OP_PROFILE=1u, PL_OP_SMART=4096u, PL_OP_BREW=8192u };
unsigned pl_start_op(void);
uint32_t pl_start_plan(void);
unsigned pl_operations(void);
bool pl_operate(unsigned op, uint32_t *session);
const char *pl_local_action(const char *cmd, int slot, const char **why);
void pl_show_receipt(int number);

/* Non-actuating preferences only, in a versioned fixed order. */
#define PL_SETTING_COUNT 23
uint32_t pl_settings_read(uint16_t *values);
bool pl_settings_apply(const uint16_t *values,uint32_t expected);
void pl_heat_times(int *brew,int *steam);
