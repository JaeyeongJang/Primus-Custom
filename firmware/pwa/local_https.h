#pragma once
#include <stdbool.h>
#include <stddef.h>

// Only the ESP32 station runs TLS. Host-side LCD simulations have no port.
#if defined(ARDUINO_ARCH_ESP32) || defined(ESP_PLATFORM)
bool pl_https_prepare(const char *owner);
bool pl_https_expired(void);
const char *pl_https_host(void);
const char *pl_https_status(void);
const char *pl_https_cert(char *url,size_t cap);
void pl_https_hide_cert(void);
#else
static inline bool pl_https_prepare(const char *s) { (void)s; return true; }
static inline bool pl_https_expired(void) { return false; }
static inline const char *pl_https_host(void) { return "primus.local"; }
static inline const char *pl_https_status(void) { return "HTTPS"; }
static inline const char *pl_https_cert(char *s,size_t n) { (void)s; (void)n; return NULL; }
static inline void pl_https_hide_cert(void) {}
#endif
