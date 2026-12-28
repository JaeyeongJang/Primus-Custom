"""Build copyable OndoCoffee files from a clean checkout, leaving it untouched."""
from pathlib import Path
import shutil,sys
R=Path(__file__).resolve().parents[1]
base=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
if out==base: raise SystemExit('Choose a separate output directory')
js=out/'page/assets/js'
js.mkdir(parents=True,exist_ok=True)
def edit(path,replacements):
    data=(base/path).read_text(encoding='utf8')
    for a,b in replacements:
        if data.count(a)!=1:raise SystemExit('Different OndoCoffee version at '+a[:55])
        data=data.replace(a,b)
    (out/path).write_text(data,encoding='utf8')
edit('page/assets/js/app.js',[
 ("    openDialog($('#log-dialog'));","    window.primusLog.open(log);\n    openDialog($('#log-dialog'));"),
 ("    if (!$('#log-dialog').open) return;","    if (!$('#log-dialog').open) return;\n    if (!window.primusLog.save(log)) return;"),
 ("  }\n  let pendingDeletion = null;", "    window.primusLog.show(l);\n  }\n  let pendingDeletion = null;")])
edit('page/index.html',[('<script src="assets/js/app.js?v=unify57"></script>',
 '<script src="assets/js/primus-exchange.js?v=1"></script><script src="assets/js/primus-journal.js?v=1"></script><script src="assets/js/app.js?v=unify57-p1"></script>')])
shutil.copyfile(R/'web/exchange.js',js/'primus-exchange.js')
shutil.copyfile(R/'ondo/journal.js',js/'primus-journal.js')
