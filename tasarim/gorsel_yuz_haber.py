"""En yeni 100 otomatik haberi yerel dosyalarda sınar. API kullanımı ve yayın yok.

Gerçek kaynak gövdesi arşivde tutulmadığından, kaynağa sadakat ölçümü yapılmaz.
Metin değişikliği deneyi için yalnızca geçici kopyalara hata eklenir.
"""
import sys
from collections import Counter
from pathlib import Path
from itertools import combinations
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gorsel_v2 as g
import haber_denetim as hd

def haberler(root=ROOT):
    aday = []
    son = ""
    for yol in sorted((root / "content/haber").glob("20*.md"), reverse=True):
        if len(aday)>=100 and son != yol.name[:8]:
            break
        _, bas, metin = yol.read_text(encoding="utf-8-sig").split("---", 2)
        v = yaml.load(bas, Loader=getattr(yaml,"CSafeLoader",yaml.SafeLoader))
        if not v.get("otomatik") or v.get("draft") or v.get("kaldirildi"):
            continue
        aday.append((yol.name,v,metin.strip()))
        son = yol.name[:8]
    return sorted(aday, key=lambda x: str(x[1]["date"]), reverse=True)[:100]

def dene():
    veriler = haberler()
    assert len(veriler) == 100
    say = Counter()
    izler = {}
    dosyalar = set()
    print("Örnek tarihleri", veriler[-1][1]["date"], veriler[0][1]["date"])
    for ad, v, metin in veriler:
        hb = {"baslik":v["title"], "spot":v.get("ozet",""), "ilce":(v.get("ilceler") or [""])[0]}
        kaynak = "\n".join([hb["baslik"], hb["spot"], metin])
        neden = hd.dil(kaynak)
        if neden:
            print("İncelenecek yazı", ad, neden)
        say.update(neden)
        say["tam metin"] += int(bool(hb["baslik"] and hb["spot"] and metin))
        say["ilave sayıyı yakaladı"] += int("kaynakta bulunmayan sayı" in hd.denetle(
            dict(hb,metin=metin+"\nÖrnek olarak 9837142 kişi geldi."), kaynak))
        say["aynı metni tanıdı"] += int(hd.benzer_metin(metin, metin))
        res = v.get("gorsel") or ""
        sec = v.get("gorsel_secim") or {}
        gorunen = sec.get("gosterilen") or ""
        say["görüntü tarifi mevcut"] += int(bool(gorunen))
        hb["baglam"] = metin[:3600]
        uyum = g.yerel.ikinci_kontrol(hb, gorunen) or g.yerel.yanlis_ilce(hb,gorunen)
        if uyum:
            print("Görsel uyarısı", ad, uyum, gorunen[:120])
            say["görsel uyarısı"] += 1
        if not res.startswith("/images/"):
            say["yerel değil"] += 1
            continue
        dosya = (ROOT/"static"/res.lstrip("/")).resolve()
        assert dosya.is_relative_to((ROOT/"static/images").resolve())
        if not dosya.exists():
            say["eksik"] += 1
            continue
        dosyalar.add(dosya)
        veri = dosya.read_bytes()
        izler[ad] = g.phash(veri)
        try:
            g._incele(veri, True)
        except (ValueError,OSError) as err:
            say["teknik ret"] += 1
            print("Teknik uyarı", ad, str(err)[:100])
            continue
        say["teknik geçti"] += 1
    for a,b in combinations(veriler,2):
        if hd.benzer_metin(a[2], b[2]):
            say["benzer metin çifti"] += 1
            print("Benzer yazı", a[0], b[0])
        if a[0] in izler and b[0] in izler:
            fark = g.hash_uzaklik(izler[a[0]], izler[b[0]])
            if fark <= g.PHASH_ESIK:
                say["benzer kare çifti"] += 1
                print("Yakın görsel", fark, a[0], b[0])
    print("GERÇEK HABER",len(veriler),"Farklı yerel dosya", len(dosyalar), "Teknik kontrolden geçti",say["teknik geçti"])
    print("Metin ve fotoğraf bulguları",dict(say))
    print("Yakın kare",say["benzer kare çifti"],"Benzer metin",say["benzer metin çifti"])
    print("Kaynak doğruluğu ölçülmedi. Eklenen sayı ve özdeş metin deneyleri yapaydır.")
    assert say["ilave sayıyı yakaladı"] == len(veriler)

if __name__ == "__main__":
    dene()
