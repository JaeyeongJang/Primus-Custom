"""Assemble the standalone PC demo. The machine web app lives in tools/pwa.py."""
import argparse
import base64
from pathlib import Path

R = Path(__file__).resolve().parents[1]


def read(name):
    return (R / name).read_text(encoding='utf8')


def bundle(*, pc=False):
    fonts = []
    for name, weight in [('bRg', '300 500'), ('cBd', '600 900')]:
        data = base64.b64encode((R / 'fonts' / (name + '.woff2')).read_bytes()).decode()
        fonts.append(f'@font-face{{font-family:Neo;font-weight:{weight};src:url(data:font/woff2;base64,{data})}}')
    css = read('web/style.css').replace('/*FONT*/', ''.join(fonts))
    page = read('web/index.html').replace('/*STYLES*/', css)
    scripts = read('web/site.js')
    if pc:
        scripts += '\n' + read('web/pc.js')
    page = page.replace('/*EXCHANGE*/', read('web/exchange.js')).replace('/*SITE*/', scripts)
    return page + '\n<!-- ' + read('fonts/OFL.txt') + ' -->'


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    (R / 'Primus-Local.html').write_text(bundle(), encoding='utf8')
