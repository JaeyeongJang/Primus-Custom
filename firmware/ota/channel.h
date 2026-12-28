#pragma once
#define PL_MINOR 18u
#define PL_LABEL "PL-KD360X-0.18"
#define PL_ROOT "https://raw.githubusercontent.com/JaeyeongJang/Primus-Custom/main/"
#define PL_LIST PL_ROOT "ota/kd360x.plm"
#define PL_PATH "firmware/v0.%u/Primus-Local-v0.%u-KD360X-test.bin"
#define PL_HEADER 80u
#define PL_MAGIC "PL1-KD360X-S3-16"

static inline uint32_t pl_be32(const uint8_t *p) {
    return ((uint32_t)p[0]<<24) | ((uint32_t)p[1]<<16) | ((uint32_t)p[2]<<8) | p[3];
}
