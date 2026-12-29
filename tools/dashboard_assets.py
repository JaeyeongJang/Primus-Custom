"""Regenerate the typographic app icon and UI-only NanumSquareNeo subsets.

Run from the root with requirements-dev and Chromium. Firmware preparation uses
the committed files and does not start a browser or require these build tools.
"""
from pathlib import Path
import io
import re
import shutil

from fontTools import subset
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'firmware/dashboard'
FONTS = ROOT / 'fonts'


def word(text, weight, spacing, y, width=350):
    font = TTFont(FONTS / (weight + '.woff2'))
    glyphs = font.getGlyphSet()
    pen, bounds = SVGPathPen(glyphs), BoundsPen(glyphs)
    x = 0
    for ch in text:
        g = glyphs[font.getBestCmap()[ord(ch)]]
        for dest in (pen, bounds):
            g.draw(TransformPen(dest, (1, 0, 0, 1, x, 0)))
        x += g.width + spacing
    l, b, r, t = bounds.bounds
    scale = width / (r-l)
    tx = 256 - (r+l)*scale/2
    ty = y + (t+b)*scale/2
    return (f'<path fill="#fff" transform="translate({tx:.3f} {ty:.3f}) '
            f'scale({scale:.6f} {-scale:.6f})" d="{pen.getCommands()}"/>')


def icons(sizes=(152, 167, 180, 192, 512)):
    from playwright.sync_api import sync_playwright
    mark = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
            '<path fill="#242420" d="M0 0h512v512H0z"/>'
            + word('WPM', 'eHv', -22, 211, 344)
            + word('PRIMUS', 'dEb', 155, 337, 338) + '</svg>')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        page = browser.new_page()
        for size in sizes:
            filename=(f'apple-touch-icon-{size}x{size}.png' if size in (152,167)
                      else 'apple-touch-icon.png' if size==180 else f'icon-{size}.png')
            page.set_viewport_size(dict(width=size, height=size))
            page.set_content('<style>body{margin:0}svg{display:block}</style>'+mark)
            page.screenshot(path=str(D / filename))
        browser.close()


def fonts():
    # Include every interface string. User profile names not in this set
    # fall back to the local Korean system font, without contacting a CDN.
    files = [D/'index.html', D.parent/'check.html', *D.glob('*.js'), *D.glob('*.css')]
    chars = set(map(chr, range(32, 127))) | set('가나다라마바사아자차카타파하한글원두에티오피아내추럴콜롬비아케냐과테말라브라질디카페인라떼블렌드클래식롱샷오늘의기본여름봄커피')
    for path in files:
        chars.update(path.read_text(encoding='utf-8'))
    # Statuses and lock reasons are supplied by the controller, not by JS.
    for path in [D.parent/'commands.inc', D.parent/'monitor.inc', *(D.parent/'local_web').glob('*.inc')]:
        for literal in re.findall(r'"([^"\n]*[가-힣][^"\n]*)"', path.read_text(encoding='utf-8')):
            chars.update(literal)
    for name, source in [('regular', 'bRg'), ('bold', 'cBd')]:
        font = TTFont(FONTS / f'{source}.woff2', recalcTimestamp=False)
        sub = subset.Subsetter()
        sub.populate(text=''.join(sorted(chars)))
        sub.subset(font)
        out = io.BytesIO()
        font.save(out)
        (D / f'{name}.woff2').write_bytes(out.getvalue())


if __name__ == '__main__':
    icons()
    fonts()
