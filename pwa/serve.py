"""Serve Primus on a secure browser origin without changing installed firmware."""
import argparse
import http.client
import ipaddress
import json
import re
import ssl
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from pwa import MIME, assets

READ = re.compile(r'/(?:|session|pin\?v=[0-9]{6}&r=[01]|logout|info(?:\?pack=[0-9a-f]{16})?|'
                  r'live(?:\?from=[0-9]{1,10}(?:&drive=[0-9]{1,10}&di=[0-9]{1,10})?'
                  r'(?:&tail=[0-9]{1,10})?(?:&wi=[0-9]{1,10}&wb=[0-9]{1,10})?)?|shot\?from=\d+|'
                  r'prof(?:\?i=\d+)?|brew|history\?slot=\d+(?:&from=\d+)?)')
PRIVATE = [ipaddress.ip_network(x) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]


def lan(value):
    ip = ipaddress.IPv4Address(value)
    if not any(ip in net for net in PRIVATE):
        raise argparse.ArgumentTypeError('Use a private LAN IPv4 address.')
    return str(ip)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # No PIN query strings in logs.

    def reply(self, code, data=b'', mime='text/plain', cookie=None):
        try:
            self.send_payload(code,data,mime,cookie)
        except (BrokenPipeError,ConnectionResetError):
            pass

    def send_payload(self, code, data, mime, cookie):
        self.send_response(code)
        public_asset = code == 200 and self.path in self.server.files and mime.startswith(('font/', 'image/png'))
        cache='private, max-age=86400' if mime=='image/png' else 'private, max-age=0'
        self.send_header('Cache-Control', cache if public_asset else 'no-store')
        self.send_header('Content-Type', mime)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Content-Length', str(len(data)))
        if cookie:
            self.send_header('Set-Cookie', cookie)
        self.end_headers()
        if self.command!='HEAD':
            self.wfile.write(data)

    def do_GET(self):
        server = self.server
        origin = self.headers.get('Origin', server.origin)
        if (self.headers.get('Host') != server.origin.split('//')[1] or origin != server.origin
                or self.headers.get('Sec-Fetch-Site') in ('cross-site','same-site')):
            return self.reply(403)
        headers = {}
        body = None
        if self.command in ('GET','HEAD'):
            icon=re.fullmatch(r'/(?:a/)?apple-touch-icon(?:-(76x76|120x120|152x152|167x167|180x180|192x192|512x512))?(?:-precomposed)?\.png',
                              self.path.split('?',1)[0])
            large=re.fullmatch(r'/(?:a/)?icon-(192|512)\.png',self.path.split('?',1)[0])
            if large or icon and icon[1] in ('192x192','512x512'):
                self.path='/a/icon-'+(large[1] if large else icon[1][:3])+'.png'
            elif icon:
                size={'76x76':'-152x152','152x152':'-152x152','167x167':'-167x167'}.get(icon[1],'')
                self.path='/a/apple-touch-icon'+size+'.png'
            elif self.command=='HEAD':
                return self.reply(404)
            if self.path in server.files:
                return self.reply(200, server.files[self.path], MIME[self.path[3:]])
            if not READ.fullmatch(self.path):
                return self.reply(404)
        else:
            size = self.headers.get('Content-Length','')
            csrf = self.headers.get('X-NK-CSRF','')
            if (self.path != '/ctl' or self.headers.get('Origin') != server.origin
                    or not re.fullmatch('[a-zA-Z0-9]{32}',csrf) or not re.fullmatch('[0-9]{1,4}',size)
                    or int(size)>4096 or self.headers.get_content_type()!='application/json'):
                return self.reply(403)
            body = self.rfile.read(int(size))
            try:
                cmd = json.loads(body)
                if cmd.get('cmd') not in {9:('pset','bset','padd','psend','bsend','probe'),12:('pick','preset','tare','atare')}.get(cmd.get('pl'),()):
                    return self.reply(403)
                if cmd['cmd']=='atare' and (set(cmd)!={'pl','cmd','v'} or type(cmd.get('v')) is not int or cmd['v'] not in (0,1)):
                    return self.reply(403)
            except (ValueError, TypeError, AttributeError):
                return self.reply(400)
            headers.update({'Origin':'http://'+server.target,'X-NK-CSRF':csrf,'Content-Type':'application/json'})
        tokens = re.findall(r'(?:^|;\s*)(nk[mw]=[a-zA-Z0-9.\-_]+)(?=;|$)',self.headers.get('Cookie',''))
        headers['Cookie'] = '; '.join(tokens)
        conn = http.client.HTTPConnection(server.target,timeout=3)
        try:
            # Only this optional adapter talks to older HTTP firmware. Translate
            # its bootstrap response here so both PWA pages use the same JSON.
            upstream = '/' if self.path == '/session' else self.path
            # The bridge targets older firmware with only named /info fields.
            if upstream.startswith('/info?'):
                upstream = '/info'
            if upstream == '/':
                headers['Accept'] = '*/*'
            conn.request(self.command,upstream,body=body,headers=headers)
            r = conn.getresponse()
            data = r.read(512*1024)
            cookie = None
            raw = r.getheader('Set-Cookie','')
            token = re.match(r'(nk[mw]=[a-zA-Z0-9.\-_]*);',raw)
            if token:
                cookie = token[1]+'; Path=/; HttpOnly; SameSite=Strict'
                if server.origin.startswith('https:'):
                    cookie += '; Secure'
                age = re.search(r'Max-Age=(\d+)',raw)
                if age:
                    cookie += '; Max-Age='+age[1]
            if upstream.split('?', 1)[0] == '/live' and r.status == 200:
                # Older PC-connected firmware can still return its account list.
                try:
                    live = json.loads(data)
                    if isinstance(live,dict) and 'sreg' in live:
                        live.pop('sreg')
                        data = json.dumps(live,separators=(',',':')).encode()
                except (ValueError,UnicodeError):
                    return self.reply(502)
            if upstream == '/':
                fields = dict(re.findall(rb'(dev|fw|csrf):"([^"<>]{1,40})"',data))
                if self.path == '/session':
                    value = {k.decode():v.decode('utf8','replace') for k,v in fields.items()}
                    return self.reply(r.status,json.dumps(value).encode(),'application/json',cookie)
                if r.status == 200 and 'text/html' in self.headers.get('Accept',''):
                    self.send_response(302)
                    self.send_header('Location','/a/primus.html' if fields else '/a/check.html')
                    self.send_header('Cache-Control','no-store')
                    self.send_header('Content-Length','0')
                    if cookie:
                        self.send_header('Set-Cookie',cookie)
                    self.end_headers()
                    return
                # A cached pre-upgrade PWA still reads this as plain text.
                data = b'window.NK={'+b','.join(k+b':"'+v+b'"' for k,v in fields.items())+b'}'
            self.reply(r.status,data,'text/plain; charset=utf-8',cookie)
        except (OSError,http.client.HTTPException):
            self.reply(502)
        finally:
            conn.close()

    do_POST = do_GET
    do_HEAD = do_GET


def make_server(target, bind='127.0.0.1', port=8787, tls=None):
    if bind!='127.0.0.1' and not tls:
        raise ValueError('LAN serving requires a trusted TLS certificate and key')
    srv=ThreadingHTTPServer((bind,port),Handler)
    srv.target=target
    srv.files={'/a/'+k:v for k,v in assets().items()}
    srv.origin=('https' if tls else 'http')+'://'+bind+':'+str(srv.server_port)
    if tls:
        srv.socket=tls.wrap_socket(srv.socket,server_side=True)
    return srv


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('machine',type=lan,nargs='?')
    parser.add_argument('--open',action='store_true',help='Open the login page in your browser')
    parser.add_argument('--listen',type=lan,help='Trusted LAN only. Requires --tls.')
    parser.add_argument('--tls',nargs=2,metavar=('CERT','KEY'))
    args=parser.parse_args()
    if not args.machine:
        args.machine=lan(input('Primus LCD IP (e.g. 172.30.1.48): ').strip())
    ctx=None
    if args.tls:
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(*args.tls)
    with make_server(args.machine,args.listen or '127.0.0.1',tls=ctx) as server:
        print('Login:',server.origin+'/a/check.html',flush=True)
        print('App:  ',server.origin+'/a/primus.html',flush=True)
        if args.open:
            import webbrowser
            webbrowser.open(server.origin+'/a/check.html')
        server.serve_forever()
