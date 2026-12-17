"""Runs the iPhone build of Nixt in a browser, checks it, and draws the store pictures, icon and launch image."""
import asyncio, base64, datetime as dt, functools, http.server, json, tempfile, threading
from playwright.async_api import async_playwright


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory='www'))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_port}/index.html'
TMP = tempfile.mkdtemp()
T = dt.date.today()
d = lambda n: (T + dt.timedelta(n)).isoformat()


def sub(i, name, price, n, cat, **k):
    return dict(id=i, name=name, price=price, n=1, unit='m', anchor=d(n), trial=False, bill='direct', cat=cat, scope='personal',
                need='want', uses=None, split=1, remind=[7, 1], status='active', paid=[], skip=[], hist=[], done=[], note='', url='') | k


# invented services, so no one else's brand appears in the store pictures
rows = [
    sub('a', 'Stillwater Yoga', 69.99, 3, 'Health and fitness', unit='y', trial=True, bill='apple', uses=2),
    sub('b', 'Lantern TV', 17.99, 6, 'Streaming', uses=14, hist=[{'d': d(-300), 'price': 15.49}, {'d': d(-20), 'price': 17.99}]),
    sub('c', 'Photo Vault', 2.99, 9, 'Cloud storage', need='need', bill='apple', uses=30),
    sub('d', 'Harbor Music', 11.99, 13, 'Music', uses=26),
    sub('e', 'Marquee Films', 13.99, 15, 'Streaming', split=2, uses=3),
    sub('f', 'Draftboard Pro', 54.99, 18, 'Productivity', need='need', scope='work', uses=18),
    sub('g', 'Trailmate', 79.99, 24, 'Health and fitness', unit='y', uses=1),
    sub('h', 'Lingo Daily', 12.99, 27, 'Learning', uses=20),
    sub('i', 'Page & Spine', 14.95, -92, 'News and books', status='cancelled', cancelledOn=d(-100), watch=d(-92), end=d(-92), check='clear', conf='PS-20418'),
]
seed = {r['id']: r for r in rows} | {'settings': dict(kind='settings', cur='USD', budget=120, music=True, introOn=False, started=True)}
errors = []


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()

        async def page(data, scale=1):
            g = await b.new_page(viewport=dict(width=440, height=956), device_scale_factor=scale)
            g.set_default_timeout(5000)
            g.on('pageerror', lambda e: errors.append(str(e)))
            put = f"localStorage.setItem('CapacitorStorage.nixt.rows',{json.dumps(json.dumps(data))})" if data else ''
            await g.add_init_script("if(!sessionStorage.s){sessionStorage.s=1;" + put + "}")
            await g.goto(URL)
            await g.add_style_tag(content=':root{--sat:54px!important;--sab:24px!important}')
            await g.wait_for_timeout(500)
            return g

        # first launch
        g = await page(None)
        await g.click('text=Open Nixt')
        await g.wait_for_timeout(800)
        assert 'Nix it' in await g.inner_text('#view h1')
        assert not await g.is_visible('#samp')
        assert 'App Store complaints' not in await g.inner_text('body')
        await g.evaluate("nixtNative.enable=async()=>nixtNative.on=true;nixtNative.schedule=async l=>{window.sent=l.map(x=>({...x,at:+x.at}))};0")
        await g.click('.hero [data-act=add]')
        assert 'Screenshot' not in ' '.join(await g.locator('.seg button').all_inner_texts())
        await g.click('text=By hand')
        await g.fill('[name=name]', 'Lantern TV')
        await g.fill('#f [name=price]', '17.99')
        await g.fill('[name=anchor]', d(10))
        await g.click('#f button.pri')
        await g.wait_for_timeout(200)
        await g.click('text=Turn on reminders')
        await g.wait_for_timeout(900)
        sent = await g.evaluate('sent')
        assert 0 < len(sent) <= 60 and sent == sorted(sent, key=lambda x: x['at'])
        print('First reminder:', sent[0]['title'], '|', sent[0]['body'], '|', dt.datetime.fromtimestamp(sent[0]['at'] / 1000))
        await g.evaluate("for(const k of Object.keys(localStorage))if(k.startsWith('nixt.'))localStorage.removeItem(k)")
        await g.reload()
        await g.wait_for_timeout(600)
        await g.keyboard.press('Escape')
        await g.wait_for_timeout(800)
        assert 'Lantern TV' in await g.inner_text('#view')
        print('The list survives a cleared web cache')

        # the reminder switch, with the app's own code and notifications allowed
        async def switch(r):
            g = await b.new_page(viewport=dict(width=440, height=956))
            g.set_default_timeout(5000)
            g.on('pageerror', lambda e: errors.append(str(e)))
            data = json.dumps(json.dumps({'a': r, 'settings': seed['settings']}))
            await g.add_init_script("window.Notification=class{static permission='granted';static async requestPermission(){return 'granted'}};"
                                    "if(!localStorage.seeded){localStorage.seeded=1;localStorage.setItem('CapacitorStorage.nixt.rows'," + data + ")}")
            await g.goto(URL)
            await g.wait_for_timeout(1000)
            return g

        async def tap(g, on):
            await g.click('[data-act=ics]')
            await g.wait_for_timeout(900)
            assert await g.evaluate('nixtNative.on') is on
            assert await g.inner_text('[data-act=ics]') == ('Turn off reminders' if on else 'Turn on reminders')

        g = await switch(sub('a', 'Lantern TV', 17.99, 10, 'Streaming'))
        for on in (False, True, False):
            await tap(g, on)
        await g.reload()
        await g.wait_for_timeout(1000)
        assert await g.evaluate('nixtNative.on') is False
        # a list with only cancelled apps still has follow-up reminders, so it needs the switch too
        g = await switch(sub('a', 'Lantern TV', 17.99, 10, 'Streaming', status='cancelled', cancelledOn=d(-1), watch=d(10), end=d(10), check=None))
        await tap(g, False)
        await tap(g, True)
        print('The reminder switch works and stays off after a restart')

        # every tab label fits on every iPhone width, and the Settings screen saves
        g = await page(seed)
        for w in (320, 375, 390, 402, 440):
            await g.set_viewport_size(dict(width=w, height=800))
            boxes = await g.evaluate("""[...document.querySelectorAll('nav a')].map(a=>{const r=document.createRange();r.selectNodeContents(a);const b=r.getBoundingClientRect();return[b.left,b.right]})""")
            assert boxes[0][0] >= 0 and boxes[-1][1] <= w, (w, boxes)
            assert all(b[0] - a[1] >= 4 for a, b in zip(boxes, boxes[1:])), (w, boxes)
        await g.evaluate("location.hash='settings'")
        await g.fill('#setBudget', '50')
        await g.press('#setBudget', 'Tab')
        await g.select_option('#setCur', 'EUR')
        await g.wait_for_timeout(300)
        await g.reload()
        await g.wait_for_timeout(600)
        assert await g.input_value('#setBudget') == '50' and await g.input_value('#setCur') == 'EUR'
        print('Tabs fit on every iPhone width and Settings are kept')

        # store pictures
        g = await page(seed, 3)

        async def go(v):
            await g.evaluate(f"location.hash='{v}'")
            await g.wait_for_timeout(350)

        async def shot(n):
            await g.evaluate("document.querySelector('#toast').hidden=true")
            await g.wait_for_timeout(350)
            await g.screenshot(path=f'{TMP}/{n}.png')
            assert await g.evaluate('document.documentElement.scrollWidth') <= 440, n

        await shot(1)
        await go('plan')
        await g.locator('[data-off=g]').click()
        await g.locator('[data-off=b]').click()
        await g.evaluate('scrollTo(0,0)')
        await shot(2)
        await go('home')
        await g.click('.card.open button >> nth=0')
        await shot(3)
        await g.click('[data-act=close]')
        await go('calendar')
        await shot(4)
        await go('cancelled')
        print('Cancelled page says:', await g.inner_text('#view h1'))
        await shot(5)
        font = base64.b64encode(open('src/fonts/marcellus.woff2', 'rb').read()).decode()
        for i, c in enumerate(['Every charge, before it lands', 'Try your year without it', 'Cancel in clear steps', 'Real dates on a real calendar', 'Savings you can prove'], 1):
            im = base64.b64encode(open(f'{TMP}/{i}.png', 'rb').read()).decode()
            h = await b.new_page(viewport=dict(width=1320, height=2868))
            await h.set_content(f'''<style>@font-face{{font-family:M;src:url(data:font/woff2;base64,{font})}}body{{margin:0;background:#000;height:2868px;overflow:hidden;text-align:center;position:relative}}
body::before{{content:"";position:absolute;inset:0;background:repeating-conic-gradient(from -90deg at 50% 60%,#dcb96440 0 .16deg,#0000 .16deg 5deg);mask:linear-gradient(#000,#0000 60%)}}
h1{{font:400 112px/1.15 M;color:#ecd08a;margin:140px 110px 0;height:270px;position:relative;text-wrap:balance}}
img{{width:1060px;border-radius:92px;border:5px solid #8a6f35;margin:70px auto 0;position:relative;display:block}}</style><h1>{c}</h1><img src="data:image/png;base64,{im}">''')
            await h.evaluate('document.fonts.ready.then(()=>1)')
            await h.wait_for_timeout(300)
            await h.screenshot(path=f'fastlane/screenshots/en-US/large-{i}.png')
            await h.close()

        # icon and launch image
        mark = '''<svg viewBox="0 0 1024 1024" width="{0}" height="{0}"><defs><linearGradient id="a" x2="1" y2="1"><stop stop-color="#f6e2a8"/><stop offset=".5" stop-color="#dcb45a"/><stop offset="1" stop-color="#a87f2f"/></linearGradient></defs><rect x="300" y="236" width="500" height="330" rx="66" fill="#80642b"/><rect x="212" y="352" width="560" height="420" rx="78" fill="url(#a)"/><path d="M392 462l200 200m0-200l-200 200" stroke="#0b0a08" stroke-width="58" stroke-linecap="round"/></svg>'''
        A = 'ios/App/App/Assets.xcassets/'
        for size, m, out in ((1024, 1024, [A + 'AppIcon.appiconset/AppIcon-512@2x.png']),
                             (2732, 620, [A + f'Splash.imageset/splash-2732x2732{s}.png' for s in ('', '-1', '-2')])):
            h = await b.new_page(viewport=dict(width=size, height=size))
            await h.set_content(f'<body style="margin:0;background:#000;height:{size}px;display:grid;place-items:center">{mark.format(m)}')
            for o in out:
                await h.screenshot(path=o)
        assert not errors, errors


asyncio.run(main())
print('All checks passed')
