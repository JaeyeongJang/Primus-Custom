# KD360X 배포 채널

[0.24 설치 안내](../firmware/v0.24/README.md) · [공개키](../firmware/ota/trusted.pub) · [기존 목록](kd360x.plm) · [새 목록](kd360x-v2.plm)

머신은 공개된 GitHub 저장소의 main 브랜치에서 HTTPS GET으로 파일을 읽습니다. GitHub 토큰, 로그인 정보, 프로필, 일지와 진단 로그를 전송하지 않습니다. 저장소를 비공개로 바꾸거나 경로를 변경하면 자동 조회가 중단됩니다.

## 0.24 배포와 1.0 호환 경로

두 목록 모두 0.24 빌드 20261230_17_1_T를 안내합니다. [0.24 개발 브랜치](https://github.com/JaeyeongJang/Primus-Custom/tree/release/v0.24)에서 빌드와 모의 시험을 진행하세요.

| 머신 버전 | 확인하는 목록 | 다음 버전 |
| --- | --- | --- |
| 0.23 및 이전 채널 | `ota/kd360x.plm` (PL1) | 0.24에 고정 |
| 0.24 이상 | `ota/kd360x-v2.plm` (PL2) | 0.24에서 시작해 1.0 이상 지원 |

기존 머신은 파일명을 0.x 형식으로만 생성합니다. 0.23에서 1.0으로 올릴 때는 먼저 0.24 설치를 LCD에서 승인하고 재시작합니다. 이후 새 목록에서 1.0을 확인하고 한 번 더 승인합니다. 0.24 BIN과 PL1 목록은 이후에도 같은 경로에 유지합니다. 0.24는 최초 발행 시 두 목록에 같은 파일, 같은 빌드 번호와 같은 해시로 들어갑니다. 목록별 형식 식별자까지 포함해 각각 서명합니다.

### 발행 전 모의 시험

`bash tests/lcd/caramel.sh`로 PC용 LVGL 환경을 준비한 뒤 실행합니다. 기존 [0.23 개발 소스](https://github.com/JaeyeongJang/Primus-Custom/tree/release/v0.23) 커밋과 현재 작업 트리로 별도 PC 클라이언트를 만듭니다. 실제 머신이나 배포 서명 키가 필요하지 않습니다.

```sh
python tests/ota_channel.py
python tests/ota_bridge.py
python tests/dashboard_upgrade.py chromium webkit
```

버전과 URL, 테스트 키로 생성한 서명, 잘못된 빌드 번호, 손상된 파일, 연결 중단 및 부팅 영역을 검사합니다. 모의 업데이트 전후에 프로필, 저울 자동 영점 설정, 스마트 목표, 보정값과 기록을 다시 읽습니다. 0.23에서 승인한 모의 브라우저의 권한과 0.24의 스마트 결과 및 무게 곡선도 1.0에서 확인합니다. 브라우저 시험은 캐시된 0.23 화면에서 업데이트 실패, 재시도와 서버 종료 후 오프라인 열기까지 확인합니다. 실물 플래시 쓰기와 수동 복구는 별도 검증이 필요합니다.

### 다음 버전 발행

1. `firmware/ota/channel.h`의 `PL_MAJOR`, `PL_MINOR`를 정합니다. LCD와 웹의 표시, 파일명, 배포 도구의 버전은 이 두 값에서 정해집니다. 1.0은 각각 1과 0으로 설정합니다. 자동 업데이트를 받으려면 릴리스 번호와 누적 빌드 번호가 모두 증가해야 합니다. 패키징 도구가 직전 서명 목록을 검증해 누적 번호를 이어받습니다.
2. 발행할 때만 `python tools/firmware.py`를 실행합니다. 검토한 BIN과 SHA-256은 `firmware/v0.24/` 또는 `firmware/v1.0/`처럼 버전별로 보관합니다. 먼저 배포한 BIN을 덮어쓰지 마세요. `python tests/firmware.py`, `python tests/commands.py`, `python tests/snapshots.py`와 위 모의 시험을 실행합니다. [빌드 환경](../firmware/v0.10/README.md)과 requirements-dev.txt를 참고하세요.
3. 최종 검토한 파일만 로컬에서 서명합니다. 서명 키는 저장소 외부에 보관하며 커밋과 배포용 ZIP에 넣지 마세요.

```sh
python tools/ota_release.py --sign 0.24 --key /private/path/kd360x.key
python tools/ota_release.py
python tests/ota.py
```

4. 0.24를 발행할 때는 버전별 BIN과 두 서명 목록을 같은 커밋으로 main에 올립니다. 이후 1.0을 발행할 때는 `--sign 1.0`을 사용하고 새 버전의 파일과 PL2 목록만 올립니다. 기존 0.24 목록과 파일을 유지하세요.
5. 발행한 뒤 `python tests/ota.py --online`으로 로그인 없이 받은 모든 목록과 버전별 파일이 로컬 원본과 일치하는지 확인합니다. CDN 반영에 시간이 걸릴 수 있습니다.

## 신뢰와 복구

- 두 OTA 목록의 기준 주소는 `https://raw.githubusercontent.com/JaeyeongJang/Primus-Custom/main/`입니다. 인증서 검증과 호스트 이름 검증을 사용하며 리디렉션을 허용하지 않습니다. BIN 주소는 릴리스 번호로 직접 구성합니다.
- 서명 대상은 80바이트 고정 헤더입니다. 순서대로 모델과 형식 16바이트, 릴리스 번호 4바이트, 파일 길이 4바이트, 빌드 문자열 24바이트, BIN 전체 SHA-256 32바이트입니다. 숫자는 빅엔디언입니다. 릴리스 번호는 주 버전 × 10000 + 부 버전이며 각 항은 최대 9999입니다. 1.10은 1.9보다 최신입니다. 뒤에 ECDSA P-256 / SHA-256 DER 서명이 붙습니다.
- 머신은 펌웨어에 포함한 공개키로 헤더를 검증합니다. LCD 승인 뒤에만 BIN을 요청하며 기종, 파일 길이, 빌드, 해시와 ESP 이미지를 검사합니다. Naoken의 로컬 수동 DFU 복구는 별도 경로로 유지합니다.
- 서명키를 분실하면 해당 키를 사용하는 머신에 새 OTA를 발행할 수 없습니다. 안전한 곳에 별도 백업하세요. 키가 유출되면 배포를 중지하고 신뢰할 수 있는 수동 DFU 경로로 새 공개키가 든 앱을 설치하세요.
