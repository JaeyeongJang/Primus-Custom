"""Generate LVGL dial glyph masks, in Naoken's 4-bit format, from NanumSquare Neo."""
from PIL import ImageFont, ImageDraw, Image
from pathlib import Path
import sys
P=Path(__file__).parent
digits='0123456789.:'
latin='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
labels='°C gbar/mLs·단목표온도스팀꺼짐압력유량모드무게최대저울없음현재브루잉편집즐겨찾기프로필히스토리초스마트추출시간목표경로기록수중예열보일러그룹헤프인퓨전연결필요사용안함월화수목금토일요일내꺼짐수위확인예정비완료설뚜'
titles="설정 프리인퓨전 출수/스팀 저울연동 추출 예약 세척/관리 시스템 웹 연결 프로필 순서 자동 꺼짐 와이파이 Wi-Fi 사용 환경 안전 모드 압력 유량 목표 온도 무게 보일러 온수 정량 물흘리기 단계 시간 램프 이름 편집 제어 방식 업데이트 정보 펌웨어 진단 등록된 휴대폰·계정 확인 수동 패들 최대 밝기 예열 추출량 적심 세기 대기 종료 누적량 온도 상세 보정 원두 카드 추가 스마트 브루잉 새 예약 캘린더 정보 전원 모드 커피 회로 씻기 청소 백플러싱 배수 연결 코드 보기"
theme_labels="테마 색상 화면 구성 스팀 설정 모노 딥 그린 와인 크림 네이비 퍼플 앰버 올리브 버튼형 슬라이더형 홈 온도 표시 개"

def generate(path, load_face=None, extra=""):
 with open(path,'w') as out:
  print('typedef struct {unsigned code; int adv; dl_mask_t mask;} neo_glyph;',file=out)
  for size,chars,stroke in [(15,digits+labels,0.27),(18,digits+labels+latin+theme_labels,0.4),(22,digits+labels,0.45),(26,digits+latin+titles+' .-스마트추출브루잉',0.7),(29,digits+titles+"s테마",0.75),(48,digits,1.7),(75,digits,0.55)]:
   if load_face:
    font=load_face(size)
    stroke=0
    chars+=extra+latin+titles+theme_labels if size<=29 else " g"
   else:
    font=ImageFont.truetype(sys.argv[1],size*4)
   data=[];entries=[]
   for ch in sorted(set(chars)):
    a=round(font.getlength(ch)/4)+int(size>23)
    im=Image.new('L',(size*8,size*8))
    ImageDraw.Draw(im).text((size*4,size*4),ch,font=font,anchor='mm',fill=255,stroke_width=round(stroke*4),stroke_fill=255)
    im=im.resize((size*2,size*2),Image.Resampling.LANCZOS)
    l,t,r,b=im.point(lambda p:255 if p>=8 else 0).getbbox() or (0,0,2,1)
    r+=(r-l)%2
    entries.append('{%d,%d,{%d,%d,%d,%d,neo_bits%d+%d}}'%(ord(ch),a,l-size+a//2,t-size,r-l,b-t,size,len(data)))
    px=im.crop((l,t,r,b)).tobytes()
    data.extend([(px[i]&240)|(px[i+1]>>4) for i in range(0,len(px),2)])
   print('static const uint8_t neo_bits%d[]={'%size,file=out)
   for i in range(0,len(data),32):print(','.join(map(str,data[i:i+32]))+',',file=out)
   print('};\nstatic const neo_glyph neo%d[]={'%size,',\n'.join(entries),'};',file=out)

if __name__=="__main__":
 generate(P/"glyphs.h")
