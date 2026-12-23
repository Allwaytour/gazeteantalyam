"""Depodaki bekleyen haberlerle yayın yapmadan arama ve kuyruk sınaması.

Aday sayısı, görüntü onayı veya yayın sayısı değildir. Pixabay ve görsel
puanlayıcıya istek atılmaz. İsteğe bağlı Commons denetimi dosya bilgilerini ve örnek
bir görseli denetler. Kullanım: python tasarim/gorsel_dogrula.py [--commons]
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import requests

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "scripts"))
import gorsel_v2 as g
import haber_cek as h


def karsilastir(bekleyen):
    # Her iki yöntem aynı kayıt anındaki arama yanıtlarını kullanır.
    with open(g.PIXABAY_ONBELLEK, encoding="utf-8") as f:
        veri = json.load(f)
    with open(g.KAYIT_DOSYA, encoding="utf-8") as f:
        gunluk = json.load(f)
    an = max(k["ts"] for k in veri.values())
    kullanim = g.Kullanim(h.HABER_KLASOR)
    eski, yeni, fark, eksik = [], [], 0, 0
    with patch.object(g, "PIXABAY_KEY", ""), patch.object(g.time, "time", return_value=an), \
         patch.object(g, "_pixabay_onbellek", return_value=veri), \
         patch.object(g, "kurum_adaylari", return_value=[]), patch.object(g, "commons_ara", return_value=[]):
        for yol in bekleyen:
            v, _ = h.gs.md_oku(str(yol))
            b = v["bekleme"]
            hb = {"baslik": v["title"], "spot": v.get("ozet", ""), "ilce": (v.get("ilceler") or [""])[0],
                  "deneme": int(b.get("deneme", 0)) + 1}
            brief = g.brief_duzelt(b["brief"], hb)
            # 2026-12-18'deki algoritma, aynı en çok üç sorgunun ilk beşer
            # sonucunu sırasıyla harmanlıyordu.
            once = {}
            for a in g._donusumlu([g.pixabay_ara(None, q, 5) for q in brief["sorgular_en"]]):
                once[a["id"]] = a
            sonra = g.adaylari_topla(None, hb, brief, [], {})
            gorulmus = {r["id"] for k in gunluk if k.get("haber") == yol.name for r in k["reddedilen"]}
            def yeni_sayisi(liste):
                izinli = [a for a in liste if not kullanim.tekrar_mi(a["id"], "", yol.name)]
                return len({g.iz(a["id"]) for a in izinli[:g.EN_FAZLA_ADAY]} - gorulmus)
            onceki = yeni_sayisi(once.values())
            sonraki = yeni_sayisi([a for a in sonra if g.iz(a["id"]) not in kullanim.ret.get(yol.name, set())])
            eski.append(onceki)
            yeni.append(sonraki)
            fark += sonraki > onceki
            eksik += sonraki < onceki
    print("Kuyruktaki haber sayısı:", len(bekleyen))
    print("Daha önce görülmeyen aday eşleşmesi:", sum(eski), "→", sum(yeni))
    print("En az bir yeni adayı olan haber:", sum(bool(x) for x in eski), "→", sum(bool(x) for x in yeni))
    print("Yeni aday sayısı artan / azalan haber:", fark, "/", eksik)


def kuyruk_sina(ornek):
    v, govde = h.gs.md_oku(str(ornek))
    with TemporaryDirectory() as gecici:
        dizin = Path(gecici)
        bekleme = dizin / "bekleyen"
        bekleme.mkdir()
        dosya = bekleme / ornek.name
        yayin = dizin / "haber"
        yayin.mkdir()
        v["bekleme"].update(deneme=2, sonraki=(datetime.now(h.TR)-timedelta(hours=1)).isoformat())
        h.gs.md_yaz(str(dosya), v, govde)
        with patch.object(h, "BEKLEYEN", str(bekleme)), patch.object(h, "HABER_KLASOR", str(yayin)), \
             patch.object(h, "gorsel_bul", return_value=(None, {"hata": True, "sonuc": "429"})) as bul:
            rapor = {"iptal": 0, "yayinlanan": 0, "gec_yayinlanan": 0}
            h.bekleyenleri_isle(None, rapor, {})
            assert bul.call_args.args[0]["deneme"] == 3
            yeni, _ = h.gs.md_oku(str(dosya))
            assert yeni["bekleme"]["deneme"] == 2 and rapor["iptal"] == 0
            assert datetime.fromisoformat(yeni["bekleme"]["sonraki"]) > datetime.now(h.TR)
            assert not list(yayin.iterdir())
            h.gs.md_yaz(str(dosya), v, govde)
            secim = g.secim_kaydi({"id":"test", "kaynak":"pixabay", "puan":8,
                                   "url":"/images/haber-gorsel/test.jpg", "gorunen":"Test"})
            bul.return_value = (secim, {"sonuc":"test"})
            h.bekleyenleri_isle(None, rapor, {})
            sonuc, _ = h.gs.md_oku(str(yayin / ornek.name))
            assert "bekleme" not in sonuc and sonuc["gorsel_secim"]["arama_surum"] == g.ARAMA_SURUM
            assert rapor["gec_yayinlanan"] == 1 and not dosya.exists()
    print("Geçici dosyalarla kuyruk ve onaylı haber aktarımı doğrulandı.")


def arsiv_sina():
    adlar = sorted({ad for yer in g.yerel.dizin() for ad in yer["dosyalar"]})
    print("Yerel dizin:", len(adlar), "farklı dosya.")
    if "--commons" not in sys.argv:
        return
    with requests.Session() as oturum:
        oturum.headers["User-Agent"] = g.UA
        try:
            notlar = []
            sonuc = []
            for i in range(0, len(adlar), 35):
                sonuc.extend(g.commons_ara(oturum, "Dizin kontrolü", notlar, adet=35, dosyalar=adlar[i:i+35]))
        except (requests.RequestException, ValueError) as e:
            print("::warning::Commons ağ doğrulaması tamamlanamadı", type(e).__name__)
            return
        eslesen = {a["id"].removeprefix("commons:").replace("_", " ") for a in sonuc}
        print("Commons ön kontrolünden geçen dosya:", len(eslesen))
        print("Dizinde ön kontrolü geçmeyenler:", sorted(set(adlar) - eslesen))
        for not_ in notlar:
            print("Dosya ön kontrolü", not_)
        if sonuc:
            ornek = next((a for a in sonuc if "Konyaaltı" in a["id"]), sonuc[0])
            try:
                kucuk, _ = g.kucuk_indir(oturum, ornek)
                print("Teknik kontrolden geçen örnek:", ornek["id"], len(kucuk), "bayt küçük kopya")
            except (requests.RequestException, ValueError, OSError) as e:
                print("::warning::Örnek dosya kontrolü", type(e).__name__, getattr(getattr(e, "response", None), "status_code", ""))


if __name__ == "__main__":
    bekleyen = sorted((KOK / "bekleyen" / "haber").glob("*.md"))
    if bekleyen:
        karsilastir(bekleyen)
        kuyruk_sina(bekleyen[0])
    arsiv_sina()
