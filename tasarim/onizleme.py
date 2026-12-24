"""Derlenmiş sayfalardan yerel inceleme paketi oluşturur. Yayın yapmaz."""
import os
import re
from pathlib import Path
from shutil import copy2
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

site = Path("public").resolve()
cikti = Path("onizleme").resolve()
host = "https://www.gazeteantalyam.com"

def dosya(yol):
    p = (site / unquote(urlsplit(yol).path).lstrip("/")).resolve()
    if not p.is_relative_to(site):
        raise ValueError("site kapsamı dışında")
    return p

def html(p):
    return BeautifulSoup(p.read_text(encoding="utf-8"), "html.parser")

def sec(s, css):
    return {a["href"] for a in s.select(css) if a.get("href","").startswith("/")}

def ekle(p):
    hedef = cikti / p.relative_to(site)
    if hedef.is_file():
        return
    hedef.parent.mkdir(parents=True,exist_ok=True)
    if p.suffix == ".css":
        css = re.sub(r'url\((["\x27]?)/fonts/', r'url(\1../fonts/', p.read_text(encoding="utf-8"))
        hedef.write_text(css,encoding="utf-8")
    else:
        copy2(p,hedef)

ana = html(site / "index.html")
sayfalar = {"/", "/yazarlar/", "/ilceler/", "/kose/"} | sec(ana,".ga-ust a,.ak-haberler a,.ak-spor a,.ga-bant-liste a,.ga-son li a,.yazar-kart,#ga-ilceler a,.ga-nav nav a")
sayfalar.update(sec(html(site / "yazarlar/index.html"), ".yazar-kutu"))
for yol in list(sayfalar):
    if yol.startswith(("/ilceler/","/yazarlar/")) and (dosya(yol) / "index.html").is_file():
        sayfalar.update(sec(html(dosya(yol)/"index.html"),".ga-yerel,.ga-son-yazi"))
for yol in list(sayfalar):
    if yol.startswith("/haber/") and (dosya(yol) / "index.html").is_file():
        sayfalar.update(sec(html(dosya(yol)/"index.html"), ".ga-komsu a"))
for p in (site/"fonts").glob("*.woff2"):
    ekle(p)
for yol in sorted(sayfalar):
    sayfa = dosya(yol)/"index.html"
    if not sayfa.is_file():
        continue
    s = html(sayfa)
    s.title.string = "Önizleme · "+s.title.get_text()
    def bag(u):
        if not u.startswith("/") or u.startswith("//"):
            return u
        p = dosya(u)
        if p.is_dir():
            if u not in sayfalar or not (p/"index.html").is_file():
                return host+u
            p = p/"index.html"
        elif p.is_file() and p.suffix.lower() in (".js",".css",".woff2",".jpg",".png",".webp",".svg",".jpeg",".ico"):
            ekle(p)
        else:
            return host+u
        return os.path.relpath(p, sayfa.parent).replace(os.sep,"/")
    for e in s.select("a[href],form[action],link[href],img[src],source[src],script[src]"):
        for k in ("src","action","href"):
            if e.get(k):
                e[k] = bag(e[k])
        if e.has_attr("srcset"):
            parts = [x.strip().split() for x in e["srcset"].split(",")]
            e["srcset"] = ", ".join(" ".join([bag(x[0]),*x[1:]]) for x in parts if x)
        if e.get("data-asil","").startswith("/"):
            e["data-asil"] = host + e["data-asil"]
    for devam in s.select(".ga-komsu [data-yon]"):
        if devam.get("href","").startswith("https:"):
            del devam["data-yon"]
    hedef = cikti / sayfa.relative_to(site)
    hedef.parent.mkdir(parents=True,exist_ok=True)
    hedef.write_text(str(s),encoding="utf-8")
print("Paketteki HTML sayfaları", len(list(cikti.rglob("index.html"))))
with sync_playwright() as p:
    tarayici = p.chromium.launch(channel="chrome",headless=True)
    sayfa = tarayici.new_page(viewport={"width":390,"height":880})
    sayfa.route("**/*",lambda r:r.continue_() if r.request.url.startswith("file:") else r.abort())
    sayfa.goto((cikti/"index.html").as_uri())
    assert sayfa.locator(".ga-sahne:visible img").evaluate("e=>e.naturalWidth")>0
    assert sayfa.locator(".ak-yan a").evaluate_all("links=>links.length===2 && links.every(a=>a.protocol==='file:')")
    sayfa.locator(".ga-manset [data-sonra]").click(timeout=4000)
    sayfa.locator(".ga-sahne:visible a").click(timeout=4000)
    sayfa.locator("#haber-metni").wait_for(timeout=4000)
    assert sayfa.url.startswith("file:")
    tarayici.close()
