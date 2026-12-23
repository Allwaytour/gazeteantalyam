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
import spor_kaynak as sk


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

    def test_eski_uc_kare_tam_puanla_bile_reddedilir(self):
        ornekler = [
            ("Alanyaspor maçı sonrası Galatasaray'a disiplin sevki", "PFDK",
             "Galatasaray formalı futbolcu sahada diz çökmüş vaziyette duruyor", "futbol"),
            ("Antalya Gençlik Spor Pizza Bulls deplasmanda kaybetti", "Türkiye Basketbol 2. Ligi",
             "Kapalı salonda basketbol maçı oynayan sporcular", "basketbol"),
            ("1207 Antalyaspor evinde Yüksekova Spor'u konuk ediyor", "Kadın Futbol Süper Ligi",
             "Stadyumda maç sırasında sevinç yaşayan kadın futbolcular", "futbol"),
        ]
        for baslik, spot, tarif, dal in ornekler:
            hb = dict(baslik=baslik, spot=spot, kategori="Spor")
            self.assertEqual(g.spor.brans(hb, {}), dal)
            for tur in ("olay","nesne","belirsiz"):
                p = puan(1,10,gorunen=tarif,spor_kare=tur,spor_brans=dal,spor_isaret=False,spor_uyum=True)
                self.assertTrue(g.karar(aday(1),p,{},hb)[1], (baslik,tur))

    def test_spor_celiski_puani_gecersiz_kilar(self):
        self.hb = {"baslik":"Pizza Bulls deplasmanda kaybetti","kategori":"Spor","spot":"Basketbol maçı"}
        p = puan(1,10,gorunen="Basketbol potası",spor_kare="nesne",spor_brans="basketbol",spor_isaret=False)
        self.assertFalse(g.karar(aday(1),p,{},self.hb)[1])
        for degis in (dict(gerekce="Salon uygun ancak takımlar tam olarak uyuşmuyor."),dict(spor_kare=None),
                      dict(spor_isaret=True), dict(spor_isaret=None),dict(taninir_yuz=True),dict(spor_brans="futbol"),
                      dict(gorunen="Futbol sahası"),dict(gorunen="Basketbol potası önünde oyuncu"),
                      dict(gorunen="Basketbol potası önünde takımın maç sonu sevinci")):
            self.assertTrue(g.karar(aday(1),dict(p,**degis),{},self.hb)[1],degis)
        self.assertTrue(g.karar(dict(aday(1),aciklama="NBA basketball player"),p,{},self.hb)[1])
        liste = [aday(1),aday(2)]
        cevap = [dict(p,gerekce="Takımlar farklı"),dict(p,no=2,puan=7)]
        a, kayit = self.sec(liste,cevap)
        self.assertEqual(a["id"], "pixabay:2")
        self.assertEqual(g.secim_kaydi(a)["tur"], "stok")
        self.assertIn("çelişki",kayit["reddedilen"][0]["neden"])

    def test_takim_kurum_kaniti(self):
        self.hb = {"baslik":"1207 Antalyaspor Yüksekova Spor'u yendi","kategori":"Spor",
                   "spot":"Kadın futbol ligi maçı sona erdi.", "tarih":"2026-12-22"}
        self.brief = {"varliklar":[{"ad":x,"tur":"takim"} for x in ("1207 Antalyaspor","Yüksekova Spor")]}
        a = dict(aday(2,"kurum"),sayfa="https://example.org/mac", kurum_tarihi="2026-12-22",
                 foto_alt="1207 Antalyaspor - Yüksekova Spor kadın futbol maçı", lisans_kaniti="Kurum")
        p = puan(2,8,spor_kare="olay",spor_brans="futbol",spor_uyum=True,spor_isaret=True,
                 gorunen="Kadın futbolcular sahada")
        self.assertFalse(g.karar(a,p,self.brief,self.hb)[1])
        for fark in (dict(kurum_tarihi="2025-12-22"),dict(kurum_tarihi=""),dict(cekim_yili="2019"),
                     dict(foto_alt="Kadın futbol maçı"),dict(foto_alt="Antalyaspor - Yüksekova Spor kadın futbol maçı"),
                     dict(foto_alt="1207 Antalyaspor - Yüksekova Spor erkek futbol maçı"),
                     dict(foto_alt="Arşiv 1207 Antalyaspor - Yüksekova Spor kadın futbol maçı"),
                     dict(foto_alt=a["foto_alt"]+" 2019"),dict(lisans_kaniti="")):
            self.assertTrue(g.karar(dict(a,**fark),p,self.brief,self.hb)[1],fark)
        for fark in (dict(spor_uyum=False),dict(gorunen="Galatasaray formalı futbolcular")):
            self.assertTrue(g.karar(a,dict(p,**fark),self.brief,self.hb)[1])
        self.assertTrue(g.karar(a,p,self.brief,dict(self.hb,spot="Kadın futbol maçı yarın oynanacak"))[1])
        nesne = puan(1,9,spor_kare="nesne",spor_brans="futbol",spor_isaret=False,gorunen="Futbol topu")
        secilen,_ = self.sec([aday(1),a],[nesne,p])
        self.assertEqual(secilen["id"],"kurum:2")
        self.assertEqual(g.secim_kaydi(secilen)["tur"],"gercek")

    def test_spor_sorgusu_ve_kapsami(self):
        for brans in ("basketbol","voleybol","hentbol","futsal","futbol"):
            hb = {"baslik":"Antalyaspor kazandı","spot":brans+" takımı","kategori":"Spor"}
            self.assertEqual(g.spor.brans(hb,{}),brans)
            en,tr = g.spor.sorgular(hb,brans,["players"],["oyuncular"])
            self.assertNotIn("players",en)
            self.assertIn(brans,tr[0])
            self.assertNotEqual(en,g.spor.sorgular(dict(hb,deneme=1),brans,[],[])[0])
            self.assertIn("spor_kare",g.puan_istegi(hb,{},[])[0]["text"])
        for hb in (self.hb, {"baslik":"Millî takım yüzme seçmeleri","kategori":"Spor"},
                   {"baslik":"Beşiktaş'ta kiralar arttı","kategori":"Ekonomi"}):
            self.assertNotIn("spor_kare",g.puan_istegi(hb,{},[])[0]["text"])
        self.assertEqual(g.spor.brans({"baslik":"Pizza Bulls kazandı","gorsel_sinif":"basketbol"},{}),"basketbol")
        hb = dict(baslik="PFDK'ya sevk",baglam="Tribünde kötü tezahürat")
        p = puan(1,8,spor_brans="futbol",spor_isaret=False,spor_kare="nesne",gorunen="Boş tribün koltukları")
        self.assertFalse(g.karar(aday(1),p,{},hb)[1])
        self.assertTrue(g.karar(aday(1),p,{},dict(hb,baglam=""))[1])

    def test_karar_gunlugunde_adres_yok(self):
        a, k = self.sec([aday(1),aday(2)], [puan(1),puan(2,6)])
        self.assertNotIn("https:", json.dumps(g.kalici_kayit(k)))
        self.assertEqual(g.secim_kaydi(a)["hat"], "b2")
        self.assertEqual(g.secim_kaydi(a)["arama_surum"], g.ARAMA_SURUM)


class ResmiSporTest(unittest.TestCase):
    def setUp(self):
        self.hb = dict(baslik="Antalya Gençlik Spor Pizza Bulls deplasmanda kaybetti",
                       spot="Türkiye Basketbol 2. Ligi'nde Karatay Belediyespor'a 88-83 mağlup oldu.",
                       tarih="2026-12-22", kategori="Spor", kaynak_url="https://www.karatay.bel.tr/haber/1")
        self.brief = {"varliklar": [dict(tur="takim", ad=ad) for ad in (
            "Antalya Gençlik Spor Pizza Bulls", "Karatay Belediyespor")]}
        self.alt = "Karatay Belediyespor - Antalya Gençlik Spor Pizza Bulls basketbol maçı"
        self.kayit = [dict(alan="bel.tr", izin=True, haber_gorseli=True, dayanak="yalnız test")]

    def sayfa(self, alt=None, tarih="2026-12-20", skor="88-83", yol="/mac.jpg", ek=""):
        return sk.html.fromstring(f"""<html><head><meta content="{tarih}" property="article:published_time"></head>
          <body><article>{self.alt} {skor}<figure><img src="{yol}"><figcaption>{self.alt if alt is None else alt}</figcaption>
          </figure>{ek}</article></body></html>""")

    def bul(self, kayit=None, **ayar):
        with patch.object(sk, "sayfa", return_value=self.sayfa(**ayar)), \
             patch.object(sk.gs, "izinleri_oku", return_value=self.kayit if kayit is None else kayit), \
             patch.object(sk.kf, "google_ara", return_value=[]):
            return g.kurum_adaylari(self.hb, self.brief, [], {})

    def test_kurum_ve_kredi(self):
        a, = self.bul()
        self.assertEqual(a["sahip"], "Karatay Belediyesi")
        self.assertEqual(a["url"], "https://www.karatay.bel.tr/mac.jpg")
        self.assertEqual(a["foto_alt"], self.alt)
        a.update(yerel_url="/images/haber-gorsel/b.jpg", spor_kare="olay", puan=9)
        v = sk.gs.secimi_uygula({}, g.secim_kaydi(a))
        s = v["gorsel_secim"]
        self.assertEqual((s["tur"],s["kaynak_sayfa"],s["kredi"]),("gercek",a["sayfa"],a["sahip"]))
        self.assertEqual(s["izin_kontrolu"]["dosya"], a["url"])
        self.assertNotIn("izin_kapsami",g.secim_kaydi(aday(1)))

    def test_farkli_mac_ajans_tarih_ve_sahte_alan(self):
        for d in (dict(skor="80-77"),dict(tarih="2025-12-20"),dict(tarih=""),dict(alt=""),
                  dict(alt=self.alt+" 77-72"),dict(ek="Fotoğraf: DHA"),dict(alt=self.alt+" arşiv"),
                  dict(alt=self.alt+" / Getty"),dict(yol="https://karatay.bel.tr.baska.test/a.jpg"),
                  dict(yol="https://aa.com.tr/a.jpg"),dict(yol="http://karatay.bel.tr/a.jpg"),
                  dict(yol="https://user@karatay.bel.tr/a.jpg"),dict(yol="/logo.jpg")):
            self.assertFalse(self.bul(**d), d)

    def test_acik_izin_gerekiyor(self):
        for d in (dict(izin=False),dict(dayanak=""),dict(haber_gorseli=False)):
            self.assertFalse(self.bul([dict(self.kayit[0],**d)]))
        self.assertFalse(self.bul(self.kayit+[dict(alan="karatay.bel.tr",izin=False)]))
        self.hb["kaynak_url"] = "https://www.tbf.org.tr/haber/1"
        with patch.object(sk, "sayfa") as istek,patch.object(sk.gs, "izinleri_oku", return_value=self.kayit), \
                patch.object(sk.kf, "google_ara", return_value=[]) as arama:
            self.assertEqual(sk.ara(self.hb,self.brief,[],{}),[])
            istek.assert_called_once_with("https://www.karatay.bel.tr/haberler")
            self.assertNotIn("tbf.org.tr",arama.call_args.kwargs["alanlar"])
        self.assertFalse(self.bul([dict(self.kayit[0],alan="org.tr")]))
        self.assertEqual(self.bul([dict(self.kayit[0],alan="tbf.org.tr")])[0]["sahip"],
                         "Türkiye Basketbol Federasyonu")

    def test_resmi_arama_ve_alan_denetimi(self):
        ornek = dict(link="https://news.google.com/a",alan="https://www.karatay.bel.tr")
        self.hb["kaynak_url"] = "https://gazete.test/haber"
        with patch.object(sk,"dizinler",return_value=[]), patch.object(sk.gs,"izinleri_oku",return_value=self.kayit), \
                patch.object(sk.kf,"google_ara",return_value=[ornek]), \
                patch.object(sk.kf,"cozumle",side_effect=["https://karatay.bel.tr.evil.test/x",
                                                         "https://karatay.bel.tr/haber"]), \
                patch.object(sk,"sayfa",return_value=self.sayfa()) as istek:
            self.assertFalse(sk.ara(self.hb,self.brief,[],{}))
            istek.assert_not_called()
            self.assertEqual(len(sk.ara(self.hb,self.brief,[],{})),1)
            self.assertEqual(istek.call_count,1)

    def test_resmi_voleybol_haberi_ve_kulup_dizini(self):
        self.hb = dict(baslik="Alanya Belediyespor voleybolda Galatasaray'ı mağlup etti",
                       spot="Efeler Ligi'nde On Hotels Alanya Belediyespor, Galatasaray Madeş Mobilya'yı 3-2 yendi.",
                       tarih="2026-12-05", kategori="Spor")
        self.brief = {"varliklar":[dict(tur="takim",ad=x) for x in
                                  ("On Hotels Alanya Belediyespor", "Galatasaray Madeş Mobilya")]}
        self.alt = "ON Hotels Alanya Bld. 3-2 Galatasaray Madeş Mobilya"
        sayfa = self.sayfa(tarih="5 Aralık 2026 Cumartesi 18:35", skor="3-2",
                           yol="https://hlkiurt3.rocketcdn.com/news/mac.jpeg")
        dizin = sk.html.fromstring(f'<div><a href="/haber/voleybol/mac">{self.alt}</a></div>')
        kayit = [dict(self.kayit[0],alan="galatasaray.org")]
        with patch.object(sk.gs,"izinleri_oku",return_value=kayit), \
                patch.object(sk.kf,"google_ara") as arama, \
                patch.object(sk,"sayfa",side_effect=[dizin,sayfa]) as istek:
            a, = sk.ara(self.hb,self.brief,[],{})
            self.assertEqual(a["kurum_tarihi"],"2026-12-05")
            self.assertEqual(a["sahip"],"Galatasaray SK")
            yanlis = puan(1,9,spor_brans="voleybol",spor_uyum=True,spor_kare="olay",
                          gorunen="Kadın voleybolcular file önünde")
            self.assertIn("kategorisi",g.spor.denetle(self.hb,self.brief,a,yanlis))
            self.assertEqual(istek.call_count,2)
            arama.assert_not_called()
        self.assertFalse(sk.sayfa_adaylari(self.hb,self.brief,a["sayfa"],sk.oku(
            self.sayfa(tarih="2026-12-05",skor="3-2",yol="https://baska.rocketcdn.com/mac.jpg"),
            a["sayfa"]),kayit))

    def test_ayni_dosyada_celisen_hak_bilgisi(self):
        for veri in (dict(license="https://example.test/hak"),dict(creditText="Başka bir fotoğrafçı"),
                     dict(dateCreated="2020-12-20")):
            nesne = {"@type":"ImageObject","contentUrl":"/mac.jpg", **veri}
            ek = f'<script type="application/ld+json">{json.dumps(nesne)}</script>'
            self.assertFalse(self.bul(ek=ek))

    def test_eski_cekim_tarihi(self):
        a, = self.bul()
        b = io.BytesIO()
        exif = Image.Exif()
        exif[36867] = "2019:12:20 16:00:00"
        Image.new("RGB",(800,450)).save(b,format="JPEG",exif=exif)
        with patch.object(g,"_indir",return_value=b.getvalue()), self.assertRaisesRegex(g.TeknikRet,"çekim tarihi"):
            g.kucuk_indir(Mock(),a)

    def test_yonlendirme_ve_kayit(self):
        a, = self.bul()
        oturum = Mock()
        r = requests.Response()
        r.status_code = 302
        r._content_consumed = True
        oturum.get.return_value = r
        with self.assertRaises(g.TeknikRet):
            g.kucuk_indir(oturum,a)
        self.assertFalse(oturum.get.call_args.kwargs["allow_redirects"])
        with self.assertRaises(g.TeknikRet):
            g.kalici_kaydet(oturum,a)
        self.assertEqual(oturum.get.call_count,1)

    def test_mac_oncesi_ve_disiplin(self):
        a, = self.bul()
        self.hb.update(spot="Karatay Belediyespor ile yarın karşılaşacak")
        self.assertFalse(g.spor.olay_kaniti(self.hb,self.brief,a))
        antrenman = dict(a,foto_alt=self.alt+" öncesi antrenman")
        self.assertTrue(g.spor.olay_kaniti(self.hb,self.brief,antrenman))
        self.assertFalse(g.spor.olay_kaniti(self.hb,self.brief,dict(antrenman,kurum_tarihi="2026-12-23")))
        self.hb.update(spot="Karatay Belediyespor maçı sonrası disipline sevk")
        self.assertFalse(g.spor.olay_kaniti(self.hb,self.brief,a))


if __name__ == "__main__":
    unittest.main()
