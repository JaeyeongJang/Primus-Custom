"""Paired host-only response tests. See firmware/response.md for assumptions."""
import csv
import json
import os
from pathlib import Path
import statistics
import subprocess

folder = Path('build/response')
targets = json.loads(Path('tests/lcd/response_targets.json').read_text())
series = {}
columns = ['s', 'target', 'pump_cmd_pct', 'pressure_raw_bar', 'flow_board_ml_s',
           'pressure_display_bar', 'flow_display_ml_s', 'model_g', 'flow_control_ml_s', 'smart_cap_bar', 'pressure_adc', 'flow_count']
metrics = [['mode', 'relative_resistance', 'version', 'seconds', 'unit', 'mean_abs_error',
            'peak_abs_error', 'peak_raw_bar', 'last_model_g']]
steps = [['mode', 'version', 'from', 'to', 'threshold', 'raw_crossing_s', 'display_crossing_s']]


def simulate(mode, version, drag, inputs, prefix):
    proc = subprocess.run([folder/version], env=dict(os.environ, MODE=mode, DRAG=str(drag)),
                          input=' '.join(map(str, inputs)), text=True, capture_output=True, timeout=15)
    if proc.returncode:
        raise RuntimeError((mode, version, drag, proc.stderr[-450:]))
    rows = [list(map(float, row.split(','))) for row in proc.stdout.splitlines() if row and row[0].isdigit()]
    assert len(rows) > 100 and all(len(r) == len(columns) and r[0] == (i+1)/10 for i, r in enumerate(rows))
    assert (mode == 'smart' and 'model stop 2' in proc.stderr) or len(rows) == len(inputs)
    save(f'{prefix}-{mode}-{version}.csv', [columns, *rows])
    return rows


def save(name, data):
    with (folder/name).open('w', newline='') as f:
        csv.writer(f).writerows(data)


for mode, inputs in {'smart': [0]*600, **targets}.items():
    pressure = mode in ('profile', 'pressure')
    col = 5 if pressure else 6
    for drag in ([1.] if mode == 'brew' else [1., .8, 1.2]):
        for ver in ('before', 'after'):
            rows = simulate(mode, ver, drag, inputs, f'r{drag}')
            if drag == 1:
                series.setdefault(mode, {})[ver] = rows
            errors = [abs(row[1]-row[col]) for row in rows]
            metrics.append([mode, drag, ver, rows[-1][0], 'bar' if pressure else 'mL/s',
                            round(statistics.mean(errors), 5), round(max(errors), 3),
                            max(x[3] for x in rows), rows[-1][7]])
            print(*metrics[-1])
    if mode != 'smart':  # Smart calculates its own target.
        a, b = (3, 7) if pressure else (3, 5) if mode == 'brew' else (1.1, 1.55)
        level = round(a + .9*(b-a), 4)
        for ver in ('before', 'after'):
            rows = simulate(mode, ver, 1., [a]*80 + [b]*80, 'step')
            times = [next((round(r[0]-8, 1) for r in rows[80:] if r[k] >= level), 'N/A')
                     for k in (col-2, col)]
            steps.append([mode, ver, a, b, level, *times])
            print('step', *steps[-1])

save('metrics.csv', metrics)
save('steps.csv', steps)
(folder/'samples.json').write_text(json.dumps(series))
