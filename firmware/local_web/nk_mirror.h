/* Primus Local. Keep the LCD, HAL and simulator entry points stable. */
#ifndef NK_MIRROR_H
#define NK_MIRROR_H
#include "fw_mirror.h"

#ifdef __cplusplus
extern "C" {
#endif

#define NK_MIRROR_SES_MS 600000u
#define NK_MIRROR_MAX 3

void nk_mirror_init(void);
void nk_mirror_tick(void);
void nk_mirror_set(bool enabled);
void nk_mirror_suspend(void);
bool nk_mirror_on(void);
void nk_mirror_forget(void);
void nk_mirror_ctl_set(bool allowed);
bool nk_mirror_ctl(void);
const char *nk_mirror_addr(void);
bool nk_mirror_qr_local(char *url, size_t size, int *left_s);
const char *nk_mirror_pin(void);
void nk_mirror_pin_new(void);
int nk_mirror_viewers(void);

#ifdef __cplusplus
}
#endif
#endif
