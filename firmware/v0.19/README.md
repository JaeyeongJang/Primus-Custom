# Primus Local 0.19 · KD360X

[수동 설치 BIN](Primus-Local-v0.19-KD360X-test.bin) · [SHA-256](Primus-Local-v0.19-KD360X-test.bin.sha256) · [이미지 검사 결과](image-info.txt) · [아이폰 PWA 연결](https://github.com/JaeyeongJang/Primus-Custom/blob/5c3424924e949684f0bac2ab25d75163365cdac9/pwa/README.md)

빌드 **20261229_12_3_T** · 4,197,376바이트 · ESP32-S3 N16R8 LCD 앱 · LCD 승인형 OTA 및 수동 설치 시험판

![실제 LCD 코드로 PC에서 실행한 6개 화면](LCD.png)

## 0.19 변경 사항

- LCD 배경과 카드 그래프의 그라데이션을 제거했습니다. 프로필과 히스토리 카드는 미리보기용 곡선을 최대 72점으로 만들고 화면을 나눠 그릴 때 재사용합니다. 저장된 프로필과 추출 기록의 해상도는 그대로입니다.
- 카드보다 위에 얇은 테두리를 그립니다. 설정 목록의 나눔스퀘어 네오 굵기, 글자 배경, 뒤로가기와 홈 버튼을 정리하고 시스템의 중복 테마 항목을 제거했습니다.
- 프리인퓨전, 예약, 세척/관리와 자동 꺼짐에 테마를 적용했습니다. 세척 알림과 자동 꺼짐 시간은 슬라이더와 ± 버튼으로 조절합니다.
- 가열만 끄기를 선택하고 시간을 지정하면 대기 시계와 화면 끄기를 10초간 체험할 수 있습니다. 체험 중 실제 가열과 전원 상태는 유지됩니다. 화면을 터치하면 바로 종료됩니다.
- 커피·스팀 회로 세척, 보일러 물빼기, 백플러싱은 기존 제어 로직과 중단 절차를 유지합니다. 0.18의 기기별 HTTPS, 오프라인 PWA와 웹 명령 범위도 유지됩니다.

[세척과 자동 꺼짐 화면](https://github.com/JaeyeongJang/Primus-Custom/blob/5c3424924e949684f0bac2ab25d75163365cdac9/firmware/lcd/caramel/maintenance.png) · [설정과 프로필 화면](https://github.com/JaeyeongJang/Primus-Custom/blob/5c3424924e949684f0bac2ab25d75163365cdac9/firmware/lcd/caramel/settings.png)

## 머신에서 업데이트하기

Primus Local 0.13~0.18에서 0.19로 바로 업데이트할 수 있습니다. 0.19를 이미 설치했다면 같은 버전은 표시되지 않습니다. [OTA 목록](../../ota/kd360x.plm)은 Primus Local 배포 키로 서명했습니다. Naoken 공식 서명이 없는 시험판입니다. 실물 KD360X에서의 업데이트, 부팅, 터치, 가열·출수, 복구와 아이폰 연결은 검증 전입니다.

1. 기존 Naoken 계열 앱을 수동 설치하고 복구할 수 있는 KD360X인지 확인하세요. 대상은 플래시 16 MB, 옥탈 PSRAM 8 MB, 앱 슬롯 0x640000입니다. 부트로더와 파티션 표는 포함하지 않습니다.
2. 정상 부팅한 BIN, 프로필, 설정과 보정값을 백업하세요. [이전 버전](../v0.18/README.md)도 보관할 수 있습니다. 웹의 미전송 변경을 먼저 처리하고 중요 기록은 내보내세요.
3. 추출과 출수를 마치고 가열과 스팀을 모두 끄세요. 패들을 0에 놓고 머신을 충분히 식히세요. 예열 예약도 확인하세요. 이상 발열이나 누출이 의심되면 설치와 사용을 중단하고 점검받으세요.
4. 인터넷이 되는 Wi-Fi에 연결하고 홈 화면에서 알림을 기다리거나 **설정 → 시스템 → 펌웨어 업데이트 → 목록 불러오기**를 선택하세요. 이전 목록이 보이면 **다시**를 누르세요.
5. **Primus Local 0.19**를 선택하고 LCD에서 승인하세요. 쓰기와 재부팅 중 전원을 유지하고 머신 곁에 머무르세요. 빌드 번호와 표시, 터치가 정상일 때만 1 → 2 → 3 확인을 완료하세요.

## 수동 설치

위의 준비 사항을 지킨 후 진행하세요.

1. 위 파일을 다운로드하고 PowerShell에서 다음 명령의 결과를 SHA-256 파일과 대조하세요.

```powershell
Get-FileHash .\Primus-Local-v0.19-KD360X-test.bin -Algorithm SHA256
```

2. **사용자 환경설정 → 펌웨어 복구**에서 LCD 안내에 따라 PrimusUpdate Wi-Fi에 연결합니다. 안내된 주소에서 **Erase all data를 끄고** 위 0.19 BIN 한 개만 선택합니다. 쓰기와 재부팅 중 전원을 유지하세요. 화면과 터치, 빌드 번호가 정상일 때만 1 → 2 → 3 확인을 완료하세요. 설정 보존이나 복구는 보장할 수 없습니다.

## 설치 후

**설정 → 커스터마이즈 → 테마 색상**에서 캐러멜을 선택하세요. 미리보기처럼 온도 세 개를 보려면 **화면 구성**에서 보일러·그룹·스팀을 모두 켜세요.

0.18에서 사용한 기기별 HTTPS 주소와 인증서 저장 방식을 유지합니다. 주소와 인증서가 그대로라면 기존 홈 화면 앱을 온라인 상태로 열고 버전 표시를 확인하세요. 업데이트가 대기 중이면 앱과 열린 탭을 모두 닫았다가 다시 여세요. 인증서 경고가 뜨면 진행을 중단하고 [인증서 지문 대조 절차](https://github.com/JaeyeongJang/Primus-Custom/blob/5c3424924e949684f0bac2ab25d75163365cdac9/pwa/README.md)를 따르세요.

## 개발 검증

PC의 모의 LCD와 업데이트 저장 공간으로 0.18에서 0.19로 넘어가는 정상 경로, 승인 취소, 파일 손상, 전송 중단, 메인보드 응답 누락을 확인했습니다. 서명과 BIN은 별도로 검증합니다. 실제 머신의 가용 메모리와 네트워크는 시뮬레이터와 다를 수 있습니다.

[0.19 개발 소스](https://github.com/JaeyeongJang/Primus-Custom/tree/5c3424924e949684f0bac2ab25d75163365cdac9/)의 루트에서 실행합니다. LCD 검사에는 GCC, FFmpeg, LVGL 9.6.0, Chromium과 Python 개발 의존성이 필요합니다. OTA 클라이언트 검사는 Git 기록에서 0.18 소스를 가져옵니다.

```sh
python tools/firmware.py
python tests/firmware.py
python tests/https_source.py
python tests/offline.py
python tests/commands.py
python tests/snapshots.py
bash tests/lcd/caramel.sh
python tests/lcd/integrity.py
python tools/lcd_preview.py
python tests/ota.py
bash tests/lcd/ota-client.sh
```
