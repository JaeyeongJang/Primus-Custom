"""Scroll isolation of the embedded dialogs, using only the offline fixture."""
import shutil
import sys

from playwright.sync_api import sync_playwright
from dashboard_preview import HTML, URL


def swipe_up(page, client, x):
    for i in range(11):
        client.send('Input.dispatchTouchEvent', {
            'type': 'touchMove' if i else 'touchStart',
            'touchPoints': [{'id': 1, 'x': x, 'y': 480 - i * 27}],
        })
    client.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    page.wait_for_timeout(220)


def exercise(engine):
    browser = engine.launch(executable_path=shutil.which('chromium') if engine.name == 'chromium'
                            else engine.executable_path)
    page = browser.new_page(locale='ko-KR', has_touch=True, viewport={'width': 390, 'height': 650})
    page.set_default_timeout(9000)
    page.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html;charset=utf-8')
               if r.request.url == URL else r.abort())
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: d.dismiss())
    page.goto(URL)
    page.wait_for_function('()=>connected && info && detail && br && result')
    page.evaluate('document.fonts.ready')
    page.evaluate("""()=>{
        const confirm = window.confirm
        window.prompts = []
        window.confirm = message => {
            window.scrollBy(0,110)
            prompts.push([getComputedStyle(document.body).position,
                          document.querySelector('dialog[open]')?.id])
            return confirm.call(window, message)
        }
    }""")

    def position():
        # A fixed body changes scrollY while preserving the page's *visual* offset.
        return page.evaluate("""()=>{
          const r=document.querySelector('main').getBoundingClientRect()
          return [r.left,r.top,r.width]
        }""")

    def check(opener, dialog, close, scrollable=True):
        button = page.locator(opener)
        button.evaluate("e=>e.scrollIntoView({block:'center'})")
        y = page.evaluate('window.scrollY')
        assert y > 0, opener
        original = position()
        button.tap()
        pane = page.locator(dialog + '[open]')
        pane.wait_for()
        assert position() == original, (opener, original, position())
        if dialog == '#transfer':
            # Cancel the native overwrite prompt while the parent is open.
            page.select_option('#targetSlot', index=2)
            page.wait_for_function('()=>!document.getElementById("sendNow").disabled')
            page.click('#sendNow')
            page.wait_for_function('()=>document.getElementById("sendResult").textContent.includes("취소")')
            assert page.evaluate('prompts.at(-1)') == ['fixed', 'transfer']
            assert pane.is_visible() and position() == original
        page.mouse.move(3, 300)
        page.mouse.wheel(0, 450)
        page.evaluate('window.scrollBy(0,110)')
        if dialog == '#editor':
            # Shorter viewport and field focus while a phone keyboard is open.
            page.set_viewport_size({'width': 390, 'height': 390})
            pane.locator('input:visible').last.focus()
            page.set_viewport_size({'width': 390, 'height': 650})
            assert position() == original, opener
        if engine.name == 'chromium' and dialog == '#editor' and opener == '#editE':
            client = page.context.new_cdp_session(page)
            pane.evaluate('e=>e.scrollTop=0')
            swipe_up(page, client, 4)
            assert position() == original and pane.evaluate('e=>e.scrollTop') == 0
            swipe_up(page, client, 182)
            assert position() == original and pane.evaluate('e=>e.scrollTop') > 0
            pane.evaluate('e=>e.scrollTop=e.scrollHeight')
            swipe_up(page, client, 182)
            assert position() == original
            client.detach()
        if scrollable:
            pane.evaluate('e=>e.scrollTop=0')
            page.mouse.move(page.viewport_size['width'] // 2, 310)
            page.mouse.wheel(0, 240)
            page.wait_for_function("()=>document.querySelector('dialog[open]').scrollTop>0")
            pane.evaluate('e=>e.scrollTop=e.scrollHeight')
            page.mouse.wheel(0, 500)
        page.wait_for_timeout(150)
        assert position() == original, (dialog, original, position())
        if close == 'Escape':
            page.keyboard.press('Escape')
        else:
            page.locator(close).tap()
        page.wait_for_function("()=>!document.querySelector('dialog[open]') && !document.documentElement.classList.contains('modalOpen')")
        assert page.evaluate('window.scrollY') == y, opener
        assert position() == original, (close, original, position())
        page.evaluate('window.scrollTo(0,0)')
        assert page.evaluate('window.scrollY') == 0

    page.click('nav [data-tab=espresso]')
    check('#editE', '#editor', 'Escape')
    page.click('#newE')
    page.fill('#nm', '모달 테스트')
    page.click('#save')
    page.locator('#sendE').wait_for()
    check('#sendE', '#transfer', '#cancelSend', False)
    remove = page.locator('#removeE')
    remove.evaluate("e=>e.scrollIntoView({block:'center'})")
    before = position()
    remove.tap()
    assert page.evaluate('prompts.at(-1)') == ['fixed', None]
    assert position() == before and remove.is_visible()
    assert not page.evaluate("document.documentElement.classList.contains('modalOpen')")
    page.click('nav [data-tab=brew]')
    check('#editB', '#editor', '#cancel')
    for width in (390, 820, 1280):
        page.set_viewport_size({'width': width, 'height': 600})
        page.click('nav [data-tab=home]')
        check('#liveTraces [data-tool=wide]', '#wideTraces', '#wideClose')
    assert not errors, errors
    browser.close()
    print('PASS', engine.name, 'editor, transfer, full screen, native confirmations, wheel boundaries, Escape and scroll restoration')


with sync_playwright() as pw:
    for name in sys.argv[1:] or ['chromium', 'webkit']:
        exercise(getattr(pw, name))
