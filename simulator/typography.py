"""Embed real NanumSquare Neo weights in the offline simulator and its previews."""
from base64 import b64encode
from pathlib import Path

FONT_FILES = {300: 'aLt', 400: 'bRg', 700: 'cBd', 800: 'dEb', 900: 'eHv'}


def font_css(weights=FONT_FILES):
    fonts = Path(__file__).resolve().parent.parent / 'fonts'
    return '\n'.join(
        '@font-face{font-family:NanumSquareNeo;'
        f'font-weight:{weight};font-style:normal;'
        'src:url(data:font/woff2;base64,' +
        b64encode((fonts / (FONT_FILES[weight] + '.woff2')).read_bytes()).decode('ascii') +
        ") format('woff2')}"
        for weight in weights
    )
