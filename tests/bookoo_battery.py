"""Replay synthetic BOOKOO frames through the prepared ESP32 decoder on the host."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

port=Path(__file__).resolve().parents[1]/'build/diagnostic/fw_common/port_esp32'
direct=(port/'ble_scale_direct.cpp').read_text()
link=(port/'ble_scale.cpp').read_text()
decoder=direct[direct.index('void ScaleLink::decode_bookoo()'):direct.index('void ScaleLink::decode_felicita()')]
assert link.index('ble_scale_battery = -1;') < link.index('ml->open(')
source=r'''
#include <cstdint>
#include <cstddef>
#include <cassert>
#include <vector>
volatile int ble_scale_battery=-1;
struct ScaleLink {
  struct {
    int frames=0;
    float grams=0;
    void frame(){++frames;}
    void weight(float g){grams=g;}
  } hk;
  std::vector<uint8_t> buf;
  void decode_bookoo();
};
''' + decoder + r'''
int main(){
  ScaleLink s;
  for(int value:{86,0,20,100,101,255,57}){
    // +36.00 g, with different flow and standby fields around the percentage.
    uint8_t frame[20]={3,11,0,0,0,0,'+',0,14,16,'+',0,94,(uint8_t)value,1,44};
    for(int i=0;i<19;i++)frame[19]^=frame[i];
    const int prior=ble_scale_battery, seen=s.hk.frames;
    s.buf.insert(s.buf.end(),frame,frame+14);
    s.decode_bookoo();
    assert(ble_scale_battery==prior && s.hk.frames==seen);
    s.buf.insert(s.buf.end(),frame+14,frame+20);
    s.decode_bookoo();
    assert(ble_scale_battery==(value>100?-1:value));
    assert(s.hk.frames==seen+1 && s.hk.grams==36);
    frame[13]^=1;
    s.buf.insert(s.buf.end(),frame,frame+20);
    s.decode_bookoo();
    assert(ble_scale_battery==(value>100?-1:value) && s.hk.frames==seen+1);
  }
}
'''
with TemporaryDirectory() as d:
    exe=Path(d)/'bookoo'
    subprocess.run(['c++','-std=c++11','-Wall','-Werror','-x','c++','-','-o',exe],
                   input=source,text=True,check=True)
    subprocess.run([exe],check=True)
print('PASS BOOKOO weight and battery, split notifications, 0–100%, invalid values and checksum')
