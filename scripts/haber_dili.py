"""Gazete Antalya için türe göre yazım notları ve güvenli metin kısaltmaları."""
import re

from gorsel_yerel import duz

NOTLAR = {
    "asayis": ("Olayda doğrulanan son durumu öne al. Şüpheli, sanık ve hükümlüyü karıştırma. "
               "Gözaltı, tutuklama talebi, tutuklama ve mahkûmiyet ayrı aşamalardır. "
               "İddiayı başlıkta da iddia olarak ver. Kişiyi suçlu ilan etme."),
    "spor": ("Maç sonuçlandıysa skoru ve iki tarafı, oynanacaksa saat ve sahayı ver. "
             "Seçmelerde branş, tarih, tesis ve seçilme koşulu varsa bunları kullan. "
             "Tribün coşkusu, kıyasıya rekabet ve kentin tanıtımıyla boşluk doldurma."),
    "ekonomi": ("Fiyatı tutar, para birimi, satış noktası ve ölçü birimi ile birlikte aktar. "
                "Ton, kilo ve adedi ayır. Maliyet ile satış fiyatını, teklif ile yürürlükteki tutarı karıştırma. "
                "Yüzde artış ile yüzde puan farkını değiştirme."),
    "turizm": ("Verinin kapsadığı dönem ve coğrafyayı belirt. Yolcu, ziyaretçi, yabancı turist, "
               "geceleme ve doluluk oranını birbirinin yerine kullanma. Tanıtım sıfatlarını çıkar."),
    "saglik": ("Araştırma sonucu ile uzmanın görüşünü ayır. Kesin tedavi vaadi veya kişisel tıbbi öneri ekleme."),
    "egitim": ("Etkilenen öğrencileri, sınıf düzeyini, başvuru koşulu ve son tarihini kaynaktaki kapsamla ver."),
    "duyuru": ("Yer, başlangıç ve bitiş saatlerini ilgili mahalle veya tesisle birlikte ver. "
               "Ücretsiz, zorunlu, ertelendi veya iptal edildi demek için açık dayanak ara."),
    "aciklama": ("Açıklamanın özünü konuşan kişinin adı ve göreviyle ver. Örneğin 'meclise teklif sundu' ile "
                 "'meclis kabul etti' aynı anlama gelmez. Öneri sahibinin sözlerini kurum kararı gibi sunma."),
    "yerel": ("Bir belediye duyurusunda protokol sırasından önce okurun yararlanacağı somut hizmeti yaz. "
              "İlçeyi kent geneline genişletme. Haberle tanıtım bültenini ayır."),
}


def konu_notu(h, kaynak):
    s = duz(h["baslik"] + " " + kaynak[:900])
    turler = []
    if re.search(r"\b(?:gozalti|tutukla|iddianame|supheli|sorusturma|sanik|mahkum|beraat)\w*", s):
        turler.append("asayis")
    if re.search(r"\b(?:oneri|teklif|talep etti|cagri|milletvekili|savundu|iddia)\w*", s):
        turler.append("aciklama")
    if re.search(r"\b(?:kesinti|trafige kap|konser|basvuru|festival|sefer saati|carsi|etkinlik takvimi)\w*", s):
        turler.append("duyuru")
    kat = duz(h.get("kategori"))
    if kat in NOTLAR:
        turler.append(kat)
    if re.search(r"\b(?:asgari ucret|fiyat|enflasyon|ithalat|ucret tarife)\w*", s):
        turler.append("ekonomi")
    return "\n".join("- " + NOTLAR[t] for t in list(dict.fromkeys(turler or ["yerel"]))[:3])


# Değiştirilmemesi gereken alıntılar ve kısaltmalar.
ALINTI = re.compile(r'“([^”\n]+)”|"([^"\n]+)"|«([^»\n]+)»')
SOZ = r"(?:dedi|söyledi|belirtti|aktardı|açıkladı|ifade etti|vurguladı|savundu|önerdi)"
GOREV = r"(?:Milletvekili|Belediye Başkanı|Valisi|Kaymakamı|Rektörü|Bakanı|İl Başkanı|Genel Başkanı|Oda Başkanı)"
ISIM = r"[A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]+"
KONUSAN = re.compile(rf"\b{GOREV}[ \t]+((?:{ISIM}[ \t]+){{1,2}}{ISIM})\b")

# Liste yalnız anlam ve zaman kipi korunabilen dar karşılıkları içerir.
SADE = (
    (r"\bkonu ile ilgili olarak\b", "konuyla ilgili"),
    (r"\bbu konuya ilişkin olarak\b", "bu konuda"),
    (r"\bkonuya ilişkin olarak\b", "konuyla ilgili"),
    (r"\bkonu hakkında açıklamalarda bulunan\b", "açıklama yapan"),
    (r"\bkonuya ilişkin açıklamalarda bulunan\b", "açıklama yapan"),
    (r"\baçıklamalarda bulundu\b", "açıklama yaptı"),
    (r"\bgerçekleştirilmiş olan\b", "gerçekleştirilen"),
    (r"\byapılmış olan\b", "yapılan"),
    (r"\bdüzenlenmiş olan\b", "düzenlenen"),
    (r"\btoplamda\b", "toplam"),
    (r"\bher geçen gün giderek\b", "giderek"),
    (r"\bşu anda halen\b", "hâlen"),
    (r"\bgerçekleştirilecek olan\b", "gerçekleştirilecek"),
    (r"\bgözler önüne serdiğini\b", "gösterdiğini"),
    (r"\bgözler önüne serdi\b", "gösterdi"),
    (r"\bgözler önüne seriyor\b", "gösteriyor"),
    (r"\b(\d+|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on) gün boyunca renkli görüntülere sahne olacak\b",
     r"\g<1> gün sürecek"),
)
KALIP2 = re.compile(r"\b(?:kiyasiya mucadele(?:lere|ye)? sahne ol\w*|gozler onune ser\w*|buyuk bir heyecanla"
                    r"|yuzleri guldur\w*|onemli basarilara imza at\w*|tarihi anlara sahne ol\w*"
                    r"|renkli goruntulere sahne ol\w*|unutulmaz anlar yasat\w*|gundeme damga vur\w*|dikkatleri uzerine cek\w*)\b")
TIK = re.compile(r"^(?:iste (?:o|detaylar)|son dakika\b|aman dikkat\b|bunu (?:yapan|bilmeyen))"
                 r"|\b(?:sok gelisme|pes dedirtti|inanamayacaksiniz|bakin ne (?:oldu|dedi)|herkesi sasirtti)\b")


def _kucult(s):
    return s.replace("I","ı").replace("İ","i").lower()


def _sadelestir(s):
    for p, kisa in SADE:
        def uygula(m):
            if m[0].isupper():
                return m[0]
            sonuc = m.expand(kisa)
            return sonuc[:1].upper()+sonuc[1:] if m[0][0].isupper() else sonuc
        s = re.sub(p, uygula, s, flags=re.I)
    return s


def _ilk_cumle(s):
    # Noktalı sayılar ve A.K., Prof. Dr. vb. ad parçaları bölünmez.
    for m in re.finditer(r"[.!?](?=\s|$)",s):
        parca = s[:m.end()]
        if not re.search(r"(?:\b(?:[A-ZÇĞİÖŞÜ]|Dr|Prof|Av|Doç|No|Sn|vb|vs)|\d+)\.$", parca):
            return parca
    return s


def iyilestir(a):
    """Yalnız taslağa uygulanır. Tırnaklı cümlelere, kişi kimliğine ve sayılara dokunma."""
    yeni, islemler = dict(a), []
    for k in ("baslik","spot","metin"):
        s = a.get(k,"")
        if re.search(r'["“”«»‘]|(?<!\w)\x27', s):
            continue
        t = _sadelestir(s)
        if s != t:
            islemler.append(k+" sadeleştirildi")
            yeni[k] = t
    # Spot ve ilk cümle, tüm işaretler ve sayı biçimleri dahil birebir aynı olmalı.
    spot = yeni.get("spot","").strip()
    metin = yeni.get("metin","").strip()
    if len(spot.split()) >= 6 and spot == _ilk_cumle(metin) and not ALINTI.search(spot):
        kalan = metin[len(spot):].strip()
        if len(kalan.split()) >= 12 and not re.match(r"^(?:Bu|Bunun|O|Onun|Böylece|Ancak|Ayrıca)\b", kalan):
            yeni["metin"] = kalan
            islemler.append("spotun birebir tekrarı kaldırıldı")
    return yeni, islemler


def bicim(a):
    baslik = a.get("baslik","").strip()
    spot = a.get("spot","").strip()
    metin = a.get("metin","").strip()
    sorun = []
    if baslik and (len(baslik)>90 or TIK.search(duz(baslik)) or baslik.endswith(("!", "...", "…"))):
        sorun.append("başlığı kısalt veya abartıyı çıkar")
    if len(spot.split())>48:
        sorun.append("spot çok uzun")
    if len(metin.split())>350:
        sorun.append("metin çok uzun")
    if re.search(r"(?im)^\s*(?:#{1,6} |(?:başlık|spot|haber metni|kaynak)\s*:|[-*•] |\x60{3})|https?://|</?\w+[^>]*>|\*\*",
                 "\n".join((baslik,spot,metin))):
        sorun.append("metinde biçimlendirme veya çıktı etiketi")
    if len(spot.split())>=4 and _kucult(spot.rstrip(".!?"))==_kucult(baslik.rstrip(".!?")):
        sorun.append("spot başlığı tekrarlıyor")
    if metin and spot:
        x, y = duz(_ilk_cumle(spot)).split(), duz(_ilk_cumle(metin)).split()
        if min(len(x),len(y))>=9 and len(set(x)&set(y))/len(set(x)|set(y)) >= .88:
            sorun.append("giriş spotu tekrarlıyor")
    if KALIP2.search(duz(ALINTI.sub("", " ".join((baslik,spot,metin))))):
        sorun.append("kalıplaşmış anlatım")
    if not baslik or not spot or not metin:
        sorun.append("başlık, spot veya haber metni eksik")
    return sorun


# Bir metinde yanıtın yer almaması, muhatabın hiç yanıt vermediğini kanıtlamaz.
# Açıklama yapmamak ve belirli bir soruyu yanıtlamamak aynı olgu değildir.
YANITSIZ = (
    (re.compile(r"\baciklama (?:yapilmadi|yapmadi(?:lar)?|gelmedi|yok|yapilma(?:mis|digi)\w*)\b"),
     "açıklama yapılmadığı kaynakta belirtilmiyor"),
    (re.compile(r"\b(?:(?:yanit|cevap) (?:verilmedi|vermedi(?:ler)?|gelmedi|alinamadi)|yanitlamadi(?:lar)?)\b"),
     "yanıt verilmediği kaynakta belirtilmiyor"),
)


def atif(a, kaynak):
    """İsimleri tahmin etme. İmzasız görüşü ve doğrulanamayan sözü işaretle."""
    sorun = []
    spot, govde = a.get("spot",""), a.get("metin","")
    tum = "\n".join(a.get(k,"") for k in ("baslik","spot","metin"))
    haber, belge = duz(tum), duz(kaynak)
    for desen, neden in YANITSIZ:
        if desen.search(haber) and not desen.search(belge):
            sorun.append(neden)
    # Doğrudan sözü noktalama ve boşluk dışında kaynağın içinde ara.
    k = " " + alinti_anahtari(kaynak) + " "
    for es in ALINTI.finditer(tum):
        soz = next(x for x in es.groups() if x is not None)
        if len(soz.split()) >= 3 and " "+alinti_anahtari(soz)+" " not in k:
            sorun.append("doğrudan alıntı kaynakta bulunamadı")
            break
    for s in (a.get("baslik",""),spot,govde):
        if s.count('"')%2 or s.count("“")!=s.count("”") or s.count("«")!=s.count("»"):
            sorun.append("kapanmayan tırnak")
            break
    if re.search(r"\byetkililer(?:in|den|e)?\b",_kucult(ALINTI.sub("",tum))) and not re.search(r"\byetkililer\w*",_kucult(kaynak)):
        sorun.append("kaynakta kimliği belirsiz yetkiliye atıf yok")
    # Açıklama yapan kişiyi yalnız soyadıyla anan spot. Tam ad kaynakta da
    # eksikse uydurmak yerine insan denetimine bırak.
    for es in re.finditer(rf"\b(?:belirten|aktaran|söyleyen|savunan|konuşan|kaydeden|dile getiren|çeken) ({ISIM}),", spot):
        if not re.search(rf"\b{ISIM} {re.escape(es[1])}\b", spot[:es.end()]):
            sorun.append("açıklama yapan kişinin kimliği spotta eksik")
            break
    for es in KONUSAN.finditer(kaynak):
        ad = es[1]
        soyad = ad.split()[-1]
        if soyad in {"Antalya","Genel","Yeni","Belediyesi","Meclisi","Türkiye","İlçe","Büyükşehir"}:
            continue
        # İsim yalnızca kaynakta açıkça kamu göreviyle yazılmışsa bu kural devrede.
        # Kaynaktan kimlik otomatik tamamlanmaz.
        yuzey = spot + "\n" + govde
        ilk = re.search(r"\b"+re.escape(soyad)+r"\b", yuzey)
        if ilk and not yuzey[:ilk.end()].endswith(ad) and re.search(
                rf"\b{re.escape(soyad)}(?:['’]\w+)?(?:,|\s+{SOZ}\b)", yuzey):
            sorun.append("konuşan kişi ilk kullanımda soyadıyla bırakılmış")
            break
    return sorun


def alinti_anahtari(metin):
    # Sayı işaretleri ve olumsuzluk korunur. Virgüllü oran ve para işareti kaybolmaz.
    s = _kucult(metin).replace("’","'").replace("‘","'")
    return " ".join(re.findall(r"[%₺$€+\-]|\d+(?:[.,:]\d+)*|[^\W\d_]+",s))


def kalem_kontrol(once, sonra):
    """Yazım onarımında haberin anlamını tersine çevirebilecek değişiklikleri yakala."""
    tehlike = re.compile(
        r"\b(?:var|yok|değil\w*|iddia\w*|şüpheli\w*|sanık\w*|tutuk\w*|hüküm\w*|beraat\w*|"
        r"gözalt\w*|talep\w*|öner\w*|planla\w*|redd\w*|onay\w*|iptal\w*|arttı|azaldı|"
        r"artacak|azalacak|kazandı|kaybetti|en az|en fazla|\w+ma(?:dı|yacak)\w*|\w+me(?:di|yecek)\w*)\b")
    for alan in ("baslik","spot","metin"):
        a, b = once.get(alan,""), sonra.get(alan,"")
        if a == b:
            continue
        if [duz(x) for x in tehlike.findall(_kucult(a))] != [duz(x) for x in tehlike.findall(_kucult(b))]:
            return ["yazım değişikliği haberin anlamını etkileyebilir"]
    return []
