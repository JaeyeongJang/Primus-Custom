# 온도 커피 일지 확장

기존 온도 레시피 공유 코드는 그대로 사용합니다. 운영 사이트에는 아직 적용하지 않았습니다. changes.patch에 변경 파일 네 개가 들어 있습니다. journal.js는 프리머스 저장소에서 관리하는 모듈 원본입니다. 단독 적용 파일은 저장소 루트에서 `python tools/ondo_patch.py 온도원본폴더 build/ondo`로 생성할 수 있습니다.

- page/index.html에서 아래 두 스크립트를 app.js 앞에 로드합니다.
- page/assets/js/primus-exchange.js가 코드 해석과 그래프 작성을 담당합니다.
- page/assets/js/primus-journal.js가 붙여넣기, 그래프 미리보기, 첨부 해제와 다시 복사를 담당합니다.
- page/assets/js/app.js의 일지 열기·저장·표시 위치 세 곳에 연결했습니다.

확인한 OndoCoffee main의 app.js?v=unify57 기준입니다. 최신 변경과 충돌하지 않도록 별도 브랜치에서 첨부한 changes.patch를 git apply --check로 확인한 뒤 적용하세요. 네 파일을 적용하는 방법과 패치 적용은 둘 중 하나만 사용하세요. 기존 config.js, Firebase 설정과 다른 기능을 그대로 유지하세요. 이 확장이 적용되면 로그인 사용자의 기록은 온도의 기존 동기화 설정에 따라 전송됩니다. 계정과 Firestore 동기화는 시험하지 않았습니다.

커피 일지 → 커피 기록 → 프리머스 추출 결과 붙여넣기에 PRIMUS.1. 코드를 넣고 그래프를 확인합니다. 기존 필수 항목도 입력하고 저장하세요. 나중에 일지를 수정하거나 과거 결과를 복사할 수 있습니다.
