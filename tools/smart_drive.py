"""Install the Smart-only drive in the pinned controller, before the UI overlays."""
from pathlib import Path

DRIVE = Path(__file__).resolve().parents[1] / 'firmware/smart_drive.inc'


def controller(text, replace):
    anchor = 'static void br_drive_end(void);'
    text = replace(text, anchor, 'static void pl_smart_reset(void);\n' + anchor)
    text = replace(text, '    br_drive_end();', '    if (sm_on) pl_smart_reset();\n    else br_drive_end();')
    text = replace(text, '    br_on = true; sm_on = true;', '    pl_smart_reset();\n    br_on = true; sm_on = true;')
    anchor = 'static void brew_step(float dt)\n{'
    text = replace(text, anchor, DRIVE.read_text(encoding='utf8') + '\n' + anchor)
    old, = (line for line in text.splitlines() if '(void)pcap;' in line)
    text = replace(text, old, '''        S.pump_out = sm_on ? pl_smart_drive(S.setpoint, pcap)
                           : br_drive(fminf(S.setpoint, NK_FLOW_FULL));''')
    anchor = '        S.hist_sp[S.hist_n] = S.setpoint;'
    return replace(text, anchor, '        pl_capture_smart(S.hist_n);\n' + anchor)


def header(text, replace):
    anchor = 'bool ctrl_smart_start(float grams, float seconds);'
    return replace(text, anchor, anchor + '''
typedef struct {
    uint8_t pump, cap10, stage, hw, gp, st;
    int16_t scale10;
} pl_smart_sample_t;
const uint8_t *ctrl_scale_samples(void);
pl_smart_sample_t ctrl_smart_sample(unsigned index);''')
