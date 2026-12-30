#pragma once
#include <stdint.h>

// Single source for the LCD, web UI, artifact names and update checks.
// Keep the two components decimal. 0.10 is newer than 0.9.
#define PL_MAJOR 0
#define PL_MINOR 26
#define PL_STRING_(x) #x
#define PL_STRING(x) PL_STRING_(x)
#define PL_RELEASE PL_STRING(PL_MAJOR) "." PL_STRING(PL_MINOR)
#define PL_LABEL "PL-KD360X-" PL_RELEASE
#define PL_CODE(major,minor) ((major)*10000u+(minor))
#define PL_VERSION PL_CODE(PL_MAJOR,PL_MINOR)
#define PL_BRIDGE PL_CODE(0,24)
#if PL_MAJOR > 9999 || PL_MINOR > 9999 || PL_VERSION < 13
#error Unsupported Primus release version
#endif
#define PL_ROOT "https://raw.githubusercontent.com/JaeyeongJang/Primus-Custom/main/"
#define PL_HEADER 80u
// Old clients understand minor numbers only. Their feed ends at 0.24.
// The bridge and all later clients use the new, independently signed feed.
#if PL_VERSION < PL_BRIDGE
#define PL_LIST PL_ROOT "ota/kd360x.plm"
#define PL_MAGIC "PL1-KD360X-S3-16"
#else
#define PL_LIST PL_ROOT "ota/kd360x-v2.plm"
#define PL_MAGIC "PL2-KD360X-S3-16"
#endif
#define PL_ARTIFACT_NAME "Primus-Local-v%u.%u-KD360X-test.bin"
#define PL_PATH "firmware/v%u.%u/" PL_ARTIFACT_NAME
#define PL_PARTS(v) ((v)/10000u),((v)%10000u)
static inline int pl_channel_version(uint32_t v) {
#if PL_VERSION < PL_BRIDGE
    return v>=13u && v<=PL_BRIDGE;
#else
    return v>=PL_BRIDGE && v<=PL_CODE(9999,9999);
#endif
}
static inline uint32_t pl_be32(const uint8_t *p) {
    return ((uint32_t)p[0]<<24) | ((uint32_t)p[1]<<16) | ((uint32_t)p[2]<<8) | p[3];
}
