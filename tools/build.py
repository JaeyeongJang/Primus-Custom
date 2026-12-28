"""Standalone distribution and optional Naoken web asset. No flashing or publishing."""
import base64,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def read(n):return (R/n).read_text(encoding='utf8')
def bundle(device=False):
    css=read('web/style.css')
    if not device:
        fonts=''
        for name,w in [('bRg','300 500'),('cBd','600 900')]:
            data=base64.b64encode((R/'fonts'/(name+'.woff2')).read_bytes()).decode()
            fonts+=f'@font-face{{font-family:Neo;font-weight:{w};src:url(data:font/woff2;base64,{data})}}'
        css=css.replace('/*FONT*/',fonts)
    out=read('web/index.html').replace('/*STYLES*/',css).replace('/*EXCHANGE*/',read('web/exchange.js')).replace('/*SITE*/',read('web/site.js'))
    if not device:out+='\n<!-- '+read('fonts/OFL.txt')+' -->'
    return out
if __name__=='__main__':
    (R/'Primus-Local.html').write_text(bundle(),encoding='utf8')
    if len(sys.argv)>1:
        project=Path(sys.argv[1])
        f=project/'tools/embed_web.py'
        data=f.read_text(encoding='utf8')
        key='o = [\'/* nk_web_assets.c'
        entry="items.append(('/a/primus.html', 'text/html; charset=utf-8', rd('primus.html')))"
        if entry not in data:
            if key not in data:raise ValueError('Unexpected Naoken source')
            f.write_text(data.replace(key,entry+'\n'+key),encoding='utf8')
        (project/'web/primus.html').write_text(bundle(True),encoding='utf8')
        print('Web files updated. No device writes.')
