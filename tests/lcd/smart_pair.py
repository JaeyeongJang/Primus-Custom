"""Replay 0.22 smart JSON pairs on a PC. Identical inputs do not predict a new cup weight."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("shot30", type=Path)
parser.add_argument("shot25", type=Path)
parser.add_argument("--csv", type=Path)
args = parser.parse_args()
core = root/"build/diagnostic/naoken_fw/src/core"
rows = []
with tempfile.TemporaryDirectory() as temp, ZipFile(root/"vendor/Naoken_src_20261227_194_9.zip") as vendor:
    bench = Path(temp)
    (bench/"original.c").write_bytes(vendor.read("naoken_fw/src/core/mk_smart.c"))
    (bench/"run.c").write_text(r"""
#include "mk_smart.h"
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
int main(int argc,char **argv) {
    mk_smart_t s;
    assert(mk_smart_begin(&s,0,0,atoi(argv[1]),36));
    mk_smart_plan_set(&s,0,0,0);
    int ms;
    float w,p,q;
    while(scanf("%d%f%f%f",&ms,&w,&p,&q)==4){
        int state=mk_smart_step(&s,ms,ms,w,p,q);
        printf("%d %.3f %.3f %.3f %d\n",ms,s.flow,s.cap,s.need_rate,state);
        if(state!=1)break;
    }
}
""")
    for binary, model in [('reference',bench/'original.c'),('current',core/'mk_smart.c')]:
        subprocess.run(['cc','-O2','-I',core,'run.c',model,'-lm','-o',binary],cwd=bench,check=True)
    for goal,path in [(30,args.shot30),(25,args.shot25)]:
        record=json.loads(path.read_text())['record']
        drive,points=record['drive'],record['points']
        assert record['smart'] and len(drive)==len(points)+1==record['driveTotal']
        assert drive[-1][1]=='idle' and all(r[1]=='smart' and r[0]==(i+1)*100 and
             r[12:]==[0,1] and abs(r[3]-points[i][5])<=.01 for i,r in enumerate(drive[:-1]))
        data=''.join(f'{r[0]} {p[3]} {r[10]} {r[9]}\n' for r,p in zip(drive,points))
        def replay(name):
            text=subprocess.check_output([bench/name,str(goal)],input=data,text=True)
            return [list(map(float,line.split())) for line in text.splitlines()]
        old,new=replay('reference'),replay('current')
        assert len(old)==len(new)==len(points)
        for a,b,d,p in zip(old,new,drive,points):
            assert a[0]==b[0]==d[0] and a[-1]==b[-1]
            assert 1<=b[2]<=9 and .2<=b[1]<=6
            if a[0]<=(goal-3)*1000: assert a==b
            rows.append([goal,d[0],p[3],d[3],a[1],b[1],a[2],b[2]])
        changed=[int(a[0]) for a,b in zip(old,new) if a[1]!=b[1]]
        if goal==30: assert not changed
        else:
            assert changed and new[231][1]>old[231][1]
            print('23.2 s, replay target mL/s',old[231][1],new[231][1])
        print('PASS',goal,'s,',len(new),'samples. Changed flow interval (ms)',changed[:1],changed[-1:])
if args.csv:
    with args.csv.open('w',encoding='utf-8-sig',newline='') as stream:
        out=csv.writer(stream)
        out.writerow(['goal_s','ms','observed_g','observed_target_ml_s','reference_replay_ml_s',
                      'new_replay_ml_s','reference_replay_cap_bar','new_replay_cap_bar'])
        out.writerows(rows)
