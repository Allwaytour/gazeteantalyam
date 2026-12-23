"""Takım haberlerinde resmî kaynak keşfi. Alan adı listesi tek başına izin vermez."""
from datetime import date
import json
import re
from urllib.parse import urljoin, urlsplit

import requests
from lxml import html
from lxml.etree import ParserError

import gorsel_sec as gs
import kurum_foto as kf
import spor_gorsel as spor
from gorsel_yerel import duz, gecer

# Yalnız branş ve haberdeki takımlarla ilişkili sayfalarda ara.
FEDERASYON = {
    "futbol": ("tff.org", "Türkiye Futbol Federasyonu"),
    "futsal": ("tff.org", "Türkiye Futbol Federasyonu"),
    "basketbol": ("tbf.org.tr", "Türkiye Basketbol Federasyonu"),
    "voleybol": ("tvf.org.tr", "Türkiye Voleybol Federasyonu"),
    "hentbol": ("thf.org.tr", "Türkiye Hentbol Federasyonu"),
}
KULUP = {
    "antalyaspor": ("antalyaspor.com.tr", "Antalyaspor"),
    "alanyaspor": ("alanyaspor.org.tr", "Alanyaspor"),
    "galatasaray": ("galatasaray.org", "Galatasaray SK"),
    "karatay": ("karatay.bel.tr", "Karatay Belediyesi"),
    "pizza bulls": ("antalya.gsb.gov.tr", "Antalya Gençlik ve Spor İl Müdürlüğü"),
}
YEREL = {
    "antalya.gsb.gov.tr": "Antalya Gençlik ve Spor İl Müdürlüğü",
    "antalya.bel.tr": "Antalya Büyükşehir Belediyesi",
    "antalyaism.saglik.gov.tr": "Antalya İl Sağlık Müdürlüğü",
    "muratpasa-bld.gov.tr": "Muratpaşa Belediyesi",
    "konyaalti.bel.tr": "Konyaaltı Belediyesi",
    "kepez-bld.gov.tr": "Kepez Belediyesi",
    "alanya.bel.tr": "Alanya Belediyesi",
    "manavgat.bel.tr": "Manavgat Belediyesi",
    "akdeniz.edu.tr": "Akdeniz Üniversitesi",
    "alanya.edu.tr": "Alanya Alaaddin Keykubat Üniversitesi",
}
# Kulüplerin resmî haberlerinde kullandıkları kesin görsel sunucuları.
CDN = {"alanyaspor.org.tr": "cdn.alanyaspor.org.tr",
       "galatasaray.org": "hlkiurt3.rocketcdn.com"}
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
AJANS = re.compile(r"\b(?:aa|anadolu ajansi|iha|ihlas haber|dha|demiroren haber|anka|reuters|afp|getty|"
                   r"associated press|shutterstock|depositphotos|ap photo|epa)\b")
AYLAR = "ocak subat mart nisan mayis haziran temmuz agustos eylul ekim kasim aralik".split()


def alan(url):
    try:
        p = urlsplit(url)
        if p.scheme == "https" and p.hostname and p.netloc.lower() == p.hostname and "\\" not in url:
            return p.hostname.removeprefix("www.")
    except ValueError:
        pass
    return ""


def hedefler(hb, brief):
    dal = spor.brans(hb, brief)
    if dal not in FEDERASYON:
        return {}
    adlar = duz(f"{hb.get('baslik','')} {hb.get('spot','')}")
    sec = {}
    for takim, (host, isim) in KULUP.items():
        if takim == "antalyaspor" and "1207 antalyaspor" in adlar:
            continue
        if gecer(takim, adlar):
            sec[host] = isim
    fed, ad = FEDERASYON[dal]
    sec[fed] = ad
    return {**sec, **YEREL}


def gun(s):
    if not isinstance(s, str):
        return ""
    try:
        m = re.match(r"(\d{1,2})[./-](\d{1,2})[./-](20\d\d)\b", s.strip())
        if m:
            return date(*map(int, reversed(m.groups()))).isoformat()
        m = re.match(r"(\d{1,2}) ([a-z]+) (20\d\d)\b", duz(s))
        if m:
            return date(int(m[3]), AYLAR.index(m[2])+1, int(m[1])).isoformat()
        return date.fromisoformat(s.strip()[:10]).isoformat()
    except ValueError:
        return ""


def yapilar(nesne):
    if isinstance(nesne, list):
        for oge in nesne:
            yield from yapilar(oge)
    elif isinstance(nesne, dict):
        yield nesne
        for k in ("@graph", "mainEntity", "image", "primaryImageOfPage"):
            yield from yapilar(nesne.get(k))


def oku(kok, url):
    """Fotoğrafa bağlı altyazı gerekir. Sayfa başlığını altyazı yerine koyma."""
    meta = {(m.get("property") or m.get("name") or m.get("itemprop") or "").lower(): m.get("content")
            for m in kok.xpath("//meta[@content]")}
    tarihler = [meta.get(k) for k in ("article:published_time", "datepublished", "pubdate", "date")]
    kareler = []
    for s in kok.xpath('//script[@type="application/ld+json"]/text()')[:12]:
        try:
            for o in yapilar(json.loads(s)):
                if o.get("@type") in ("NewsArticle", "Article", "SportsArticle", "ReportageNewsArticle"):
                    tarihler.append(o.get("datePublished"))
                if o.get("@type") == "ImageObject":
                    k = o.get("contentUrl") or o.get("url")
                    kareler.append((k, o.get("caption") or o.get("description") or "", o.get("license"),
                                    o.get("dateCreated"), o.get("creditText") or o.get("copyrightHolder") or ""))
        except (ValueError, RecursionError):
            continue
    if len(kok.xpath('//meta[@property="og:image"]')) == 1:
        kareler.append((meta.get("og:image"), meta.get("og:image:alt"), None, "", ""))
    for im in kok.xpath("//img[@src or @data-src]")[:180]:
        alt = im.get("alt", "")
        fig = im.xpath("ancestor::figure[1]")
        if fig and len(fig[0].xpath(".//img")) == 1:
            altyazi = " ".join(fig[0].xpath(".//figcaption//text()"))
            if altyazi:
                alt = (alt + " " + altyazi).strip()
        kareler.append((im.get("data-src") or im.get("src"), alt, None, "", ""))
    tarihler += kok.xpath('//*[@itemprop="datePublished"]/@datetime | //article//time[1]/@datetime')
    if not any(gun(t) for t in tarihler):
        tarihler += kok.xpath('//time/@datetime | //*[contains(@class,"tarih") or contains(@class,"date")]/text()')[:1]
    yayinlar = {gun(t) for t in tarihler if gun(t)}
    tarih = yayinlar.pop() if len(yayinlar) == 1 else ""
    for tag in kok.xpath("//script|//style|//nav|//footer|//aside|//noscript"):
        tag.drop_tree()
    metin = " ".join((kok.xpath("//article") or kok.xpath("//main") or [kok])[0].itertext())
    adaylar = []
    for dosya, alt, lisans, cekim, kredi in kareler:
        if not isinstance(dosya, str) or not dosya:
            continue
        if isinstance(kredi, dict):
            kredi = kredi.get("name") or "?"
        if not isinstance(kredi, str) or len(kredi) > 160 or (cekim and not gun(cekim)):
            lisans, kredi = "belirsiz", ""
        # Altyazısı bulunmayan ImageObject bile bir lisans kısıtı taşıyabilir.
        alt = " ".join(alt.split()) if isinstance(alt, str) else ""
        adaylar.append((urljoin(url, dosya), alt, lisans, gun(cekim), kredi))
    return tarih, " ".join(metin.split()), adaylar


def izin_bul(kayitlar, url, foto, lisans):
    # Sayfaya veya dosyaya konmuş ret, daha genel izinlerin önüne geçer.
    eslesen = [k for k in kayitlar if k.get("alan") and any(
        alan(u) == k["alan"] or alan(u).endswith("." + k["alan"]) for u in (url, foto))]
    if any(k.get("izin") is not True or k.get("haber_gorseli") is not True for k in eslesen):
        return None
    yetki = [k for k in eslesen if alan(url) == k["alan"] or (
        k["alan"] in {"bel.tr", "gov.tr"} and alan(url).endswith("." + k["alan"]))]
    if not yetki:
        return None
    kayit = max(yetki, key=lambda k: len(k["alan"]))
    if not str(kayit.get("dayanak") or "").strip() or lisans not in (None, "", CC0):
        return None
    return "Kurum izni", kayit["dayanak"], kayit.get("kosul", "")


def sayfa_adaylari(hb, brief, url, veri, izinler):
    tarih, metin, kareler = veri
    kurum = hedefler(hb, brief).get(alan(url))
    if not kurum or not tarih or not gun(str(hb.get("tarih") or "")):
        return []
    konu = spor.takim_metni(metin[:4500])
    takimlar = spor.takim_adlari(brief)
    if not takimlar or any(not gecer(spor.takim_metni(ad), konu) for ad in takimlar):
        return []
    dal = spor.brans(hb, brief)
    dallar = spor.branslar(konu)
    if dallar and dal not in dallar:
        return []
    ana = f"{hb.get('baslik','')} {hb.get('spot','')}"
    skor = spor.skorlar(ana)
    if len(skor) > 1:
        return []
    if skor and not skor.issubset(spor.skorlar(metin[:4500])):
        return []
    if spor.DISIPLIN.search(duz(ana)) and not spor.DISIPLIN.search(konu):
        return []
    # Aynı görsel bir kez JSON-LD'de, ayrıca img ve og:image olarak geçebilir.
    # Daha kısıtlayıcı lisansı, arşiv notunu veya ajans adını kaybetme.
    adaylar = []
    for foto, alt, lisans, cekim, kredi in kareler:
        if not 5 <= len(alt) <= 450 or not alan(foto) or alan(foto) not in (alan(url), CDN.get(alan(url))):
            continue
        if kf.ISTENMEYEN_GORSEL.search(urlsplit(foto).path) or "noimg" in foto.lower():
            continue
        ayni = [k for k in kareler if k[0] == foto]
        if any(k[2] and k[2] != CC0 for k in ayni):
            continue
        if any(k[4] and duz(k[4]) != duz(kurum) for k in ayni):
            continue
        if any(k[3] and (not 0 <= (date.fromisoformat(tarih)-date.fromisoformat(k[3])).days <= 4
                         or abs((date.fromisoformat(str(hb['tarih'])[:10])-date.fromisoformat(k[3])).days) > 4)
               for k in ayni):
            continue
        bilgiler = duz(" ".join(k[1] + " " + k[4] for k in ayni))
        if AJANS.search(bilgiler) or re.search(r"\b(arsiv|temsili|stok|gecen sezon|eski sezon|file photo)\b", bilgiler):
            continue
        if spor.branslar(duz(alt)) - {dal} or kf.AJANS_KREDISI.search(metin):
            continue
        izin = izin_bul(izinler, url, foto, lisans)
        if not izin:
            continue
        a = dict(kaynak="kurum", id="kurum:"+foto, url=foto, kucuk=foto, orijinal=foto,
                 sayfa=url, kurum_tarihi=tarih, foto_alt=alt, aciklama=alt, sorgu="resmî spor haberi",
                 spor_izin=True, sahip=kurum, lisans=izin[0], lisans_kaniti=izin[1], kosul=izin[2],
                 fotografci="", cekim_yili=cekim[:4])
        if spor.olay_kaniti(hb, brief, a):
            adaylar.append(a)
    return adaylar


def sayfa(url):
    with requests.get(url, headers={"User-Agent": kf.UA}, timeout=(3, 6),
                      stream=True, allow_redirects=False) as r:
        if r.status_code != 200 or "text/html" not in r.headers.get("Content-Type", ""):
            raise ValueError("haber sayfası alınamadı")
        veri = bytearray()
        for parca in r.iter_content(65536):
            veri.extend(parca)
            if len(veri) > 3 * 1024 * 1024:
                raise ValueError("sayfa çok büyük")
    if not veri:
        raise ValueError("boş sayfa")
    return html.fromstring(bytes(veri), parser=html.HTMLParser(no_network=True, encoding="utf-8"))


def dizinler(hb, brief, siteler, onbellek, notlar):
    """Arama motoru dizine almadan önce ilgili kulübün haber akışına bak."""
    adresler = {
        "alanyaspor.org.tr": "https://www.alanyaspor.org.tr/haberler",
        "antalyaspor.com.tr": "https://www.antalyaspor.com.tr/tr/",
        "karatay.bel.tr": "https://www.karatay.bel.tr/haberler",
    }
    dal = spor.brans(hb, brief)
    if dal == "futbol":
        adresler["galatasaray.org"] = "https://www.galatasaray.org/haberler/futbol/43"
    elif dal == "voleybol" and "efeler ligi" in duz(f"{hb.get('baslik','')} {hb.get('spot','')}"):
        adresler["galatasaray.org"] = "https://www.galatasaray.org/haberler/voleybol/erkek-voleybol/144?page=1"
    takimlar = [spor.takim_metni(ad) for ad in spor.takim_adlari(brief)]
    for host, url in adresler.items():
        if host not in siteler:
            continue
        anahtar = "spor-dizin:" + url
        if anahtar not in onbellek:
            try:
                kok = sayfa(url)
                onbellek[anahtar] = [(urljoin(url, a.get("href")), spor.takim_metni(a.text_content()[:450]))
                                      for a in kok.xpath("//a[@href]")[:350]]
            except (requests.RequestException, ValueError, ParserError):
                notlar.append("kulüp dizini okunamadı")
                onbellek[anahtar] = []
        for link, baslik in onbellek[anahtar]:
            if (alan(link) == host and re.search(r"/(?:haber/|haberdetay/|tr/haber)", link, re.I)
                    and all(gecer(ad, baslik) for ad in takimlar)):
                yield link


def sayfalar(hb, brief, siteler, onbellek, notlar):
    if alan(hb.get("kaynak_url") or "") in siteler:
        yield hb["kaynak_url"]
    yield from dizinler(hb, brief, siteler, onbellek, notlar)
    adlar = spor.takim_adlari(brief)
    sorgu = " ".join(re.sub(r"[^\w ]", " ", ad) for ad in adlar[:2])
    try:
        sonuclar = kf.google_ara(sorgu, alanlar=tuple(siteler))
    except requests.RequestException:
        notlar.append("spor kaynakları arama servisi yanıt vermedi")
        sonuclar = []
    for sonuc in sorted(sonuclar, key=lambda x: list(siteler).index(alan(x["alan"]))
                        if alan(x["alan"]) in siteler else len(siteler))[:6]:
        adres = kf.cozumle(sonuc["link"])
        if alan(adres) in siteler and alan(adres) == alan(sonuc["alan"]):
            yield adres


def ara(hb, brief, notlar, onbellek):
    siteler = hedefler(hb, brief)
    if not siteler or not spor.takim_adlari(brief):
        return []
    if not gun(str(hb.get("tarih") or "")):
        return []
    izinler = gs.izinleri_oku()
    if not izinler:
        notlar.append("spor fotoğrafı izin kayıtları okunamadı")
        return []
    siteler = {host: ad for host, ad in siteler.items()
               if izin_bul(izinler, "https://"+host, "https://"+host, None)}
    if not siteler:
        return []
    adaylar, bakilan = {}, set()
    for url in sayfalar(hb, brief, siteler, onbellek, notlar):
        host = alan(url)
        if host not in siteler or url in bakilan:
            continue
        if not izin_bul(izinler, url, url, None):
            continue
        bakilan.add(url)
        try:
            anahtar = "spor:" + url
            if anahtar not in onbellek:
                onbellek[anahtar] = oku(sayfa(url), url)
            for a in sayfa_adaylari(hb, brief, url, onbellek[anahtar], izinler):
                adaylar.setdefault(a["id"], a)
        except (requests.RequestException, ValueError, TypeError, ParserError):
            notlar.append("resmî spor sayfası incelenemedi")
        if adaylar or len(bakilan) >= 4:
            break
    notlar.append(f"Spor taraması {len(bakilan)} sayfa, {len(adaylar)} izinli kare")
    return list(adaylar.values())[:3]
