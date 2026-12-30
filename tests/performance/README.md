# Primus 성능과 표시 정확도 확인

모든 명령은 저장소 최상위에서 실행합니다. 브라우저 검사는 로컬 HTML과 가상 머신을 사용합니다. LCD 검사는 PC에서 제어 코드와 LVGL을 실행합니다. 실제 머신에 명령을 보내거나 배포용 BIN을 만들지 않습니다.

## 대시보드

Python 3.10 이상에서 다음과 같이 준비합니다. 브라우저 구동에 필요한 운영체제 라이브러리도 설치되어 있어야 합니다.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium webkit
python tests/performance/dashboard.py
python tests/performance/storage.py
```

0.27의 소스를 별도 폴더에 풀고 같은 측정을 번갈아 실행할 수 있습니다. 기존 작업 디렉터리와 브라우저 프로필은 유지됩니다.

```sh
mkdir -p build/compare/v027
git archive 90ff54f tools firmware/dashboard firmware/check.html firmware/ota/channel.h demo/dashboard.js fonts/OFL.txt | tar -x -C build/compare/v027
python build/compare/v027/tools/web_preview.py build/compare/v027.html
python tests/performance/dashboard.py --against build/compare/v027.html --rounds 5 --output build/compare/web
python tests/performance/dashboard.py --against build/compare/v027.html --scrub-only --rounds 8 chromium
python tests/performance/storage.py --html build/compare/v027.html
```

- 각 엔진에서 820 × 1180 화면으로 같은 가상 시각과 데이터를 사용합니다. 처음 8회는 제외합니다. 5회 비교 시 실행마다 새 브라우저를 열고 기준 버전부터 실행하는 순서와 현재 버전부터 실행하는 순서를 번갈아 사용합니다.
- `mean_ms`는 한 번의 갱신에 걸린 자바스크립트 실행과 강제 레이아웃 시간의 평균입니다. `p95_ms`는 한 실행 안에서 얻은 95백분위입니다. 여러 번 실행하면 각 지표의 중앙값과 회차별 원본을 별도 JSON에 저장합니다. 비동기 페인트와 네트워크 왕복 시간은 포함하지 않습니다.
- `mutations`와 `insertions`는 한 번 갱신할 때 관찰한 DOM 변경 건수와 추가 노드 수입니다. 결과가 같은 5개 탭, 120개 프로필, 1,200개 기록, 10 Hz 추출, 900점 비교, 커서 이동과 정지, 스마트 추출 완료 상태를 검사합니다. 늦게 들어온 최종 무게와 선택된 기록도 확인합니다.
- `--against`와 `--output`을 함께 쓰면 엔진별로 첫 회의 8개 화면을 RGB 픽셀 단위로 대조합니다. 각 엔진 안에서 같은 글꼴로 렌더링한 결과를 비교합니다.
- 현재 소스에서는 값이 같은 화면에 DOM 변경이 없고, 연속해서 값이 바뀌는 추출·비교·커서 이동 검사에서 준비 구간 이후 새 노드가 추가되지 않는지 확인합니다. 소요 시간에는 고정 합격선을 두지 않습니다.
- `storage.py`는 머신 기록 1,200개, 그래프 40개, 프로필 40개를 IndexedDB에 넣고 키 조회와 실제 본문 읽기·쓰기 횟수를 측정합니다. 같은 60초 추출의 3초 간격 임시 저장 20회 뒤에 마지막 저울값을 수정하고 별도 작성자의 온도 샘플을 섞어 최종 저장까지 보존되는지 확인합니다.
- 이전에 저장한 추출 JSON이 있으면 `python tests/performance/recordings.py --against build/compare/v027.html 파일1.json 파일2.json`으로 검사할 수 있습니다. 압력·유량·무게와 온도 그래프, 축, 0.1초 간격의 커서 표시값, JSON 내보내기를 비교합니다. 파일은 로컬에서만 읽습니다.

## 펌웨어와 LCD

PC에서 GCC, FFmpeg, LVGL 9.6.0이 필요합니다. 먼저 C 소스와 내장 웹 파일을 준비합니다.

```sh
PYTHONPATH=tools python -c 'import firmware, caramel; firmware.prepare(); caramel.apply(firmware.FW)'
python tests/snapshots.py
python tests/performance/writer.py
```

`writer.py`는 표본 0개, 3개, 32개, 200개에 대해 생성한 JSON과 버퍼 경계, 한글, 특수문자, 부호 있는 정수를 검사합니다. 별도 작업 폴더에 0.27 소스를 준비해 두었다면 `--against 이전폴더/build/diagnostic/naoken_fw/src/web/nk_mirror.c`를 붙여 바이트 단위로 비교할 수 있습니다. 실행 시간은 PC에서 JSON을 만드는 구간만 측정합니다.

`build/diagnostic/naoken_fw/.pio/libdeps/naoken/lvgl/src`가 없으면 준비한 프로젝트에 PlatformIO 의존성을 설치합니다. 그 뒤 동일한 `LCD_OBJECTS` 경로로 실행합니다.

```sh
python -m platformio pkg install --project-dir build/diagnostic/naoken_fw --environment naoken
export LCD_OBJECTS="$PWD/build/performance-host"
bash tests/lcd/caramel.sh
bash tests/performance/lcd.sh
bash tests/lcd/steam_time.sh
python tests/live_stream.py
```

`lcd.sh`는 프로필, 압력 패들, 유량 패들, 스마트 추출을 각 360프레임씩 실행합니다. 추가 900프레임은 프리인퓨전, 큰 압력과 유량 변화, 저울 연결 해제와 복구, 동시 스팀과 타이머 해제를 포함합니다. 매 프레임 부분 갱신 결과를 전체 다시 그리기와 RGB565로 대조합니다. `mismatch`가 하나라도 있으면 실패합니다. `pixels`와 `calls`는 LVGL이 요청을 합치기 전의 합계로, 같은 영역이 겹쳐서 집계될 수 있습니다. 이 수치로 LCD 버스 전송량이나 실물 FPS를 추정하지 않습니다.
