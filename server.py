"""Loopback-only adapter for machines with Naoken's existing local viewer API."""
import http.client
from functools import cache
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import ipaddress,json,re,secrets,threading,time,webbrowser,sys
from tools.build import bundle

LOCK=threading.Lock()
sessions={}

@cache
def pc_page():
    return bundle(pc=True).encode()

def require(ok,msg='입력값이 잘못되었습니다.'):
    if not ok:raise ValueError(msg)

def valid_ip(addr):
    ip=ipaddress.IPv4Address(addr)
    require(any(ip in ipaddress.ip_network(x) for x in ('192.168.0.0/16','10.0.0.0/8','172.16.0.0/12')),'머신의 사설 IPv4 주소를 확인하세요.')
    return str(ip)

def temp(c):
    name=c['nh']
    require(re.fullmatch('[0-9a-f]{2,64}',name) and bytes.fromhex(name).decode().isprintable())
    require(type(c['bt'])==int and 70<=c['bt']<=98)
    require(len(c['bp'])<1024)
    rows=c['bp'].split(';')
    require(1<=len(rows)<=13)
    last=-1
    for row in rows:
        require(re.fullmatch(r'[0-9.,]+',row))
        g,t,f,u,d=map(float,row.split(','))
        require(5<=g<=500 and g%5==0 and 0<=t<=600 and t%5==0 and (t==0 if last<0 else t>last))
        require((.5<=f<=9 or f==10) and f%.5==0)
        require(d==(2.5 if g/f>4 else 0) and (u==0 or 2.5<=u<=g/f-d and u%.5==0))
        last=t
    return dict(cmd='btmp',bt=c['bt'],nh=name,bp=c['bp'])

class Device:
    def __init__(self,ip,pin):
        self.ip=valid_ip(ip)
        self.cookies={}
        self.prepared=None
        require(re.fullmatch('[0-9]{6}',pin),'PIN 6자리를 입력하세요.')
        require(self.call('/pin?v='+pin).strip()=='OK' and 'nkw' in self.cookies,'인증 실패')
        page=self.call('/')
        token=re.search(r'csrf:"([a-fA-F0-9]{32})"',page)
        require(token and 'nkm' in self.cookies,'호환되는 Naoken 세션이 없습니다.')
        self.csrf=token[1]

    def call(self,path,body=None):
        h={'Cookie':'; '.join(k+'='+v for k,v in self.cookies.items())}
        conn=http.client.HTTPConnection(self.ip,80,timeout=3)
        try:
            if body:
                h.update({'Content-Type':'application/json','X-NK-CSRF':self.csrf,'Origin':'http://'+self.ip})
                conn.request('POST',path,json.dumps(body,separators=(',',':')),h)
            else:conn.request('GET',path,headers=h)
            res=conn.getresponse()
            require(res.status==200,{403:'PIN과 원격 조작 허용 여부를 확인하세요.',429:'요청이 너무 빠릅니다. 머신을 확인하세요.'}.get(res.status,'머신 응답 오류'))
            for k,v in SimpleCookie(res.getheader('Set-Cookie','')).items():
                if k in ('nkw','nkm'): self.cookies[k]=v.value
            data=res.read(262144).decode()
            if path=='/' or path.startswith('/pin?'):return data
            return json.loads(data)
        finally:conn.close()

    def read(self,start=0):
        require(type(start)==int and 0<=start<=100000)
        live=self.call('/live?from='+str(start))
        allowed='act scr pressure flow brew_s weight sw pts hist_n prof bt rdy link_ok paddle_mode ctl err mo slp nw shot'.split()
        return dict(live={k:live[k] for k in allowed if k in live},brew=self.call('/brew') if live['scr']==3 else None)

    def action(self,data):
        c=data['command'];name=c['cmd']
        require(name in ('btmp','bgo','stop','bstop'),'지원하지 않는 명령입니다.')
        info=self.read();l=info['live'];b=info['brew']
        require(l['ctl'],'머신에서 원격 조작을 허용하세요.')
        cmd=dict(cmd=name)
        if name in ('stop','bstop'):
            require(b and b['st']==1 if name=='bstop' else l['act']==1 and l['scr']==2 and not l['paddle_mode'],'머신의 추출 상태를 직접 확인하세요.')
        else:
            require(b and b['ctl'] and b['st']!=1 and not any(l[k] for k in ('act','mo','slp','err')),'브루잉 대기 상태를 확인하세요.')
            if name=='btmp':
                cmd=temp(c)
                self.prepared=None
            else:
                require(l['rdy'] and l['link_ok'] and not l['paddle_mode'] and c.get('confirm')==1,'머신에서 추출 준비를 확인하세요.')
                require(self.prepared and self.prepared==temp(data['expected']) and b['cur']==3,'다시 임시 적용하세요.')
                p=b['ps'][3]
                rows=[list(map(float,row.split(','))) for row in self.prepared['bp'].split(';')]
                require(p['t']==self.prepared['bt'] and p['n']==len(rows) and rows==[list(row) for row in zip(*(p[k] for k in ['g','s','f','ri','ro']),strict=True)],'임시 설정이 바뀌었습니다.')
                cmd['confirm']=1
                self.prepared=None
        ack=self.call('/ctl',cmd)
        require(ack.get('ok') is True and ack.get('cmd')==name,ack.get('msg') or '머신이 요청을 거절했습니다.')
        if name=='btmp':self.prepared=cmd
        return dict(ok=True,cmd=name)

def handle(path,d):
    with LOCK:
        now=time.monotonic()
        for key in list(sessions):
            if now-sessions[key].last>590:del sessions[key]
        if path=='/session':
            machine=Device(d['ip'],d['pin'])
            machine.last=now
            sid=secrets.token_urlsafe()
            sessions[sid]=machine
            return dict(sid=sid)
        key=d['sid']
        require(key in sessions,'세션이 만료되었습니다. 다시 연결하세요.')
        dev=sessions[key];dev.last=now
        if path=='/disconnect':
            del sessions[key]
            return dict(ok=True)
        if path=='/read':return dev.read(d['from'])
        require(path=='/action')
        return dev.action(d)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,body,mime,status=200):
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; font-src data:; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)
    def local(self):
        return self.client_address[0]=='127.0.0.1' and self.headers.get('Host')=='127.0.0.1:'+str(self.server.server_port)
    def do_GET(self):
        if self.path=='/' and self.local():return self.send(pc_page(),'text/html')
        self.send(b'','text/plain',404)
    def do_POST(self):
        if not(self.local() and self.headers.get('Origin')=='http://'+self.headers['Host'] and self.headers.get('Content-Type')=='application/json'):
            return self.send(b'','text/plain',403)
        try:
            n=int(self.headers['Content-Length'])
            require(0<n<=8192)
            result=handle(self.path,json.loads(self.rfile.read(n)))
        except (ipaddress.AddressValueError,UnicodeError,json.JSONDecodeError):
            result=dict(error='머신 주소와 응답 형식을 확인하세요.')
        except ValueError as e:result=dict(error=str(e))
        except Exception:result=dict(error='통신 오류입니다. 머신에서 직접 상태를 확인하세요.')
        self.send(json.dumps(result).encode(),'application/json')
if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',8765),Handler) as web:
        url='http://127.0.0.1:8765/'
        print('Primus Local',url,flush=True)
        if '--open' in sys.argv:webbrowser.open(url)
        try:web.serve_forever()
        except KeyboardInterrupt:pass
