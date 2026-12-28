"""Make an offline review copy of the native 480px framebuffer captures."""
from pathlib import Path
import base64
import json
import sys

groups = {
    '홈': 'home=홈·압력 flow=홈·유량 triple=세_온도_표시 sensors=온도_상세 number=목표_온도 steam=스팀_세기 clock=대기_시계',
    '에스프레소': 'profile=프로필 shot=추출_중 result=추출_완료 history=히스토리 smart=스마트_추출 favorites=즐겨찾기 choices=프로필_관리 steps=단계_편집 kind=제어_방식 kind2=제어_방식_2 infusion=프리인퓨전 order=프로필_순서 order2=프로필_순서_2',
    '브루잉': 'brew=브루잉_준비 pour-edit=주입_단계_편집 pouring=주입_중 poured=주입_완료',
    '원두': 'card=원두_카드 bean-edit=추출_설정 notes=원두_정보 keyboard=한글_입력 beans=원두_추가',
    '설정': 'settings=설정 settings2=설정_2 water=출수와_스팀 scale=저울연동 scan=저울_연결 extract=추출_설정 schedule=예약 timer=예약_편집 off=자동_꺼짐 confirm=확인_창',
    '연결': 'web=웹_연결 web-on=웹_연결_켜짐 receipt=웹_수신_시험 wifi=Wi-Fi pair=휴대폰_연결_대기 phones=등록_목록',
    '관리': 'clean=세척과_관리 clean2=세척과_관리_2 cycle=백플러싱 system=시스템 system2=시스템_2 info=펌웨어_정보 updates=업데이트',
    '기동·서비스': 'boot=부팅 prepare=초기_준비 verify=새_펌웨어_확인 service=사용자_환경설정 service2=사용자_환경설정_2 diag=진단 diag2=진단_2 diag3=진단_3 diag4=진단_4 paddle=패들_보정 recovery=펌웨어_복구 previous=이전_펌웨어',
}
frames = Path(sys.argv[1])
output = Path(sys.argv[2])
data = []
for group, pages in groups.items():
    for pair in pages.split():
        name, title = pair.split('=')
        raw = (frames/(name+'.png')).read_bytes()
        assert raw[16:24] == (480).to_bytes(4,'big')*2
        data.append([name,title.replace('_',' '),group,base64.b64encode(raw).decode()])
assert len(data) == len({row[0] for row in data}) == 64
html=Path(__file__).with_name('gallery.html').read_text()
output.write_text(html.replace('/*DATA*/',json.dumps(data,ensure_ascii=False)))
print(f'{len(data)} captures, {output}')
