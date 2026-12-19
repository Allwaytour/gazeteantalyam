"""Hugo çıktısında ana sayfa ve haber bağlarını kontrol eder. Yayın yapmaz."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
import json

class Sayfa(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
    def sinif(self, ad):
        return [a for _, a in self.tags if ad in a.get("class","").split()]
    def denetle(self):
        ids = [a["id"] for _, a in self.tags if "id" in a]
        assert len(ids) == len(set(ids)), "Çakışan kimlikler"
        assert sum(tag == "h1" for tag, _ in self.tags) == 1
        assert self.sinif("ga-bas")
        for tag, attrs in self.tags:
            if "aria-controls" in attrs:
                assert attrs["aria-controls"] in ids, attrs
            if tag == "img":
                assert attrs.get("src") and "alt" in attrs
            if tag == "a" and attrs.get("href", "").startswith(("/haber/", "/kategoriler/", "/ilceler/")):
                path = unquote(urlsplit(attrs["href"]).path).lstrip("/")
                assert (Path("public") / path / "index.html").exists(), path

ana = Sayfa(Path("public/index.html"))
ana.denetle()
assert 1 <= len(ana.sinif("ga-sahne")) <= 5
assert len(ana.sinif("yazar-kart")) > 0
assert json.loads(Path("public/index.json").read_text())
haberler = [a["href"] for t,a in ana.tags if t=="a" and a.get("href","").startswith("/haber/") and a["href"]!="/haber/"]
ilceler = {a["href"] for t,a in ana.tags if t=="a" and a.get("href","").startswith("/ilceler/") and a["href"]!="/ilceler/"}
assert len(ilceler) == 19, ilceler
for link in ilceler:
    sayfa = Sayfa(Path("public") / unquote(link.strip("/")) / "index.html")
    sayfa.denetle()
    assert sayfa.sinif("ga-yerler"), link
print("İlçe sayfaları", len(ilceler))
ornek = list(dict.fromkeys(haberler))
for yol in sorted(Path("public/haber").glob("*/index.html"), reverse=True):
    if len(ornek) >= 100:
        break
    if yol.parent.name.startswith("20") and ("ga-boy" in yol.read_text(encoding="utf-8")):
        ornek.append("/haber/"+yol.parent.name+"/")
        ornek = list(dict.fromkeys(unquote(x) for x in ornek))
assert len(ornek) >= 100
for link in ornek:
    sayfa = Sayfa(Path("public") / unquote(link.strip("/")) / "index.html")
    sayfa.denetle()
    assert sayfa.sinif("ga-boy")
print("Doğrulandı:", len(ornek), "haber,", len(ana.sinif("ga-sahne")), "manşet,", len(ana.sinif("yazar-kart")), "yazar.")
