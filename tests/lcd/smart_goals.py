"""Compare the generated device model with the pinned reference on a PC."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile

root = Path(__file__).resolve().parents[2]
core = root / 'build/diagnostic/naoken_fw/src/core'
with TemporaryDirectory() as tmp, ZipFile(root/'vendor/Naoken_src_20261227_194_9.zip') as archive:
    folder = Path(tmp)
    (folder/'original.c').write_bytes(archive.read('naoken_fw/src/core/mk_smart.c'))
    compiler = ['cc', '-std=c11', '-O2', '-I', core]
    renames = ['-Dmk_smart_'+n+'=ref_'+n for n in ['begin', 'plan_set', 'step']]
    run(compiler+renames+['-c','original.c','-o','reference.o'],cwd=folder,check=True)
    run(compiler+[core/'mk_smart.c',root/'tests/lcd/smart_goals.c','reference.o','-lm','-o','test'],cwd=folder,check=True)
    run([folder/'test'],check=True)
