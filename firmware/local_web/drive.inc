/* Write the copy, never call the controller outside the LCD lock. */
static void pl_write_drive(wb_t *b)
{
    const pl_drive_batch_t *d = &Q.drive;
    put(b, ",\"drive\":{\"id\":%lu,\"from\":%lu,\"total\":%lu,\"brew\":%u,\"ok\":%u,\"running\":%u,\"rows\":[",
        (unsigned long)d->id, (unsigned long)d->from, (unsigned long)d->total, d->brew, d->available, d->running);
    for (unsigned i=0; i<d->n; ++i) {
        const pl_drive_row_t *r = &d->rows[i];
        put(b,"%s[%lu,%u,%d,%d,%u,%u,%d,%u,%d,%d,%d,%d,%u,%u]",
            i ? "," : "", (unsigned long)r->ms, r->mode, r->bar, r->rate, r->pump,
            r->adc, r->raw_p, r->pulses, r->board_f, r->control_f, r->disp_p,
            r->disp_f, r->adc_stale, r->link);
    }
    put(b, "]}");
}
