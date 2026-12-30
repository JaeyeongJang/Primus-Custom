"""Check bounded /live and /shot encoders and time only the host C writer."""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
default = root/'build/diagnostic/naoken_fw/src/web/nk_mirror.c'
prefix = r'''
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include <time.h>
typedef struct {uint8_t pump,cap10,stage,hw,gp,st; int16_t scale10;} pl_smart_sample_t;
static struct {
    int n; bool has_smart;
    uint16_t p[200],f[200],w[200],sp[200]; uint8_t spk[200];
    pl_smart_sample_t smart[200];
} Q;
'''
main = r'''
static size_t encode(char *out,size_t cap) {
    wb_t w={out,cap,0};
    put(&w,"{\"name\":");
    put_js(&w,"에스프레소 <\"test\"> \\ \x01\x1f");
    put_arrs(&w);
    put(&w,"}");
    return w.n;
}
int main(void) {
    for(int i=0;i<200;i++) {
        Q.p[i]=i*5; Q.f[i]=65535-i; Q.w[i]=i*20; Q.sp[i]=900; Q.spk[i]=255-i;
        Q.smart[i]=(pl_smart_sample_t){77,81,3,96,95,175,i?i-100:INT16_MIN};
    }
    char full[20000],shorter[20001];
    const int sizes[]={0,3,32,200};
    for(int j=0;j<4;j++) {
        Q.n=sizes[j]; Q.has_smart=j>=2;
        size_t n=encode(full,sizeof full);
        assert(n==strlen(full) && n<sizeof full-1);
        puts(full);
        // Prefix, terminator and guard byte, including truncation inside
        // multibyte text, escapes, negative numbers and array delimiters.
        for(size_t cap=0;cap<=n+2;cap+=cap<320?1:17) {
            memset(shorter,'!',cap+1);
            if (cap) shorter[0]=0;
            size_t k=encode(shorter,cap);
            assert(k==(cap>n?n:cap?cap-1:0));
            assert(!memcmp(full,shorter,k) && (!cap || !shorter[k]) && shorter[cap]=='!');
        }
        volatile size_t bytes=0;
        int samples=40000/(1+Q.n);
        clock_t start=clock();
        for(int i=0;i<samples;i++) bytes+=encode(full,sizeof full);
        double us=(double)(clock()-start)*1000000/CLOCKS_PER_SEC/samples;
        assert(bytes==n*samples);
        fprintf(stderr,"%d points %zu bytes %.2f us/request\n",Q.n,n,us);
    }
}
'''


def check(source):
    content = source.read_text(encoding='utf-8')
    writer = content[content.index('typedef struct { char *o; size_t cap, n; } wb_t;'):
                     content.index('static void put_pts(')]
    with tempfile.TemporaryDirectory() as directory:
        exe = Path(directory)/'writer'
        subprocess.run(['gcc','-std=c11','-O2','-Wall','-Werror','-x','c','-','-o',exe],
                       input=(prefix+writer+main).encode(),check=True)
        result = subprocess.check_output([exe])
    lines = result.decode().splitlines()
    assert len(lines)==4 and b'<' not in result
    for raw,n in zip(lines,(0,3,32,200)):
        values = {'name':'에스프레소 <"test"> \\ \x01\x1f',
                  'p':[i*5 for i in range(n)],'f':[65535-i for i in range(n)],
                  'w':[i*20 for i in range(n)],'sp':[900]*n,'spk':[255-i for i in range(n)]}
        if n:
            values['sensors']=[[96,95,175,i-100 if i else -32768] for i in range(n)]
        if n>=32:
            values['smart']=[[77,81,3]]*n
        assert json.loads(raw)==values
    return result


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--against',type=Path,help='Previous prepared nk_mirror.c')
    args = parser.parse_args()
    before = check(args.against) if args.against else None
    now = check(default)
    if before:
        assert before==now
    print('PASS bounded point arrays and JSON escapes')
