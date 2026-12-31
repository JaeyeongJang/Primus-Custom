"""Rasterize the simulator's vector paths and Neo faces into native A4 masks."""
from pathlib import Path
import base64
import hashlib
import importlib.util
import math
import re
import struct
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT/'simulator'
FONTS = importlib.util.spec_from_file_location('typography', SIM/'typography.py')
typography = importlib.util.module_from_spec(FONTS)
FONTS.loader.exec_module(typography)

# Draw at the same 2x scale as the simulator. Output only the nontransparent
# bounding box, padded to an even width for the LCD's two pixels per byte.
RASTER = r"""async ({paths,sizes,icons})=>{
    await Promise.all([300,400,700,800,900].map(w=>document.fonts.load(w+' 22px NanumSquareNeo')))
    const canvas=document.createElement('canvas'), R=90
    canvas.width=canvas.height=4*R
    const c=canvas.getContext('2d',{willReadFrequently:true})
    c.scale(2,2);c.lineCap=c.lineJoin='round'
    c.textAlign='center';c.textBaseline='middle'
    function mask(size,adv){
        const start=R-size,d=4*size
        const p=c.getImageData(2*start,2*start,d,d).data
        const buf=[],stride=d/2
        let l=stride,t=stride,r=0,b=0
        for(let y=0;y<stride;y++)for(let x=0;x<stride;x++){
            const i=(2*y*d+2*x)*4+3
            const a=Math.round((p[i]+p[i+4]+p[i+4*d]+p[i+4*d+4])/68)
            buf.push(a)
            if(a){l=Math.min(x,l);r=Math.max(x+1,r);t=Math.min(y,t);b=Math.max(y+1,b)}
        }
        if(!r)return [adv,0,0,2,1,'AA==']
        r+=(r-l)%2
        let bytes=''
        for(let y=t;y<b;y++)for(let x=l;x<r;x+=2)
            bytes+=String.fromCharCode(16*buf[y*stride+x]+(x+1<stride?buf[y*stride+x+1]:0))
        return [adv,l-size,t-size,r-l,b-t,btoa(bytes)]
    }
    const out={}
    for(const [id,[size,weight,chars]] of Object.entries(sizes)){
        c.font=weight+' '+size+'px NanumSquareNeo'
        out[id]=Array.from(chars,ch=>{
            c.clearRect(0,0,2*R,2*R)
            c.fillText(ch,R,R+size*.045)
            return [ch.codePointAt(0),...mask(size,Math.round(c.measureText(ch).width))]
        })
    }
    out.icons=Object.entries(icons).map(([key,size])=>{
        const path=new Path2D(paths[key])
        if(!paths[key])throw new Error(key)
        c.clearRect(0,0,R*2,R*2);c.save()
        c.translate(R-size/2,R-size/2);c.scale(size/24,size/24);c.lineWidth=key==='hotWater'?1.7:1.9
        if(key==='play'||key==='stop'||key==='cleanstop')c.fill(path);else c.stroke(path)
        c.restore()
        return [key,...mask(size,0)]
    })
    return out
}"""


def write_arcs(out):
    # Fixed LVGL integer endpoints. Match dl_px/dl_py rounding at each
    # single-precision operation, including the cardinal directions.
    def f(x):
        return struct.unpack('f', struct.pack('f', x))[0]
    print('typedef struct {int16_t x,y,xx,yy;} pl_ray_t;',file=out)
    print('typedef struct {int start,end,count,major;const pl_ray_t *rays;} pl_arc_t;',file=out)
    arcs = [('steam',356,274,7,1), ('heat',184,266,28,4), ('brew',184,258,28,4),
            ('flow',90,180,90,10), ('pressure',90,180,12,1), ('weight',86,4,100,10)]
    for name,start,end,count,major in arcs:
        print('static const pl_ray_t rays_%s[]={'%name,file=out)
        for i in range(count+1):
            a=f(90+start+f((end-start)*i/count))
            rad=f(f(a*f(math.pi))/180)
            def point(radius):
                return int(f(240+f(radius*f(math.sin(rad))))),int(f(240-f(radius*f(math.cos(rad)))))
            print('{%d,%d,%d,%d},'%(*point(229 if i%major else 226),*point(231)),file=out)
        print('};',file=out)
        print('static const pl_arc_t arc_%s={%d,%d,%d,%d,rays_%s};'%(name,start,end,count,major,name),file=out)


def pack_mask(raw):
    """Lossless A4. Four pair tags per byte, followed by the literal pairs."""
    tags = bytearray((len(raw)+3)//4)
    literals = bytearray()
    last = 0
    for i, pair in enumerate(raw):
        if pair == 0:
            continue
        if pair == 255:
            tag = 1
        elif pair == last:
            tag = 2
        else:
            tag = 3
            literals.append(pair)
            last = pair
        tags[i//4] |= tag << (2*(i%4))
    return tags + literals


def generate(ui):
    src=(SIM/'next.js').read_text()
    paths=dict(re.findall(r"(\w+):'([^']+)'",src.split('const symbols={')[1].split('const icons=')[0]))
    paths['confirm']=paths['check']
    for kind in ('flush','steam','drop','repeat','check','stop','next'):
        paths['clean'+kind]=paths[kind]
    for key in ('minus','plus','next'):
        paths['small'+key]=paths[key]
    icons={name:41 if name.startswith('clean') else 21 for name in paths}
    icons.update(smallminus=17,smallplus=17,smallnext=16,cleannext=34,pause=34,repeat=25)
    icons.update(confirm=34,heat=18,steam=18,pressure=18,flow=18,weight=18,scale=22,
                 back=25,cup=25,hotWater=25,settings=24,flush=25,play=34,stop=34,home=34,
                 power=20,lock=14,edit=16,more=18,minus=23,plus=23,next=25,prev=25)
    ascii_set=''.join(chr(i) for i in range(32,127))+'°·—–…★'
    ko=''.join(re.findall('[가-힣]',src+(ROOT/'firmware/lcd/font.py').read_text()+
                          ''.join(f.read_text() for f in (ROOT/'firmware/lcd/caramel').glob('*.inc'))))
    # Include native settings strings and weekday abbreviations as well as simulator labels.
    # Only include string literals, not the extensive source annotations.
    for file in ('ui_naoken.c','ui_naoken_num.inc','ui_naoken_more.inc','ui_naoken_sched.inc','design.inc'):
        body=re.sub(r'/\*.*?\*/|//[^\n]*','',(ui/file).read_text(),flags=re.S)
        ko+=''.join(re.findall('[가-힣]',''.join(re.findall(r'"([^"\n]*)"',body))))
    labels=''.join(sorted(set(ko+ascii_set+'검색등록약동안붓기ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎㅏㅐㅑㅒㅓㅔㅕㅖㅗㅛㅜㅠㅡㅣ')))
    numbers=''.join(sorted(set('0123456789 .:-°g초단꺼짐사용안함최대끔')))
    sizes={i:(i,w,labels) for i,w in [(14,700),(15,700),(16,700),(17,400),(18,700),
                                      (19,700),(21,700),(20,800),(22,800),(25,800),(24,800),(26,800),(29,800)]}
    sizes[88]=(88,900,'MPW')  # WPM startup wordmark only
    sizes[76]=(76,300,numbers)
    sizes[117]=(17,800,labels)
    for i in (27,31,32,33,34,35,37,40,48,49,52,75):
        sizes[i]=(i,900,numbers)
    css=typography.font_css((300,400,700,800,900))
    digest=hashlib.sha256((str((sizes,icons,paths))+css+Path(__file__).read_text()).encode()).hexdigest()
    cache=ROOT/'build'/('lcd-'+digest+'.h')
    if not cache.exists():
        with sync_playwright() as pw:
            with pw.chromium.launch(executable_path=shutil.which('chromium')) as browser:
                page=browser.new_page(offline=True)
                page.set_content('<style>'+css+'</style>')
                data=page.evaluate(RASTER,dict(paths=paths,icons=icons,sizes={str(k):v for k,v in sizes.items()}))
        with cache.with_suffix('.part').open('w') as out:
            write_arcs(out)
            print('typedef struct {uint16_t code; uint8_t adv,w,h; int8_t x,y; const uint8_t *data;} neo_glyph;',file=out)
            for size,items in data.items():
                buf=bytearray()
                entries=[]
                for key,adv,x,y,w,h,b64 in items:
                    offset=len(buf)
                    raw=base64.b64decode(b64)
                    assert w%2==0 and len(raw)==w*h//2
                    if size=='icons':
                        buf.extend(raw)
                        entries.append('static const dl_mask_t ci_%s={%d,%d,%d,%d,neo_bitsicons+%d};'%(key,x,y,w,h,offset))
                    else:
                        assert key<=65535 and 0<=adv<256 and 0<w<256 and 0<h<256
                        assert -128<=x+adv//2<=127 and -128<=y<=127
                        buf.extend(pack_mask(raw))
                        entries.append('{%d,%d,%d,%d,%d,%d,neo_bits%s+%d}'%(key,adv,w,h,x+adv//2,y,size,offset))
                print('static const uint8_t neo_bits%s[]={'%size,file=out)
                for i in range(0,len(buf),48):
                    print(','.join(map(str,buf[i:i+48]))+',',file=out)
                print('};',file=out)
                if size=='icons':
                    print('\n'.join(entries),file=out)
                else:
                    print('static const neo_glyph neo%s[]={'%size,',\n'.join(entries),'};',file=out)
            print('#define NEO_SIZES '+''.join('NF(%d);'%i for i in sizes),file=out)
        cache.with_suffix('.part').replace(cache)
    shutil.copyfile(cache,ui/'glyphs.h')
