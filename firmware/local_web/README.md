# Primus Local 기기 서버

0.21부터 사용하는 로컬 웹 서버입니다. 머신의 평상시 Wi-Fi 연결에서 사용하는 HTTPS 서버만 담당합니다. 수동 업데이트용 AP, 복구 페이지와 서명된 OTA는 별도 경로를 사용합니다.

## 화면과 인증

| 요청 | 동작 |
| --- | --- |
| `GET /`, `GET /a/` | 인증 전에는 `/a/check.html`, 인증 후에는 `/a/primus.html`로 이동합니다. |
| `GET /session` | 미인증 시 빈 JSON 객체를 반환합니다. 인증 시 기기 식별자, 펌웨어 버전과 CSRF 토큰을 반환합니다. |
| `GET /pin`, `GET /logout` | LCD의 PIN을 확인하거나 현재 접속을 종료합니다. |
| `GET /live`, `/shot`, `/info`, `/history`, `/prof`, `/brew` | 로그인한 브라우저에 상태, 그래프, 기록과 프로필을 제공합니다. |
| `POST /ctl` | LCD에서 허용한 경우에만 프로필 저장·선택, 저울 영점과 수신 시험을 처리합니다. |

- 쿠키의 기존 이름과 PIN 저장 형식을 유지합니다. `nkw`는 사용자가 선택한 로그인 유지용이고, `nkm`은 IP에 연결된 임시 세션입니다. 브라우저에 저장되는 기간은 로그인 유지 선택에만 적용됩니다. 접속은 최대 3개이며 10분 동안 요청이 없으면 세션이 만료됩니다.
- 이전 `nk_mpair`에서 웹 연결 여부만 복원합니다. 저장된 계정과 제어 권한은 사용하지 않습니다. PIN을 바꾸면 모든 세션을 닫습니다. 예전 기기에 남아 있는 계정 파일을 자동 삭제하지 않습니다.
- `routing.inc`는 캐시에 남은 0.20의 세션 조회만 텍스트 응답으로 연결합니다. 구형 HTML, 모바일·태블릿 CSS, 계정 등록과 인터넷 명령 처리기는 포함하지 않습니다. 활성 페이지 두 개가 모두 `/session`을 사용합니다.
- 서비스 워커는 `/a/`의 화면, 매니페스트, 아이콘과 UI 글꼴만 캐시합니다. 오프라인 기록과 수정본은 기기별 IndexedDB에 남습니다. 이전 `tg` 필드가 있는 수정본은 자동 전송하지 않습니다. 사용자가 마지막 단계의 종료 조건과 값을 확인한 뒤 다시 저장합니다.

## 추출 시점과 저울

- `GET /live`에 `pi_n`, `tare_start`, `zero_wait`를 추가했습니다. 상태와 같은 LCD 잠금 안에서 읽습니다. 온도용 별도 요청은 없습니다. 기존 저울 실측값 `sw`와 온도 `t_hw`, `t_gp`, `t_st`를 사용합니다.
- `pi_n`은 적심과 불림 중 기록한 10 Hz 측정점 수입니다. `0 < pi_n < hist_n`일 때 `pi_n / 10`초를 본 추출의 첫 시점으로 표시합니다. 머신 저장본은 `MK_SPK_PI`가 끝나는 첫 측정점을 씁니다. 이전 응답에 `pi_n`이 없으면 적심 또는 불림 다음에 본 추출을 관측했을 때만 추정값으로 구분합니다.
- `zero_wait`는 `ctrl_auto_zero_wait()`를 그대로 전달합니다. 영점 조정이 끝나면 머신이 기록 버퍼와 추출 시계를 초기화하므로 그 전 데이터는 그래프나 별도 추출로 저장하지 않습니다. 제어기는 기존의 안정화 확인, 필요한 경우 재시도, 시간 초과와 저울 연결 끊김 처리를 유지합니다.
- `POST /ctl`에서 `pl=12`, `cmd=atare`, `v=0` 또는 `v=1`로 LCD의 `tare_start` 설정을 저장합니다. 기존 PIN 세션, 원격 조작 권한, 출처, CSRF와 LCD 대기 조건을 적용합니다. 저울 영점 명령과 추출 명령을 보내지 않습니다. 웹에서 설정 후 `/info`로 읽어 확인합니다. 수동 영점은 종전대로 `cmd=tare`이며 추출 중에는 둘 다 차단합니다.
- 내보낸 JSON의 `columns`는 `record.points`, `temperatureColumns`는 `record.temps`의 순서입니다. 온도는 경과 초, 보일러, 그룹헤드, 스팀 순서입니다. `record.piEnd`는 초 또는 `null`이고 추정값은 `piApprox`로 표시합니다. 실시간 그래프는 이 브라우저에만 보존되고 머신의 저장 형식은 바뀌지 않습니다.

## 스마트 추출 진단

스마트 추출은 기존 에스프레소 유량 제어기를 사용합니다. 스마트 모델이 계산한 압력 상한에 도달하면 펌프 명령을 0으로 내리고, 상한보다 0.1 bar 이상 낮아지면 다시 제어합니다. 2 bar 미만에서 펌프 명령이 5% 이상이고 제어용 유량과 표시 유량이 모두 0.15 mL/s 미만이면 명령 증가를 보류합니다. 급수 펄스 감시와 저울 보호 정지는 계속 동작합니다.

웹의 `/live` 응답 중 `pts`와 `/shot`은 스마트 측정점이 있는 구간에만 `smart` 배열을 포함합니다. 각 원소는 펌프 명령(%), 압력 상한(0.1 bar 단위), 단계 번호 순입니다. 브라우저에서 저장한 스마트 추출 JSON은 기존 열 뒤에 다음 세 열을 추가합니다.

| 열 | 의미 |
| --- | --- |
| `pump_cmd_pct` | 제어기가 메인보드에 요청하는 출력(%)입니다. 펌프 실측값은 별도로 수집하지 않습니다. |
| `pressure_cap_bar` | 제어기에 적용된 압력 상한(bar)입니다. |
| `smart_stage` | 1은 `before_drop`, 2는 `after_drop`, 3은 `pressure_limit`, 4는 `low_flow_hold`입니다. |

기존 머신 저장 기록의 형식은 유지합니다. 진단 정보는 브라우저가 실시간 버퍼에서 읽은 데이터에만 있습니다. PC 테스트는 `tests/lcd/caramel.sh`로 준비한 호스트 객체를 사용합니다.

```sh
python tests/lcd/smart_replay.py /path/to/primus-1798525912701.json --csv replay.csv
```

18.1초 기록을 100 ms 간격으로 재생합니다. 비교용 두 열 `old_cmd_pct`, `new_cmd_pct`는 기록된 목표 유량을 고정하고 계산합니다. `recomputed_*` 열은 30초·36 g의 목표 유량부터 다시 계산합니다. 원 유량은 표시 유량으로 대체하고 BLE는 매 표본마다 갱신한다고 가정합니다. 원본에 없는 급수 펄스는 추정하지 않습니다. 펄스가 끊겼을 때의 보호 정지는 별도로 검사합니다. 파일 끝에서 테스트가 정지 명령을 호출합니다.

## 보관함 전송

0.22부터 `GET /info`의 `recipe_api: 1`을 확인한 경우에만 보관함 전송을 켭니다. `collection.js`가 이름과 설정을 기기의 IndexedDB에 저장합니다. 보관함은 기존 머신 수정본 동기화 큐를 사용하지 않습니다. 새 브라우저에서는 머신에 먼저 로그인해야 합니다.

| `POST /ctl` 명령 | 처리 |
| --- | --- |
| `pl=9, padd` | 사용자가 확인한 위치가 아직 첫 빈자리이고 이름과 전체 설정이 유효하면 에스프레소 프로필을 만들고 선택합니다. |
| `pl=9, psend` | 사용자 프로필의 기존 `rev`와 일치할 때 전체 설정을 저장하고 선택합니다. 기본 프로필은 보호합니다. |
| `pl=9, bsend` | `rev`가 일치하는 0~2번 프리셋의 주입 설정과 온도를 저장하고 선택합니다. |
| `pl=12, pick / preset` | 같은 값은 다시 쓰지 않고 선택합니다. `rev`를 제공하면 LCD 잠금 안에서 비교한 뒤 선택합니다. |
| `pl=9, pset / bset` | 기존 머신 프로필 수정용입니다. 이전 대기열과 호환되도록 `rev`가 없는 요청도 처리합니다. |

- `rev`는 동시 편집 감지를 위한 변경 표식입니다. 로그인, CSRF, Origin, 조작 허용 설정, LCD 화면, 터치, 패들, 동작 상태의 검사는 별도로 유지합니다.
- 교체할 때 웹은 원본을 다시 읽고 백업을 완료한 뒤 요청합니다. 설정 전송에는 LCD의 범위와 간격 검사를 적용하며, 값이 보정되는 경우 저장 전에 거절합니다. 전송 후 설정과 현재 선택을 다시 읽습니다. 응답이 끊겨도 전송 명령을 자동 재시도하지 않습니다.
- 브라우저의 인증 API 요청은 한 번에 하나씩 처리하고 추출 중에는 기록과 다른 프로필의 선행 조회를 중지합니다. 머신 기록 목록이 메모리에 있을 때만 `/info`의 `slots`로 비어 있거나 이미 받은 기록을 건너뜁니다. 목록이 없으면 유휴 상태에서 기존 방식으로 읽습니다.
- 대시보드와 연결 확인 화면이 OndoCoffee의 색, 간격과 나눔스퀘어 네오를 공유합니다. `python tools/dashboard_assets.py`로 저장소 글꼴에서 UI용 WOFF2와 PNG 아이콘을 다시 생성할 수 있습니다. 개발 의존성과 Chromium이 필요합니다. 글꼴 사용 조건은 [OFL](../../fonts/OFL.txt)을 확인하세요. 외부 폰트나 사이트 연결은 사용하지 않습니다.
- `demo/dashboard.js`는 `tools/web_preview.py`에서만 사용합니다. 가상 머신은 전용 저장소와 메모리 응답만 사용하고, 미리보기의 보안 정책도 네트워크 연결을 차단합니다.

## 소스 구성

- `tools/firmware.py`의 `prepare()`가 고정된 원본 ZIP을 검증하고 `build/diagnostic`에 생성합니다. 생성 폴더의 수동 편집은 다음 준비 시 덮어씁니다.
- `tools/primus_web.py`는 원본에서 필요한 기기 식별, PIN, 상태와 프로필 직렬화, LCD 입력값 검증 부분을 가져옵니다. `native/*.inc`는 이 단계에서 채워지는 위치 표시입니다.
- `server.c`, `session.inc`, `response.inc`는 접속과 응답을 담당합니다. 한 HTTP 작업자가 요청을 순서대로 처리하므로 기록 조회와 프로필 저장이 같은 8 KiB 작업 공간을 사용합니다. HTTP 작업자를 늘릴 때는 요청별로 분리해야 합니다.
- `fields.inc`, `profile_fields.inc`, `post.inc`, `../commands.inc`는 대시보드가 생성하는 평면 JSON을 검사합니다. 이름은 UTF-8을 16진수로 표현하며, 단계와 주입 행은 숫자 목록입니다. 검사를 마치면 `profiles.inc`와 `../actions.inc`가 기존 LCD의 저장 함수와 저울 API를 사용합니다.
- `tools/pwa.py`에서 만든 8개 파일만 `tools/embed_primus.py`가 gzip으로 압축합니다. `web/site.js`는 PC 체험판이고 `web/pc.js`는 `server.py`로 구형 기기를 연결할 때만 포함됩니다.
- `local_slots()`는 인터넷 즉시 추출에 사용했던 메모리 전용 프로필과 프리셋만 제외합니다. 기존 파일 구조와 유효한 슬롯 번호는 유지합니다. `tests/lcd/integrity.py`가 원본과 대조합니다.
- `tools/lcd_cleanup.py`에서 이미 교체한 화면과 그리기 코드를 제거합니다. `../lcd/caramel/brew_state.inc`는 표시 중인 프리셋을 비교해 변경된 정보만 갱신합니다. PC 비교용 LCD에서는 자체 타임라인을 계속 사용합니다.
- `tools/local_log.py`와 `../local_log.inc`는 기존 진단 기록 형식과 오류 분류를 유지합니다. 외부 전송 기능은 제거했습니다. 기록은 머신의 메모리에만 남으며 끄거나 재시작하면 지워집니다.

## 검증

저장소 루트에서 실행합니다. LVGL 9.6.0, GCC, FFmpeg와 Playwright의 브라우저가 필요합니다. 호스트용 실행 파일과 화면 캡처만 생성합니다.

```sh
bash tests/lcd/caramel.sh
python tests/local_web.py
python tests/commands.py
python tests/snapshots.py
python tests/lcd/integrity.py
python tests/native_dashboard.py chromium webkit
python tests/https_source.py
python tests/firmware.py --source
python tests/bookmark.py webkit chromium
python tests/offline.py
python tests/latency.py
python tests/dashboard_flow.py
python tests/dashboard_preview.py chromium webkit
```

`native_dashboard.py`는 브라우저의 요청을 메모리에서 구동한 펌웨어 C 처리기에 직접 전달합니다. ESP32의 실제 무선 통신과 TLS 지연은 이 검사로 측정할 수 없습니다.

[추출 응답 조정, 진단 JSON 열과 PC 비교 방법](../response.md)
