"""Version/filename rules shared by packaging, the dashboard and OTA tooling."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = 24
MAX_CODE = 99_999_999
BASE_URL = 'https://raw.githubusercontent.com/JaeyeongJang/Primus-Custom/main/'
LEGACY_LIST = 'ota/kd360x.plm'
CURRENT_LIST = 'ota/kd360x-v2.plm'


def parse_release(value):
    """Parse two decimal components or a legacy minor-only command line."""
    if isinstance(value, int):
        code = value
    elif isinstance(value, str) and re.fullmatch(r'(?:(0|[1-9][0-9]{0,3})\.)?(0|[1-9][0-9]{0,3})', value):
        major, _, minor = value.rpartition('.')
        code = int(major or '0') * 10_000 + int(minor)
    else:
        raise ValueError('expected a decimal version such as 0.24 or 1.0')
    if not 13 <= code <= MAX_CODE:
        raise ValueError('unsupported KD360X release')
    return code


def release_name(code):
    return '%d.%d' % divmod(parse_release(code), 10_000)


def artifact_name(code):
    return f'Primus-Local-v{release_name(code)}-KD360X-test.bin'


def channel_name(code):
    return CURRENT_LIST if parse_release(code) >= BRIDGE else LEGACY_LIST


def source_release(path=ROOT/'firmware/ota/channel.h'):
    header = path.read_text(encoding='utf8')
    def number(key):
        value, = re.findall(rf'^#define PL_{key} ([0-9]+)$', header, re.M)
        return value
    return parse_release(number('MAJOR')+'.'+number('MINOR'))


RELEASE = source_release()
VERSION = release_name(RELEASE)
OUTPUT = ROOT/'build'/('release'+VERSION.removeprefix('0.'))
