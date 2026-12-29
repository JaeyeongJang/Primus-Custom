/* Parse rows delimited by ';'. A trailing separator or partial row is invalid.
 * The LCD's native validators still own the physical ranges and step sizes. */
static bool read_row(const char **cursor, float *values, int min, int max)
{
    const char *p = *cursor;
    int n = 0;
    do {
        if (n) ++p;
        if (n == max || !decimal(&p, &values[n++])) return false;
    } while (*p == ',');
    if (n < min || (*p != ';' && *p != '"')) return false;
    *cursor = *p == ';' ? p + 1 : NULL;
    return true;
}

static bool whole(float v, unsigned limit)
{
    return v <= limit && v == (unsigned)v;
}

static bool read_brewing(const fields_t *f, pl_brewing_t *q)
{
    const char *p = f->text[K_BP - K_CMD];
    if (!p || !whole(f->number[K_BT], 98)) return false;
    memset(q, 0, sizeof *q);
    q->temp = (int)f->number[K_BT];
    while (p) {
        /* New presets carry ramp-up, older ones may omit it or include a
         * ramp-down. Only the machine computes ramp-down via bw_ramp_fit. */
        float row[5] = {0};
        if (q->n == UI_BR_POURS || !read_row(&p, row, 3, 5)) return false;
        int i = q->n++;
        q->g[i] = row[0];
        q->s[i] = row[1];
        q->f[i] = row[2];
        q->ri[i] = row[3];
    }
    return true;
}

static int hex_digit(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static bool read_espresso(const fields_t *f, pl_espresso_t *q)
{
    memset(q, 0, sizeof *q);
    const char *p = f->text[K_NH - K_CMD];
    if (p) {
        size_t n = 0;
        while (*p != '"') {
            int a = hex_digit(p[0]), b = hex_digit(p[1]);
            if (a < 0 || b < 0 || !(a || b) || n >= sizeof q->name - 1) return false;
            q->name[n++] = (char)(a * 16 + b);
            p += 2;
        }
        q->has_name = true;
    }
    p = f->text[K_PI - K_CMD];
    if (p) {
        float row[7];
        if (!read_row(&p, row, 7, 7) || p || !whole(row[0], 2) || !whole(row[1], 1)) return false;
        q->pi.end = (uint8_t)row[0];
        q->pi.method = (uint8_t)row[1];
        q->pi.pres = row[2];
        q->pi.flow = row[3];
        q->pi.time = row[4];
        q->pi.ml = row[5];
        q->pi.wait = row[6];
        q->has_pi = true;
    }
    p = f->text[K_S - K_CMD];
    if (p) {
        if (!whole(f->number[K_K], 1) || !whole(f->number[K_SC], 1)) return false;
        mk_steps_t *st = &q->st;
        st->kind = f->number[K_K] ? SEG_FLOW : SEG_PRESSURE;
        st->linear = (f->seen & FIELD(K_LINEAR)) != 0;
        st->pmax = f->number[K_M];
        st->wmax = f->number[K_W];
        st->scale = (uint8_t)f->number[K_SC];
        while (p) {
            float row[6];
            if (st->n == MK_SEG_MAX || !read_row(&p, row, 6, 6) ||
                !whole(row[3], EC_FLOW) || !whole(row[4], 1)) return false;
            int i = st->n++;
            st->tgt[i] = row[0];
            st->dur[i] = row[1];
            st->ramp[i] = row[2];
            st->ec[i] = (uint8_t)row[3];
            st->ehi[i] = (uint8_t)row[4];
            st->ev[i] = row[5];
        }
        q->has_st = true;
    }
    return q->has_name || q->has_pi || q->has_st;
}
