from pathlib import Path
from base64 import b64encode
from typography import font_css
def inline(path):return b64encode(Path(path).read_bytes()).decode()
root=Path('simulator')
page=(root/'page.html').read_text()
for token,value in {'ENGINE':(root/'engine.js').read_text(),'NEXT':(root/'next.js').read_text(),'APP':(root/'app.js').read_text(),'WASM':inline('build/simulator.wasm'),'FONTS':font_css(),'LICENSE':Path('fonts/OFL.txt').read_text()+'\n'+Path('build/diagnostic/naoken_fw/.pio/libdeps/naoken/lvgl/LICENCE.txt').read_text()}.items():
 page=page.replace('__'+token+'__',value)
Path('Primus-Simulator.html').write_text(page)
