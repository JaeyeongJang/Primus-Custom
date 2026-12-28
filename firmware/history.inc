/* Read one slot without invoking hist_load (which can migrate old files).
   The mirror task holds the normal LCD lock. Never write to flash from here. */
int pl_history_read(int slot, mk_shot_t *out, uint32_t *seq, bool idle)
{
    if (slot < 0 || slot >= MK_HIST_MAX || g_nk_safe) return -1;
    if (h_loaded && H) {
        for (int k = 0; k < hn; k++) {
            if (Hslot[k] == slot) {
                *out = H[k];
                *seq = Hseq[k];
                return 1;
            }
        }
        return 0;
    }
    if (!idle) return -1;
    hs_file_t *tmp = (hs_file_t *)hal_psram_alloc(sizeof *tmp);
    if (!tmp) return -1;
    char key[12];
    hs_key(key, sizeof key, slot);
    bool ok = hal_store_load(key, tmp, sizeof *tmp) && tmp->s.magic == SHOT_MAGIC;
    if (ok) { *out = tmp->s; *seq = tmp->seq; }
    hal_psram_free(tmp);
    return ok ? 1 : 0;
}
