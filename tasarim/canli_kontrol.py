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
    assert page.locator(".ga-sahne").count() > 1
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


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for width in (390, 1280):
            denetle(browser, width)
        browser.close()
