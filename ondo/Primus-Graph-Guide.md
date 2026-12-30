# ondocoffee 개발 가이드 · Primus 추출 기록 그래프

**화면 기준**은 Primus Local 0.29의 웹 → 추출 기록 → 상세입니다. **데이터 기준**은 Firestore의 Primus v1입니다. 이 문서만으로 구현할 수 있도록 열 순서, 좌표식, 스타일과 검수값을 함께 적었습니다. 기준 소스 링크는 마지막에 있습니다.

## 1. 완성 화면과 작업 범위

기존 ondocoffee의 Primus 목록, 커피 일지 작성·수정 중 기록 선택, 저장한 일지의 기록 열기에서 **같은 상세 컴포넌트**를 사용합니다. 모바일에서도 위아래 두 그래프의 시간축과 선택선을 일치시킵니다. 온도 자료가 전혀 없을 때만 두 번째 그래프를 접습니다.

```text
Classic Espresso                              에스프레소
날짜 · 머신 이름 · 301개 측정점                 [출처 선택]

[ 이전 기록과 비교                       ▾ ]        [ ⛶ ]
[ 프리인퓨전 종료 5.0초 ]  [ 스팀 9.3초 ]

추출 곡선
 bar   mL/s │                                      │ g
            │   압력 · 유량 · 무게 · 목표 · 저울    │
            └──────────────────────────────────────┘
             0s       10s       20s       30s    40s
[압력 ✓] [유량 ✓] [추출 무게 ✓] [목표 압력 ✓] [저울 ✓]
────────────────────────────────────────────────────────
온도 변화
 °C      %  │                     ░ 스팀 ░          │ °C
            │ 보일러 · 그룹헤드 · 스팀 · 목표 · 출력 │
            └──────────────────────────────────────┘
             0s       10s       20s       30s    40s
[보일러 ✓] [그룹헤드 ✓] [스팀 ✓] [스팀 목표 ✓] [히터 출력 ✓]
스팀 9.3초 · 5단    기록 중 최저 168°C

마지막 값    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━●
그래프를 눌러 시점을 확인하세요.               [모두 켜기]
추출 시간 · 안정 무게 · 설정 온도 · 목표 무게 · 목표 시간
```

각 범례 버튼은 위에 이름과 체크, 아래에 해당 시점의 수치와 단위를 표시합니다. 위 그림은 목표 압력만 받은 예시입니다. 목표 유량도 수신한 기록은 해당 버튼까지 총 6개입니다. 커피 일지의 첨부·취소·삭제 등은 기존 ondocoffee 동작을 유지합니다.

**선택 자료**를 함께 받았다면 `Primus-Graph-Reference.html`을 브라우저에서 여세요. 0.29의 실제 SVG 렌더러에 가상 기록 2개를 넣은 오프라인 예시입니다. `shot.json`과 `compare.json`은 같은 측정값입니다. 실행 없이 보려면 `01-shot.png`, `02-comparison.png`, `03-phone.png`를 참고하세요. 예시의 제목·스팀 요약은 v1 필드만으로 구성했습니다.

### 기존 ondocoffee에서 바꿀 곳

| 파일 | 구현 지점 |
|---|---|
| `page/assets/js/primus.js` | `showShot()`과 내부 `source(key)`를 유지합니다. 제목과 메타, 출처 탭 다음에 그래프를 넣습니다. `.ps-facts`는 그래프 아래로 옮기고 중복되는 PI 종료 칸은 상단 칩으로 합칩니다. |
| `page/assets/js/primus-graph.js` | `window.renderPrimusGraph(root,data)`의 기존 3개 Canvas를 공통 시간축을 가진 SVG 2개로 교체합니다. 기존 `plot()`의 단일 low/high 계산은 서로 다른 단위에 쓸 수 없습니다. 무게 전용 패널과 목표 무게 수평선은 제거합니다. |
| `page/assets/css/primus.css` | `.ps-plot canvas`의 180/160px 고정 높이와 텍스트 전용 `.ps-legend` 규칙을 정리합니다. 그래프 스타일은 `.primus-traces` 안으로 한정합니다. 전체화면에도 같은 클래스를 둡니다. |
| `page/assets/js/sync.js` | `reader.samples(id,source)`가 이미 파싱한 객체를 그대로 받습니다. 계정 인증, Firestore 경로와 저장 규칙은 유지합니다. |
| `page/index.html` | 그래프 JS와 CSS의 캐시 버전을 함께 올립니다. 프리머스의 접속·제어·통신 스크립트는 가져오지 않습니다. |

**비교용 확장**은 선택적 세 번째 인자 `{ currentId, choices, loadComparison }`로 전달하면 기존 호출부가 유지됩니다. `choices`에는 현재 목록에서 같은 mode의 다른 기록 요약만 넣습니다. 선택 시에만 해당 요약의 `preferredSource`를 읽습니다. `renderPrimusGraph`는 동기적으로 정리 함수를 반환해야 기존 `stopGraph?.()`가 작동합니다. 출처 변경, 상세 닫기, 계정 변경 시 관찰자·포인터·이벤트·예약된 프레임을 해제합니다. `detailVersion`, `selected` 검사에 비교 요청 순번도 더해 늦은 응답이 새 기록을 덮지 않게 합니다.

## 2. Firestore에서 그래프로

- 요약은 `users/{uid}/primusShots/{machineId}__{shotKey}`, 원본은 그 아래 `samples/{browser|machine}` 문서의 `payloadJson`입니다. 목록은 요약만 조회합니다. JSON 문자열을 직접 읽는 어댑터에서만 한 번 파싱합니다.
- 첫 화면은 `s.preferredSource`를 따릅니다. 같은 문서의 `browser`와 `machine`은 같은 추출의 두 출처입니다. 비교 후보는 문서 ID로 중복 제거합니다. 탭 전환 시 해당 출처의 열, 누락 상태, 스팀, 종료점을 다시 계산합니다. 통합 요약과 현재 출처의 값이 다를 수 있습니다.
- `version === 1`, 출처, 모드, 행 길이, 유한한 시각과 시간 오름차순을 확인합니다. 같은 시각의 행 순서는 보존합니다. `null`은 결측, `0`은 실제 측정값입니다. 숫자 검사에는 `Number.isFinite`를 씁니다. 이름은 `textContent`로 넣습니다.
- `startedAtMs`는 일시 표시용입니다. 값이 없는 머신 기록은 ‘시각 미상’과 별도 ‘최초 수신’ 시각으로 구분합니다. 그래프 X축에는 추출 시작 기준 경과 초를 사용합니다.

| 필드 | 열 또는 역할 |
|---|---|
| `points` | `[초, 압력 bar, 유량 mL/s, 추출 무게 또는 주입량 g, 목표 압력 bar, 목표 유량 mL/s, 저울 g]` |
| `temperatures` | `[초, 보일러 °C, 그룹헤드 °C, 스팀 °C]`. 각 행 자체의 시각을 사용합니다. |
| `recoveredGrams` | 과거 기록의 복원 무게 배열. i번째 원소는 `i / 10`초입니다. 원본 points의 행 번호와 매칭하지 않습니다. |
| `steam[]` | `offsetMs`는 추출 시작 대비 분사 시작 시차, `durationMs`는 밸브가 열린 시간입니다. 각 `points` 행은 `[분사 시작 후 ms, 스팀 °C, 목표 °C, 히터 출력 %, 스팀 단계]`입니다. |
| `mode, profile, methods, smart` | espresso 또는 brew, 이름, 실제 추출 방식 목록, 스마트 여부입니다. methods는 smart, profile, paddle_pressure, paddle_flow, brew를 사용합니다. |
| `durationS, weightG, weightSource` | 요약값입니다. settled는 안정 무게, stop은 정지 무게, archive는 머신 저장 무게, display는 표시값, poured는 주입량입니다. |
| `targetG, targetS, temperatureC` | 설정 정보입니다. 측정 곡선에는 넣지 않습니다. |
| `piEndS, partial` | PI 종료 초, 일부 누락 표시입니다. 0.29의 partial은 제어 기록 누락도 포함할 수 있어 특정 구간의 결측 근거로 사용할 수 없습니다. |

### 전송 경계

그래프에는 추출 요약과 위 시계열만 사용합니다. 전송에 필요한 버전·기록 키·출처·방식 등은 유지합니다. 로컬의 ‘측정 데이터 저장’ JSON은 진단용 정보를 포함할 수 있으므로 통째로 업로드하지 않습니다. 서버도 허용한 키와 열 수만 수용합니다.

- **로컬에만 남김** — 제어 틱 원본 `drive`, `diagnostics`, 연결 지연·수신 누락·재연결 로그, 센서 ADC/펄스, 펌프 명령 %, 스마트 제어 단계·제한값, 정지 후 내부 추적 배열, 진단 열 이름, 기기 인증·조작 정보.
- **추출 그래프에 사용** — 표시 압력과 유량, 각 목표, 무게와 저울, 온도, 해당 추출에 연결된 정상 스팀의 온도·목표·히터 출력·단계입니다. 스팀 히터 출력은 온도 패널에 그리는 값이며 펌프 명령과 별개입니다. 짧은 분사와 단독 스팀은 이 전송 대상에 포함되지 않습니다.
- 새 전송 규칙에서 `partial`은 추출 데이터 자체의 누락에만 사용합니다. 과거 기록에 없는 센서 원본이나 진단을 추가로 요청할 필요가 없습니다.

## 3. 시리즈와 색상

아래 순서가 범례와 선의 기본 순서입니다. P는 points, T는 temperatures, S는 추출 시각으로 변환한 steam.points입니다. 열은 0부터 셉니다. E는 추출, T축은 온도 패널입니다. 축 번호는 각 패널 안에서 독립적입니다.

| 키 / 표시명 | 출처 | 축 | 단위 | 색상 | 소수 자리 | 선 폭 / dasharray |
|---|---|---|---|---|---:|---|
| pressure · 압력 | P[1] | E0 | bar | `#a85833` | 2 | 2.1 실선 |
| flow · 유량 | P[2] | E2 | mL/s | `#327895` | 2 | 2.1 실선 |
| weight · 추출 무게 / 주입량 | P[3] 또는 복원 | E1 | g | `#5e762f` | 1 | 3 실선 |
| targetPressure · 목표 압력 | P[4] | E0 | bar | `#844978` | 1 | 1.6 / 2 4 |
| targetFlow · 목표 유량 | P[5] | E2 | mL/s | `#7557a6` | 1 | 1.6 / 2 4 |
| scale · 저울 | P[6] | E1 | g | `#24786e` | 1 | 2.7 / 1 6 |
| boiler · 보일러 | T[1] | T0 | °C | `#a95923` | 1 | 2.1 실선 |
| group · 그룹헤드 | T[2] | T0 | °C | `#187a72` | 1 | 2.1 실선 |
| steam · 스팀 | T[3] + S[1] | T1 | °C | `#86508a` | 1 | 2.1 실선 |
| wandTarget · 스팀 목표 | S[2] | T1 | °C | `#78513c` | 0 | 1.6 / 2 4 |
| wandPower · 히터 출력 | S[3] | T2 | % | `#327895` | 1 | 2.1 실선 |

축 0은 왼쪽 바깥, 2는 왼쪽 안쪽, 1은 오른쪽입니다. 보일러와 그룹헤드는 같은 범위를 공유하고 스팀은 별도 범위를 씁니다. 같은 단위도 다른 패널 간에는 범위를 공유하지 않습니다. 각 축의 단위·숫자·세로 레일은 표시 중인 기준 시리즈 중 표에서 가장 앞선 항목의 색으로 그립니다. 기준 쪽이 없으면 비교 쪽 색을 씁니다. 목표만 보이면 목표 색으로 바뀝니다.

### 무게를 다루는 순서

1. 브라우저 기록은 P[3]을 사용합니다. 머신 기록에 유효한 복원 배열이 있으면 그 배열의 독립적인 10 Hz 시각을 사용합니다. 그 외에는 머신 P[3]을 사용합니다. 복원선을 별도 범례로 중복 표시하지 않습니다.
2. 곡선이 없고 **머신 최종 무게만** 있으면 `durationS ?? 마지막 P 시각`에 반지름 4의 점 하나와 ‘최종 무게’ 범례를 표시합니다. 0초와 잇지 않습니다. P[6]은 저울이 실제 보고한 값이므로 독립적으로 유지합니다.
3. 기준 무게의 마지막 행이 유효할 때만 끝 라벨을 붙입니다. 반지름 3.4, 녹색 굵은 글꼴, 종이색 외곽선 3px입니다. 오른쪽 잔여 폭이 68px 미만이면 점 왼쪽 7px, 아니면 오른쪽 7px에 둡니다. 위쪽 16px 이내라면 아래 16px, 그 외에는 위 7px입니다.
4. 예시의 마지막 추출 무게는 35.0 g이고 안정 무게는 36.2 g입니다. 선 끝은 35.0 g 그대로 두고 요약에 ‘안정 무게 36.2 g’을 표시합니다. 저울을 사용하지 않았을 때 유량으로 저울 선을 합성하지 않습니다.

## 4. 두 패널의 시간축과 눈금 계산

먼저 현재 기록과 비교 기록을 각각 정규화한 뒤 **한 번만** X축을 계산해 공유합니다. 패널마다 보이는 시리즈에 따라 Y축만 다시 계산합니다. 다음 JS 예시는 서로 이어서 실행할 수 있습니다. 입력은 ondocoffee 서버에서 유효성 검사를 마친 v1 객체입니다.

### 4.1 스팀과 온도 병합

분사 시작은 밸브 시계, 첫 온도 표본은 센서 시계입니다. 초반에 온도 수신이 늦어도 음영 시작은 바뀌지 않습니다. 분사가 끝난 뒤의 회복 표본도 선에는 포함합니다. 같은 구간에 T[3]와 S[1]이 모두 있으면 S[1]을 우선하고, 보일러와 그룹헤드에는 원래 T를 사용합니다.

```js
function graphTrack(d) {
  const ok = Number.isFinite;
  const P = d.points, T = d.temperatures;
  const last = rows => rows.at(-1)?.[0] ?? 0;
  const machine = d.source === "machine";
  const recovered = machine && d.recoveredGrams?.some(ok);
  let mass = recovered
    ? d.recoveredGrams.map((g,i) => [i / 10, g])
    : P.map(p => [p[0], p[3]]);
  const finalOnly = machine && !mass.some(p => ok(p[1])) && ok(d.weightG);
  if (finalOnly) mass = [[d.durationS ?? last(P), d.weightG]];

  const sessions = d.steam.filter(s => s.points.length)
    .sort((a,b) => a.offsetMs - b.offsetMs);
  const wand = [], spans = [], steamC = [];
  let i = 0;
  for (const s of sessions) {
    const at = ms => (s.offsetMs + ms) / 1000;
    const rows = s.points.map(([ms,c,goal,duty,level]) =>
      [at(ms), c, goal, duty, level]);
    const start = rows[0][0], end = last(rows);
    const stop = ok(s.durationMs) ? at(s.durationMs) : null;
    spans.push({opened: at(0), start, stop, last: end, durationMs: s.durationMs});
    while (i < T.length && T[i][0] < start) {
      steamC.push([T[i][0], T[i][3]]);
      i++;
    }
    while (i < T.length && T[i][0] <= end) i++;
    if (wand.length) wand.push([start,null,null,null,null]);
    for (const row of rows) {
      wand.push(row);
      steamC.push([row[0],row[1]]);
    }
  }
  for (;i < T.length;i++) steamC.push([T[i][0], T[i][3]]);
  const shotEnd = Math.max(last(P), last(mass));
  return {P,T,mass,finalOnly,steamC,wand,spans,shotEnd,
    end: Math.max(shotEnd, last(wand))};
}
```

이 예시에서 `mass`와 `steamC`는 [초, 값]으로 만든 두 열 배열입니다. 표의 원본 열 번호 대신 [1]을 읽습니다. `wand`는 목표·출력용입니다. 여러 세션은 시간순으로 처리하고 그 사이에 null 행을 넣어 무관한 두 분사를 잇지 않습니다. 일반적인 분리된 세션 기준이며, 겹치는 원본이 들어오면 같은 시간대의 샘플을 이중으로 그리지 않도록 별도 검증합니다.

### 4.2 좌표와 축의 범위

```js
const steps = [.1,.2,.5,1,2,5,10,15,20,30,45,60,90,120,180,240,300,600,900,1800];
const nice = n => steps.find(x => x >= n) ?? Math.ceil(n/60)*60;

function frame(tracks, clientWidth, expanded = false) {
  const W = Math.max(200,clientWidth);
  const D = Math.max(...tracks.map(t => t.end));
  const step = D > 180 ? 30 : D > 60 ? 10 : D > 15 ? 5 : 1;
  const from = Math.min(0,...tracks.map(t => Math.floor(t.spans[0]?.opened ?? 0)));
  const to = Math.max(D ? 5 : 30, Math.ceil(D/step)*step);
  const narrow = W < 350;
  const L = tracks.some(t => t.spans.length) ? (narrow ? 84 : 88) : (narrow ? 69 : 76);
  const R = W - (narrow ? 48 : 51);
  const top = 34, bottom = top + (expanded && W > 570 ? 264 : 216);
  const x = t => L + (t-from)*(R-L)/(to-from);
  const y = (v,[lo,hi]) => bottom - (v-lo)*(bottom-top)/(hi-lo);
  const tick = nice((to-from)/Math.max(2,Math.min(8,Math.floor((R-L)/52))));
  return {W,L,R,D,from,to,top,bottom,height:bottom+26,tick,x,y};
}

// lo, hi는 현재 켠 시리즈의 유효 표본 전체에서 구한 최솟값과 최댓값입니다.
// 같은 축을 쓰는 비교 기록의 값도 포함합니다.
function axisRange(panel, axis, lo, hi) {
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) return null;
  if (panel === "extraction") {
    const start = Math.min(0, Math.floor(lo));
    const size = Math.max([3,10,2][axis], (hi-start)/4);
    const step = size <= 4 ? Math.ceil(size) : nice(size);
    return [start, start + 4*step];
  }
  if (axis === 2) return [0,100];
  const step = nice(Math.max(.5,(hi-lo)*.36));
  const start = Math.floor(((lo+hi)/2-2*step)/step+.5)*step;
  return [start, start+4*step];
}
```

- `D`는 실제 선택 가능한 끝점이고 `to`는 눈금에 맞춘 화면 끝입니다. 브라우저 기록에서 `durationS`는 정지 시각일 수 있으므로 마지막 실측점과 구분합니다. 머신의 저장 시간에 0.1초가 더 들어 있어도 선을 늘리지 않습니다.
- X축 레이블은 `ceil((from−0.0001)/tick)`부터 정수 배수로 생성합니다. `j*tick ≤ to+0.0001`까지 그립니다. 기본은 소수 한 자리에서 끝의 0을 뺀 `5s` 형식입니다. `to ≥ 120`, tick ≥ 1인 양수·0은 분과 초를 두 자리로 표시합니다. 음수는 초로 유지합니다.
- Y축의 기본 최소 범위는 압력 0–12, 유량 0–8, 무게 0–40입니다. 최대 유량 9가 기록되면 축은 0–12가 됩니다. 12가 기계의 유량 한도라는 뜻은 아닙니다. 히터 축은 0–100% 고정입니다. 온도는 두 축의 실제 범위에 따라 움직입니다.
- SVG는 `viewBox="0 0 W height"`, `preserveAspectRatio="none"`, 폭 100%입니다. 일반 높이 **276px**, 크게 보기에서 폭이 570px 초과면 **324px**입니다. 모든 시리즈를 끈 경우에도 높이와 X축을 유지합니다.
- 눈금은 위아래 포함 가로선 5개입니다. 세로축의 숫자는 별도로 계산합니다. 압력·유량은 `N = min(상한−하한,20)`, 그 외는 `N = 8`입니다. 0부터 N까지 `값 = 하한 + (상한−하한) × j/N`입니다. `(j*4) % N !== 0`이면 보조 눈금입니다. **소수인 보조 눈금은 짧은 선만 남기고 숫자를 생략**합니다. 주요 눈금의 소수는 유지합니다. 0–100%에서는 0, 25, 50, 75, 100이 표시되고 12.5 등은 선만 보입니다.
- 선이 없는 축은 숨깁니다. 추출 패널이 전부 꺼지면 0–12 중립 축과 ‘표시할 항목을 선택하세요’를 남깁니다. 온도 자료가 있었으나 전부 끈 경우에도 패널을 유지합니다. 두 기록 모두 온도 시리즈가 없으면 온도 패널을 접고 ‘이 기록에는 시간별 온도가 없습니다.’를 표시합니다.

### 4.3 축 위치와 경로

`gap = W < 350 ? 33 : 37`입니다. 축 1의 레일은 `R+7`, 숫자는 레일 오른쪽 22px에 둡니다. 축 2의 레일은 `L−7`, 축 0은 축 2가 있으면 여기서 gap만큼 왼쪽입니다. 왼쪽 숫자는 레일에서 `min(22,rail/2)`만큼 왼쪽으로 옮깁니다. 축 0과 2가 모두 있으면 축 2의 숫자만 `gap/2`만큼 왼쪽에 둡니다.

```js
// 이 함수는 [초, 값]으로 정규화한 단일 시리즈를 받습니다.
function seriesPath(rows, f, range) {
  let d = "", previous = null;
  for (const [t,v] of rows) {
    if (!Number.isFinite(v)) { previous = null; continue; }
    d += previous === null || t-previous > 2 ? "M" : "L";
    d += f.x(t).toFixed(1) + " " + f.y(v,range).toFixed(1);
    previous = t;
  }
  return d;
}
```

원본 시각 순서대로 직선으로 연결합니다. 곡선 보간·이동평균·의미 없는 0 채우기를 하지 않습니다. 결측 뒤와 2초 초과 공백에서 경로를 재시작합니다. 한 점만 남으면 원을 그립니다. 0.29의 일부 구형 기록에는 2–4초 공백을 옅은 안내선으로 잇는 예외가 있지만 v1에는 판별에 필요한 sensorHz가 없습니다. ondocoffee에서는 기본적으로 공백을 유지합니다. 안내용 추정치를 측정값으로 저장하지 않습니다.

## 5. 그리는 순서와 이벤트 표시

| 순서 | 표현 |
|---|---|
| 1. 프리인퓨전 배경 | 두 패널에 기준 기록의 0초부터 PI 종료까지 `#f5ede2` 불투명도 0.65. brew에서는 생략합니다. |
| 2. 스팀 배경 | **온도 패널에만** 기준 기록의 분사 구간마다 `#b78ad8` 불투명도 0.13. 회복 구간을 칠하지 않습니다. |
| 3. 그리드·축 | 가로선 `#e2dfd5`, 맨 아래만 실선, 나머지 4 4 점선. 세로 레일 2px/0.20, 보조 눈금 길이 3px, 두께 1.4px/0.38. |
| 4. 시간 기준선 | 음수 시작이면 0초에 `#938d81`, 3 3. 스팀 시작과 종료는 `#86508a`, 1.1px, 5 4. 온도 패널에만 표시합니다. |
| 5. 시리즈 | 비교를 먼저 그리고 기준을 위에 얹습니다. fill none, linecap·linejoin round. 비교선은 1.6px/0.72, 일반 6 4, 목표 4 4 1 4. 기준 실측 끝에 r=2.8, 종이색 테두리 1px. 목표와 비교 곡선의 끝점은 생략합니다. |
| 6. PI 종료 | 두 패널에 기준 `#966030`, 1.1px, 6 3, 위쪽 r=3. 비교 `#515c73`, 1.1px, 2 3, 아래쪽 r=3. |
| 7. 라벨·커서 | 기준 무게의 마지막 실측값, 양쪽 패널의 선택선, 각 시리즈 표식과 하단 시간 배지 순서입니다. |

시리즈와 세로 이벤트 표시는 패널별 고유한 clipPath로 자릅니다. 경계는 `x=L−1, y=top−3, width=R−L+2, height=bottom−top+6`입니다. 축 숫자와 시간 배지는 바깥에서 표시합니다.

**PI 칩**은 에스프레소에서 양수인 `piEndS`가 있으면 ‘프리인퓨전 종료 5.0초’를 표시하고 누르면 두 커서가 정확히 그 지점으로 이동합니다. `null` 하나로 미실시·도중 종료·정보 없음은 구분할 수 없습니다. v1에서는 ‘프리인퓨전 정보 없음’으로 표시하고, 확정된 미실시 정보가 추가될 때만 ‘미실시’를 씁니다. 스마트 추출의 저압 구간을 PI로 추측하지 않습니다.

**스팀 칩**은 PI 옆에 ‘스팀 9.3초’를 표시합니다. 여러 번이면 ‘1차 스팀’, ‘2차 스팀’ 순서입니다. 시작·종료 칩은 만들지 않습니다. 시간이 없는 경우 ‘스팀 시간 미확인’으로 두고 종료선은 생략합니다. 원본 화면처럼 열린 구간을 마지막 측정점까지 임시로 칠하더라도 확정 분사 시간으로 계산하지 않습니다. v1에 회복 완료 상태나 정확한 회복 시간이 없으므로 해당 설명은 생략합니다. 히터 출력과 스팀 온도는 마지막 회복 표본까지 표시합니다.

## 6. 공통 디자인 규칙

ondocoffee의 기존 전역 토큰을 사용하되 아래 값과 충돌하는 부분은 그래프 컨테이너에서만 조정합니다. 부모에 이미 카드가 있으면 중복 테두리를 만들지 않습니다. 기본 글꼴은 **나눔스퀘어 네오 Regular 400 / Bold 700**입니다. 숫자는 `tabular-nums`를 사용합니다.

```css
.primus-traces {
  --bg: #f6f4ef;
  --paper: #fffefa;
  --ink: #302e29;
  --secondary: #6d695f;
  --muted: #8a887f;
  --line: #e5e2d9;
  --olive: #697653;
  --coffee: #78513c;
  --light: #edece3;
  --control-height: 44px;
  --control-radius: 7px;
  --card-radius: 12px;
  container-type: inline-size;
  min-width: 0;
  color: var(--ink);
  font: 14px/1.55 NanumSquareNeo, "Apple SD Gothic Neo", system-ui, sans-serif;
  font-variant-numeric: tabular-nums;
  accent-color: var(--olive);
}
.primus-traces *, .primus-traces *::before, .primus-traces *::after {
  box-sizing: border-box;
}
.primus-traces [hidden] { display: none !important; }
.primus-traces .traceArea {
  position: relative;
  cursor: crosshair;
  touch-action: pan-y;
  user-select: none;
  -webkit-user-select: none;
  -webkit-touch-callout: none;
}
.primus-traces .traceSvg {
  display: block;
  width: 100%;
  overflow: visible;
  font-size: 11px;
  fill: var(--secondary);
  pointer-events: none;
}
.primus-traces .traceLegend { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 9px; }
.primus-traces .traceLegend button {
  flex: 1 1 90px;
  min-width: 0;
  background: #faf9f5;
  border: 1px solid var(--line);
  color: var(--tone);
  border-radius: 7px;
  text-align: left;
  padding: 8px 10px 7px;
  line-height: 1.4;
}
.primus-traces .traceLegend button[aria-pressed="false"] {
  background: transparent;
  color: var(--secondary);
  border-style: dashed;
}
.primus-traces .traceHelp {
  display: grid;
  grid-template-columns: minmax(0,1fr) auto;
  align-items: center;
  gap: 8px;
}
.primus-traces .traceHelp button:disabled { visibility: hidden; }
@container (max-width: 600px) {
  .primus-traces .traceLegend button { padding: 7px 8px; }
}
@container (max-width: 470px) {
  .primus-traces .traceLegend { gap: 5px; }
  .primus-traces .traceLegend button { flex-basis: 28%; padding: 7px 6px; }
  .primus-traces .traceLegend:has(> button:nth-child(4):last-child) button { flex-basis: 42%; }
}
@container (max-width: 290px) {
  .primus-traces .traceLegend button { flex-basis: 42%; }
}
```

위 코드는 기본 뼈대입니다. 세부 상태는 아래와 원본 `traces.css`를 적용합니다. 앱의 기존 버튼·입력·dialog 규칙보다 높은 범위로 한정하고 다른 일지나 로스팅 그래프에는 적용하지 않습니다.

| 요소 | 치수와 상태 |
|---|---|
| 상세 카드 | 종이색, 테두리 1px, 반경 12px, 기본 여백 22px. 화면 폭 700px 이하 16px, 360px 이하 13px. 제목 20px/700, 모바일 18px. 메타 13px/400. |
| 비교·확대 | 왼쪽 비교 선택 최대 420px, 오른쪽 올리브색 44×44px 버튼과 흰 아이콘 18px. 둘 사이 10px, 아래 16px. 크게 보기에서는 비교 선택 최대 560px. |
| PI·스팀·비교 칩 | 최소 높이 40px, 반경 6px, 여백 5px 10px, 글자 12px, 간격 6px 10px. PI `#f5ede2 / #824e23`, 스팀 `#ebdef4 / #724275`, 비교 `#ebedf2 / #515c73`. |
| 그래프 제목 | 16px/700, 아래 6px. 두 번째 패널 위 18px, 가로 경계 1px, 안쪽 위 16px. |
| 단위 배지 | 상단 y=2, 높이 19px, 반경 5px. bar 폭 24, mL/s 31, 나머지 22px. 글자 11px, 계열색 채움 0.055, 테두리 0.28. |
| 숫자 | 주요 눈금 12px/700, 컨테이너 650px 이상 13px, 분할 수 16 초과 10.5px. 보조 눈금은 0.92em/400. Y 라벨 baseline y+4, X 라벨 bottom+19. |
| 범례 | 계열별로 `--tone` 설정. 위 12px/700, 아래 14px/700, 간격 4px. 비교값은 세 번째 줄 12px. 폭 600px 이하면 주 수치 13px. 이름 앞 선 13px, 목표·저울은 점선. 켜짐은 체크, 꺼짐은 빈 원·점선 테두리·회색 수치. 취소선은 쓰지 않습니다. |
| 시간 이동 | 위 여백 15px, 시간 라벨 최소 65px, 높이 40px의 range, 간격 12px. 아래 안내와 ‘모두 켜기’는 같은 줄에 두고 비활성 버튼 자리도 유지합니다. 별도 ‘해제’, 배율 및 스팀 다운로드 버튼은 두지 않습니다. |
| 크게 보기 | 폭 min(1170px,97vw), 최대 높이 96dvh, 좌우 24px. 화면 폭 700px 이하면 100vw, 최대 높이 100dvh, 좌우 12px. 닫기 40px, 상단 고정. 기존 팝업 안에서 열 때 부모 스크롤도 잠그고 마지막 팝업을 닫을 때 원래 위치로 복귀합니다. |

## 7. 터치·슬라이더·비교 동작

1. 초기에는 선택선 없이 ‘마지막 값’을 보여줍니다. 비교 중이면 ‘각 종료값’을 보여주고 각 추출은 자기 종료점, 스팀 온도·목표·출력은 각 시계열의 마지막 시각을 읽습니다. **기본 상태**와 **사용자가 우측 끝을 선택한 상태**를 구분합니다.
2. 두 SVG 위에 각각 하나의 `.tracePin`을 두고 공통 상태 `cursor = null | 초`로 제어합니다. 선택선 폭 1px, 색 `#544f45c9`, 세로 범위 top부터 bottom까지입니다. 선택 시점의 데이터는 9px 원, 흰색 2px 테두리, 계열색 외곽선 1px입니다. 비교 원은 종이색 안쪽과 계열색 테두리를 씁니다.
3. 시간 배지는 선 아래 14px, 11px/700, 진한 잉크색 배경과 흰 글씨입니다. X거리 42px 미만의 시간 눈금 글자만 일시적으로 숨깁니다. 왼쪽·오른쪽 축 레일의 세로 막대와 r=3.4 원은 같은 시점의 기준 계열 수치로 이동합니다. 결측이면 원과 막대도 숨깁니다.
4. 범례를 누르면 해당 시리즈의 기준과 비교를 동시에 전환합니다. `aria-pressed`를 동기화하고 에스프레소와 브루잉의 숨김 목록은 따로 기억합니다. 범례와 숫자는 유지합니다. ‘모두 켜기’는 현재 모드만 초기화합니다. 출처가 둘 다 결측인 계열은 버튼 자체를 만들지 않습니다.
5. 비교 목록은 같은 모드의 다른 기록을 보여줍니다. 선택하면 기준·비교 이름, 선 모양, ‘비교 해제’를 표시합니다. 시작 0초를 맞추고 짧은 추출을 늘리지 않습니다. 두 그래프의 X축과 같은 단위 Y축은 두 기록을 함께 계산합니다. 비교 기록의 스팀 곡선은 점선으로 그리되 음영과 스팀 시간 칩은 기준 기록만 사용합니다.
6. 그래프 확대는 같은 DOM과 상태를 옮기는 방식이 좋습니다. 크기 변경 시 `ResizeObserver`로 실측 폭이 바뀐 경우만 재계산합니다. 닫을 때 비교·숨김·시점·스크롤을 보존하고 확대 버튼으로 포커스를 돌려줍니다.

### 시점 계산 예시

```js
function pointerTime(clientX, rect, f) {
  const px = (clientX-rect.left)*f.W/rect.width;
  const t = f.from + (px-f.L)*(f.to-f.from)/(f.R-f.L);
  if (t >= f.D) return f.D;
  return Math.max(f.from, Math.min(f.D, Math.round(t*10)/10));
}
function scrubTime(value, f) {
  const max = Math.ceil(f.D*10)/10;
  return Number(value) >= max ? f.D : Math.min(f.D, Math.max(f.from, Number(value)));
}
```

- range의 min은 from, max는 `ceil(D*10)/10`, step은 0.1입니다. input뿐 아니라 **pointerup에서도 우측 끝이면 D를 다시 선택**합니다. Safari에서 이미 오른쪽에 있는 손잡이를 누르면 input이 발생하지 않을 수 있습니다. 시점 0도 선택 상태이므로 `cursor !== null`을 사용합니다.
- 터치는 주 포인터만 허용하고 `setPointerCapture`를 사용합니다. 손을 떼어도 선택선은 남습니다. 취소·캡처 상실 시 드래그 상태만 해제합니다. 위아래 페이지 스크롤을 허용합니다. 화살표 ±0.1초, Shift와 화살표 ±1초, Home 시작, End 실제 끝, Escape 선택 해제입니다. PI 버튼은 0.1초로 반올림하지 않고 정확한 원본 시간을 선택합니다.
- 선택 시 각 시리즈의 시각 배열에서 이진 탐색으로 양쪽 이웃을 찾습니다. 실제로 측정된 쪽을 사용하고 동률이면 앞쪽을 택합니다. 브라우저 10 Hz 에스프레소는 ±0.051초, 머신 기록은 ±0.25초, 브루잉·스팀은 ±0.75초가 기준입니다. v1에는 sensorHz가 없으므로 불규칙한 구형 온도·저울은 ±0.75초까지 허용하되 명시적인 결측 구간은 유지합니다. 선택한 시간이 해당 기록의 종료보다 0.001초 이상 늦으면 그 계열은 ‘—’입니다. 스팀 목표와 출력은 각 세션의 첫 표본과 마지막 표본 사이에서만 읽습니다.
- `role="slider"`, `tabindex="0"`, aria-valuemin/max/now와 현재 시각·수치를 요약한 aria-valuetext를 설정합니다. 같은 0.1초 시점에 반복되는 포인터 이벤트는 건너뜁니다. 드래그 중에는 선 전체를 다시 만들거나 Firestore를 호출하지 않고 선택선·마커·레일·범례 숫자만 갱신합니다.

## 8. 완료 기준

### 재현용 수치

예시 `shot.json`은 추출 30.0초, PI 종료 5.0초, 밸브 열림 22.5초, 실제 분사 9.3초, 회복까지 마지막 스팀 표본 36.25초입니다. 아래 숫자는 **그래프 컨테이너 안쪽 폭 720px** 기준입니다. 화면 폭과 구분하세요.

| 점검 | 기대 결과 |
|---|---|
| 좌표계 | L=88, R=669, top=34, bottom=250, 높이 276. X 범위 0–40초, 5초마다 숫자. |
| 추출 축 | 압력 0–12, 유량 0–8, g 0–40. 9bar의 y는 88, 35g은 61. |
| 온도 축 | 보일러·그룹헤드 90–98°C, 히터 0–100%, 스팀 160–180°C. |
| PI | 두 패널 x=160.625에 기준 종료선. 버튼을 누르면 둘 다 5.0초를 선택합니다. |
| 스팀 | 온도 패널 x≈414.81–549.90만 연보라색입니다. 31.8초 이후 회복선은 남고 음영은 끝납니다. |
| 끝점 | 추출 무게 35.0g에서 곡선이 끝납니다. 요약은 36.2g입니다. 슬라이더 max=36.3, 실제 선택은 36.25초, x≈614.53입니다. 배지는 36.3초이며 추출 계열은 ‘—’, 스팀은 175.0°C입니다. |
| 비교 | `compare.json`의 PI는 4.0초, 종료는 27.0초입니다. 28초를 선택하면 비교 압력은 ‘—’이며 기준 압력은 남습니다. |

### 다음 경우도 확인하세요

- [ ] 목표 압력에서 목표 유량으로 전환할 때 두 목표를 분리하고 없는 구간을 0까지 잇지 않습니다.
- [ ] 머신에 최종 무게만 있으면 점 하나, 복원 곡선이 있으면 10 Hz 선 하나가 보입니다. 저울 0.0g과 결측 ‘—’를 구분합니다.
- [ ] 브루잉은 ‘주입량’을 사용하고 PI 칩이 없습니다. 2분 이상 기록은 분·초 눈금으로 바뀝니다.
- [ ] 스팀이 추출보다 먼저 시작하면 음수 시간과 0초 기준선이 표시됩니다. 두 번 분사하면 각 구간 사이 음영과 목표·출력 연결선이 끊깁니다.
- [ ] 모든 항목을 꺼도 패널 높이가 유지됩니다. 다시 켜기, 비교 해제, 오른쪽 끝 누르기와 확대·복귀가 작동합니다.
- [ ] 320·390·820·1024px와 iPad 분할 화면에서 가로 스크롤이 없고 팝업 뒤의 일지 화면이 움직이지 않습니다.
- [ ] 로그인 계정 변경, 원본 삭제, 출처 전환, 비교 요청 지연 중에도 이전 그래프를 잘못 표시하지 않습니다. 기록 열람과 비교는 읽기 전용이며 일지와 원두 재고를 변경하지 않습니다.
- [ ] Firestore 수신 본문에 진단 로그·펌프 제어·네트워크 정보가 없고 앱 로그에도 인증 토큰과 원본 JSON을 남기지 않습니다.

## 9. 원본 코드 찾아보기

기준 커밋은 `d7a43b9c7b8e64a09f4473522f0c3ba733b4c867`입니다. **main에는 배포용 파일이 있으므로 아래 고정 링크를 사용하세요.** 렌더링 로직을 가져올 때 머신 전용 전역 변수와 저장소 대신 선택한 v1 기록을 인자로 전달합니다.

- [축·눈금·색상·경로·패널 좌표 — traces.js 225–542](https://github.com/JaeyeongJang/Primus-Custom/blob/d7a43b9c7b8e64a09f4473522f0c3ba733b4c867/firmware/dashboard/traces.js#L225-L542)
- [비교·범례·슬라이더·선택선 — traces.js 543–893](https://github.com/JaeyeongJang/Primus-Custom/blob/d7a43b9c7b8e64a09f4473522f0c3ba733b4c867/firmware/dashboard/traces.js#L543-L893)
- [스팀 시각 변환과 온도 병합 — steam.js](https://github.com/JaeyeongJang/Primus-Custom/blob/d7a43b9c7b8e64a09f4473522f0c3ba733b4c867/firmware/dashboard/steam.js#L85-L130)
- [그래프 CSS](https://github.com/JaeyeongJang/Primus-Custom/blob/d7a43b9c7b8e64a09f4473522f0c3ba733b4c867/firmware/dashboard/traces.css) · [공통 디자인 토큰](https://github.com/JaeyeongJang/Primus-Custom/blob/d7a43b9c7b8e64a09f4473522f0c3ba733b4c867/firmware/dashboard/base.css)
- [배포된 0.29의 전송 필드](https://github.com/JaeyeongJang/Primus-Custom/blob/d7a43b9c7b8e64a09f4473522f0c3ba733b4c867/firmware/dashboard/ondo.js#L124-L152) · [v1 API와 저장 명세](https://github.com/JaeyeongJang/Primus-Custom/blob/d7a43b9c7b8e64a09f4473522f0c3ba733b4c867/ondo/Primus-OndoCoffee-Firestore.md)
