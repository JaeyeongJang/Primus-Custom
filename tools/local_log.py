"""Keep the native diagnostic record format and remove Internet uploads."""
from pathlib import Path

from primus_web import splice, without_lines

LOCAL = Path(__file__).resolve().parents[1] / 'firmware/local_log.inc'


def local_source(source, replace):
    includes = source[source.index('#include "nk_syslog.h"'):source.index('extern const uint8_t nk_log_key')]
    includes = without_lines(includes, '#include "nk_sig.h"', 'bool ui_naoken_net_busy(', 'bool ui_naoken_upd_open(')
    records = source[source.index('static void drop_half('):source.index('const nk_log_stat_t *nk_log_stat(')]
    records = without_lines(records, 'sent = sent > cut', 'if (inflight) req_end', 'if (err) urgent = armed')
    records = replace(records, 'len = 0; sent = 0; return;', 'len = 0; ST.lines = 0; return;')
    records = replace(records, '    char t[240], j[300];', '    if (!log_on || !B) return;\n    char t[240], j[300];')
    records = replace(records, '    memcpy(B + len, l, (size_t)n);',
                      '    if (len + (size_t)n > cap) return;\n    memcpy(B + len, l, (size_t)n);')
    watch = source[source.index('/* ---- watching changes ---- */'):source.index('/* ---- upload ---- */')]
    watch = without_lines(watch, 'if (strcmp(P0.wifi_ssid,')
    s = includes + LOCAL.read_text(encoding='utf8')
    s = replace(s, '#include "native/log_records.inc"', records.rstrip())
    return replace(s, '#include "native/log_watch.inc"', watch.rstrip())


def local_header(source):
    header = source[source.index('#ifndef NK_SYSLOG_H'):]
    header = without_lines(header, '#define NK_LOG_URL', '#define NK_LOG_EVERY', '#define NK_LOG_CHUNK')
    # Keep the status structure for the simulator. Network counters remain zero.
    return '/* RAM-only local diagnostics. */\n' + ''.join(
        line.split('/*')[0].rstrip() + '\n' for line in header.splitlines()
        if line.strip() and not line.lstrip().startswith('/*'))


def apply(fw, replace, write):
    core = fw / 'src/core'
    path = core / 'nk_syslog.c'
    write(path, local_source(path.read_text(), replace))
    path = core / 'nk_syslog.h'
    write(path, local_header(path.read_text()))
    app = fw / 'src/app'
    # Keep the optional local heap tracer. Its old mode 1 only exercised the
    # retired remote polling, firmware-list and log-upload servers.
    path = app / 'nk_memdiag.c'
    code = path.read_text()
    trace = code[code.index('#include "hal/hal.h"'):code.index('#elif NK_MEMDIAG')]
    trace = without_lines(trace, 'bool nk_memdiag_on(')
    write(path, '#include "app/nk_memdiag_cfg.h"\n#if NK_MEMDIAG == 2\n' + trace + '#endif\n')
    path = app / 'nk_memdiag_cfg.h'
    text = path.read_text()
    write(path, '/* 2 enables local allocation tracing in test builds. */\n' + text[text.index('#ifndef NK_MEMDIAG'):])
    path = app / 'nk_app.c'
    code = replace(path.read_text(), '#if NK_MEMDIAG\n', '#if NK_MEMDIAG == 2\n')
    code = replace(code, 'tm[7]', 'tm[6]')
    code = without_lines(code, '    tm[5] = hal_millis();')
    code = replace(code, 'mirror %u, rc %u, lvgl', 'mirror %u, lvgl')
    code = replace(code, '(unsigned)(tm[5] - tm[4]), (unsigned)(tm[6] - tm[5]),', '(unsigned)(tm[6] - tm[4]),')
    i = code.index('    lv_timer_handler();')
    write(path, code[:i] + code[i:].replace('tm[6]', 'tm[5]'))

    path = fw / 'src/ui/ui_naoken.c'
    code = splice(path.read_text(), 'static const char *log_text(void)', 'static void dlog_agree(void)', '''static const char *log_text(void)
{
    const nk_log_stat_t *log = nk_log_stat();
    static char b[32];
    snprintf(b, sizeof b, "%u / %u KB", (unsigned)(log->bytes / 1024), (unsigned)(log->cap / 1024));
    return b;
}
static bool pv_going;
''')
    code = splice(code, '    ask("진단 로그 보내기 동의"', ', LV_SYMBOL_OK, dlog_agree);',
                  r'    ask("진단 로그 켜기", "동작과 오류를 머신에만 기록합니다.\n외부 전송은 없습니다.\n끄거나 재시작하면 지워집니다.\n기록을 시작할까요?"')
    write(path, code)
    translations(fw / "src/ui", write)


def translations(ui, write):
    """Drop text specific to account pairing, Internet commands and upload consent."""
    table = ui / 'nk_lang_en.inc'
    retired = (
        '계정', '인터넷 원격', '원격 추출', '원격 · ', '휴대폰 등록', '휴대폰을 등록하세요',
        '웹 미러링', '진단 로그 보내기 동의', 'Naoken 서버', '원격 조작 허용 ·', '임시 프로필', '"임시", "Temp"',
        '새 PIN을 정합니다.', '휴대폰 카메라로 QR 코드를 찍어 로그인', '남은 시간 %d:%02d · 보는 중',
        '같은 Wi-Fi의 휴대폰 카메라로', 'paired accounts (§111', 'web remote control (§118',
    )
    rows = [line for line in table.read_text().splitlines() if not any(s in line for s in retired)]
    rows.extend([
        '    { "진단 로그 켜기", "Enable local log" },',
        r'    { "동작과 오류를 머신에만 기록합니다.\n외부 전송은 없습니다.\n끄거나 재시작하면 지워집니다.\n기록을 시작할까요?", "Keep events and errors on the machine?\nNothing is uploaded.\nTurning logging off or restarting clears the log." },',
        r'    { "모든 브라우저에서 로그아웃됩니다.\n다시 연결하려면 새 PIN이 필요합니다.\n새 PIN을 만들까요?", "Sign out all browsers and create a new PIN?" },',
        r'    { "웹에서 예열·추출·스팀·출수와\n프로필·저울 조작을 허용할까요?\n뜨거운 물과 증기에 주의하세요.", "Allow heating, shots, steam, water, profiles\nand scale controls on the web?\nBeware of hot water and steam." },',
        '    { "웹 QR", "Web QR" },',
        '    { "인증서", "Certificate" },',
    ])
    write(table, '\n'.join(rows) + '\n')
