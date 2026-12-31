"""Browser → TLS/WSS → RAM-backed LCD. Run after tests/lcd/caramel.sh and tests/lcd/steam_time.sh."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile

from aiohttp import web
from playwright.async_api import async_playwright

root = Path(__file__).resolve().parents[1]
exe = Path(os.environ.get('LCD_OBJECTS', root/'build/host23'))/'steam_time'


async def exercise(browser, engine, tls, lcd):
    def line():
        return lcd.stdout.readline().rstrip(b'\n').decode()

    address, pin, _ = line().split()
    paths, frames, actions, errors = [], [], [], []
    live_queries = []
    fault = None
    slow = asyncio.Event()
    resume = asyncio.Event()

    def request(method, path, query, cookie, csrf='', mime='', source='', body=''):
        fields = [method, path, query, cookie, csrf, mime, source, body]
        assert all('\n' not in field for field in fields)
        lcd.stdin.write(('\n'.join(fields)+'\n').encode())
        lcd.stdin.flush()
        status, size, coding = line().split()
        headers = {'Content-Type': line(), 'Cache-Control': 'no-store'}
        for name in ('Location', 'Set-Cookie'):
            value = line()
            if value:
                headers[name] = value
        if coding == 'gzip':
            headers['Content-Encoding'] = 'gzip'
        return int(status), headers, lcd.stdout.read(int(size))

    def button(event):
        lcd.stdin.write(('@lcd\n'+event+'\n').encode())
        lcd.stdin.flush()
        assert line() == 'OK'

    async def serve(req):
        nonlocal fault
        paths.append(req.path)
        if req.path == '/live':
            live_queries.append(req.query_string)
        cookie = req.headers.get('Cookie', '')
        if req.path == '/stream':
            assert req.headers.get('Origin') == origin and 'nkm=' in cookie
            ws = web.WebSocketResponse(compress=False, max_msg_size=112)
            await ws.prepare(req)
            async for msg in ws:
                q = '' if msg.data == '-' else msg.data
                assert len(q) <= 112 and (not q or q.startswith('from='))
                assert 'cmd' not in q and 'csrf' not in q
                status, _, body = request('GET', '/live', 'pack=1'+('&'+q if q else ''), cookie)
                frames.append((status, len(body)))
                if fault and fault!='slow':
                    kind, fault = fault, None
                    if kind == 'late':
                        await asyncio.sleep(1.45)
                        if ws.closed:
                            break
                    if kind == 'bad':
                        await ws.send_str('[200,1,1,{"v":[0]}]')
                        continue
                    if kind == 'busy':
                        await ws.send_str('[503,60,0,null]')
                        continue
                    if kind == 'close':
                        await ws.close()
                        break
                data = body.decode() if status == 200 else 'null'
                await ws.send_str(f'[{status},2,3,{data}]')
            return ws
        h = req.headers
        source = 'https://'+address if h.get('Origin') == origin else ''
        body = await req.text()
        if req.method == 'POST':
            actions.append(json.loads(body)['cmd'])
        status, headers, data = request(req.method, req.path, req.query_string, cookie,
                                       h.get('X-NK-CSRF',''),h.get('Content-Type',''),source,body)
        if req.path == '/session' and status == 200 and b'"csrf"' in data:
            data = json.dumps({**json.loads(data), 'wss':1}).encode()
        if req.path == '/info' and fault == 'slow':
            fault = None
            slow.set()
            await resume.wait()
        return web.Response(body=data, status=status, headers=headers)

    app = web.Application()
    app.router.add_route('*', '/{path:.*}', serve)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, '127.0.0.1', 0, ssl_context=tls)
    await site.start()
    origin = 'https://127.0.0.1:'+str(runner.addresses[0][1])
    ctx = await browser.new_context(ignore_https_errors=True)
    page = await ctx.new_page()
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('console',lambda e: print(e.text[:200]) if e.type=='error' and 'ecurity' in e.text else None)
    page.set_default_timeout(10000)

    async def wait(expr):
        await page.wait_for_function('()=>!!('+expr+')',timeout=20000)

    try:
        await page.goto(origin+'/a/check.html')
        await page.fill('#pin',pin)
        await page.click('#submit')
        await wait("liveTiming.mode()==='WSS' && count>=3")
        await page.goto(origin+'/a/primus.html')
        await wait("connected && info && profiles && liveTiming.mode()==='WSS'")
        cookie = '; '.join(c['name']+'='+c['value'] for c in await ctx.cookies())
        assert live_queries and all(query.startswith('pack=1') for query in live_queries),live_queries
        path = await page.evaluate('infoPath')
        fields = request('GET', '/info', '', cookie)[2]
        compact = request('GET', '/info', path.split('?')[1], cookie)[2]
        decoded = await page.evaluate('x=>decodeInfo(x)', json.loads(compact))
        named = json.loads(fields)
        for k in ('signal_ms', 'age_ms'):
            named.pop(k,None)
            decoded.pop(k,None)
        assert named == decoded and len(compact) < len(fields)*.6
        assert await page.evaluate("""()=>{
            try{decodeInfo({values:[1]});return false}catch{}
            return decodeInfo({edit:1}).edit===1
        }""")
        print(f'PASS {engine} info JSON {len(fields)} → {len(compact)} bytes')
        query = 'from=0&drive=0&di=0&wi=0&wb=0'
        full = request('GET','/live',query,cookie)[2]
        small = request('GET','/live','pack=1&'+query,cookie)[2]
        a, b = json.loads(full), json.loads(small)
        assert len(small)<len(full)*.6 and len(b['v'])==54
        keys = list(a)[:54]
        values = b.pop('v')
        unpacked = {**dict(zip(keys,values)), **b}
        assert unpacked.pop('seq') == a.pop('seq')+1
        for field in ('uptime_ms','board_ms'):
            assert unpacked.pop(field) == a.pop(field)+100
        if not a.get('pts',{}).get('n'):
            a.pop('pts',None)
        assert a==unpacked
        assert await page.evaluate("live.pressure===0 && live.link_ok && liveTiming.stats().range!=='—'")
        print(f'PASS {engine} live over WSS, comparable idle JSON {len(full)} → {len(small)} bytes')
        await page.click('#pairButton')
        await wait("live.pair && !pairing")
        code=await page.evaluate('live.pair')
        button('approve '+str(code))
        await wait("live.ctl && liveTiming.mode()==='WSS'")
        fault='slow'
        await page.evaluate('due.info=0;wake()')
        await asyncio.wait_for(slow.wait(),5)
        old=len(frames)
        await page.wait_for_timeout(1200)
        assert len(frames)>old, 'slow side request blocked live'
        # Leave the optional read blocked. Motion must preempt it and
        # require a fresh post-dispatch live sample for confirmation.
        await page.click('[data-motion=shot]')
        await wait('live.act===1 && controlCheck?.confirmed && !sideTask')
        await page.click('[data-motion=shot]')
        await wait('!live.act && controlCheck?.confirmed && !motionPending')
        assert actions == ['pair','shot','brewoff']
        resume.set()
        # Real compact WSS frames carry two IDs while a purge overlaps water.
        # Validate independent leases and stop targets all the way to the HAL.
        button('ready')
        await wait('live.scr===1 && (live.ops&32)')
        await page.click('[data-motion=flush]')
        await wait("waterDose?.kind==='flush' && controlCheck.confirmed")
        await page.click('[data-motion=purge]')
        await wait("live.water_aux?.kind==='flush' && live.aux?.kind==='purge' && guards.size===2 && controlCheck.confirmed")
        await page.click('[data-motion=flush]')
        await wait('!waterDose && purgeDose && guards.size===1 && guards.has(0) && controlCheck.confirmed')
        await page.click('[data-motion=purge]')
        await wait('!dose && !live.act && !guards.size && controlCheck.confirmed')
        commands=['pair','shot','brewoff','flush','purge','endflush','endpurge']
        assert [a for a in actions if a not in ('keep','release')]==commands,actions
        print('PASS',engine,'two live doses, independent guards and stops over WSS')
        for mode in ['busy','bad','close','late']:
            await wait("liveTiming.ready() && liveTiming.mode()==='WSS'")
            start=len(live_queries)
            fault=mode
            for _ in range(50):
                await page.wait_for_timeout(70)
                if fault is None and any(q.startswith('pack=1') for q in live_queries[start:]):
                    break
            assert fault is None and any(q.startswith('pack=1') for q in live_queries[start:]), mode
            assert await page.evaluate('connected && !missed'), mode
            await wait("liveTiming.mode()==='WSS'")
        button('delete '+str(code))
        await wait('!live.ctl && !live.ops')
        # Isolate stream expiration. A racing /info 403 could otherwise
        # legitimately retire the old socket before it sees a single frame.
        await page.evaluate('window.savedRead=nextRead;nextRead=()=>null;void 0')
        await wait("!sideTask && liveTiming.ready() && liveTiming.mode()==='WSS'")
        button('restart')
        await wait("connected && liveTiming.mode()==='WSS' && !live.ctl")
        for _ in range(90):
            if any(code==403 for code,_ in frames):
                break
            await page.wait_for_timeout(50)
        assert any(code==403 for code,_ in frames)
        await page.evaluate('nextRead=window.savedRead;void 0')
        await wait("connected && liveTiming.mode()==='WSS' && !live.ctl")
        assert [a for a in actions if a not in ('keep','release')]==commands and not errors, (actions, errors)
        print('PASS',engine,'priority shot/stop, slow side read, LCD busy, malformed/closed/late frame, new cookie, revocation, restart and no POST replay')
    finally:
        resume.set()
        await ctx.close()
        await runner.cleanup()


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        cert, key = Path(tmp)/'cert.pem', Path(tmp)/'key.pem'
        subprocess.run(['openssl','req','-new','-x509','-newkey','ec','-pkeyopt',
                        'ec_paramgen_curve:prime256v1','-nodes','-days','1',
                        '-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1',
                        '-keyout',key,'-out',cert],check=True,stderr=subprocess.DEVNULL)
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert,key)
        async with async_playwright() as pw:
            for name in sys.argv[1:] or ['chromium','webkit']:
                browser=await getattr(pw,name).launch(executable_path=shutil.which('chromium') if name=='chromium' else getattr(pw,name).executable_path)
                with subprocess.Popen([exe.resolve()],cwd=tmp,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL,env={**os.environ,'PL_WEB_PIPE':'1'}) as lcd:
                    try:
                        await exercise(browser,name,tls,lcd)
                    finally:
                        lcd.stdin.close()
                        await browser.close()
                        assert lcd.wait(timeout=5)==0


if __name__=='__main__':
    asyncio.run(main())
