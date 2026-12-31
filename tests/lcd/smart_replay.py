"""PC regression for the 18.1 s, 30 s / 36 g espresso capture. No ESP build."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'tools'))
from primus_version import VERSION
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('capture', type=Path)
parser.add_argument('--csv', type=Path)
args = parser.parse_args()
capture = json.loads(args.capture.read_text(encoding='utf8'))
assert capture['columns'][:6] == ['s','bar','ml_s','g','target_bar','target_ml_s']
points = capture['record']['points']
assert len(points) == 182 and all(p[0] == i/10 for i,p in enumerate(points))
assert points[-1][:6] == [18.1,1.4,0,2.9,None,6]
data = ''.join(f'{t} {p} {q} {w} {f}\n' for t,p,q,w,_,f,*rest in points)

folder = Path(os.getenv('LCD_OBJECTS',root/'build/host23')).resolve()
subprocess.run(['bash','-euc','''P=$PWD; D=$1; unit=smart_replay; define=PL_SMART_REPLAY
. tests/lcd/controller_host.sh''','replay',folder], cwd=root, check=True)


def run(**flags):
    env = {k:v for k,v in os.environ.items() if k not in ('PL_WEB','GUARD','FIXED')}
    test = subprocess.run([folder/'smart_replay'], cwd=folder, env=dict(env,**flags),
                          input=data, text=True, capture_output=True, timeout=15)
    if test.returncode:
        raise RuntimeError(test.stderr)
    return test.stdout.splitlines()


for issue in range(7):
    lines=run(SCALE_CASE=str(issue),PL_WEB="1")
    drive=json.loads(next(s[5:] for s in lines if s.startswith('TAIL ')))['drive']
    assert drive['scale_diag'][0]==issue and drive['scale_diag'][2]==17
    assert drive['finish'][5]==(4 if issue else 2)
    if not issue:
        assert drive['scale_diag'][5:]==[1,13] and drive['finish'][6]==382
print("PASS BLE clock skew, timer wrap, single missed read, persistent loss, reconnect, tare, stale, invalid and offset")
for kind in (0,2,3,4,5,6):
    if kind != 2:
        run(RUNOFF=str(kind))
        continue
    lines = run(RUNOFF='2', PL_WEB='1')
    response=json.loads(next(line[7:] for line in lines if line.startswith('DETAIL ')))
    assert response['steam_elapsed_s']==-1
    assert response['wand']['ok'] and response['wand']['total']==0
    full, late = [json.loads(next(line[len(tag):] for line in lines if line.startswith(tag)))['drive']
                  for tag in ('DETAIL ', 'LATE ')]
    assert len(full['detail']) == len(full['rows']) == 48 and full['detail'][0][0:3] == [345,0,750]
    assert full['scale_diag']==late['scale_diag']==[0,0,0,0,0,0,0]
    assert late['rows'] == [] and 'detail' not in late
    assert full['local']==late['local']==VERSION and not full.get('smart')
    assert full['finish'] == late['finish'] and late['finish'][3:] == [345,150,2,360]
    assert len(late['tail']) == 39 and late['tail'][-1] == [3900,360]
print('PASS scale off, stable, unstable, disconnect, cup moved and interrupted on all four espresso modes')
for case in ('trace','flow_age','cap','fill','recovery','stale','loss','over','invalid','inlet','paddle'):
    run(GUARD=case)
    print('PASS', case)


def rows(lines):
    out = [list(map(float,s.split()[1:])) for s in lines if s.startswith('ROW ')]
    assert len(out) == len(points)
    for i,(t,target,cap,old,new,stage) in enumerate(out):
        assert t == points[i][0] and 1 <= cap <= 9 and 0 < target <= 6
        assert 0 <= new <= 100 and stage in (1,2,3,4)
        if i >= 127:
            assert new <= out[i-1][4] and stage == 4
    return out


fixed = rows(run(FIXED='1'))
full = run(PL_WEB='1')
model = rows(full)
assert fixed[107][3] == 1 and fixed[107][4] > fixed[90][4]
assert model[107][4] > model[90][4] and model[107][5] == 1 and model[115][5] == 2
assert max(abs(m[1]-p[5]) for m,p in zip(model[:141],points)) < 0.11
assert all(a[1] == b[5] for a,b in zip(fixed, points))
shot, = [json.loads(s[5:]) for s in full if s.startswith('SHOT ')]
live, = [json.loads(s[5:]) for s in full if s.startswith('TAIL ')]
diag=live['drive']
assert len(diag['detail'])==len(diag['rows']) and diag['finish'][:2]==[30,360]
assert not diag['running'] and diag['ok'] and diag['from']==0 and diag['total']==len(points)+1 and len(diag['rows'])==48
assert all(row[1]==1 and row[4]==model[i][4] and row[11]==round(points[i][2]*1000)
           for i,row in enumerate(diag['rows']))
assert live['pts']['from'] == 150 and live['pts']['smart'] == shot['smart'][150:]
assert len(shot['smart']) == len(points)
assert live['pts']['sensors'] == shot['sensors'][150:]
assert len(shot['sensors']) == len(points)
assert all(row[3] == round(points[i][3]*10) for i,row in enumerate(shot['sensors']))
for i,(pump,cap10,stage) in enumerate(shot['smart']):
    assert pump == model[i][4] and stage == model[i][5] and abs(cap10/10-model[i][2]) <= .051
assert live['stop_reason'] == capture['record']['end'] == '화면 정지'
print('PASS 182 samples, fixed vs recalculated targets, /shot and /live tail')
if args.csv:
    with args.csv.open('w',newline='',encoding='utf-8-sig') as stream:
        writer = csv.writer(stream)
        writer.writerow(['s','recorded_bar','recorded_ml_s','recorded_g','recorded_target_ml_s',
                         'sim_cap_bar','old_cmd_pct','new_cmd_pct','recomputed_target_ml_s',
                         'recomputed_cmd_pct','recomputed_stage'])
        for point,a,b in zip(points,fixed,model):
            writer.writerow([*point[:4],point[5],b[2],int(a[3]),int(a[4]),b[1],int(b[4]),int(b[5])])
