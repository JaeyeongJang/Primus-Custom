"""Run after tests/lcd/run.sh. Render the slider concept with only the host simulator."""
import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
HOST = Path(os.environ.get('LCD_OBJECTS', ROOT / 'build/host11')).resolve() / 'test11'
OUT = ROOT / 'firmware/design/previews'


def data(png):
    return 'data:image/png;base64,' + base64.b64encode(png).decode()


def render():
    frames = {}
    with tempfile.TemporaryDirectory() as work:
        subprocess.run([HOST], env=dict(os.environ, PL_STEAM_SLIDER='1'), cwd=work,
                       check=True, timeout=30)
        for on in (0, 1):
            for level in range(1, 8):
                png = subprocess.check_output([
                    'ffmpeg', '-loglevel', 'error', '-threads', '1', '-f', 'rawvideo',
                    '-video_size', '480x480', '-pix_fmt', 'rgb565le', '-i',
                    f'steam-slider-{on}-{level}', '-frames:v', '1', '-f', 'image2pipe',
                    '-vcodec', 'png', '-'], cwd=work)
                frames[f'{on}-{level}'] = data(png)
                if on and level == 5:
                    (OUT / 'steam-slider.png').write_bytes(png)
    assert len(set(frames.values())) == 14
    frames['original'] = data((OUT / 'steam-settings.png').read_bytes())
    template = Path(__file__).with_suffix('.html').read_text()
    (OUT / 'steam-slider.html').write_text(template.replace('/*FRAMES*/', json.dumps(frames)))


if __name__ == '__main__':
    render()
