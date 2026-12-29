"""Run the firmware version parser and ESP32 URL allowlist on the host."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from primus_version import parse_release, release_name, artifact_name, channel_name, BASE_URL

src=root/'firmware/ota'
transport=(src/'transport.inc').read_text()
allow=transport[transport.index('static bool pl_url('):transport.index('static bool pl_signed_header(')]
offer=(src/'offer.inc').read_text().split('static bool pl_idle(')[0]
native=(root/'build/diagnostic/naoken_fw/src/core/nk_build.c').read_text()
build=native[native.index('long nk_build_total('):].split('\n}',1)[0]+'\n}'
unit=r"""
#include <assert.h>
#include <stdbool.h>
#include <ctype.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "channel.h"
#define NK_FW_VERSION "20261229_16_7_T"
typedef struct {char ver[24], date[12], name[48], build[24];} up_ent_t;
static up_ent_t UPL[1];
static unsigned char up_lbuf[PL_HEADER];
static int up_n, up_ln=PL_HEADER,upm=1;
"""+build+'\n'+allow+'\n'+offer+r"""
static void set_version(unsigned v){
    for(int i=0;i<4;i++)up_lbuf[19-i]=(uint8_t)(v>>(8*i));
}
int main(int argc,char **argv){
    assert(argc==8);
    assert(!strcmp(PL_RELEASE,argv[1]) && !strcmp(PL_LIST,argv[2]) && !strcmp(PL_MAGIC,argv[3]));
    assert(pl_url(PL_LIST));
    assert(!pl_url(PL_ROOT "ota/kd360x.plm?version=1"));
    assert(!pl_url(PL_ROOT "firmware/v1.00/Primus-Local-v1.00-KD360X-test.bin"));
    assert(!pl_url(PL_ROOT "firmware/v1.0/Primus-Local-v0.24-KD360X-test.bin"));
    assert(!pl_url(PL_ROOT "firmware/v0.24/Primus-Local-v1.0-KD360X-test.bin"));
    assert(!pl_url(PL_ROOT "firmware/v10000.0/Primus-Local-v10000.0-KD360X-test.bin"));
    assert(!pl_url(PL_ROOT "firmware/v1.0/Primus-Local-v1.0-KD360X-test.bin?file=other"));
    char url[160];
    snprintf(url,sizeof url,PL_ROOT PL_PATH,PL_PARTS(PL_VERSION),PL_PARTS(PL_VERSION));
    assert(!pl_url(url));
    memcpy(up_lbuf,PL_MAGIC,16);
    unsigned v=atoi(argv[4]);
    set_version(v);
    up_lbuf[22]=16;
    char *tag=(char *)up_lbuf+24;
    strcpy(tag,"20261230_17_1_T");
    up_parse();
    bool expected=!!argv[5][0];
    assert(pl_url(argv[6])==expected);
    assert(up_n==expected && !pl_approved);
    if(expected){
        assert(!strcmp(UPL[0].ver,argv[5]));
        assert(!strcmp(UPL[0].name,argv[7]));
        assert(pl_release==v);
        snprintf(url,sizeof url,PL_ROOT PL_PATH,PL_PARTS(v),PL_PARTS(v));
        assert(!strcmp(url,argv[6]));
    }
    const char *bad[]={"20261230_15_1_T","20261230_16_1_T","20261230_0_2_T",
        "20261230_17_1","20261230_17__T","20261230_17_2__T","20261230_2147483648_1_T"};
    for(unsigned i=0;i<sizeof bad/sizeof *bad;i++){
        memset(tag,0,24);strcpy(tag,bad[i]);
        pl_approved=true;up_parse();
        assert(!up_n&&!pl_approved);
    }
    memset(tag,0,24);strcpy(tag,"20261230_17_1_T");
    up_lbuf[2]^=3;up_parse();assert(!up_n&&!up_all);
    up_lbuf[2]^=3;set_version(PL_VERSION);up_parse();assert(!up_n&&up_all);
    up_ln--;up_parse();assert(!up_n&&!up_all);
}
"""
with tempfile.TemporaryDirectory() as temp:
    output=Path(temp)
    code=output/'version.cpp'
    code.write_text(unit)
    for client in ('0.23','0.24','0.25','1.0','1.9','1.10'):
        old=parse_release(client)
        text=(src/'channel.h').read_text()
        for key,value in zip(('MAJOR','MINOR'),client.split('.')):
            text=re.sub('^#define PL_'+key+' [0-9]+$', '#define PL_'+key+' '+value,text,flags=re.M)
        (output/'channel.h').write_text(text)
        binary=output/'check'
        subprocess.run(['g++','-std=c++17','-Werror=format','-Werror=return-type',code,'-o',binary],check=True)
        magic=('PL1' if old<24 else 'PL2')+'-KD360X-S3-16'
        for v in [13,23,24,25,9999,10000,10001,10009,10010,20000,99999999]:
            version=release_name(v)
            name=artifact_name(v)
            allowed=v>old and (old>=24 or v==24)
            url=BASE_URL+'firmware/v'+version+'/'+name
            subprocess.run([binary,client,BASE_URL+channel_name(old),magic,str(v),version if allowed else '',url,name],check=True)
        print('PASS',client,'firmware parser, channel, strict download URL and build number checks')
