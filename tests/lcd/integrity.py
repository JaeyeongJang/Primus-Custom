"""Verify native control, mainboard protocol, and brewing stop paths against the vendor ZIP."""
import re
import sys
from pathlib import Path
from zipfile import ZipFile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'tools'))
from ota13 import update_core
from firmware import replace
from response import install as response_control
from smart_drive import controller, header
from smart_goals import with_goals, DEVICE
from local_log import local_header, local_source
from primus_web import local_slots
import linear_profile


def records(data):
    text = re.sub(rb'/\*.*?\*/', b'', data, flags=re.S)
    result = re.findall(rb'typedef\s+struct\b.*?}\s*\w+\s*;', text, flags=re.S)
    assert result
    return [decl.split() for decl in result]


build = root/'build/diagnostic'
with ZipFile(root/'vendor/Naoken_src_20261227_194_9.zip') as vendor:
    checked = []
    for name in vendor.namelist():
        if not name.startswith(('naoken_fw/src/core/', 'fw_common/src/link/')):
            continue
        if not name.endswith(('.c', '.h')) or name.endswith('/nk_build.h'):
            continue
        if name.endswith(('/nk_mirrorkey.c', '/nk_logkey.c')):
            assert not (build/name).exists(), 'Removed Internet service key was restored'
            continue
        expected = vendor.read(name)
        if name.endswith(('/ctrl.c', '/ctrl.h')):
            original = expected.decode().replace('\r\n','\n')
            adapt = controller if name.endswith('/ctrl.c') else header
            changed = linear_profile.controller(original, replace) if name.endswith('/ctrl.c') else original
            expected = adapt(changed, replace).encode()
            if name.endswith('/ctrl.c'):
                # Only the step planner may opt in to the new timeline. Keep
                # pressure guards, dosing, thermal cutoffs and brewing untouched.
                start = 'static bool mk_steps_setpoint('
                end = original.index('\n}', original.index(start)) + 2
                assert changed.startswith(original[:original.index(start)])
                assert changed.endswith(original[end:])
                for start, end in [('static bool pump_guard(void)', 'static uint8_t br_drive(float tgt)'),
                                   ('static uint8_t br_drive(float tgt)', 'static void brew_step(float dt)'),
                                   ('static int mk_inlet_watch(', 'static void tank_check(')]:
                    assert changed[changed.index(start):changed.index(end,changed.index(start))].encode() in expected
        if name.endswith(('/ctrl.c','/ctrl.h','/pressure.c','/pressure.h')):
            original = expected.decode().replace('\r\n','\n')
            expected = response_control(Path(name).name,original,replace).encode()
            if name.endswith('/ctrl.c'):
                for start,end in [('static bool pump_guard(void)', 'static float pump_react_k('),
                                  ('static int mk_inlet_watch(', 'static void tank_check('),
                                  ('static void act_step(float dt)', 'static void flow_on_resp(')]:
                    assert original[original.index(start):original.index(end,original.index(start))].encode() in expected
                assert b'if (P > 1.0f) st = fminf(st, -2);' in expected
        if name.endswith('/mk_smart.h'):
            expected=replace(expected.decode().replace('\r\n','\n'), '} mk_smart_t;',
                '    unsigned goal_mask; float stop_comp;\n} mk_smart_t;').encode()
        if name.endswith('/mk_smart.c') and (build/name).read_bytes()!=expected:
            expected = with_goals(expected.decode().replace('\r\n','\n'), DEVICE).encode()
        if Path(name).name in ('profiles.c', 'profiles.h', 'prefs.c', 'prefs.h'):
            source = expected
            expected = local_slots(Path(name).name, source)
            if name.endswith('/profiles.c'):
                # Web service cleanup must not touch the step controller or storage.
                assert source[source.index(b'float profile_duration('):source.index(b'static bool T_on;')] in expected
                assert source[source.index(b'bool mk_prof_used('):] in expected
            if name.endswith('.h'):
                # The persisted record layout is unchanged.
                assert records(expected) == records(source)
            assert not any(symbol in expected for symbol in (b'MK_PROF_TEMP', b'mk_prof_temp_', b'g_br_tmp_prev'))
            if name.endswith(('/profiles.c', '/profiles.h')):
                adapt = linear_profile.storage if name.endswith('/profiles.c') else linear_profile.header
                wire = expected.decode().replace('\r\n', '\n')
                new = adapt(wire, replace)
                # No reordering, version change or extra records. The new tag
                # occupies only existing padding (also static-asserted by C).
                old = new.replace(' char timeline[3];','').replace(' n, linear;',' n;')
                old = old.replace('    bool        linear;','')
                assert records(old.encode()) == records(wire.encode())
                expected = new.encode()
        if name.endswith('/nk_syslog.c'):
            original = expected.decode().replace('\r\n','\n')
            expected = local_source(original, replace).encode()
            stop = original[original.index('void nk_log_stop('):original.index('const nk_log_stat_t *nk_log_stat(')]
            assert stop.rstrip().encode() in expected
            assert b'hal_http_' not in expected and b'nk_log_key' not in expected
        if name.endswith('/nk_syslog.h'):
            expected = local_header(expected.decode()).encode()
        if name.endswith('/nk_update.c'):
            expected = update_core(expected.decode().replace('\r\n','\n'),replace).encode()
        if name.endswith('/prefs.c'):
            expected = expected.replace(b'stepf(p->max_flow, 1, NK_PAD_FMAX, 0.5f)',
                                        b'stepf(p->max_flow, 1, 9.0f, 0.1f)')
        if name.endswith('/profiles.c'):
            expected += b'\n' + (root/'firmware/history.inc').read_bytes()
        assert expected == (build/name).read_bytes(), name
        checked.append(Path(name).name)
    assert 'ctrl.c' in checked and 'profiles.c' in checked and 'proto.c' in checked
    path = 'naoken_fw/src/ui/ui_naoken_more.inc'
    source = vendor.read(path).decode().replace('\r\n', '\n')
    part = source[source.index('#define BW_STOP_HOLD_MS'):source.index('static float bw_left(int i)')]
    generated = (build/path).read_text()
    # Compare every line of hold detection, start, stop and the pour state
    # machine. Exclude only the remote flag and discontinued LCD plot samples.
    tick = source[source.index('static void brewing_tick(void)\n{'):source.index('#include "ui_naoken_brewing.inc"')]
    if 'bw_fq_rec(' not in generated:
        part = replace(part, '    bw_fq_clear();   /* 578 */\n', '')
        part = replace(part, 'bw_fq_end((hal_millis() - bw_t0) / 1000.0f - bw_off); ', '')
        tick = replace(tick, '    bw_fq_rec(el - bw_off, s->act == ACT_BREW);   /* 578: the measured flow line */\n', '')
        assert tick.count('bw_fq_end(el - bw_off); ') == 2
        tick = tick.replace('bw_fq_end(el - bw_off); ', '')
        assert 'bw_fq_' not in generated and 'bw_tl_time_x' not in generated
    assert tick in generated
    assert part[:part.index('static void ev_bw_go(')] in generated
    assert part[part.index('static void bw_stop_now(void)   /*'):] in generated
    assert replace(part, ' bw_remote = false;', '') in generated
    assert 'bw_remote' not in generated
print(f'PASS {len(checked)} core/link files including the history reader, native brewing stop handlers')
