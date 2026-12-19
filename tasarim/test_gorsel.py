"""Görsel kararları için ağsız gerileme testleri. Gerçek anahtar kullanılmaz."""
import io
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gorsel_v2 as g
import gorsel_yerel as y


def aday(i, kaynak="pixabay"):
    return {"id": f"{kaynak}:{i}", "kaynak": kaynak, "url": f"https://example.org/{i}.jpg",
            "kucuk": f"https://example.org/{i}-k.jpg", "aciklama": "örnek", "sorgu": "test"}


def puan(no, deger=8, **ek):
    return dict({"no": no, "puan": deger, "gorunen": "açık alanda yüzme havuzu",
                 "taninir_yuz": False, "donem": "guncel", "ihlaller": []}, **ek)


def hata(kod, bekle="90"):
    r = requests.Response()
    r.status_code = kod
    r.headers["Retry-After"] = bekle
    return requests.HTTPError("Özel adres hata kaydına geçmemeli", response=r)


class GorselTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        p = patch.multiple(g, KAYIT_DOSYA=str(self.d / "log.json"), KULLANIM_DOSYA=str(self.d / "kul.json"),
                           PIXABAY_ONBELLEK=str(self.d / "px.json"), PIXABAY_KEY="", CIKTI=str(self.d), _BEKLE={})
        p.start()
        self.addCleanup(p.stop)
        self.k = g.Kullanim()
        self.hb = {"baslik": "Antalya'da yüzme seçmeleri", "ilce": "Konyaaltı"}
        self.brief = g.brief_duzelt({"sorgular_en": ["swimming pool"]}, self.hb)

    def sec(self, liste, yanit, indir=None, kaydet=None, izler=None):
        indir = indir or Mock(return_value=(b"jpeg", ""))
        kaydet = kaydet or Mock(return_value="/images/haber-gorsel/test.jpg")
        degerlendir = Mock(return_value={"adaylar": yanit})
        with patch.object(g, "adaylari_topla", return_value=liste), patch.object(g, "kucuk_indir", indir), \
             patch.object(g, "phash", side_effect=izler or ["0"*16, "f"*16, "a"*16]), \
             patch.object(g, "kalici_kaydet", kaydet):
            sonuc = g.sec(self.hb, self.brief, degerlendir, self.k, "ornek.md")
        self.assertLessEqual(degerlendir.call_count, 1)
        return sonuc

    def test_ilce_ve_mekan(self):
        self.assertEqual(len(set(y.ILCELER)), 19)
        self.assertTrue(y.dosyalar({"baslik": "Konyaaltı Plajı'nda yaz", "ilce": "Konyaaltı"}))
        self.assertFalse(y.dosyalar({"baslik": "Konyaaltı Belediyesi'nde ihale", "ilce": "Konyaaltı"}))
        self.assertFalse(y.dosyalar({"baslik": "Alanya Kalesi", "ilce": "Manavgat"}))
        self.assertFalse(y.dosyalar({"baslik": "Antalya'da sıcaklık artıyor"}))
        self.assertTrue(y.dosyalar({"baslik": "Aspendos'ta konser", "ilce": "Serik"}))
        self.assertEqual(y.yanlis_ilce(self.hb, "Alanya Kalesi"), "Alanya")
        self.assertFalse(y.yanlis_ilce(self.hb, "emniyet kemeri takıyor"))
        self.assertFalse(y.yanlis_ilce({"ilce": "Gazipaşa"}, "Gazipaşa-Alanya Airport Terminal"))

    def test_iki_havalimani(self):
        gaz = {"baslik": "Gazipaşa-Alanya Havalimanı'nda seferler", "ilce": "Gazipaşa"}
        self.assertEqual(y.dosyalar(gaz), ["Gazipaşa-Alanya Airport Terminal.jpg"])
        self.assertTrue(y.yanlis_ilce(gaz, "Antalya airport terminal"))
        self.assertEqual(y.dosyalar({"baslik": "Antalya Havalimanı uçuşları"}), ["Aéroport d'Antalya.jpg"])

    def test_ayni_dosyanin_izinli_sunucusu(self):
        asil = "https://upload.wikimedia.org/wikipedia/commons/a/ab/test.jpg"
        harici = "https://example.org/photo.jpg"
        self.assertEqual(g._commons_adres({"thumburl": harici, "url": asil}), asil)
        self.assertEqual(g._commons_adres({"thumburl": harici, "url": harici}), "")
        self.assertEqual(g._commons_adres({"thumburl": asil[6:]}), asil)
        self.assertFalse(g._commons_adres({"url":"https://commons.wikimedia.org/other"}))

    def test_arsiv_lisans_yeniden_denetlenir(self):
        a = {"title": "File:Kaleiçi.jpg", "templates": [{"title": "Template:Cc-zero"}],
             "imageinfo": [{"mime": "image/jpeg", "width": 1800, "height": 1050, "extmetadata": {"LicenseShortName":{"value":"CC0"}},
                            "thumburl": "https://upload.wikimedia.org/test.jpg"}]}
        with patch.object(g, "_cm", return_value={"query": {"pages": [a]}}) as cm:
            args = (None, "Antalya", [])
            self.assertTrue(g.commons_ara(*args, dosyalar=["Kaleiçi.jpg"])[0]["yerel_esleme"])
            self.assertEqual(cm.call_args.args[1]["titles"], "File:Kaleiçi.jpg")
            a["templates"].append({"title": "Template:Non-free"})
            self.assertFalse(g.commons_ara(*args))
            a["templates"] = [{"title": "Template:Cc-zero"}]
            a["imageinfo"][0]["extmetadata"] = {"LicenseShortName": {"value": "CC BY-SA 4.0"}}
            self.assertFalse(g.commons_ara(*args))
        for sablonlar in ([], ["Cc-by-4.0"], ["PD-US"], ["Cc-zero", "Cc-by-sa-4.0"]):
            self.assertFalse(g.commons_lisans(sablonlar)[0])

    def test_lisans_devami_reddi(self):
        ad = "File:Deneme.jpg"
        def sayfa(k):
            return {"query": {"pages": [{"title":ad, "templates":[{"title":k}]}]}}
        ilk = dict(sayfa("Template:Cc-zero"), **{"continue":{"tlcontinue":"devam","continue":"||"}})
        with patch.object(g, "_cm", side_effect=[ilk, sayfa("Template:Cc-by-sa-4.0")]) as cm:
            self.assertFalse(g.commons_lisans(g._sablonlar(None,[ad])[ad])[0])
            self.assertEqual(cm.call_args.args[1]["tlcontinue"], "devam")
        with patch.object(g, "_cm", return_value=ilk):
            with self.assertRaises(ValueError):
                g._sablonlar(None,[ad])

    def test_donusum_ve_ikinci_bes(self):
        haber = {"baslik": "Kaleiçi'nde ulaşım", "ilce": "Muratpaşa", "deneme": 1}
        with patch.object(g, "kurum_adaylari", return_value=[aday(99, "kurum")]), \
             patch.object(g, "pixabay_ara", return_value=[aday(i) for i in range(10)]) as px, \
             patch.object(g, "commons_ara", side_effect=[[aday(21,"commons")], [aday(22,"commons")]]):
            adaylar = g.adaylari_topla(None, haber, self.brief, [], {})
        self.assertEqual([a["id"] for a in adaylar[:4]], ["kurum:99", "commons:21", "pixabay:5", "commons:22"])
        self.assertEqual(px.call_count, 1)
        self.assertEqual(px.call_args.args[2], 10)

    def test_sorgu_konuya_gore_degissin(self):
        en, _ = y.sorgular({"baslik": "Kira ücretleri arttı", "deneme": 1},
                           {"sorgular_en": ["turkish lira", "money"]})
        self.assertIn("apartment", en[0])
        self.assertLessEqual(len(en), 3)

    def test_yayinlanmis_ve_reddedilmis_kare_indirilmez(self):
        self.k.ekle("pixabay:1", "", "diger.md")
        self.k.ret["ornek.md"] = {g.iz("pixabay:2")}
        indir = Mock(return_value=(b"jpeg", ""))
        a, _ = self.sec([aday(1), aday(2), aday(3)], [puan(1)], indir)
        self.assertEqual(indir.call_count, 1)
        self.assertEqual(a["id"], "pixabay:3")

    def test_gercek_ret_hatirlanir_ag_hatasi_unutulur(self):
        Path(g.KAYIT_DOSYA).write_text(json.dumps([{"haber": "ornek.md", "reddedilen": [
            {"id": g.iz("pixabay:1"), "puan": 4, "neden": "puan 4 < 7"},
            {"id": g.iz("pixabay:2"), "neden": "indirilemedi: 429"},
            {"id": g.iz("pixabay:3"), "puan": 0, "neden": "puan 0 < 7; puanlanmadı"}]}]))
        self.assertEqual(g.Kullanim().ret["ornek.md"], {g.iz("pixabay:1")})

    def test_benzer_kare_tek_kez_puanlanir(self):
        a, k = self.sec([aday(1), aday(2), aday(3)], [puan(1), puan(2, 9)], izler=["0"*16,"0"*15+"1","f"*16])
        self.assertEqual(k["incelenen"], 2)
        self.assertEqual(a["id"], "pixabay:3")
        self.k.ekle("pixabay:5", "0"*16, "diger.md")
        self.assertIsNone(self.sec([aday(7)], [puan(1, 10)])[0])

    def test_429_sadece_ilgili_kaynagi_durdurur(self):
        indir = Mock(side_effect=[hata(429), (b"jpg", "")])
        a, k = self.sec([aday(1), aday(2), aday(4,"commons")], [puan(1)], indir)
        self.assertEqual(a["kaynak"], "commons")
        self.assertEqual(indir.call_count, 2)
        self.assertNotIn("Özel adres", str(k))
        self.assertGreater(g._BEKLE["pixabay"], time.time()+80)
        self.k.kaydet()
        g._BEKLE.clear()
        g.Kullanim()
        self.assertTrue(g._beklemede("pixabay"))

    def test_429_iptale_sayilmaz(self):
        a, k = self.sec([aday(1), aday(2)], [], Mock(side_effect=hata(429)))
        self.assertIsNone(a)
        self.assertTrue(k["hata"] and k["gecici"])

    def test_tam_dosya_hataliysa_ikinci_aday(self):
        kaydet = Mock(side_effect=[hata(404), "/images/haber-gorsel/diger.jpg"])
        a, k = self.sec([aday(1), aday(2)], [puan(1,9), puan(2,7)], kaydet=kaydet)
        self.assertEqual(a["id"], "pixabay:2")
        self.assertIn("404", k["reddedilen"][0]["neden"])

    def test_esit_puanda_ayni_motif_geri_alinir(self):
        self.hb = {"baslik":"Kira ve banknot gündemi"}
        self.k.motifler.append("para")
        a, _ = self.sec([aday(1), aday(2)], [puan(1, gorunen="Türk lirası banknotları"),
                                            puan(2, gorunen="apartmanlar")])
        self.assertEqual(a["id"], "pixabay:2")

    def test_kesin_ret_ve_hassas_kisi(self):
        for p in (puan(1,6), puan(1,10,ihlaller=["ajans"]), puan(1,9,donem="eski"),
                  puan(1,10,gorunen="Alanya Kalesi"), puan(1,10,gorunen="Galata Kulesi")):
            self.assertIsNone(self.sec([aday(1)], [p])[0])
            self.k.ret.clear()
        self.brief["hassas"] = True
        self.assertIsNone(self.sec([aday(1)], [puan(1,10,taninir_yuz=True)])[0])

    def test_eksik_veya_cakisan_puan_yayinlanmaz(self):
        for ps in ([], [puan(1,11)], [puan(1),puan(1,5)], [{"no":1,"puan":10}], [None]):
            a,k = self.sec([aday(2)],ps)
            self.assertIsNone(a)
            self.assertTrue(k["hata"])
            self.assertFalse(self.k.ret)

    def test_gercek_goruntu_denetimi(self):
        def kaydet(im):
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=90)
            return buf.getvalue()
        for im in (Image.new("L",(1200,720),128), Image.effect_noise((500,350),40), Image.effect_noise((900,1400),60)):
            with self.assertRaises(g.TeknikRet):
                g._incele(kaydet(im), True)
        veri = kaydet(Image.effect_noise((30,20),80).resize((1200,720)))
        a = dict(aday(1), _tam=veri, phash=g.phash(veri))
        self.assertTrue(g.kalici_kaydet(None, a).endswith(".jpg"))
        self.assertEqual(len(list(self.d.glob("*.jpg"))),1)
        a.update(_tam=veri, phash=f"{int(a['phash'],16) ^ ((1<<64)-1):016x}")
        with self.assertRaises(g.TeknikRet):
            g.kalici_kaydet(None, a)

    def test_karar_gunlugunde_adres_yok(self):
        a, k = self.sec([aday(1),aday(2)], [puan(1),puan(2,6)])
        self.assertNotIn("https:", json.dumps(g.kalici_kayit(k)))
        self.assertEqual(g.secim_kaydi(a)["hat"], "b2")
        self.assertEqual(g.secim_kaydi(a)["arama_surum"], g.ARAMA_SURUM)


if __name__ == "__main__":
    unittest.main()
