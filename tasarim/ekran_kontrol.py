"""Yerel Hugo derlemesinde temel gezinmeyi ve dar/geniş ekranlarda taşmaları denetle."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright

def ekran(sayfa, ad, bolum=None):
    import base64
    if bolum:
        sayfa.locator(bolum).first.evaluate("e=>e.scrollIntoView({block:'start',behavior:'instant'})")
    sayfa.evaluate("document.fonts.ready")
    sayfa.wait_for_timeout(350)
    foto = sayfa.screenshot(type="jpeg",quality=78,animations="disabled")
    veri = base64.b64encode(foto).decode("ascii")
    for i in range(0,len(veri),6000):
        print("GAFOTO_"+ad+"_"+str(i)+" "+veri[i:i+6000])

class Sessiz(SimpleHTTPRequestHandler):
    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            # Ekran değişince tarayıcı önceki görsel isteğini iptal edebilir.
            pass

    def log_message(self, *args):
        pass

with ThreadingHTTPServer(("127.0.0.1", 0), partial(Sessiz, directory="public")) as server, sync_playwright() as p:
    Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % server.server_port
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(timezone_id="Europe/Istanbul")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(8000)
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
    page.goto(base)
    page.evaluate("document.fonts.ready")
    logo = page.locator(".ga-kunye .logo img")
    assert logo.get_attribute("src") == page.locator(".alt-logo img").get_attribute("src") == "/images/logo.png"
    assert logo.evaluate("e=>e.naturalWidth>0")
    manset = page.locator(".ga-ust a").evaluate_all("links => links.map(a => a.href)")
    bant = page.locator(".ga-bant:not(.ga-acil) a").evaluate_all("links => links.map(a => a.href)")
    assert len(manset) == len(set(manset)) and not set(bant).intersection(manset)
    son = page.locator(".ak-guncel .ga-son li a").evaluate_all("links => links.map(a => a.href)")
    assert len(son) == 6 and not set(son).intersection(manset + bant[:1])
    assert page.locator(".ak-yan a").count() == 2
    assert page.locator(".ga-ust img[fetchpriority=high]").count() == 1
    for width in (1920, 1440, 1320, 1280, 1151, 1061, 1024, 981, 900, 820, 768, 641, 640, 420, 390, 360, 320):
        page.set_viewport_size({"width": width, "height": 940})
        stats = page.evaluate("""() => ({
            genislik: document.documentElement.scrollWidth,
            kirpilan: [...document.querySelectorAll('.hk-b, .ga-son li span, .yazar-baslik, .ak-yan h2')]
              .filter(el=> el.offsetWidth && (el.scrollWidth > el.clientWidth+2 || el.scrollHeight > el.clientHeight+2))
              .map(el=>el.innerText)
        })""")
        assert page.locator(".ga-sag .ga-ihbar").is_visible(), width
        assert logo.is_visible()
        assert logo.evaluate("""img=>{
            const {left, right} = img.getBoundingClientRect()
            return [...document.querySelectorAll('.ga-kunye .ga-btn,.ga-kunye .ga-ihbar')].every(button=>{
                const rect=button.getBoundingClientRect()
                return rect.right<=left || rect.left>=right
            })
        }"""), width
        if width > 980:
            nav = page.locator(".ga-nav nav").evaluate("el=>[el.scrollWidth,el.clientWidth]")
            if nav[0] > nav[1]+1:
                errors.append((width,"Menü taşması",nav))
        print(width, stats)
        if width in (1280,390,320,1320,1920):
            ekran(page,"ana"+str(width))
        if width in (1280,390):
            page.screenshot(path=f"ana-{width}.jpg",quality=75)
            page.mouse.move(0,0)
            ekran(page,"spor"+str(width),".ak-spor")
            page.locator("section.ak-spor").scroll_into_view_if_needed()
            page.wait_for_function("document.querySelector('.ak-spor img')?.naturalWidth>0")
            page.locator("section.ak-spor").screenshot(path=f"spor-{width}.jpg",quality=78)
            page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
        if stats["genislik"] > width or stats["kirpilan"]:
            errors.append((width,stats))
        # Harflerin çizgiden taşan uçları değil, manşetin gerçek kırpma sınırı önemlidir.
        for dot in page.locator('.ga-manset [data-sec]').all():
            dot.click()
            visible = page.locator('.ga-sahne:visible h2').evaluate("""h => {
                const range = document.createRange()
                range.selectNodeContents(h)
                const frame = h.closest('.ga-manset').getBoundingClientRect()
                const bottom = document.querySelector('.ga-idare').getBoundingClientRect().top
                return Array.from(range.getClientRects()).every(r => r.left >= frame.left &&
                    r.right <= frame.right && r.top >= frame.top && r.bottom <= bottom)
            }""")
            if not visible:
                errors.append((width, page.locator('.ga-sahne:visible h2').inner_text()))
        page.locator('.ga-manset [data-sec="0"]').click()
        page.evaluate("window.scrollTo(0,0)")
    for width in (390,1280):
        page.set_viewport_size({"width": width,"height": 940})
        page.locator(".ga-manset [data-sonra]").click()
        assert page.locator('.ga-manset [data-sec="1"]').get_attribute("aria-pressed")=="true"
        page.locator(".ga-manset [data-once]").click()
        page.locator("[data-ac=arama-panel]").click()
        assert page.locator("#arama-panel input").is_visible()
        page.keyboard.press("Escape")
        page.locator("[data-ac=mobil-menu]").click()
        assert page.locator("#mobil-menu").is_visible()
        page.keyboard.press("Escape")
        page.locator(".ga-sahne:visible a").click()
        page.locator("#haber-metni").wait_for()
        assert not page.locator(".wa-yuzen").count()
        assert page.locator(".ga-nav [aria-current=location]").count() == 1
        page.evaluate("document.fonts.ready")
        ekran(page,"haber"+str(width))
        page.screenshot(path=f"haber-{width}.jpg",quality=75)
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        size = lambda: page.locator("#haber-metni").evaluate("el=>parseFloat(getComputedStyle(el).fontSize)")
        old=size()
        page.locator('[data-boy="1"]').click()
        assert size() == old + 2
        page.locator('[data-boy="-1"]').click()
        assert size() == old
        page.locator(".ga-kunye .logo").click()
        page.locator("[data-yazarlar] [data-sonra]").click()
        page.wait_for_function("document.querySelector('.yazar-serit').scrollLeft>0")
        page.get_by_role("tab", name="Ekonomi", exact=True).click()
        assert page.locator("[role=tabpanel]:visible").count() == 1
        page.goto(base)
        print("Etkileşimler doğrulandı", width)
    page.set_viewport_size({"width":390,"height":880})
    assert page.locator('.ga-sahne:visible img[fetchpriority=high]').count() == 1
    assert not page.locator('#ig-galeri iframe').count()
    page.locator('[data-galeri]').click()
    assert page.locator('#ig-galeri iframe').count()
    page.locator('[data-galeri]').click()
    assert not page.locator('#ig-galeri iframe').count()
    page.locator('[data-tema-sec]').click()
    page.reload()
    assert page.locator('html').get_attribute("data-tema") == "gece"
    ekran(page,"gece390")
    page.screenshot(path="gece-390.jpg",quality=80)
    page.locator(".ga-sahne:visible a").click()
    assert page.locator('[data-tema-sec]').get_attribute("aria-pressed") == "true"
    page.locator('[data-tema-sec]').click()
    article = page.locator("[data-kaydir]")
    direct = "sol" if article.locator("[data-yon=sol]").count() else "sag"
    url = article.locator("[data-yon="+direct+"]").get_attribute("href")
    gesture = """(el, pos) => {
        const fire = (name,x,y) => {
            const t = new Touch({identifier:1,target:el,clientX:x,clientY:y});
            el.dispatchEvent(new TouchEvent(name,{touches:name==='touchstart'?[t]:[],changedTouches:[t],bubbles:true}));
        };
        fire('touchstart',190,320);
        fire('touchend',pos[0],pos[1]);
    }"""
    old = page.url
    end = 55 if direct == "sol" else 330
    article.evaluate(gesture,[end,610])
    assert page.url == old
    article.evaluate(gesture,[end,322])
    page.wait_for_url("**"+url)
    print("Gece modu, galeri ve haber kaydırma doğrulandı")
    page.goto(base)
    son_yazi = page.locator(".yazar-kart").filter(has_text="Musa Şimşek").first.get_attribute("href")
    for path,selector in (("ilceler/konyaalti/",".ga-yerler"),("yazarlar/musa-simsek/",".yazar-profil"),("yazarlar/",".yazar-izgara")):
        for width in (320,390,820,1280):
            page.set_viewport_size({"width":width,"height":900})
            page.goto(base+path)
            page.locator(selector).wait_for()
            assert page.evaluate("document.documentElement.scrollWidth") <= width, (path,width)
            if selector == ".yazar-profil":
                assert page.locator(".ga-son-yazi").get_attribute("href")==son_yazi
            if selector == ".ga-yerler" and page.locator(".ga-yerel img").count():
                ratio = page.locator(".ga-yerel img").evaluate("el => el.clientWidth/el.clientHeight")
                assert 1.55 < ratio < 1.82, (width,ratio)
            if width==390:
                page.screenshot(path=path.strip("/").split("/")[-1]+"-390.jpg",quality=78)
    browser.close()
    server.shutdown()
    assert not errors, errors
