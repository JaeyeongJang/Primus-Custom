# Primus Local 0.22 · KD360X

[수동 설치 BIN](Primus-Local-v0.22-KD360X-test.bin) · [SHA-256](Primus-Local-v0.22-KD360X-test.bin.sha256) · [이미지 검사 결과](image-info.txt) · [웹 및 PWA 연결](https://github.com/JaeyeongJang/Primus-Custom/blob/1c34711c3219722a0326bc66be9f2655a22e82b7/pwa/README.md)

빌드 **20261229_15_6_T** · 3,574,240바이트 · ESP32-S3 N16R8 LCD 앱 · LCD 승인형 OTA 및 수동 설치 시험판

## 머신에서 바로 업데이트하기

Primus Local 0.13~0.21에서 조회할 수 있는 [서명된 목록](../../ota/kd360x.plm)입니다. 같은 버전에서는 표시되지 않습니다. Primus Local 키로 서명한 개인용 커스텀 펌웨어입니다. 실물 KD360X에서 설치, 부팅, 터치, 가열·출수, 복구와 아이폰 연결은 검증 전입니다.

1. Naoken 계열 앱의 수동 설치와 복구가 가능한 KD360X인지 확인하세요. 대상은 플래시 16 MB, 옥탈 PSRAM 8 MB, 앱 슬롯 0x640000입니다. 부트로더와 파티션 표는 포함하지 않습니다.
2. 정상 부팅한 [이전 버전](../v0.21/README.md), 프로필, 설정과 보정값을 백업하세요. 웹에서 미전송 수정본을 확인하고 중요한 기록을 내보내세요.
3. 추출과 출수를 마치고 **가열과 스팀을 모두 끄세요.** 패들을 0에 놓고 머신을 충분히 식히세요. 예약 예열도 확인하세요. 이상 발열이나 누출이 의심되면 설치와 사용을 중단하고 점검받으세요.
4. 인터넷이 되는 Wi-Fi에 연결하고 **설정 → 시스템 → 펌웨어 업데이트 → 목록 불러오기**를 선택하세요. 이전 목록이 보이면 **다시**를 누르세요. 홈 화면의 대기 상태에서 자동 조회도 가능합니다.
5. **Primus Local 0.22**을 선택한 후 LCD에서 승인하세요. 다운로드와 쓰기, 재부팅이 끝날 때까지 전원을 유지하고 머신 곁에 머무르세요. 빌드 번호와 표시, 터치가 정상일 때만 **1 → 2 → 3** 확인을 완료하세요.

![0.21 클라이언트의 모의 LCD에서 확인한 0.22 업데이트 목록](OTA.png)

## 달라진 점

- 스마트 추출의 목표 시간과 목표 무게를 각각 켜거나 끌 수 있습니다. 둘 다 끄면 직접 정지해야 합니다. 스마트 모델이 계산한 유량과 압력 상한을 에스프레소 유량 제어기에 전달합니다.
- 압력 보정은 60 ms, 유량 보정은 200 ms, 브루잉은 시작 2초 이후 240 ms 간격으로 조정합니다. 자동 영점 대기는 버튼 추출과 브루잉 첫 주입에 적용하며 패들은 바로 반응합니다.
- 새 웹 대시보드에서 에스프레소와 브루잉 프로필을 보관함에 추가하고 하나씩 머신으로 보낼 수 있습니다. 추출은 머신에서 시작합니다.
- 압력, 유량, 무게, 온도 그래프를 이전 기록과 비교하고 프리인퓨전 종료 지점을 볼 수 있습니다. 추출 중 웹을 열어 두면 브라우저의 추출 기록에서 **측정 데이터 저장**으로 100 ms 간격의 목표값, 펌프 명령, 센서와 표시값을 내보낼 수 있습니다.
- [진단 JSON과 PC 시험 결과](https://github.com/JaeyeongJang/Primus-Custom/blob/1c34711c3219722a0326bc66be9f2655a22e82b7/firmware/response.md)를 참고하세요. 펌프 출력은 요청한 비율입니다. PC 시험에서 일부 조건의 최고 압력이 높아졌으며 실제 추출에서 같은 응답을 보장하지 않습니다. 첫 추출은 기기 곁에서 압력과 유량을 관찰하고 이상이 있으면 즉시 중단하세요.

![0.22 LCD 코드를 PC에서 실행한 여섯 화면](LCD.png)

## 설치 후 웹 연결

기존 HTTPS 주소와 인증서가 유효하다면 머신을 켜고 같은 Wi-Fi에서 기본 주소나 웹 QR을 열어 **0.22** 표시를 확인하세요. 이전 화면이 남아 있으면 관련 Safari 탭과 홈 화면 앱을 모두 닫았다가 다시 여세요. 사이트 데이터를 지우면 오프라인 기록과 미전송 수정본도 사라집니다. 인증서 경고가 뜨면 중단하고 [인증서 지문 대조 절차](https://github.com/JaeyeongJang/Primus-Custom/blob/1c34711c3219722a0326bc66be9f2655a22e82b7/pwa/README.md)를 따르세요.

오프라인 사용을 위해 대시보드의 **오프라인 사용 가능**과 기존 기록을 확인하고 주소 끝이 `/a/primus.html`인 페이지를 즐겨찾기에 추가하세요. 주소 끝에 경로가 없는 기본 주소로 접속하려면 머신이 켜져 있어야 합니다. 홈 화면 앱은 Safari와 저장소가 다를 수 있습니다.

## 수동 설치

위의 준비 사항을 지키고 BIN 한 개만 다운로드하세요. PowerShell에서 아래 결과를 SHA-256 파일과 대조하세요.

```powershell
Get-FileHash .\Primus-Local-v0.22-KD360X-test.bin -Algorithm SHA256
```

**사용자 환경설정 → 펌웨어 복구**에서 LCD 안내에 따라 PrimusUpdate Wi-Fi에 연결합니다. 안내된 주소에서 **Erase all data를 끄고** 0.22 BIN을 선택합니다. 쓰기와 재부팅 중 전원을 유지하세요. 설정 보존이나 복구는 보장할 수 없습니다.

## 개발 검증

PC에서 0.21 클라이언트로 목록 표시, 취소, 승인과 정상 설치를 시뮬레이션했습니다. 파일 손상, 해시·빌드 불일치, 다운로드 중단, 메인보드 무응답과 쓰기 중 연결 끊김에서는 새 슬롯이 활성화되지 않았습니다. PC에서 다섯 모드의 제어기 비교, 기존 추출 기록 재생, 자동 영점과 보호 정지 시험을 진행했습니다. BIN에서 웹 페이지를 추출해 로컬 모의 서버로 로그인, 프로필 수정과 선택, 추출 및 기록을 확인했습니다.

0.22 개발 브랜치의 저장소 루트에서 실행합니다. OTA 시험에는 Git 기록의 0.21 소스가 필요합니다. LCD 검사에는 LVGL 9.6.0, GCC, FFmpeg, Chromium과 Python 개발 의존성이 필요합니다.

```sh
python tools/firmware.py
python tests/firmware.py
bash tests/lcd/caramel.sh
python tests/lcd/integrity.py
bash tests/lcd/auto_tare.sh
bash tests/lcd/response.sh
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
