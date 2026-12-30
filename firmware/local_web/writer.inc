/* Same truncation and trailing NUL as put(). These paths only serialize
 * the request snapshot, after the controller lock has been released. */
static inline void pl_append(wb_t *b, const char *src, size_t len)
{
    if (b->n+1>=b->cap) return;
    size_t room=b->cap-b->n-1;
    if (len>room) len=room;
    memcpy(b->o+b->n,src,len);
    b->n+=len;
    b->o[b->n]=0;
}

static inline void pl_char(wb_t *b, char c)
{
    if (b->n+1>=b->cap) return;
    b->o[b->n++]=c;
    b->o[b->n]=0;
}

/* Keep UTF-8 runs intact. Escape HTML opening brackets too, as before. */
static void put_js(wb_t *b, const char *s)
{
    pl_char(b,'"');
    const char *start=s;
    for (; *s; ++s) {
        unsigned char c=(unsigned char)*s;
        if (c>=0x20&&c!='"'&&c!='\\'&&c!='<') continue;
        if (s!=start) pl_append(b,start,s-start);
        if (c=='"'||c=='\\') {
            pl_char(b,'\\');
            pl_char(b,c);
        } else put(b,"\\u%04x",(unsigned)c);
        start=s+1;
    }
    if (s!=start) pl_append(b,start,s-start);
    pl_char(b,'"');
}

/* Bounded signed decimal telemetry. Avoid a variadic formatter for each
 * element of a 10 Hz sample batch. Also handles INT32_MIN. */
static void pl_integer(wb_t *b, int32_t v, bool comma)
{
    char buf[12], *p=buf+sizeof buf;
    uint32_t n=v<0?0u-(uint32_t)v:(uint32_t)v;
    do {
        *--p=(char)('0'+n%10);
        n/=10;
    } while (n);
    if (v<0) *--p='-';
    if (comma) *--p=',';
    pl_append(b,p,buf+sizeof buf-p);
}

static void pl_row(wb_t *b, bool comma, const int32_t *values, size_t n)
{
    if (comma) pl_char(b,',');
    pl_char(b,'[');
    for (size_t i=0;i<n;i++) pl_integer(b,values[i],i!=0);
    pl_char(b,']');
}

/* 10 Hz point arrays. Indices, units and signed scale data are unchanged. */
static void put_arrs(wb_t *b)
{
    const uint16_t *columns[]={Q.p,Q.f,Q.w,Q.sp};
    static const char *const keys[]={"p","f","w","sp"};
    for (unsigned k=0;k<4;k++) {
        put(b,",\"%s\":[",keys[k]);
        for (int i=0;i<Q.n;i++) pl_integer(b,columns[k][i],i!=0);
        pl_char(b,']');
    }
    put(b,",\"spk\":[");
    for (int i=0;i<Q.n;i++) pl_integer(b,Q.spk[i],i!=0);
    pl_char(b,']');
    if (Q.n) {
        put(b,",\"sensors\":[");
        for (int i=0;i<Q.n;i++) {
            const pl_smart_sample_t *s=&Q.smart[i];
            const int32_t row[]={s->hw,s->gp,s->st,s->scale10};
            pl_row(b,i!=0,row,sizeof row/sizeof *row);
        }
        pl_char(b,']');
    }
    if (Q.has_smart) {
        put(b,",\"smart\":[");
        for (int i=0;i<Q.n;i++) {
            const pl_smart_sample_t *s=&Q.smart[i];
            const int32_t row[]={s->pump,s->cap10,s->stage};
            pl_row(b,i!=0,row,sizeof row/sizeof *row);
        }
        pl_char(b,']');
    }
}
