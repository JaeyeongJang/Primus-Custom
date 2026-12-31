"""Smart shot bench. python tests/lcd/smart_capture.py capture.json (after smart_capture.sh).
The logged stream cannot supply unobserved 20 ms peaks. Absolute plant outputs
are estimates. Both controllers use identical inputs until the hydraulic fork.
"""
import csv
import json
import math
import subprocess
import sys
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares

folder=Path(__file__).resolve().parents[2]/'build/smart32'
record=json.loads(Path(sys.argv[1]).read_text())['record']
drive=record['drive']
diag=record['diagnostics']
assert record['smart'] and record['outcome']['target_s']==30 and record['outcome']['target_g']==36
assert len(drive)==len(diag)==325 and drive[-1][1]=='idle'
assert all(i[0]==j[0]==100*k and i[12:]==[0,1] for k,(i,j) in enumerate(zip(drive[:-1],diag),1))
u,p,w=np.array([[i[4],i[6],j[1]] for i,j in zip(drive,diag)]).T
# Fit the local step response from 17 s, where the puck is already saturated.
# First-order pressure with different rise/fall times, actuator delay and
# a late drift term. Validate using the recorded command, not the driver's output.
def prediction(params):
    gain,offset,rise,fall,drift,delay=params
    y=[p[169]]
    delayed=np.interp(np.arange(170,319)-delay*10,np.arange(len(u)),u)
    for i,cmd in enumerate(delayed,170):
        equilibrium=max(0,gain*cmd+offset-drift*max(0,i/10-24))
        tau=rise if equilibrium>y[-1] else fall
        y.append(y[-1]+(equilibrium-y[-1])*(1-math.exp(-.1/tau)))
    return np.array(y)

fit=least_squares(lambda x:prediction(x)-p[169:319],[.23,-.3,.5,1.4,.1,.2],
                  bounds=([.16,-2,.15,.5,0,.05],[.3,1,.95,2,.3,.55]))
print('plant fit',fit.x.round(4),'pressure MAE on training data',round(np.mean(abs(fit.fun)),3))
# Use the measured steady and late cup rates as anchors. Inlet flow is not
# cup flow: compliant volume absorbs/releases a part as pressure changes.
steady=(w[249]-w[199])/5
late=(w[323]-w[299])/2.4
header=['s','bar','pump_pct','target_ml_s','control_ml_s','g','cap_bar','stage','stop_code']
def run(kind,closed,gain_scale=1.,lag_scale=1.,spike=False):
    gain,offset,rise,fall,drift,delay=fit.x
    gain*=gain_scale
    delay_ticks=round(delay*lag_scale/.02)
    rows=[]; scale_ms=0; k=0
    with subprocess.Popen([folder/kind],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          text=True,cwd=folder) as proc:
        proc.stdin.write('30 36\n')
        for ms in range(20,45001,20):
            t=ms/1000
            if not closed or ms<=17000:
                if ms>drive[-1][0]: break
                if k+1<len(drive) and ms>=drive[k+1][0]: k+=1
                d,b=drive[k],diag[k]
                adc,pressure,_,board,control,filtered,shown=d[5:12]
                age,scale_ms,mass=b[4],max(scale_ms,d[0]-b[2]),b[1]
                if ms==17000:
                    cup=mass
                    recent=[pressure]*8
            else:
                delayed=rows[-delay_ticks][2]
                equilibrium=max(0,gain*delayed+offset-drift*max(0,t-24))
                tau=rise if equilibrium>pressure else fall
                delta=(equilibrium-pressure)*(1-math.exp(-.02/tau))
                pressure+=delta
                # Quantize in the factory sensor units. Estimate unmeasured
                # high-frequency noise from the steady portion of the record.
                adc=round((pressure+3.0246+noise[ms//20])/.008)
                if spike and ms==20500: adc=1505 # one deliberately injected 9.015 bar reading
                recent=recent[1:]+[pressure]
                filtered=sum(recent)/len(recent)
                rate=steady+(late-steady)*min(1,max(0,(t-24)/7))
                rate*=math.sqrt(max(pressure,0)/8.9)
                cup+=rate*.02
                if ms%100==0:
                    mass=round(cup,1)
                    scale_ms=ms
                inlet=max(0,rate+.30*delta/.02)
                control+=.08*(inlet-control)
                shown+=.12*(inlet-shown)
                board=shown/.953
                age=100 if board>.1 else age+20
            proc.stdin.write(f'{ms} {adc} {filtered} {board} {control} {shown} {age} {scale_ms} {mass}\n')
            proc.stdin.flush()
            line=proc.stdout.readline()
            while line and not line.startswith('T '):line=proc.stdout.readline()
            assert line,ms
            cmd,goal,cap,stage,code,comp=map(float,line.split()[1:])
            rows.append([t,pressure,cmd,goal,control,mass,cap,stage,code])
            if code!=1:break
        proc.stdin.close()
        assert proc.wait(timeout=5)==0
    return np.array(rows)

noise=np.random.default_rng(31).normal(0,np.std(p[199:240]),2300)
def summary(data):
    t,bar,cmd,target,q,g,cap,stage,code=data.T
    window=(t>=20)&(t<30)
    return [round(float(x),3) for x in (min(bar[window]),max(bar[window]),min(cmd[window]),
        np.sum(stage[window]==3)*.02,np.mean(abs(target[window]-q[window])),g[1499],t[-1],g[-1],code[-1])]
for name in ['replay','model','spike']:
    closed=name!='replay'
    for kind in ['before','after']:
        a=run(kind,closed,spike=name=='spike')
        assert a[-1,8]==2 and a[-1,2]==0
        if not closed:
            assert int(round(1000*a[-1,0]))==record['outcome']['stop_ms']
        if name=='spike':
            assert a[1024,2]==0 and a[1024,7]==3
        if name=='model' and kind=='after':
            assert summary(a)[2]>0 and summary(a)[0]>8
        if name=='spike' and kind=='after':
            assert summary(a)[0]>summary(base)[0]
        if kind=='before':
            base=a
        print(name,kind,summary(a))
        np.savetxt(folder/f'{name}-{kind}.csv',a,delimiter=',',header=','.join(header),comments='',fmt='%.5f')

# Keep nuisance parameters paired. A sweep measures robustness under chosen
# perturbations of this model, not the probability of a future shot.
with (folder/'sensitivity.csv').open('w',newline='') as file:
    writer=csv.writer(file)
    writer.writerow(['gain_scale','delay_scale','driver','min_bar','max_bar','min_duty_pct',
                     'at_cap_s','target_mae_ml_s','g_at_30','stop_s','stop_g','stop_code'])
    for gain in (.9,.95,1.,1.05,1.1):
        for delay in (.8,1.,1.2):
            for kind in ['before','after']:
                data=run(kind,True,gain,delay)
                assert data[-1,8]==2 and data[-1,2]==0
                writer.writerow([gain,delay,kind,*summary(data)])
                file.flush()
