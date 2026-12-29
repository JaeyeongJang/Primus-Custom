# Primus Local 0.23 · KD360X

[수동 설치 BIN](Primus-Local-v0.23-KD360X-test.bin) · [SHA-256](Primus-Local-v0.23-KD360X-test.bin.sha256) · [이미지 검사](image-info.txt) · [개발 소스](https://github.com/JaeyeongJang/Primus-Custom/tree/release/v0.23) · [웹 및 PWA](https://github.com/JaeyeongJang/Primus-Custom/blob/release/v0.23/pwa/README.md)

빌드 **20261229_16_7_T** · 3,642,944바이트 · ESP32-S3 N16R8 LCD 앱 · LCD 승인형 OTA 및 수동 설치 시험판

**실물 KD360X에서 설치와 작동을 검증하기 전인 시험판입니다.** 등록한 브라우저에서 예열, 추출, 뜨거운 물과 스팀을 실제로 작동시킬 수 있습니다. 머신 옆에서 포터필터, 컵, 스팀 완드와 주변을 확인하고 사용하세요. 웹이 응답하지 않으면 머신에서 직접 정지하세요.

## 머신에서 업데이트하기

1. Primus Local 0.13~0.22를 사용하고 수동 복구가 가능한 KD360X에서 진행하세요. 대상은 플래시 16 MB, 옥탈 PSRAM 8 MB, 앱 슬롯 0x640000입니다. 이 BIN은 LCD 앱만 포함합니다.
2. [이전 버전](../v0.22/README.md)과 프로필, 보정값, 설정을 백업하세요. 웹에서 미전송 수정본을 확인하고 중요한 추출 기록을 내보내세요.
3. 추출과 출수를 마치고 **보일러와 스팀 예열을 모두 끄세요.** 패들을 0으로 돌리고 머신을 충분히 식히세요. 예약 예열도 확인하세요. 이상 발열이나 누출이 의심되면 사용을 중단하고 점검받으세요.
4. 인터넷이 되는 Wi-Fi에서 **설정 → 시스템 → 펌웨어 업데이트 → 목록 불러오기**를 선택하세요. 이전 목록이 보이면 **다시**를 누르세요. 홈에서 대기하면 자동으로도 확인합니다.
5. **Primus Local 0.23**을 선택한 뒤 LCD에서 승인하세요. 다운로드와 쓰기, 재부팅을 마칠 때까지 전원을 유지하세요. 표시와 터치가 정상이고 빌드가 **20261229_16_7_T**일 때 **1 → 2 → 3** 확인을 완료하세요.

![0.22 클라이언트의 모의 LCD에서 확인한 0.23 업데이트 목록](OTA.png)

## 처음 웹 조작을 허용할 때

1. 머신의 웹 QR 또는 기존 HTTPS 주소에서 **LOCAL 0.23**을 확인하고 PIN으로 로그인하세요. 이전 화면이 남아 있으면 Safari 탭과 홈 화면 앱을 모두 닫았다가 머신이 켜진 상태에서 다시 여세요. 사이트 데이터를 지우면 미전송 수정본과 오프라인 기록을 잃을 수 있습니다. 인증서 경고가 뜨면 중단하고 [지문 확인 절차](https://github.com/JaeyeongJang/Primus-Custom/blob/release/v0.23/pwa/README.md)를 따르세요.
2. **웹 홈 → 머신 제어 → 조작 요청**을 누르세요. 2분 안에 **LCD 설정 → 웹 연결 → 허용된 기기**에서 웹과 같은 네 자리 번호를 확인하고 허용하세요. 처음에는 **머신 정보 → 신호 수신 시험**으로 동작 없이 수신을 확인할 수 있습니다. 이 시험의 정지 버튼은 실제 작동을 멈추지 않습니다.
3. 재시작해도 허용 목록이 유지됩니다. 최대 5개 브라우저를 등록할 수 있습니다. Safari와 홈 화면 앱이 별도 쿠키를 쓰면 각각 등록하세요. **삭제**는 해당 브라우저의 조작 권한만 회수합니다. **원격 조작**을 끄면 전체 조작을 잠시 중지하고 **새 PIN**은 모든 등록과 세션을 초기화합니다. 이미 시작한 동작은 머신에서 확인하고 직접 정지하세요.

## 달라진 점

- **머신 제어**에서 보일러와 스팀 예열은 켜거나 끌 때 0.5초간 누릅니다. 짧은 스팀, 물흘리기, 온수는 같은 버튼을 한 번 더 눌러 정지합니다. 머신에서 직접 시작한 동작도 버튼에 표시됩니다. 스팀 설정을 좌우로 밀면 짧은 스팀 시간을 0.5~3초로 바꿀 수 있습니다.
- **전체 정지**는 추출과 출수 및 스팀 분사를 멈춥니다. 예열 설정은 유지됩니다. 웹으로 시작한 일반 스팀과 출수는 해당 세션의 상태 갱신이 5초간 끊기면 중단됩니다. 추출은 기존 종료 조건을 따릅니다. [조작 조건과 정지 동작](https://github.com/JaeyeongJang/Primus-Custom/blob/release/v0.23/firmware/local_web/README.md)
- **스마트 추출**은 후반 유량 계산을 조정했습니다. 완료 화면에서 같은 시간·무게 설정으로 다시 추출할 수 있습니다. 꺼 둔 목표 무게는 게이지를 움직여도 그대로 꺼져 있습니다.
- **추출 기록**에 저울 상태, 패들, 제어 및 정지 후 무게 정보를 추가했습니다. 웹을 열어 두고 펌프 정지 후 컵을 4초간 저울에 두면 안정된 무게를 확인할 수 있습니다. 스팀만 쓰거나 추출과 함께 쓴 경우에도 스팀 기록을 JSON으로 저장할 수 있습니다. 3초 미만의 분사는 기록에 남기고 그래프에서 구분합니다. [측정값과 단위](https://github.com/JaeyeongJang/Primus-Custom/blob/release/v0.23/firmware/response.md)
- **LCD와 웹**에 예열 예상 시간을 추가했습니다. LCD에서 시작 화면 A·B·C를 고를 수 있고 프로필을 드래그하면 카드가 따라옵니다. 스팀을 마친 뒤에는 시간을 한 번 눌러 지울 수 있습니다. 웹에서는 BOOKOO 저울 잔량, 그래프 눈금, 프로필 편집과 iPad 홈 아이콘을 개선했습니다.

![PC에서 실행한 0.23 LCD 화면](LCD.png)

## 수동 설치와 복구

위 준비 사항을 지키고 BIN 한 개를 다운로드한 뒤 아래 PowerShell 결과를 [SHA-256 파일](Primus-Local-v0.23-KD360X-test.bin.sha256)과 대조하세요.

```powershell
Get-FileHash .\Primus-Local-v0.23-KD360X-test.bin -Algorithm SHA256
```

**사용자 환경설정 → 펌웨어 복구**에서 LCD 안내에 따라 PrimusUpdate Wi-Fi에 연결하세요. 안내된 주소에서 **Erase all data를 끄고** 0.23 BIN을 선택합니다. 재부팅이 끝날 때까지 전원을 유지하세요. 설정 보존과 복구는 보장할 수 없습니다.

## 개발 검증

[개발 브랜치](https://github.com/JaeyeongJang/Primus-Custom/tree/release/v0.23)에서 빌드와 검증을 진행합니다. 0.22 클라이언트 시험은 해당 버전의 Git 기록이 필요합니다. 아래 절차는 PC에서 실행하며 실제 머신에 명령을 보내지 않습니다. 브라우저 시험에는 Chromium과 Playwright WebKit, LCD 시험에는 LVGL 9.6.0과 GCC, FFmpeg가 필요합니다.

```sh
python tools/firmware.py
python tests/firmware.py
bash tests/lcd/caramel.sh
python tests/lcd/integrity.py
python tests/lcd/smart_goals.py
bash tests/lcd/auto_tare.sh
bash tests/lcd/response.sh
bash tests/lcd/steam_time.sh
python tests/bookoo_battery.py
python tests/local_web.py
python tests/commands.py
python tests/snapshots.py
python tests/https_source.py
python tests/native_dashboard.py chromium webkit
PL_MOTION=1 python tests/native_dashboard.py chromium webkit
python tests/offline.py
python tests/bookmark.py webkit chromium
python tests/latency.py
python tools/lcd_preview.py
python tools/ota_release.py
python tests/ota.py
bash tests/lcd/ota-client.sh
```
