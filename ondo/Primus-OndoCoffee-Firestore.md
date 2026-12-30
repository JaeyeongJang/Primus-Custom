# ondocoffee 개발 요청 · 프리머스 추출 기록 연동 v1

대상 사이트는 **https://ondocoffee.kro.kr**입니다. 프리머스 로컬 웹과 머신 쪽 변경은 개발 소스에 준비되어 있습니다. 기존 0.28 배포본에는 이 기능이 없습니다. 이 문서의 예시 계정·호스트·키는 모두 가상 값입니다.

## 1. 완료할 사용자 흐름

1. ondocoffee에 Google로 로그인하고 **계정 설정 → 프리머스**에서 머신의 로컬 HTTPS 주소를 등록합니다. 주소 수정, 일회용 코드 발급, 연결 상태·최근 수신 시각 확인, 브라우저별 연결 해제와 주소 삭제를 지원해 주세요.
2. 같은 아이패드에서 프리머스를 열고 **머신 정보 → ondocoffee 연동**의 주소를 복사할 수 있습니다. ondocoffee에서 발급한 코드를 이곳에 붙여넣고 표시되는 계정을 확인하면 연결됩니다. Safari 일반 탭과 홈 화면 앱은 저장소가 다를 수 있습니다. 실제 사용하는 쪽에서 연결합니다.
3. 이후 새 추출은 프리머스가 로컬에 저장한 뒤 대기 상태에서 전송합니다. 이전 기록은 프리머스의 **추출 기록 → ondocoffee에 보내기**로 선택합니다. ondocoffee가 켜져 있을 필요는 없습니다.
4. ondocoffee의 **추출 기록**에서 머신 전원을 끈 뒤에도 목록과 그래프를 봅니다. **커피 일지 → 작성·수정 → 프리머스 기록 선택**에서 한 건을 연결합니다. 일지에 첨부된 추출은 상세 그래프로 다시 열 수 있어야 합니다.

**범위**는 추출 기록과 그 추출에 연결된 스팀 곡선입니다. 스팀 단독 기록, 프로필 원본, 머신 설정, PIN, 인증서, 조작 권한 및 장비 제어 기능은 포함하지 않습니다. 일지 작성과 원두 재고 차감은 사용자가 일지를 저장할 때만 기존 로직으로 처리합니다.

## 2. 역할과 기존 프로젝트 접점

| 위치 | 구현할 내용 |
|---|---|
| ondocoffee `page/index.html`, `page/assets/js/app.js` | 기존 `#account-dialog`에 프리머스 설정을 추가합니다. 추출 목록과 그래프를 구현하고 `openLog`, `#log-form` 제출, 상세 보기와 수정 시 첨부 정보를 유지합니다. |
| ondocoffee `page/assets/js/sync.js` 및 저장 모듈 | Firebase 계정의 UID별로 접근합니다. 기존 일지 저장·동기화·내보내기·복원에서 `primusShot` 필드가 사라지지 않게 합니다. 계정 전환과 로그아웃 때 이전 계정의 구독과 메모리 캐시를 비웁니다. |
| ondocoffee `functions/api/primus/` | 아래 3개 외부 API와 로그인 사용자 전용 주소 등록·코드 발급·해제 API를 구현합니다. 현재 `page/_routes.json`의 `/api/*` 범위에 포함됩니다. |
| ondocoffee Firestore | 서버에서 추출을 저장합니다. 사용자별 읽기 권한, 비공개 연결 정보, 계정 삭제 처리와 문서 크기 제한을 반영합니다. |
| 프리머스 측 구현 | `firmware/dashboard/ondo.js`가 계정 연결, 전송용 데이터 선별, IndexedDB 전송 대기 및 재시도를 담당합니다. 머신에서 제공하는 추출 식별자와 저장 슬롯 변경 정보로 웹·머신 기록을 연결합니다. |

프리머스 웹 → ondocoffee HTTPS API → Firestore 순으로 동작합니다. **ondocoffee 서버는 머신의 .local 주소에 접속하지 않습니다.** 이 주소는 로컬 네트워크에 있는 기기를 구분하고 브라우저 요청의 출처를 검증하는 데 씁니다. 웹에 Firebase 관리 권한을 배포하지 않습니다.

## 3. 주소 등록 및 인증

### ondocoffee 내부 API 제안

아래 내부 경로는 ondocoffee 측에서 조정할 수 있습니다. 모든 관리 요청에 기존 로그인 사용자의 Firebase ID 토큰을 보내고, 서버에서 프로젝트·발급자·대상·서명·만료를 확인해 UID를 결정합니다. 요청 본문의 UID는 사용하지 않습니다.

| 경로 예시 | 동작 |
|---|---|
| `POST /api/primus/machines` | 주소·표시 이름 등록. 같은 계정의 같은 주소에는 기존 machineId를 돌려줍니다. |
| `POST /api/primus/codes` | 본인 소유 machineId를 확인한 뒤 일회용 코드를 발급합니다. 만료 시간과 복사 버튼을 표시합니다. |
| `GET /api/primus/machines` | 마스킹한 계정·기기 이름, 연결별 linkId, 상태와 최근 전송 시각을 반환합니다. 토큰은 반환하지 않습니다. |
| `POST /api/primus/revoke` | 선택한 연결을 즉시 철회합니다. 주소 변경·삭제 시 기존 연결과 미사용 코드도 모두 무효화합니다. 기존 추출 기록과 일지는 별도 삭제 동의까지 유지합니다. |

- 예시 주소는 `https://primus-1234abcd.local`입니다. 전체 QR 주소를 붙여넣을 때는 `/`, `/a/`, `/a/check.html`, `/a/primus.html` 경로만 허용하고 URL 파서로 `origin`만 보관합니다. 사용자 정보, 쿼리, 해시, 비표준 포트는 거부합니다.
- 정규화 후 허용 형식은 `^https://primus-[0-9a-f]{8}\.local$`입니다. 주소는 소유권 증명이 아닙니다. 같은 주소를 다른 계정으로 임의 이전하지 마세요. 주소를 변경해 다른 물리 머신을 등록할 때는 기존 머신과 별도 machineId를 사용하세요.
- 발급 코드는 암호학적 난수 16바이트 이상을 Base64URL 무패딩으로 인코딩한 22~128자입니다. 대소문자를 구분하며 유효 시간은 5분을 권장합니다. 새 코드 발급 시 이전 미사용 코드를 무효화합니다.
- 코드와 장기 토큰 원문은 응답할 때만 사용하고 서버에는 해시와 만료·철회 상태를 저장합니다. 코드 사용과 연결 발급은 트랜잭션으로 처리해 중복 사용을 방지합니다. 요청 횟수 제한과 만료 검사를 적용합니다. 만료 정리 작업과 별개로 매 요청에서 유효성을 검사합니다.
- 토큰은 한 사용자·머신·브라우저 연결에 한정합니다. 추출 업로드와 자기 연결 해제만 허용합니다. 코드 교환 후 사용자가 계정 확인을 취소하면 토큰은 로컬에 저장되지 않습니다. 한 번도 사용하지 않은 연결의 정리 정책을 두세요.
- 코드·토큰을 URL, 액세스 로그, 오류 본문, 클라이언트 분석 도구에 남기지 마세요. 서버용 Firestore 쓰기 자격은 Cloudflare의 비공개 환경 설정으로 관리합니다.

## 4. 프리머스가 호출하는 고정 API

다음 세 경로와 필드명은 프리머스 구현과 일치해야 합니다. 호스트는 `https://ondocoffee.kro.kr`이며 후행 슬래시나 다른 주소로의 리디렉션은 허용하지 않습니다.

### 공통 HTTP 및 CORS

- `POST`와 `OPTIONS`를 지원합니다. 요청과 응답은 UTF-8 JSON입니다. 캐시는 `Cache-Control: no-store`로 설정합니다. 프리머스는 쿠키를 전송하지 않으며 요청 제한 시간은 15초입니다.
- 사전 요청은 Authorization 본문 없이 옵니다. 유효한 로컬 origin 형식을 확인하고 204로 응답하세요. 실제 POST 시에는 코드 또는 토큰에 묶인 등록 주소가 Origin과 정확히 같아야 합니다. 허용된 origin에는 오류 응답에도 CORS 헤더가 필요합니다.
- 아래처럼 검증한 실제 origin을 반환합니다. 관리 API에는 이 교차 출처 허용을 적용하지 마세요.

```http
Access-Control-Allow-Origin: https://primus-1234abcd.local
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Headers: Content-Type, Authorization
Vary: Origin
Cache-Control: no-store
```

### A. POST /api/primus/pair

Authorization 헤더 없이 일회용 코드와 주소를 보냅니다. 등록 주소, 요청 Origin, 본문 origin을 모두 대조합니다.

```json
{"version":1,"code":"EXAMPLE_code_1234567890","origin":"https://primus-1234abcd.local"}
```

성공 응답 예시

```json
{
  "version": 1,
  "origin": "https://primus-1234abcd.local",
  "linkId": "example_link_12345678",
  "account": "ja***@example.com",
  "token": "EXAMPLE_ONLY_write_grant_replace_with_random_bytes_0123"
}
```

- `linkId`는 16~80자, `token`은 43~256자입니다. 둘 다 영문 대소문자·숫자·밑줄·하이픈만 허용합니다. 토큰은 최소 32바이트 난수로 발급하세요.
- `account`는 사용자가 연결 계정을 구분할 수 있는 1~80자의 마스킹된 이름입니다. 제어 문자와 방향 전환 문자를 제외합니다. 이메일 전체나 Firebase ID 토큰을 반환할 필요가 없습니다.
- 잘못된 주소·코드, 만료, 재사용은 400 또는 403으로 응답합니다. 계정 존재 여부가 노출되지 않도록 동일한 안내를 사용합니다.

### B. POST /api/primus/shots

`Authorization: Bearer <pair에서 발급한 token>`을 사용합니다. 서버는 토큰과 등록된 origin에서 UID 및 machineId를 찾습니다. 한 요청은 한 추출의 한 출처에 해당합니다.

아래는 행 수를 줄인 유효한 요청 예시입니다. 첫 전송과 재시도의 데이터 형식이 같습니다.

```json
{
  "version": 1,
  "shotKey": "espresso-175-42-2000",
  "source": "browser",
  "mode": "espresso",
  "methods": ["smart"],
  "profile": "스마트 추출",
  "startedAtMs": 1798562638973,
  "durationS": 30,
  "weightG": 36.2,
  "weightSource": "settled",
  "targetG": 36,
  "targetS": 30,
  "temperatureC": 92,
  "smart": true,
  "piEndS": 5.1,
  "partial": false,
  "points": [[0,0,0,0,0,null,0],[5.1,3,2,1,3,null,1],[30,8.8,2,35,9,null,35]],
  "temperatures": [[0,96,92,174],[30,95,91,173]],
  "recoveredGrams": null,
  "steam": [{"offsetMs":12000,"durationMs":6000,"points":[[0,175,175,10,5],[6000,172,175,100,5]]}]
}
```

**Firestore 쓰기가 완료된 뒤에만** 200과 아래 JSON을 반환합니다. 이미 같은 데이터를 저장한 재시도도 같은 성공 응답을 반환합니다. 프리머스는 세 필드를 대조한 뒤 대기열에서 제거합니다.

```json
{"saved":true,"shotKey":"espresso-175-42-2000","source":"browser"}
```

| 필드 | 규칙 |
|---|---|
| `shotKey` | 새 기록은 `espresso-부팅식별값-세션번호-시작틱` 또는 `brew-부팅식별값-세션번호-시작틱`입니다. 구성 숫자는 10진수입니다. 이전 기록은 `slot-위치-번호-변경값` 또는 `local-시각밀리초`입니다. 문서 경로에 넣기 전 `^[a-z0-9-]{1,96}$`를 확인합니다. |
| `source` | `browser`는 웹 수신 기록, `machine`은 머신에 저장된 기록입니다. 같은 추출이라도 별도 요청으로 올 수 있습니다. |
| `mode`, `methods` | `espresso` 또는 `brew`. 방법 배열은 `smart`, `profile`, `paddle_pressure`, `paddle_flow`, `brew`의 실제 순서입니다. 전환 시 여러 항목이 올 수 있습니다. 판별할 수 없으면 빈 배열입니다. |
| `profile`, `smart`, `partial` | 표시 이름 160자 이내, 스마트 여부와 일부 데이터 누락 여부입니다. 이름은 textContent로 표시합니다. |
| `startedAtMs` | 브라우저에서 추출을 처음 관측한 기기 시각입니다. Unix 밀리초이며 머신 저장 기록은 null입니다. 실제 시작과 관측 사이에 차이가 있을 수 있습니다. |
| `durationS`, `weightG`, `weightSource` | 초와 g 단위입니다. `settled`는 안정 무게, `stop`은 정지 무게, `archive`는 머신 기록, `display`는 표시값, `poured`는 브루잉 주입량입니다. 측정 근거를 함께 표시합니다. |
| `targetG`, `targetS`, `temperatureC`, `piEndS` | 목표 무게·시간, 설정 온도, 프리인퓨전 종료 초입니다. 정보가 없으면 null입니다. 값이 없는 항목에 현재 머신의 설정을 대입하지 마세요. |
| `points` | 각 행은 [경과 초, 압력 bar, 유량 mL/s, 추출량 g, 목표 압력 bar, 목표 유량 mL/s, 저울 g]입니다. 브루잉의 추출량 열은 누적 주입량입니다. |
| `temperatures` | [경과 초, 보일러 ℃, 그룹헤드 ℃, 스팀 ℃]입니다. 미수집 시 빈 배열입니다. |
| `recoveredGrams` | 과거 기록에 연결된 무게 곡선입니다. 배열이면 i번째 무게는 i/10초에 해당합니다. 나머지는 null입니다. |
| `steam` | 연결된 스팀 세션 배열입니다. offsetMs는 추출 시작 대비 상대 시각으로 음수도 가능합니다. durationMs는 실제 스팀 시간이며 모르면 null입니다. points의 행은 [스팀 경과 ms, 온도 ℃, 목표 ℃, 히터 %, 단계]입니다. 회복 구간을 분사 시간에 더하지 마세요. |

측정값은 유한한 숫자 또는 null입니다. 0과 null을 구분합니다. 시간은 같은 값이 연속할 수 있으며 경과 시간의 역행은 거부합니다. 타임스탬프가 비어 있는 기록은 ‘추출 시각 미상’으로 표시합니다. 클라우드 수신 시각은 별도 필드로 관리하세요.

### C. POST /api/primus/unlink

같은 Bearer 토큰으로 `{"version":1}`을 전송합니다. 해당 연결만 철회하고 200과 `{"revoked":true}`를 반환합니다. 프리머스는 로컬 요청으로 연결을 끊으면 로컬 토큰과 전송 대기열을 제거하고 기존 추출 기록을 유지합니다. 오프라인 해제에 대비해 ondocoffee 계정에서도 발급 목록을 보고 철회할 수 있게 합니다.

### 응답 오류와 재시도

| 응답 | 프리머스 동작 |
|---|---|
| 401 또는 403 | 전송을 멈추고 연결 상태를 확인하도록 안내합니다. |
| 400, 413, 422 | 해당 기록을 대기열에 보존하고 다음 기록으로 넘어갑니다. 사용자가 다시 시도할 수 있습니다. |
| 429, 5xx, 네트워크 단절, 응답 유실, 잘못된 성공 응답 | 동일 키로 재시도합니다. 실패 후 기본 대기 시간은 5초에서 최대 5분까지 늘어납니다. |
| 본문 크기 | UTF-8 JSON 768 KiB 이하입니다. 서버에서도 스트림 읽기 한도, 배열 길이와 타입을 검증하세요. |


## 5. Firestore 설계와 중복 방지

아래 문서 구조를 권장합니다. 저장소 내부 경로는 ondocoffee에서 변경해도 됩니다. API v1 규격은 유지해 주세요.

```text
users/{uid}/primusMachines/{machineId}
users/{uid}/primusShots/{machineId}__{shotKey}
users/{uid}/primusShots/{machineId}__{shotKey}/samples/browser
users/{uid}/primusShots/{machineId}__{shotKey}/samples/machine
users/{uid}/logs/{logId}
primusPairCodes/{codeDigest}
primusGrants/{tokenDigest}
```

- machineId는 서버가 생성하고 연결을 다시 발급해도 같은 머신이면 유지합니다. 연결마다 변경되는 linkId를 추출 문서 ID에 쓰면 중복됩니다.
- 머신 문서는 주소·표시명·활성 상태·최근 수신 시각 등 공개 가능한 본인용 정보만 담습니다. 코드·토큰의 검증 정보는 서버 전용 문서에서 관리합니다.
- 추출 문서는 목록에 필요한 값과 `firstReceivedAt`, `updatedAt`, `sortAt`, `sources`, `preferredSource`만 저장합니다. `sortAt`은 관측 시각이 있을 때는 그 시각, 없을 때는 최초 수신 시각입니다. 동일 요청을 반복해도 최초 수신 시각을 유지합니다.
- **Firestore는 배열 안에 배열을 직접 저장할 수 없습니다.** 수신 데이터의 행 배열은 검증 후 `samples/{source}` 문서의 `payloadJson` 문자열로 직렬화하고 해당 필드의 색인을 제외합니다. 문서당 1 MiB 제한을 고려해 직렬화 후 크기를 확인하세요. 목록에서 이 문서를 모두 읽지 마세요.
- 서버 트랜잭션에서 권한·철회 여부와 기존 요약 및 해당 출처를 읽고, 사용 가능한 더 좋은 표본을 보존하면서 요약과 상세를 함께 반영합니다. 같은 키의 재전송은 정상이므로 충돌 오류로 응답하지 않습니다. 같은 출처에 새로운 스팀 데이터가 도착하면 이전 곡선이 사라지지 않게 갱신합니다.
- 한 키에 두 출처가 있으면 브라우저의 상세 시간축·온도·스팀, 머신이 가진 보완 데이터를 함께 유지합니다. 안정 무게를 우선합니다. 늦게 도착한 간략한 머신 기록으로 기존의 관측 시각, 안정 무게나 그래프를 지우지 마세요. 어느 쪽이 먼저 도착해도 목록은 한 건입니다.
- 식별자 없는 구버전과 메타데이터 저장에 실패한 기록은 별도 키를 사용합니다. 무게·프로필명이나 시각이 비슷하다는 이유만으로 합치지 않습니다.
- 기존 `firestore.rules`의 사용자별 recipes, beans, logs 및 notebook 규칙을 유지하고 새 경로를 별도로 추가합니다. 서버에서 검증한 쓰기만 허용하고 클라이언트에는 본인 기록의 읽기만 허용합니다. 다른 경로의 더 넓은 허용 규칙이 중첩되지 않는지 확인하세요.

```text
// 기존 match /databases/{database}/documents 내부에 추가할 예시
match /users/{uid}/primusMachines/{machineId} {
  allow read: if request.auth != null && request.auth.uid == uid;
  allow write: if false;
}
match /users/{uid}/primusShots/{shotId} {
  allow read: if request.auth != null && request.auth.uid == uid;
  allow write: if false;
  match /samples/{source} {
    allow read: if request.auth != null && request.auth.uid == uid;
    allow write: if false;
  }
}
match /primusPairCodes/{id} { allow read, write: if false; }
match /primusGrants/{id} { allow read, write: if false; }
```

서버의 서비스 계정은 Firestore 규칙과 별도로 IAM 권한을 사용합니다. 요청에서 임의의 문서 경로를 받지 말고 서버가 검증한 소유자와 식별자로 경로를 구성하세요. 회원 탈퇴와 기록 삭제 시 samples 하위 문서, 비공개 연결과 코드까지 정리합니다. 상위 문서만 삭제하면 하위 컬렉션은 남습니다.

## 6. 추출 기록 화면과 일지 연결

### 목록과 상세

- 기존 ondocoffee 공통 디자인을 사용합니다. 머신·에스프레소·브루잉 필터를 두고 `sortAt` 내림차순으로 20건씩 조회합니다. 동률은 문서 ID까지 사용해 페이지를 넘깁니다.
- 요약 카드에는 프로필명, 날짜, 방식, 시간, 무게와 누락 표시를 둡니다. 상세를 열었을 때만 해당 출처의 samples를 조회합니다.
- 추출 그래프는 압력·유량·무게와 목표값을 표시합니다. 온도 그래프에는 보일러·그룹헤드·스팀 및 스팀 사용 구간을 표시합니다. null을 0으로 그리거나 긴 누락 구간을 임의로 채우지 않습니다.
- 스팀의 가로축은 `(offsetMs + row[0]) / 1000`초입니다. 분사 구간의 끝은 `(offsetMs + durationMs) / 1000`초입니다. 스팀이 추출보다 늦게 끝나면 온도 그래프의 표시 범위를 늘립니다. 프리인퓨전 종료는 piEndS가 유효할 때만 표시합니다.

### 커피 일지 작성·수정

1. `#log-dialog`에 ‘프리머스 기록 선택’을 추가합니다. 목록을 검색하고 상세를 미리 본 뒤 한 건을 선택하거나 교체·해제할 수 있게 합니다.
2. 사용자가 선택한 항목은 폼 임시 상태로 보관합니다. 일지를 저장할 때만 `users/{uid}/logs/{logId}`의 선택적 `primusShot` 필드에 반영합니다. 취소하면 기존 연결을 유지하고 새 일지 열기 시 이전 선택을 초기화합니다.
3. 기존 `#log-form` 제출 코드가 새 log 객체를 구성하므로 수정 후에도 이 필드가 유지되게 명시적으로 포함합니다. 기존 원두, 로스터리, 평가, 메모, 레시피를 덮어쓰지 않습니다. 선택만으로 원두 재고가 차감되거나 일지가 중복 생성되면 안 됩니다.
4. 연결된 원본을 지운 경우 요약 스냅샷과 ‘원본 기록 없음’을 표시합니다. 일지에서 연결을 해제해도 원본 추출은 남깁니다. 계정이 다른 일지의 참조를 따라가지 않습니다.

```json
{
  "primusShot": {
    "v": 1,
    "machineId": "exampleMachine",
    "shotKey": "espresso-175-42-2000",
    "snapshot": {
      "profile": "스마트 추출",
      "mode": "espresso",
      "startedAtMs": 1798562638973,
      "durationS": 30,
      "weightG": 36.2,
      "weightSource": "settled"
    }
  }
}
```

일지 문서에 전체 곡선이나 자격 증명을 복제하지 않습니다. 공유 링크와 내보내기에는 사용자 동의 없이 머신 주소, 비공개 참조와 원본 기록이 노출되지 않도록 합니다.

## 7. 인수 시험과 배포 순서

| 상황 | 합격 기준 |
|---|---|
| 계정 연결 | 등록한 주소에서는 코드가 한 번만 동작합니다. 다른 Origin·계정, 만료·재사용 코드, 잘못된 토큰은 거부됩니다. |
| 업로드 | 위 예시 JSON을 두 번 보내도 추출 문서 하나와 browser 상세 하나가 존재합니다. 열람자 UID를 바꾸면 읽을 수 없습니다. |
| 같은 샷의 두 출처 | 같은 shotKey의 machine과 browser를 순서를 바꿔 보내도 한 카드만 보입니다. 온도·안정 무게와 시각은 유지됩니다. |
| 오프라인과 복구 | 첫 요청 저장 뒤 응답이 끊겨도 재전송이 안전합니다. 403은 자동 전송을 멈춥니다. CORS 오류 때문에 403이 일반 네트워크 실패로 바뀌지 않는지 확인합니다. |
| 기록 유형 | 스마트, 프로필, 패들 압력·유량, 브루잉, 동시 스팀, 저울값 없음과 예전 기록을 확인합니다. 실제 추출 시각이 없는 기록에 가짜 시각이 붙지 않습니다. |
| 일지 | 선택, 교체, 해제, 취소, 수정, 재접속과 원본 삭제 후 스냅샷을 확인합니다. 원두 차감은 기존 저장 로직에서 한 번만 일어납니다. |
| 철회 | 계정 설정에서 연결을 해제하면 이전 토큰으로 추가 기록을 쓸 수 없습니다. 머신 제어 권한은 변하지 않습니다. |
| 모바일 | 실제 iPad의 Safari와 홈 화면 앱에서 코드 붙여넣기와 동기화를 확인합니다. 머신을 끈 상태에서 ondocoffee에 저장된 추출 상세와 일지를 엽니다. |

**권장 배포 순서**는 Firestore 규칙과 색인 → 서버 API 및 인증 시험 → 계정 설정 → 추출 기록·일지 UI → 프리머스 시험 펌웨어 연동 → 실기 검증입니다. 운영 API가 준비되기 전에는 실제 계정이나 실제 기기 기록 대신 예시 데이터와 모의 응답을 사용해 주세요.

**운영 제약**도 UI 안내에 반영해 주세요. 프리머스의 전송 주체는 웹 앱입니다. 앱이 닫힌 동안에는 클라우드 업로드가 실행되지 않습니다. 앱을 다시 열어 머신에 연결하면 머신에 남아 있는 추출 기록을 수집합니다. 머신의 저장 슬롯은 최근 20개입니다. 브라우저에서만 수집한 상세 데이터와 브루잉은 해당 화면에서 수집·저장된 범위까지만 복원할 수 있습니다. 브라우저 저장 데이터를 지우면 미전송 대기열과 연결 정보도 삭제됩니다.
