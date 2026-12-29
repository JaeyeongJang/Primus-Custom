/* Flat JSON emitted by the dashboard. Strings are words, hex names or numeric
 * rows. Keep spans into the HAL buffer only for this request, never copy the
 * whole body or search it repeatedly while the LCD is locked. */
enum field_id {
    K_PL, K_V, K_BT, K_M, K_SC, K_W, K_K, K_LINEAR,
    K_CMD, K_KEY, K_BP, K_NH, K_PI, K_S, K_REV, K_COUNT
};
#define FIELD(k) (1u << (k))
typedef struct {
    unsigned seen;
    float number[K_CMD];
    const char *text[K_COUNT - K_CMD];
} fields_t;

static bool decimal(const char **cursor, float *value)
{
    const char *p = *cursor;
    if (*p < '0' || *p > '9') return false;
    unsigned n = 0, scale = 1;
    do {
        if (p - *cursor >= 3) return false;
        n = n * 10 + (*p++ - '0');
    } while (*p >= '0' && *p <= '9');
    if (*p == '.') {
        ++p;
        if (*p < '0' || *p > '9') return false;
        do {
            if (scale >= 10000) return false;
            n = n * 10 + (*p++ - '0');
            scale *= 10;
        } while (*p >= '0' && *p <= '9');
    }
    *cursor = p;
    *value = (float)n / scale;
    return true;
}

static bool read_fields(const char *p, fields_t *f)
{
    static const char *const names[K_COUNT] = {
        "pl", "v", "bt", "m", "sc", "w", "k", "linear", "cmd", "key", "bp", "nh", "pi", "s", "rev"
    };
    memset(f, 0, sizeof *f);
    if (*p++ != '{') return false;
    for (;;) {
        while (*p == ' ') ++p;
        if (*p++ != '"') return false;
        const char *end = strchr(p, '"');
        if (!end) return false;
        size_t len = (size_t)(end - p);
        int k = 0;
        while (k < K_COUNT && (strlen(names[k]) != len || memcmp(names[k], p, len))) k++;
        if (k == K_COUNT || (f->seen & FIELD(k))) return false;
        f->seen |= FIELD(k);
        p = end + 1;
        while (*p == ' ') ++p;
        if (*p++ != ':') return false;
        while (*p == ' ') ++p;
        if (k < K_CMD) {
            if (*p == '0' && p[1] >= '0' && p[1] <= '9') return false;
            if (!decimal(&p, &f->number[k])) return false;
        } else {
            if (*p++ != '"') return false;
            f->text[k - K_CMD] = p;
            end = strchr(p, '"');
            if (!end || end == p) return false;
            p = end + 1;
        }
        while (*p == ' ') ++p;
        if (*p == '}') break;
        if (*p++ != ',') return false;
    }
    unsigned required = FIELD(K_PL) | FIELD(K_CMD) | FIELD(K_V);
    return !p[1] && (f->seen & required) == required;
}

static bool read_word(const fields_t *f, int k, char *out, size_t cap)
{
    const char *p = f->text[k - K_CMD];
    if (!p) return false;
    size_t n = 0;
    while (p[n] >= 'a' && p[n] <= 'z') n++;
    if (n >= cap || p[n] != '"') return false;
    memcpy(out, p, n);
    out[n] = 0;
    return true;
}
