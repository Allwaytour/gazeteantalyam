"""Antalya haberlerinde yer eşleştirme, konu çeşitliliği ve sorgu seçimi.

Dizin yalnızca Commons dosya adlarını tutar. Bir kayıt, yayın izni veya
olay eşleşmesi anlamına gelmez. Güncel dosya bilgisi ve görüntü ayrıca incelenir.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
ILCELER = ("Akseki", "Aksu", "Alanya", "Demre", "Döşemealtı", "Elmalı", "Finike",
           "Gazipaşa", "Gündoğmuş", "İbradı", "Kaş", "Kemer", "Kepez", "Konyaaltı",
           "Korkuteli", "Kumluca", "Manavgat", "Muratpaşa", "Serik")
_CEVIR = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")
# Kısa ve çok anlamlı yer adları yalnızca açık yer bağlamında kullanılır.
BELIRSIZ = {"kas", "kemer", "elmali", "aksu"}
MEKAN = re.compile(r"\b(?:ilce|sahil|belediye|kaymakam|marina|kale|adliye|kent|liman|koy|plaj|havaliman|antalya|turkiye)\w*")
# Yedek sorgu başlıktaki somut konuya bağlıdır. Önceki sorgular tekrarlanmaz.
KONULAR = (
    (r"\b(?:kira|barinma|konut|daire fiyat)\w*", ("apartment building exterior", "residential apartments")),
    (r"\b(?:asgari ucret|emekli maas|maas zam|turk lirasi)\w*", ("turkish lira", "turkish banknotes")),
    (r"\b(?:mahkeme|adliye|tutukla|tahliye karari|iddianame|savcilik)\w*", ("justice scales", "law books")),
    (r"\b(?:toplu tasima|otobus|duraklari)\w*", ("public bus stop", "city bus interior")),
    (r"\b(?:taksi|taksici)\w*", ("yellow taxi turkey", "taxi meter")),
    (r"\b(?:elektrik kesinti|elektrik hat|elektrik fatura)\w*", ("electricity pylons", "power lines")),
    (r"\b(?:su kesinti|icme suyu|su fatura)\w*", ("water tap", "water meter")),
    (r"\b(?:saganak|yagmur|yagis)\w*", ("rain street", "rain drops window")),
    (r"\b(?:kuraklik|barajlarda)\w*", ("drought soil", "reservoir drought")),
    (r"\b(?:sera|domates|narenciye)\w*", ("vegetable greenhouse", "greenhouse farming")),
    (r"\b(?:otel|konaklama)\w*", ("hotel reception", "hotel room")),
    (r"\b(?:antalyaspor|alanyaspor|futbol|futbolcu|hakem)\w*", ("soccer ball grass", "football pitch")),
    (r"\b(?:yuzme|yuzucu)\w*", ("swimming lanes", "swimming pool")),
    (r"\b(?:golf)\w*", ("golf course", "golf ball grass")),
    (r"\b(?:ihale|protokol|sozlesme)\w*", ("contract document pen", "signing documents")),
    (r"\b(?:basin aciklama|basin toplant|basina acikla)\w*", ("press microphones", "microphone podium")),
    (r"\b(?:ucus|havaliman|havaalan)\w*", ("airport runway", "airport departure board")),
)


def duz(metin):
    return re.sub("[^a-z0-9]+", " ", str(metin or "").translate(_CEVIR).lower()).strip()


def gecer(soz, metin):
    # Kesme işaretli ekler duz() ile ayrılmıştır. Sözcük ortasında eşleşme yok.
    return bool(re.search(r"\b" + re.escape(duz(soz)) + r"(?:nda|nde|na|ne|nin|nun|ni|nu|si|leri|lari)?\b", metin))


@lru_cache(maxsize=1)
def dizin():
    with (KOK / "data" / "antalya_gorsel_arsivi.json").open(encoding="utf-8") as f:
        return json.load(f)


def metin_ve_ilce(hb):
    return duz(f"{hb.get('baslik', '')} {hb.get('spot', '')}"), duz(hb.get("ilce"))


def eslesen(hb):
    metin, ilce = metin_ve_ilce(hb)
    for yer in dizin():
        bolge = duz(yer["ilce"])
        if ilce and ilce != "antalya" and bolge not in (ilce, "antalya"):
            continue
        if not (ilce or gecer("antalya", metin) or gecer(bolge, metin)):
            continue
        if any(gecer(k, metin) for k in yer["konu"]):
            yield yer


def dosyalar(hb):
    # Sonraki denemelerde aynı ilk sekiz dosyada kalma.
    yerler = sorted(eslesen(hb), key=lambda y: -len(y["konu"][0]))
    adlar = list(dict.fromkeys(ad for yer in yerler for ad in yer["dosyalar"]))
    if len(adlar) > 8:
        i = int(hb.get("deneme") or 0)*8 % len(adlar)
        adlar = adlar[i:] + adlar[:i]
    return adlar[:8]


def yanlis_ilce(hb, gorunen):
    metin, ilce = metin_ve_ilce(hb)
    if not (ilce or gecer("Antalya", metin)):
        return ""
    g = duz(gorunen)
    # Gazipaşa-Alanya tek bir havalimanının iki adıdır.
    if "gazipasa alanya" in g and re.search(r"\b(?:terminal|airport|havaliman|havaalan)", g):
        g = g.replace("gazipasa alanya", "gazipasa")
    if re.search(r"\bgazipasa\b", metin) and re.search(r"\bantalya (?:airport|havaliman|havaalan)", g):
        return "Antalya Havalimanı"
    for ad in ILCELER:
        k = duz(ad)
        if k == ilce or gecer(k, metin) or not gecer(k, g):
            continue
        if k in BELIRSIZ and not MEKAN.search(g):
            continue
        return ad
    return ""


def sorgular(hb, brief):
    """En çok üç İngilizce, iki Türkçe sorgu. Yeni denemede konuyu çeşitlendir."""
    n = int(hb.get("deneme") or 0)
    en = list(brief.get("sorgular_en") or [])
    tr = list(brief.get("sorgular_tr") or [])
    metin, ilce = metin_ve_ilce(hb)
    konu = next((ar for s in (duz(hb.get("baslik")), metin)
                 for k, ar in KONULAR if re.search(k, s)), ())
    if konu and (n or len(en) < 2):
        en = [konu[(max(1, n) - 1) % len(konu)]] + en + list(konu)
    if n and len(tr) > 1:
        tr = tr[n % len(tr):] + tr[:n % len(tr)]
    yer = next(eslesen(hb), None)
    if yer:
        tr.insert(0, yer["konu"][0])
    elif ilce and (n or not tr):
        # Bir ilçenin genel manzarasını her olaya önermek yerine, adı geçen
        # kurumu / mekânı yer adıyla birlikte arat.
        ad = next((v["ad"] for v in brief.get("varliklar", [])
                   if v["tur"] in ("mekan", "kurum") and duz(v["ad"]) in metin), "")
        if ad and not gecer(ilce, duz(ad)):
            tr.insert(0, f"{hb['ilce']} {ad}"[:90])
    def tek(liste):
        seen = {}
        for x in liste:
            if duz(x):
                seen.setdefault(duz(x), x)
        return list(seen.values())
    return tek(en)[:3], tek(tr)[:2]


def motif(aciklama):
    """Yakın tarihli benzer stok konuları yalnızca eşit puanda geri al."""
    s = duz(aciklama)
    for k, desen in (("para", r"\b(?:banknot|turk lira|kagit para|madeni para)"),
                     ("hukuk", r"\b(?:adalet terazi|hukuk kitap|terazi)"),
                     ("kelepce", r"\bkelepce"), ("mikrofon", r"\bmikrofon"),
                     ("konut", r"\b(?:apartman|konut)"), ("top", r"\bfutbol top")):
        if re.search(desen, s):
            return k
    return ""

# İlk puandan bağımsız ikinci kontrol. Gerekçe, anahtar kelime ve dosya
# adından değil, sadece görüntüde görüldüğü bildirilen ayrıntılardan hareket et.
KARSIT = (
    (r"\b(?:kira|konut|barinma)\w*", r"\b(?:banknot|lira|para|doviz|madeni)\w*",
     r"\b(?:ev|konut|bina|anahtar|site|daire|apartman|kira|tapu|emlak)\w*"),
    (r"\b(?:cop ?31|iklim zirve|iklim konferans)\w*", r"\b(?:otobus|durak|taksi|tramvay)\w*",
     r"\b(?:iklim|cop ?31|konferans|zirve|ulasim|servis)\w*"),
    (r"\b(?:taksi|taksici)\w*", r"\b(?:otobus|tramvay|metrobus)\w*", r"\btaksi\w*"),
    (r"\b(?:yuzme|yuzucu)\w*", r"\b(?:futbol|basketbol|voleybol|banknot|apartman)\w*",
     r"\b(?:kulvar|havuz|yuzucu|yuzme)\w*"),
    (r"\b(?:antalyaspor|alanyaspor)\w*", r"\b(?:galatasaray|fenerbahce|besiktas|trabzonspor)\w*",
     r"\b(?:antalyaspor|alanyaspor)\w*"),
    (r"\b(?:orman yangin|ormanlik alan\w* yangin)\w*", r"\b(?:apartman|fabrika|bina|daire)\w*",
     r"\b(?:agac|orman|calilik)\w*"),
    (r"\b(?:elektrik kesint|elektrik hat)\w*", r"\b(?:musluk|su boru|su sayac)\w*",
     r"\b(?:elektrik|trafo|kablo)\w*"),
    (r"\b(?:su kesint|icme suyu)\w*", r"\b(?:trafo|elektrik direg|elektrik hat)\w*",
     r"\b(?:su|boru|musluk)\w*"),
)

def ikinci_kontrol(hb, gorunen):
    konu = duz(hb.get("baslik"))
    kare = duz(gorunen)
    if not konu or not kare:
        return ""
    # Toplu taşımanın nasıl değiştiği haberin konularından biriyse,
    # konferans haberindeki otobüs fotoğrafı doğrudan ilgili olabilir.
    baglam = duz(hb.get("baglam"))
    if re.search(r"\b(?:cop ?31|iklim zirve|iklim konferans)", konu) and "otobus" in kare:
        if "otobus" in duz(hb.get("spot")) or len(re.findall(r"\botobus\w*", baglam)) >= 2:
            return ""
    for ana, yan, kanit in KARSIT:
        if re.search(ana, konu) and re.search(yan, kare) and not re.search(kanit, kare) and not re.search(yan, konu):
            return "ana konu ile görüntüde anlatılan nesne çelişiyor"
    for takim, diger in (("antalyaspor", "alanyaspor"), ("alanyaspor", "antalyaspor")):
        if takim in konu and diger not in konu and diger in kare and takim not in kare:
            return "farklı takım"
    return ""

def kisi_kaniti(hb, brief, sayfa, fotograf):
    """Kimlik tahmini yapılmaz. Kurumun seçili kareye ait açıklaması aranır."""
    metin, _ = metin_ve_ilce(hb)
    kisiler = {duz(v["ad"]) for v in brief.get("varliklar", []) if v.get("tur") == "kisi"}
    return any(len(ad.split()) >= 2 and all(gecer(ad, duz(s)) for s in (metin, sayfa, fotograf)) for ad in kisiler)
