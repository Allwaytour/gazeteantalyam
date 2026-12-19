"""Yerel Hugo derlemesinde temel gezinmeyi ve dar/geniş ekranlarda taşmaları denetle."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright

class Sessiz(SimpleHTTPRequestHandler):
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
    for width in (1440, 1280, 1024, 820, 768, 640, 390, 360, 320):
        page.set_viewport_size({"width": width, "height": 940})
        stats = page.evaluate("""() => ({
            genislik: document.documentElement.scrollWidth,
            kirpilan: [...document.querySelectorAll('.hk-b, .ga-son li span, .yazar-baslik')]
              .filter(el=> el.offsetWidth && (el.scrollWidth > el.clientWidth+2 || el.scrollHeight > el.clientHeight+2))
              .map(el=>el.innerText)
        })""")
        print(width, stats)
        if width in (1280,390):
            page.screenshot(path=f"ana-{width}.jpg",quality=75)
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
        page.evaluate("document.fonts.ready")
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
    browser.close()
    server.shutdown()
    assert not errors, errors
