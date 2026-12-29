# Primus Local 0.21 · KD360X

[수동 설치 BIN](Primus-Local-v0.21-KD360X-test.bin) · [SHA-256](Primus-Local-v0.21-KD360X-test.bin.sha256) · [이미지 검사 결과](image-info.txt) · [웹 및 PWA 연결](https://github.com/JaeyeongJang/Primus-Custom/blob/303869ff6c56f7b1cceca055817f8efafcb3d4d2/pwa/README.md)

빌드 **20261229_14_5_T** · 3,478,528바이트 · ESP32-S3 N16R8 LCD 앱 · LCD 승인형 OTA 및 수동 설치 시험판

## 머신에서 바로 업데이트하기

Primus Local 0.13~0.20에서 조회할 수 있는 [서명된 목록](../../ota/kd360x.plm)입니다. 같은 버전에서는 표시되지 않습니다. Primus Local 키로 서명한 개인용 커스텀 펌웨어입니다. 실물 KD360X에서 설치, 부팅, 터치, 가열·출수, 복구와 아이폰 연결은 검증 전입니다.

1. Naoken 계열 앱의 수동 설치와 복구가 가능한 KD360X인지 확인하세요. 대상은 플래시 16 MB, 옥탈 PSRAM 8 MB, 앱 슬롯 0x640000입니다. 부트로더와 파티션 표는 포함하지 않습니다.
2. 정상 부팅한 [이전 버전](../v0.20/README.md), 프로필, 설정과 보정값을 백업하세요. 웹에서 미전송 수정본을 확인하고 중요한 기록을 내보내세요.
3. 추출과 출수를 마치고 **가열과 스팀을 모두 끄세요.** 패들을 0에 놓고 머신을 충분히 식히세요. 예약 예열도 확인하세요. 이상 발열이나 누출이 의심되면 설치와 사용을 중단하고 점검받으세요.
4. 인터넷이 되는 Wi-Fi에 연결하고 **설정 → 시스템 → 펌웨어 업데이트 → 목록 불러오기**를 선택하세요. 이전 목록이 보이면 **다시**를 누르세요. 홈 화면의 대기 상태에서 자동 조회도 가능합니다.
5. **Primus Local 0.21**을 선택한 후 LCD에서 승인하세요. 다운로드와 쓰기, 재부팅이 끝날 때까지 전원을 유지하고 머신 곁에 머무르세요. 빌드 번호와 표시, 터치가 정상일 때만 **1 → 2 → 3** 확인을 완료하세요.

![0.20 클라이언트의 모의 LCD에서 확인한 0.21 업데이트 목록](OTA.png)

## 달라진 점

- 머신의 기본 HTTPS 주소를 열면 연결 확인 화면이나 로그인한 대시보드로 이동합니다. 로그인 상태는 `/session`에서 확인합니다. 구형 모바일·태블릿 사이트, 계정 등록 및 인터넷 원격 제어를 제거했습니다.
- 저울 영점, 프로필 저장·선택, 수신 시험에는 머신에서 원격 조작을 허용해야 합니다. 추출·가열·스팀 시작은 머신에서만 가능합니다.
- 에스프레소 프로필의 목표 무게는 마지막 단계의 종료 조건을 따릅니다. 이전 웹에서 목표 무게를 별도로 바꾼 미전송 수정본은 편집기에서 마지막 단계의 종료 조건과 값을 확인하고 다시 저장하세요.
- 진단 로그를 켜면 머신 메모리에서만 기록합니다. 끄거나 재시작하면 지워집니다.
- 브루잉 화면은 표시 값이 바뀌면 해당 부분만 다시 그립니다. 0.20 대비 BIN 용량은 158,224바이트(4.35%) 줄었습니다. 내장 웹 파일의 압축 용량은 133,415바이트에서 47,548바이트로 줄었습니다.

![0.21 LCD 코드를 PC에서 실행한 여섯 화면](LCD.png)

## 설치 후 웹 연결

기존 HTTPS 주소와 인증서가 유효하다면 머신을 켜고 같은 Wi-Fi에서 기본 주소나 웹 QR을 열어 **0.21** 표시를 확인하세요. 이전 화면이 남아 있으면 관련 Safari 탭과 홈 화면 앱을 모두 닫았다가 다시 여세요. 사이트 데이터를 지우면 오프라인 기록과 미전송 수정본도 사라집니다. 인증서 경고가 뜨면 중단하고 [인증서 지문 대조 절차](https://github.com/JaeyeongJang/Primus-Custom/blob/303869ff6c56f7b1cceca055817f8efafcb3d4d2/pwa/README.md)를 따르세요.

오프라인 사용을 위해 대시보드의 **오프라인 사용 가능**과 기존 기록을 확인하고 주소 끝이 `/a/primus.html`인 페이지를 즐겨찾기에 추가하세요. 주소 끝에 경로가 없는 기본 주소로 접속하려면 머신이 켜져 있어야 합니다. 홈 화면 앱은 Safari와 저장소가 다를 수 있습니다.

## 수동 설치

위의 준비 사항을 지키고 BIN 한 개만 다운로드하세요. PowerShell에서 아래 결과를 SHA-256 파일과 대조하세요.

```powershell
Get-FileHash .\Primus-Local-v0.21-KD360X-test.bin -Algorithm SHA256
```

**사용자 환경설정 → 펌웨어 복구**에서 LCD 안내에 따라 PrimusUpdate Wi-Fi에 연결합니다. 안내된 주소에서 **Erase all data를 끄고** 0.21 BIN을 선택합니다. 쓰기와 재부팅 중 전원을 유지하세요. 설정 보존이나 복구는 보장할 수 없습니다.

## 개발 검증

PC에서 0.20 클라이언트로 목록 표시, 취소, 승인과 정상 설치를 시뮬레이션했습니다. 파일 손상, 해시·빌드 불일치, 다운로드 중단, 메인보드 무응답과 쓰기 중 연결 끊김에서는 새 슬롯이 활성화되지 않았습니다. LCD 화면 78장을 0.20과 대조했고, Chromium과 WebKit에서 실제 펌웨어 웹 처리기를 메모리로 실행해 로그인과 프로필 저장을 확인했습니다.

[0.21 개발 소스](https://github.com/JaeyeongJang/Primus-Custom/tree/303869ff6c56f7b1cceca055817f8efafcb3d4d2/)의 저장소 루트에서 실행합니다. OTA 시험에는 Git 기록의 0.20 소스가 필요합니다. LCD 검사에는 LVGL 9.6.0, GCC, FFmpeg, Chromium과 Python 개발 의존성이 필요합니다.

```sh
python tools/firmware.py
python tests/firmware.py
bash tests/lcd/caramel.sh
python tests/lcd/integrity.py
python tests/local_web.py
python tests/commands.py
python tests/snapshots.py
python tests/https_source.py
python tests/native_dashboard.py chromium webkit
python tests/offline.py
python tests/bookmark.py webkit chromium
python tests/latency.py
python tools/lcd_preview.py
python tests/ota.py
bash tests/lcd/ota-client.sh
```
