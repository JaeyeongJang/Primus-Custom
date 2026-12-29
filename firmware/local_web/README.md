# Primus Local 기기 서버

이 디렉터리는 다음 펌웨어용 소스입니다. 배포된 0.20에는 포함되지 않습니다. 머신의 평상시 Wi-Fi 연결에서 사용하는 HTTPS 서버만 담당합니다. 수동 업데이트용 AP, 복구 페이지와 서명된 OTA는 별도 경로를 사용합니다.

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
- 서비스 워커는 `/a/`의 화면과 아이콘만 캐시합니다. 오프라인 기록과 수정본은 기기별 IndexedDB에 남습니다. 이전 `tg` 필드가 있는 수정본은 자동 전송하지 않습니다. 사용자가 마지막 단계의 종료 조건과 값을 확인한 뒤 다시 저장합니다.

## 소스 구성

- `tools/firmware.py`의 `prepare()`가 고정된 원본 ZIP을 검증하고 `build/diagnostic`에 생성합니다. 생성 폴더의 수동 편집은 다음 준비 시 덮어씁니다.
- `tools/primus_web.py`는 원본에서 필요한 기기 식별, PIN, 상태와 프로필 직렬화, LCD 입력값 검증 부분을 가져옵니다. `native/*.inc`는 이 단계에서 채워지는 위치 표시입니다.
- `server.c`, `session.inc`, `response.inc`는 접속과 응답을 담당합니다. 한 HTTP 작업자가 요청을 순서대로 처리하므로 기록 조회와 프로필 저장이 같은 8 KiB 작업 공간을 사용합니다. HTTP 작업자를 늘릴 때는 요청별로 분리해야 합니다.
- `fields.inc`, `profile_fields.inc`, `post.inc`, `../commands.inc`는 대시보드가 생성하는 평면 JSON을 검사합니다. 이름은 UTF-8을 16진수로 표현하며, 단계와 주입 행은 숫자 목록입니다. 검사를 마치면 `profiles.inc`와 `../actions.inc`가 기존 LCD의 저장 함수와 저울 API를 사용합니다.
- `tools/pwa.py`에서 만든 6개 파일만 `tools/embed_primus.py`가 gzip으로 압축합니다. `web/site.js`는 PC 체험판이고 `web/pc.js`는 `server.py`로 구형 기기를 연결할 때만 포함됩니다.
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
```

`native_dashboard.py`는 브라우저의 요청을 메모리에서 구동한 펌웨어 C 처리기에 직접 전달합니다. ESP32의 실제 무선 통신과 TLS 지연은 이 검사로 측정할 수 없습니다.
