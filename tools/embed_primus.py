"""PlatformIO pre-build hook. Installed in the prepared tree as tools/embed_web.py."""
import gzip
from pathlib import Path

# tools.primus_web installs the same explicit allowlist as the offline web app.
FILES = {}  # populated by prepare()


def embed(root, files):
    if not files:
        raise ValueError('Run prepare() to supply the Primus asset list')
    lines = ['/* Generated from the Primus PWA. */', '#include "nk_web_assets.h"']
    entries = []
    for index, (url, mime) in enumerate(files.items()):
        name = url.removeprefix('/a/')
        if url != '/a/' + name or name != Path(name).name:
            raise ValueError(url)
        packed = gzip.compress((root / 'web' / name).read_bytes(), 9, mtime=0)
        lines.append(f'static const uint8_t file{index}[] = {{')
        for start in range(0, len(packed), 24):
            lines.append('  ' + ','.join(map(str, packed[start:start+24])) + ',')
        lines.append('};')
        entries.append(f'  {{ "{url}", "{mime}", file{index}, sizeof file{index} }},')
    lines.extend(['const nk_web_asset_t nk_web_assets[] = {', *entries, '  {0}', '};', ''])
    output = root / 'src/web/nk_web_assets.c'
    data = '\n'.join(lines).encode()
    if not output.exists() or output.read_bytes() != data:
        output.write_bytes(data)


if __name__ == '__main__':
    embed(Path(__file__).resolve().parents[1], FILES)
