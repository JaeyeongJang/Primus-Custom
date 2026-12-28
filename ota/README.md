# KD360X 배포 채널

[0.18 설치 안내](../firmware/v0.18/README.md) · [공개키](../firmware/ota/trusted.pub) · [서명된 버전 정보](kd360x.plm)

머신은 공개된 GitHub 저장소의 main 브랜치에서 HTTPS GET으로 파일을 읽습니다. GitHub 토큰, 로그인 정보, 프로필, 일지와 진단 로그를 전송하지 않습니다. 저장소를 비공개로 바꾸거나 경로를 변경하면 자동 조회가 중단됩니다.

## 다음 버전 발행

1. [0.18 개발 소스](https://github.com/JaeyeongJang/Primus-Custom/tree/ce6312c6bfb5152a8ec2d9168fb9a1458a78f29f/)를 기준으로 `firmware/ota/channel.h`의 PL_MINOR와 PL_LABEL, 빌드 스크립트의 파일명과 빌드 번호 카운터, 웹 버전과 테스트를 함께 갱신하세요. 기존에 배포한 버전별 BIN 경로를 덮어쓰지 마세요. 머신은 현재 버전보다 릴리스 번호와 Naoken 누적 빌드 번호가 모두 큰 경우에만 알립니다.
2. `python tools/firmware.py`로 빌드하고 검토할 BIN과 SHA-256을 `firmware/v0.N/`에 넣으세요. `python tests/firmware.py`, `python tests/commands.py`, `python tests/snapshots.py`, `bash tests/lcd/run.sh`로 확인하세요. [빌드 환경](../firmware/v0.10/README.md)과 requirements-dev.txt를 참고하세요.
3. 최종 검토한 이미지에만 로컬에서 서명하세요. 아래는 0.19를 가정한 예입니다. 서명 키는 저장소 밖의 비공개 경로로 지정하세요. 키 파일을 커밋하거나 배포용 ZIP에 넣지 마세요.

```sh
python tools/ota_release.py --sign 19 --key /private/path/kd360x.key
python tools/ota_release.py
python tests/ota.py
```

4. 버전별 BIN과 `ota/kd360x.plm`을 같은 커밋으로 main에 올리세요. 업로드 후 `python tests/ota.py --online`으로 로그인 없이 받는 두 파일이 로컬 원본과 일치하는지 확인하세요. CDN에 반영되기까지 시간이 걸릴 수 있습니다. BIN만 올리면 업데이트 알림은 바뀌지 않습니다.
5. main에서 0.16 → 0.18 LCD 회귀 검사는 `bash tests/lcd/run.sh` 실행 후 `bash tests/lcd/ota.sh`를 사용합니다. 시뮬레이터는 서명 검증 이후의 응답을 모의로 제공하며 이후 버전에서는 테스트 이미지와 가상 버전도 함께 갱신하세요.

## 신뢰와 복구

- OTA 목록은 `https://raw.githubusercontent.com/JaeyeongJang/Primus-Custom/main/ota/kd360x.plm`입니다. 인증서 검증과 호스트 이름 검증을 사용하며 리디렉션을 허용하지 않습니다. BIN 주소는 릴리스 번호로 직접 구성합니다.
- 서명 대상은 80바이트 고정 헤더입니다. 순서대로 모델과 형식 16바이트, 릴리스 번호 4바이트, 파일 길이 4바이트, 빌드 문자열 24바이트, BIN 전체 SHA-256 32바이트입니다. 숫자는 빅엔디언입니다. 뒤에 ECDSA P-256 / SHA-256 DER 서명이 붙습니다.
- 머신은 펌웨어에 포함한 공개키로 헤더를 검증합니다. LCD 승인 뒤에만 BIN을 요청하며 기종, 파일 길이, 빌드, 해시와 ESP 이미지를 검사합니다. Naoken의 로컬 수동 DFU 복구는 별도 경로로 유지합니다.
- 서명키를 분실하면 해당 키를 사용하는 머신에 새 OTA를 발행할 수 없습니다. 안전한 곳에 별도 백업하세요. 키가 유출되면 배포를 중지하고 신뢰할 수 있는 수동 DFU 경로로 새 공개키가 든 앱을 설치하세요.
