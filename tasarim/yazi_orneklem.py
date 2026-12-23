"""Son 100 yazı üzerinde tekrarlanabilen dil taraması. Model çağrısı yok.

--guncel seçeneği ikinci çalışma kopyasından yalnızca haber verilerini okur.
--kaynak seçeneği arşivde kayıtlı, bilinen yayıncılardan sınırlı örnek alır.
Metinleri diske veya günlüğe yazmaz. Erişilemeyen kaynakları başarı saymaz.
"""
import re
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests
from gorsel_yuz_haber import haberler
import haber_denetim as hd
import haber_cek as h

YAYINCI = {
    "www.akdenizgercek.com.tr", "www.antalyagundem.com.tr", "www.gazetealanya.com",
    "www.antalyabihaber.com", "www.antalyakorfez.com", "www.antalyaekspres.com.tr",
    "www.antalyahakkinda.com", "www.antalyahurses.com", "www.trthaber.com",
    "www.antalyabugun.com", "www.alanyapostasi.com.tr", "www.gazetebir.com.tr",
    "www.lidergazete.com", "www.mygazete.com", "www.yenialanya.com", "www.hurriyet.com.tr",
    "www.akdenizmanset.com.tr", "www.gunhaber.com.tr", "www.alanyaturk.com",
    "www.alanyagazetesi.com.tr", "www.kemergozcu.com", "www.dha.com.tr", "www.aa.com.tr", "www.iha.com.tr", "www.manavgathaber.com",
}
UA = "GazeteAntalyaBot/1.0 (+https://www.gazeteantalyam.com/)"

def temiz(v, metin):
    return dict(baslik=v["title"], spot=v.get("ozet", ""), metin=metin)

def ornekler():
    s = Path(__file__).with_name("yazi_ornekleri.md").read_text(encoding="utf-8")
    out = {}
    for parca in s.split("\n## ")[1:]:
        b,spot,govde = parca.strip().split("\n\n", 2)
        metin, son = govde.rsplit("\n\n", 1)
        url = son.split("](",1)[1].rstrip(")")
        out[url] = dict(baslik=b.strip(), spot=spot.strip("*"), metin=metin)
    assert len(out)==3
    return out


def incele(veriler):
    genel = Counter()
    tekrarlanan = Counter()
    uyari = Counter()
    duzenlenen = Counter()
    sonra = Counter()
    for ad, v, metin in veriler:
        a = temiz(v, metin)
        t = a["baslik"]+"\n"+a["spot"]+"\n"+metin
        genel["90 üzeri başlık"] += len(a["baslik"])>90
        genel["soru ekiyle biten başlık"] += bool(re.search(r"\s(?:mı|mi|mu|mü)$",a["baslik"]))
        genel["35 sözcüğü aşan spot"] += len(a["spot"].split())>35
        genel["40 sözcüğü aşan cümle"] += any(len(s.split())>40 for s in re.split(r"(?<=[.!?])\s+",metin))
        genel["yetkililer"] += bool(re.search(r"\byetkililer\b",metin,re.I))
        genel["girişte başlık tekrarı"] += hd.duz(a["baslik"]) in hd.duz(a["spot"])
        for x in re.split(r"(?<=[.!?])\s+",metin):
            tekrarlanan[" ".join(hd.duz(x).split()[-4:])] += 1
        say = hd.dil(t)
        say += hd.bicim(a)
        taslak, duzen = hd.iyilestir(a)
        sonra.update(set(hd.bicim(taslak)+hd.dil("\n".join(taslak.values()))))
        duzenlenen.update(duzen)
        uyari.update(set(say))
        if say:
            print("YAZI",ad," | ".join(say)[:155])
    imzalar = [(ad,hd.oneri_imza(v["title"]+" "+v.get("ozet",""))) for ad,v,_ in veriler]
    for i, (ad, imza) in enumerate(imzalar):
        for diger, oneri in imzalar[:i]:
            if ad[:8]==diger[:8] and imza and imza==oneri:
                print("AYNI ÖNERİ",ad,diger)
    print("Arşiv",len(veriler),veriler[-1][1]["date"],veriler[0][1]["date"])
    print("Gözlemler",dict(genel))
    print("Dil uyarıları",dict(uyari))
    print("Uygulanan düzeltmeler (kopyada)",dict(duzenlenen))
    print("Kopyada kalan dil uyarıları",dict(sonra))
    print("Yinelenen sonlar",[i for i in tekrarlanan.most_common(15) if i[1]>1])
    print("Yayıncı dağılımı",Counter(urlsplit(v.get("kaynak_url","")).hostname for _,v,_ in veriler).most_common(22))

def indir(s, url):
    with s.get(url, allow_redirects=False, timeout=(4,7),stream=True) as r:
        if r.status_code == 404 and url.endswith("/robots.txt"):
            return ""
        if r.status_code!=200:
            raise ValueError("HTTP "+str(r.status_code))
        parcalar=bytearray()
        for block in r.iter_content(65536):
            parcalar.extend(block)
            if len(parcalar)>4000000:
                raise ValueError("boyut")
        return parcalar.decode("utf-8",errors="replace")

def karsilastir(veriler):
    import trafilatura
    # Üç bilinen yazı karşılaştırılabilir örnek kümesinde kalsın.
    veriler=sorted(veriler,key=lambda x:0 if x[0].endswith(("d15d0.md","f94ce.md","b3e7a.md")) else 1)
    ornek = ornekler()
    ziyaret = Counter()
    sonuc = Counter()
    with requests.Session() as s:
        s.headers.update({"User-Agent":UA, "Accept-Language":"tr-TR,tr"})
        for ad,v,metin in veriler:
            if sum(ziyaret.values())>=16:
                break
            url = v.get("kaynak_url","")
            p = urlsplit(url)
            host = p.netloc
            if p.scheme!="https" or host not in YAYINCI or ziyaret[host] or p.query:
                continue
            ziyaret[host]+=1
            try:
                robot = RobotFileParser()
                robot.parse(indir(s,"https://"+host+"/robots.txt").splitlines())
                if not robot.can_fetch(UA,url) or (robot.crawl_delay(UA) or 0)>3:
                    raise ValueError("tarama dışı")
                time.sleep(max(1,robot.crawl_delay(UA) or 0))
                ham = indir(s,url)
                veri = trafilatura.bare_extraction(ham, include_comments=False,include_tables=False,
                                                 with_metadata=True, favor_precision=True)
                baslik = (getattr(veri,"title","") or "")[:250]
                govde = h.kaynak_ayikla(ham)
                if len(govde)<400 or len(h.kelimeler(metin)&h.kelimeler(govde))<7:
                    raise ValueError("gövde yetersiz")
            except (requests.RequestException,ValueError) as e:
                sonuc["erişim yok"]+=1
                print("ATLA",host,str(e)[:35] if isinstance(e,ValueError) else type(e).__name__)
                continue
            a = temiz(v,metin)
            kaynak = baslik+"\n"+govde
            u = hd.denetle(a,kaynak,(v.get("ilceler") or [""])[0],h.ILCE_ESLER,kaynak_govdesi=govde)
            sonuc["kaynak incelendi"]+=1
            if u:
                sonuc["uyarı içeren"]+=1
            print("KONTROL",ad,len(govde),u)
            if url in ornek:
                y = hd.denetle(ornek[url],kaynak,kaynak_govdesi=govde)
                print("ÖRNEK",ad, y)
                sonuc["örnek karşılaştırma"]+=1
                sonuc["uyarısız örnek"]+=int(not y)
            yeni, notlar=hd.iyilestir(a)
            ilce=(v.get("ilceler") or [""])[0]
            if ilce and not hd.ilce_var(ilce,kaynak,h.ILCE_ESLER):
                ilce=""
                notlar.append("etiket kaldırıldı")
            son=hd.denetle(yeni,kaynak,ilce,h.ILCE_ESLER,kaynak_govdesi=govde)
            if notlar:
                print("DÜZELTME",ad,notlar,son)
            sonuc["düzenlemeli"]+=bool(notlar)
            sonuc["düzenleme sonrası uyarılı"]+=bool(son)
    print("KAYNAK ÖZETİ", dict(sonuc))
    if not sonuc["kaynak incelendi"]:
        print("::warning::Gerçek kaynak gövdesine ulaşılamadı")

if __name__=="__main__":
    veriler=haberler()
    if "--guncel" in sys.argv:
        arsiv = {ad for ad, _, _ in veriler}
        veriler = haberler(Path("guncel"))
        yeni = {ad for ad, _, _ in veriler}
        print("Ortak haber dosyası", len(arsiv & yeni), "Toplam farklı haber dosyası", len(arsiv | yeni))
    assert len(veriler)==100
    if "--kaynak" in sys.argv:
        karsilastir(veriler)
    else:
        incele(veriler)
