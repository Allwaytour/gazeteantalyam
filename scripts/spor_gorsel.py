"""Takım haberlerinde yalnız aynı olaya ait kurum karesi veya tarafsız nesne kullan."""
from datetime import date
import re

from gorsel_yerel import duz, gecer

TALIMAT = """
TAKIM HABERLERİ. Her adayın dört ek alanını mutlaka döndür.
- spor_brans: Görseldeki donanıma ve sahaya göre futbol, basketbol, voleybol, hentbol, futsal veya belirsiz.
- spor_kare: Belirli bir oyuncu, topluluk, forma, kulüp veya müsabaka içeriyorsa yalnızca aynı olayın
  doğrulanmış kurum karesine "olay" de. Tamamen boş saha ya da spor malzemesi "nesne", diğerleri "belirsiz".
- spor_isaret: İnsan, forma, takım işareti, tanınan stat, reklam, bayrak veya maç kimliği varsa true.
  Emin değilsen true. Nesnenin üzerindeki küçük üretici adı tek başına takım işareti sayılmaz.
- spor_uyum: Yalnızca kurumun kare açıklaması, takımlar, karşılaşma, dönem ve haberdeki olay eşleşirse true.
  Aynı formayı taşıyan eski oyuncu, farklı maç, yanlış sezon ve henüz oynanmamış maça aitmiş gibi gösterilen
  görüntüler çelişkidir. Maç öncesinde yalnızca o karşılaşmaya hazırlanan takımın doğrulanmış antrenman
  görüntüsüne "olay" de ve "gorunen" alanında antrenmanı belirt. Disiplin haberinde sıradan maç karesini reddet.
  Yüzden kimlik veya dış görünüşten vatandaşlık çıkarımı yapma.
- Stoktan kişili maç karesini, takım sevincini ve arşiv portresini reddet. Gerekçe ile puan tutarlı olsun.
  Uygun güncel maç karesi bulunmadığında insansız ve işaretsiz branş nesnesi 7-8 alabilir.
  Tribün haberlerinde boş koltuklar uygundur. 'gorunen' alanına yalnızca görünen nesneyi ve branşını yaz.
"""

# Başlıkta kulübün adı basketbol, hentbol vb. şubeyi tek başına belirlemez.
# Önce metinde açıkça belirtilen branş, sonra sınıf ve futbol terimleri.
BRANSLAR = {
    "basketbol": r"basketbol\w*|basketball|pota(?:si|lar)?|ribaund\w*|tb2l|bsl",
    "voleybol": r"voleybol\w*|volleyball|sultanlar ligi|efeler ligi",
    "hentbol": r"hentbol\w*|handball",
    "futsal": r"futsal\w*",
    "futbol": r"futbol\w*|soccer|pfdk\w*|tff|ofsayt\w*",
}
ARAMA = {
    "basketbol": ("indoor basketball hoop", "basketball hardwood floor", "basketball net", "basketball court parquet"),
    "voleybol": ("volleyball ball", "volleyball net indoor", "empty volleyball court"),
    "hentbol": ("handball ball floor", "indoor handball goal", "handball court empty"),
    "futsal": ("futsal ball court", "indoor futsal goal", "futsal court"),
    "futbol": ("soccer ball pitch", "soccer goal net", "football corner flag", "soccer ball grass"),
}
KULUP = re.compile(r"\b(?:[a-z]+spor|galatasaray|fenerbahce|besiktas|pizza bulls|milli takim\w*)\b")
OYUN = re.compile(r"\b(?:mac\w*|deplasman\w*|karsilasma\w*|konuk edi\w*|derbi\w*|transfer\w*|lig\w*|"
                  r"sampiyon\w*|takim\w*|antrenman\w*|teknik direktor\w*|turnuva\w*|maglup|yendi|yenildi|galibiyet\w*)\b")
INSAN = re.compile(r"\b(?:oyuncu|sporcu|futbolcu|basketbolcu|voleybolcu|hentbolcu|kaleci|hakem|taraftar|seyirci|"
                   r"antrenor|formal[i]|forma|takim|arma|amblem|reklam|logo|portre|yuzu|insan|kadin|erkek|cocuk|"
                   r"kutlama|sevinc|mucadele|smac|player|jersey|fans?|athlete|people|match|goalkeeper|nba|wnba|uefa)\w*\b")
CELISKI = re.compile(r"\b(?:uyusm\w*|eslesm\w*|ortusm\w*|dogrulanam\w*|uyumlu degil|uymuyor|"
                     r"(?:farkli|baska|yanlis|ilgisiz|eski) (?:bir )?(?:takim|sezon|forma|mac|sporcu|kulup|oyuncu)\w*|"
                     r"(?:takim|forma|sezon|mac|oyuncu)\w* (?:tam olarak )?(?:farkli|belirsiz|yanlis|belli degil))\b")
NESNE = {
    "basketbol": r"pota\w*|basketbol (?:top\w*|saha\w*|cember\w*)|basketball (?:hoop|ball|court)",
    "voleybol": r"voleybol (?:top\w*|file\w*|saha\w*)|volleyball (?:net|court|ball)",
    "hentbol": r"hentbol (?:top\w*|kale\w*|saha\w*)|handball (?:goal|court|ball)",
    "futsal": r"futsal (?:top\w*|kale\w*|saha\w*)|futsal (?:goal|court|ball)",
    "futbol": r"futbol (?:top\w*|kale\w*|saha\w*)|soccer (?:ball|goal|field)|kose (?:dire\w*|bayra\w*)|korner bayra\w*",
}


def branslar(s):
    return {k for k, desen in BRANSLAR.items() if re.search(rf"\b(?:{desen})\b", s)}


def brans(hb, brief):
    ana = duz(f"{hb.get('baslik','')} {hb.get('spot','')}")
    spor = duz(hb.get("kategori")) == "spor"
    takim = any(v.get("tur") == "takim" for v in brief.get("varliklar", []))
    ad = KULUP.search(ana)
    tur = duz(hb.get("gorsel_sinif"))
    if not (spor or takim or (ad and OYUN.search(ana)) or branslar(ana) or tur in ARAMA):
        return ""
    for s in (ana, duz(hb.get("baglam"))[:900]):
        bulunan = branslar(s)
        if len(bulunan) == 1:
            return next(iter(bulunan))
        if bulunan:
            return tur if tur in bulunan else "belirsiz"
    if tur in ARAMA:
        return tur
    if re.search(r"\b(?:yuzme|gures|atletizm|tenis|golf|bisiklet|jimnastik|boks|karate|kayak|satranc|okculuk)\w*", ana):
        return ""
    if ad and re.search(r"\b(?:gol(?:u|le|ler\w*)?|super lig|penalti\w*|forvet\w*|stoper\w*)\b", ana):
        return "futbol"
    return "belirsiz" if takim or (ad and (spor or OYUN.search(ana))) or (spor and re.search(r"\b(?:mac|deplasman|derbi|takim)\w*", ana)) else ""


def tribun(hb):
    return bool(re.search(r"\b(?:tezahurat|taraftar|tribun|seyirci)\w*",
                          duz(" ".join(str(hb.get(k) or "") for k in ("baslik","spot","baglam")))))


def sorgular(hb, tur, en, tr):
    if tur not in ARAMA:
        return en, tr
    dizi = list(ARAMA[tur])
    if tur == "futbol" and tribun(hb):
        dizi = ["empty stadium seats", "football stadium seats"] + dizi
    n = int(hb.get("deneme") or 0) % len(dizi)
    # Kulüp adları kurum aramasında kalır. Stok aramada maç/oyuncu fotoğrafı isteme.
    return (dizi[n:]+dizi[:n])[:3], [tur+" topu", tur+" sahası"]


ONIZLEME = re.compile(r"\b(?:oynanacak\w*|agirlayacak\w*|konuk edecek\w*|karsilasacak\w*|konuk ediyor|"
                       r"karsi karsiya gelecek\w*|deplasmana gidecek\w*|deplasmanina cikacak\w*|maca dogru|yarin)\b")
HAZIRLIK = re.compile(r"\b(?:antrenman|idman)\w*\b")
DISIPLIN = re.compile(r"\b(?:pfdk|disiplin|tezahurat|sevk)\w*\b")
SKOR = re.compile(r"(?<![\d./:-])(\d{1,3})\s*[-–—]\s*(\d{1,3})(?![\d./:-])")


def skorlar(s):
    return {tuple(sorted((int(a), int(b)))) for a, b in SKOR.findall(str(s or ""))}


def takim_metni(metin):
    # Başka kulüplere veya yaş gruplarına genellemeden resmî kısa yazımlar.
    s = re.sub(r"\balanya bld\b", "alanya belediyespor", duz(metin))
    return re.sub(r"\b(?:alanyaspor|antalyaspor)umuz\b", lambda m: m[0][:-4], s)


def takim_adlari(brief):
    return list(dict.fromkeys(v["ad"] for v in brief.get("varliklar", [])
                              if v.get("tur") == "takim" and duz(v.get("ad"))))


def olay_kaniti(hb, brief, a):
    """Resmî sayfa, yakın yayın tarihi ve doğrudan seçilen kareye ait açıklama gerekir."""
    if a.get("kaynak") != "kurum" or not a.get("sayfa") or not a.get("lisans_kaniti"):
        return False
    try:
        gun = date.fromisoformat(str(hb["tarih"])[:10])
        haber = date.fromisoformat(str(a["kurum_tarihi"])[:10])
    except (ValueError, KeyError):
        return False
    if abs((gun-haber).days) > 4:
        return False
    alt = takim_metni(a.get("foto_alt"))
    metin = takim_metni(f"{hb.get('baslik','')} {hb.get('spot','')}")
    if not alt or re.search(r"\b(?:arsiv|temsili|stok|gecen sezon|eski sezon|file photo)\b", alt):
        return False
    if any(int(y) not in {gun.year, gun.year-1, gun.year+1} for y in re.findall(r"\b(?:19|20)\d{2}\b", alt)):
        return False
    takimlar = {takim_metni(ad) for ad in takim_adlari(brief)}
    if not takimlar or (re.search(r"\b(?:mac\w*|karsilasma\w*|konuk ed\w*|deplasman\w*|maglup|yendi)\b", metin)
                        and len(takimlar) < 2):
        return False
    if ONIZLEME.search(metin):
        if not (a.get("spor_izin") and HAZIRLIK.search(alt) and len(takimlar) >= 2
                and not skorlar(a["foto_alt"]) and haber <= gun):
            return False
    elif ONIZLEME.search(alt) or HAZIRLIK.search(alt) and not HAZIRLIK.search(metin):
        return False
    if DISIPLIN.search(metin) and not DISIPLIN.search(alt):
        return False
    skor = skorlar(f"{hb.get('baslik','')} {hb.get('spot','')}")
    if skor and skorlar(a.get("foto_alt")) - skor:
        return False
    takimlar |= set(KULUP.findall(metin))
    # Örneğin "1207 Antalyaspor"u erkek A takımıyla eşleştirme.
    if "1207 antalyaspor" in metin:
        takimlar.add("1207 antalyaspor")
    if any(not gecer(t, metin) or not gecer(t, alt) for t in takimlar):
        return False
    if ("1207 antalyaspor" in alt) != ("1207 antalyaspor" in metin):
        return False
    if set(KULUP.findall(alt)) - set(KULUP.findall(metin)):
        return False
    grup = r"\b(?:kadin|kiz|erkek|u\s?\d{2})\b"
    if set(re.findall(grup, metin)) != set(re.findall(grup, alt)):
        return False
    return True


def denetle(hb, brief, a, p):
    tur = brans(hb, brief)
    if not tur:
        return ""
    gorunen = duz(p.get("gorunen"))
    if CELISKI.search(duz(p.get("gerekce"))) or CELISKI.search(gorunen):
        return "spor fotoğrafında çelişki"
    if p.get("spor_brans") != tur or tur not in ARAMA or branslar(gorunen) - {tur}:
        return "spor dalı doğrulanamadı"
    if a.get("spor_izin") and p.get("spor_kare") != "olay":
        return "resmî spor karesi olarak doğrulanamadı"
    if p.get("spor_kare") == "olay":
        if a.get("spor_izin") and ONIZLEME.search(duz(f"{hb.get('baslik','')} {hb.get('spot','')}")):
            if not HAZIRLIK.search(gorunen):
                return "maç öncesi antrenman görüntüsü doğrulanamadı"
        yil = str(a.get("cekim_yili") or p.get("tahmini_yil") or "")
        if yil and yil != str(hb.get("tarih"))[:4]:
            return "spor fotoğrafının yılı farklı"
        metin = duz(f"{hb.get('baslik','')} {hb.get('spot','')}")
        if ((re.search(r"\b(?:efeler ligi|erkek)\b", metin) and re.search(r"\b(?:kadin|kiz)\w*", gorunen))
                or (re.search(r"\b(?:sultanlar ligi|kadin)\b", metin) and re.search(r"\berkek\w*", gorunen))):
            return "takım kategorisiyle çelişen görüntü açıklaması"
        if set(KULUP.findall(gorunen)) - set(KULUP.findall(metin)):
            return "görünen takım haberde yok"
        if (p.get("donem") != "guncel" or p.get("spor_uyum") is not True
                or not olay_kaniti(hb, brief, a)):
            return "takım, tarih veya olay kanıtı eksik"
        return ""
    if (p.get("spor_kare") != "nesne" or p.get("taninir_yuz") is not False
            or p.get("spor_isaret") is not False):
        return "takım ve oyuncu içermeyen fotoğraf doğrulanamadı"
    # Serbest açıklama ve stok etiketleri yapılandırılmış yanıttan bağımsızdır.
    ipucu = duz(f"{gorunen} {a.get('aciklama','')} {a.get('foto_alt','')}")
    if INSAN.search(ipucu) or KULUP.search(ipucu) or branslar(ipucu) - {tur}:
        return "tarafsız spor nesnesiyle çelişen görsel veya etiket"
    if re.search(rf"\b(?:{NESNE[tur]})\b", gorunen):
        return ""
    if tur == "futbol" and tribun(hb) and re.search(r"\b(?:bos tribun\w*|tribun koltuk\w*|stadyum koltuk\w*)\b", gorunen):
        return ""
    return "branşa özgü nesne gösterilmiyor"
