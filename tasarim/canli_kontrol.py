"""Yayın sonrasında, herkese açık sitenin ana sayfasını ve manşet haberini denetle."""
from playwright.sync_api import sync_playwright

SITE = "https://www.gazeteantalyam.com/"


def denetle(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 880}, timezone_id="Europe/Istanbul",
                            service_workers="block", reduced_motion="reduce")
    page.set_default_timeout(15000)
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(SITE)
               and r.request.method == "GET" else r.abort())
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)[:180]))
    def kontrol():
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.documentElement.scrollWidth") <= width, "Yatay taşma"
        assert not errors, errors

    r = page.goto(SITE, wait_until="domcontentloaded", timeout=35000)
    print("Ana sayfa", width, page.url, r.status, r.headers.get("last-modified"))
    assert r.status == 200
    page.locator(".ga-manset").wait_for()
    kontrol()
    logo = page.locator(".ga-kunye .logo img")
    assert logo.is_visible() and logo.get_attribute("src") == "/images/logo.png"
    page.wait_for_function("document.querySelector('.ga-kunye .logo img')?.naturalWidth > 0")
    assert page.locator(".ga-sag .ga-ihbar").is_visible()
    assert not page.locator(".wa-yuzen").count()
    assert page.locator(".ga-sahne").count() > 1
    assert page.locator(".ak-yan a").count() == 2
    page.wait_for_function("Array.from(document.querySelectorAll('.ak-yan img')).every(img=>img.naturalWidth>0)")
    assert page.locator(".ak-guncel .ga-son li").count() == 6
    assert page.locator(".ak-spor .hk").count() > 0
    print("Yeni tasarım, yan kartlar, son haberler ve spor", width, "OK")
    page.locator('[data-tema-sec]').click()
    assert page.locator("html").get_attribute("data-tema") == "gece"
    page.locator('[data-tema-sec]').click()
    page.locator('.ga-manset [data-sec="0"]').click()
    page.locator(".ga-manset [data-sonra]").click()
    assert page.locator('.ga-manset [data-sec="1"]').get_attribute("aria-pressed") == "true"
    page.locator(".ga-manset [data-once]").click()
    page.wait_for_function("document.querySelector('.ga-sahne:not([hidden]) img')?.naturalWidth > 0")
    print("Gece modu, manşet, fotoğraf", width, "OK")
    page.locator(".ga-sahne:visible a").click()
    page.locator("#haber-metni").wait_for()
    assert page.url.startswith(SITE+"haber/")
    assert page.locator(".haber-bas h1").inner_text().strip()
    assert page.locator("#haber-metni").inner_text().strip()
    kontrol()
    def boy():
        return page.locator("#haber-metni").evaluate("el=>parseFloat(getComputedStyle(el).fontSize)")
    once = boy()
    page.locator('[data-boy="1"]').click()
    assert boy() == once + 2
    page.locator('[data-boy="-1"]').click()
    assert boy() == once
    kontrol()
    print("Canlı haber ve yazı boyutu", width, page.url, "OK")
    page.close()


def spor_kontrol(browser, width):
    """Yayına çıkan örnekte yerel dosya, kaynak bağlantısı ve kırpmayı denetle."""
    sayfa = browser.new_page(viewport={"width": width, "height": 880}, service_workers="block")
    sayfa.route("**/*", lambda r: r.continue_() if r.request.url.startswith(SITE)
                and r.request.method == "GET" else r.abort())
    yol = "haber/20261205-alanya-belediyespor-voleybolda-galatasarayi-maglup-etti-51f23/"
    for ek in ("", "?kontrol=spor-kurum"):
        cevap = sayfa.goto(SITE + yol + ek, wait_until="domcontentloaded", timeout=35000)
        kapak = sayfa.locator("figure.kapak").first
        foto = kapak.locator("img").first
        foto.wait_for(state="attached", timeout=12000)
        kaynak = kapak.locator("figcaption a").first
        print("Kurum fotoğrafı", width, cevap.status, cevap.headers.get("last-modified"),
              foto.get_attribute("alt"), kaynak.count())
        if kaynak.count():
            break
    assert cevap.status == 200
    assert kaynak.count() == 1 and kaynak.is_visible()
    assert kaynak.get_attribute("href") == "https://www.galatasaray.org/haber/voleybol/erkek-voleybol/on-hotels-alanya-bld-3-2-galatasaray-mades-mobilya/61557"
    assert kaynak.inner_text().strip() == "Galatasaray SK"
    assert foto.get_attribute("data-asil") == "/images/kurum/alanya-galatasaray-voleybol-20261205.png"
    sayfa.wait_for_function("document.querySelector('figure.kapak img')?.naturalWidth > 0")
    assert foto.is_visible() and foto.bounding_box()["width"] <= width
    assert sayfa.evaluate("document.documentElement.scrollWidth") <= width
    print("Spor yayında", width, sayfa.url, foto.evaluate("el=>el.currentSrc"),
          foto.evaluate("el=>el.naturalWidth"), kaynak.inner_text())
    sayfa.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for width in (390, 1280):
            spor_kontrol(browser, width)
        for width in (390, 1280):
            denetle(browser, width)
        browser.close()
