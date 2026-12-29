/* Primus Local. Keep the LCD, HAL and simulator entry points stable. */
#ifndef NK_MIRROR_H
#define NK_MIRROR_H
#include "fw_mirror.h"

#ifdef __cplusplus
extern "C" {
#endif

#define NK_MIRROR_SES_MS 600000u
#define NK_MIRROR_MAX 3
#define PL_CLIENTS 5
#define PL_MODELS 7
#define PL_DEVICE_ROWS (PL_CLIENTS+NK_MIRROR_MAX)
typedef struct {uint32_t id; unsigned model; bool pending;} pl_device_t;

void nk_mirror_init(void);
void nk_mirror_tick(void);
void nk_mirror_set(bool enabled);
void nk_mirror_suspend(void);
bool nk_mirror_on(void);
void nk_mirror_forget(void);
bool nk_mirror_ctl_set(bool allowed);
bool nk_mirror_ctl(void);
bool nk_mirror_paused(void);
typedef enum { PL_CLIENT_OK, PL_CLIENT_EXPIRED, PL_CLIENT_FULL, PL_CLIENT_READ,
    PL_CLIENT_WRITE, PL_CLIENT_VERIFY, PL_CLIENT_MIGRATE } pl_client_issue_t;
pl_client_issue_t nk_mirror_client_issue(void);
unsigned nk_mirror_saved(void);
unsigned nk_mirror_code(uint32_t id);
unsigned nk_mirror_devices(pl_device_t out[PL_DEVICE_ROWS]);
bool nk_mirror_device_change(uint32_t id,bool approve);
const char *nk_mirror_addr(void);
bool nk_mirror_qr_local(char *url, size_t size, int *left_s);
const char *nk_mirror_pin(void);
bool nk_mirror_pin_new(void);
int nk_mirror_viewers(void);

#ifdef __cplusplus
}
#endif
#endif
