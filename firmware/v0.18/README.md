# Primus Local 0.18 · KD360X

[수동 설치 BIN](Primus-Local-v0.18-KD360X-test.bin) · [SHA-256](Primus-Local-v0.18-KD360X-test.bin.sha256) · [이미지 검사 결과](image-info.txt) · [아이폰 PWA 연결](https://github.com/JaeyeongJang/Primus-Custom/blob/ce6312c6bfb5152a8ec2d9168fb9a1458a78f29f/pwa/README.md)

빌드 **20261229_11_2_T** · 3,745,312바이트 · ESP32-S3 N16R8 LCD 앱 · LCD 승인형 OTA 및 수동 설치 시험판

![실제 LCD 코드로 PC에서 실행한 6개 화면](LCD.png)

## 0.17에서 바뀐 화면

- 캐러멜 11 시뮬레이터의 아이콘 경로와 나눔스퀘어 네오 원본을 사용해 LCD용 글자·아이콘을 생성합니다. 홈 수치와 단위, 온도 표시 영역, 게이지, 버튼과 배경을 조정했습니다. 저장해 둔 센서 표시 설정을 따릅니다.
- 프로필 카드 양쪽에 이웃한 프로필 곡선을 표시합니다. 좌우로 넘기면 첫 카드와 끝 카드가 이어집니다. 새 프로필은 이름 옆의 점 세 개를 눌러 프로필 관리에서 만듭니다.
- 브루잉 프리셋, 주입 단계 편집, 진행 표시, 온도 상세, 커스터마이즈, 슬라이더, 설정 목록, 키패드, 시계, 스마트 추출과 추출 그래프를 조정했습니다.
- 시뮬레이터와 LCD는 서로 다른 그래픽 엔진을 사용합니다. RGB565의 색상 계조, 긴 이름과 일부 문자에 사용하는 기본 글꼴, 카드 전환 애니메이션, 시스템·복구·업데이트 등 일부 화면에는 차이가 있습니다.
- 스마트 추출은 머신의 기존 목표 시간·무게 조건을 유지합니다. 시뮬레이터의 가상 작동이나 목표 해제 기능은 포함하지 않습니다. 가열·펌프·정지 제어 로직과 웹 명령 권한은 0.17과 같습니다. 추출 시작과 정지는 머신에서 하세요.

## 머신에서 업데이트하기

Primus Local 0.13~0.17에서 0.18로 바로 업데이트할 수 있습니다. 0.18을 이미 설치했다면 같은 버전은 표시되지 않습니다. [OTA 목록](../../ota/kd360x.plm)은 Primus Local 배포 키로 서명했습니다. Naoken 공식 서명이 없는 시험판입니다. 실물 KD360X에서의 업데이트, 부팅, 터치, 가열·출수, 복구와 아이폰 연결은 검증 전입니다.

1. 기존 Naoken 계열 앱을 수동 설치하고 복구할 수 있는 KD360X인지 확인하세요. 대상은 플래시 16 MB, 옥탈 PSRAM 8 MB, 앱 슬롯 0x640000입니다. 부트로더와 파티션 표는 포함하지 않습니다.
2. 정상 부팅한 BIN, 프로필, 설정과 보정값을 백업하세요. [0.17 파일](https://github.com/JaeyeongJang/Primus-Custom/blob/ce6312c6bfb5152a8ec2d9168fb9a1458a78f29f/firmware/v0.17/README.md)도 보관할 수 있습니다. 웹의 미전송 변경을 먼저 처리하고 중요 기록은 내보내세요.
3. 추출과 출수를 마치고 가열과 스팀을 모두 끄세요. 패들을 0에 놓고 머신을 충분히 식히세요. 예열 예약도 확인하세요. 이상 발열이나 누출이 의심되면 설치와 사용을 중단하고 점검받으세요.
4. 인터넷이 되는 Wi-Fi에 연결하고 홈 화면에서 알림을 기다리거나 **설정 → 시스템 → 펌웨어 업데이트 → 목록 불러오기**를 선택하세요. 이전 목록이 보이면 **다시**를 누르세요.
5. **Primus Local 0.18**을 선택하고 LCD에서 승인하세요. 쓰기와 재부팅 중 전원을 유지하고 머신 곁에 머무르세요. 빌드 번호와 표시, 터치가 정상일 때만 1 → 2 → 3 확인을 완료하세요.

## 수동 설치

위의 준비 사항을 지킨 후 진행하세요.

1. 위 파일을 다운로드하고 PowerShell에서 다음 명령의 결과를 SHA-256 파일과 대조하세요.

```powershell
Get-FileHash .\Primus-Local-v0.18-KD360X-test.bin -Algorithm SHA256
```

2. **사용자 환경설정 → 펌웨어 복구**에서 LCD 안내에 따라 PrimusUpdate Wi-Fi에 연결합니다. 안내된 주소에서 **Erase all data를 끄고** 위 0.18 BIN 한 개만 선택합니다. 쓰기와 재부팅 중 전원을 유지하세요. 화면과 터치, 빌드 번호가 정상일 때만 1 → 2 → 3 확인을 완료하세요. 설정 보존이나 복구는 보장할 수 없습니다.

## 설치 후

**설정 → 커스터마이즈 → 테마 색상**에서 캐러멜을 선택하세요. 미리보기처럼 온도 세 개를 보려면 **화면 구성**에서 보일러·그룹·스팀을 모두 켜세요.

0.17에서 사용한 기기별 HTTPS 주소와 인증서 저장 방식을 유지합니다. 주소와 인증서가 그대로라면 기존 홈 화면 앱을 온라인 상태로 열고 버전 표시를 확인하세요. 업데이트가 대기 중이면 앱과 열린 탭을 모두 닫았다가 다시 여세요. 인증서 경고가 뜨면 진행을 중단하고 [인증서 지문 대조 절차](https://github.com/JaeyeongJang/Primus-Custom/blob/ce6312c6bfb5152a8ec2d9168fb9a1458a78f29f/pwa/README.md)를 따르세요.

## 개발 검증

[0.18 소스](https://github.com/JaeyeongJang/Primus-Custom/tree/ce6312c6bfb5152a8ec2d9168fb9a1458a78f29f/)의 저장소 루트에서 Python 의존성, Chromium, GCC 및 FFmpeg를 준비합니다. 마스크 생성 시 로컬 Chromium에서 시뮬레이터의 글꼴과 아이콘을 오프라인으로 그립니다. 웹 브라우저는 펌웨어 실행에 필요하지 않습니다.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python tools/firmware.py
python tests/firmware.py
python tests/https_source.py
python tests/offline.py
python tests/commands.py
python tests/snapshots.py
bash tests/lcd/caramel.sh
python tools/lcd_preview.py
```

LCD 검사는 PC에서 펌웨어 UI 코드와 모의 센서를 사용합니다. 부팅 설정 4가지와 터치 경로를 검사하고 22개 화면을 캡처합니다. 비교용 기존 시뮬레이터 캡처가 있으면 미리보기 도구가 build/Primus-0.18-Compare.html도 생성합니다. 웹 통신 검사는 모의 머신과 Chromium을 사용합니다.
