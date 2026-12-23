"""Kaynaktan sapma, kimlik kanıtı ve yanlış resim için regresyon testleri."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import haber_cek as h
import haber_denetim as d
import gorsel_v2 as g
import kurum_foto

class Editor(unittest.TestCase):
    metin = "Ayşe Yılmaz, Konyaaltı ilçesinde 07.04.2026 tarihinde saat 12.30'da 12.500 lira ödedi."

    def test_yazim(self):
        self.assertFalse(d.denetle({"baslik":"Ayşe Yılmaz 7 Nisan 2026'da 12500 lira ödedi.",
                                    "spot":"Saat 12:30", "metin":"Konyaaltı'nda"},self.metin,"Konyaaltı"))
        self.assertFalse(d.denetle({"baslik":"Kaleiçi'nde çalışma"},"Kaleiçi'nde çalışma","Muratpaşa",h.ILCE_ESLER))

    def test_kaynak(self):
        for x in ("Ayşe Şahin", "Kepez'de", "8 Nisan 2026", "13:30", "12 milyon", "%12", "12.501 TL",
                  "Yüzme名的 takımı", "Gözler şimdi seçimde"):
            with self.subTest(x=x):
                self.assertTrue(d.denetle({"baslik":x}, self.metin))

    def test_editor(self):
        for y in (None, {}, {"baslik":"A","spot":"B","metin":"C","kaynak_kontrol":"uygun"}):
            with self.assertRaises(ValueError):
                d.editor_cagir(lambda _:y,"istek",self.metin)
        def model(s):
            self.assertIn(self.metin,s)
            return {"baslik":"A","spot":"B","metin":"C","kaynak_kontrol":["isim"]}
        self.assertEqual(d.editor_cagir(model,"istek",self.metin)[1],["isim"])

    def test_olay(self):
        s = "Alanya’da yargılanan 3 kişi hakkında açıklama yapıldı. Geçen hafta mahkeme önüne gelen sanıklar suçlamaları kabul etmedi. Duruşma başka güne bırakıldı."
        self.assertTrue(d.benzer_metin(s,s.replace("Alanya’da","Alanya'da")))
        self.assertFalse(d.benzer_metin(s,s.replace("3 kişi","4 kişi")))
        self.assertTrue(d.yeniden("2 kişi gözaltında","2 kişi tutuklandı"))
        self.assertFalse(d.benzer_metin(s, "Antalya haberleri"))

    def test_ikinci_kontrol(self):
        for konu, gosterilen in (("Kira artışı","Türk lirası banknotları"),("Taksi zammı","Otobüs durağı"),
                    ("Antalyaspor maçı","Alanyaspor sahaya çıkıyor"),("COP31 toplantısı","otobüs durağı")):
            puan,red = g.karar({"kaynak":"pixabay"},{"puan":10,"gorunen":gosterilen}, {}, {"baslik":konu})
            self.assertTrue(red,konu)
        self.assertFalse(g.yerel.ikinci_kontrol({"baslik":"COP31 otobüs hatları"},"Otobüs durağı"))
        self.assertFalse(g.yerel.ikinci_kontrol({"baslik":"İklim zirvesinin etkileri",
            "baglam":"Elektrikli otobüs alındı. Otobüs filosu yenilendi."},"Elektrikli otobüs"))

    def test_kurum_kaniti(self):
        br = {"varliklar":[{"ad":"Ayşe Yılmaz","tur":"kisi"}]}
        hb = {"baslik":"Ayşe Yılmaz konuştu"}
        self.assertTrue(g.yerel.kisi_kaniti(hb, br, "Ayşe Yılmaz konuştu", "Ayşe Yılmaz kürsüde"))
        self.assertFalse(g.yerel.kisi_kaniti(hb, br, "Ayşe Yılmaz", "Ayşe Yılmazer"))
        p = {"puan":10,"taninir_yuz":True,"gorunen":"Kürsüde konuşma"}
        self.assertTrue(g.karar({"kaynak":"kurum"},p,br,hb)[1])
        self.assertFalse(g.karar({"kaynak":"kurum","kisi_kaniti":True},p,br,hb)[1])
        self.assertTrue(g.karar({"kaynak":"kurum","kisi_kaniti":True},p,dict(br,hassas=True),hb)[1])

    def test_arsiv_devami(self):
        h1 = {"baslik":"Konyaaltı Plajı'nda yoğunluk", "ilce":"Konyaaltı"}
        self.assertTrue(set(g.yerel.dosyalar(dict(h1,deneme=1))) - set(g.yerel.dosyalar(h1)))
        self.assertTrue(g.yerel.dosyalar({"ilce":"Alanya","baslik":"Kleopatra Plajı’nda yaz"}))

    def test_yayin_oncesi(self):
        """Gerçek editör birleştirmesi ve dosya yazımı. Model ve fotoğraf ağı kapalı."""
        h1 = {"baslik":"Antalya'da yüzme yarışları başladı", "kategori":"Spor", "ilce":"Konyaaltı",
              "ts":1797580800,"link":"https://example.org/haber","kaynak":"Deneme","ozet":""}
        yz = {"baslik":h1["baslik"],"spot":"Yüzücüler Konyaaltı'nda bir araya geldi.",
              "metin":"Konyaaltı'nda düzenlenen yüzme yarışlarına 12 sporcu katıldı. Yarışlar pazar günü sona erecek."}
        kaynak = yz["spot"] + " " + yz["metin"]
        for neden, adet, beklenen in (([],12,"gorsel_bekliyor"), (["iddia"],12,"karantina"),
                                       ([],11,"karantina"), (None,12,"karantina")):
            with self.subTest(neden=neden,adet=adet), TemporaryDirectory() as td:
                tur = {"karantina":0,"gorsel_yok":0}
                root = Path(td)
                with patch.multiple(h, HABER_KLASOR=str(root/"haber"), BEKLEYEN=str(root/"bekleyen")), \
                     patch.object(h.kalite,"KARANTINA",str(root/"karantina")), \
                     patch.object(h,"gemini_json",return_value=dict(yz, kaynak_kontrol=neden)) as model, \
                     patch.object(h,"gorsel_bul",return_value=(None,{"sonuc":"örnek"})) as gorsel:
                    ham = kaynak.replace("12",str(adet))
                    cikti = h.kalite_v2_isle(h1,yz,ham,h1["link"],None,tur,{})
                    self.assertEqual(cikti["durum"],beklenen,cikti.get("kalite"))
                    self.assertIn(ham,model.call_args.args[0])
                    self.assertEqual(model.call_count,1)
                    self.assertEqual(gorsel.call_count,int(beklenen=="gorsel_bekliyor"))
                    self.assertFalse((root/"haber").exists())
                    self.assertEqual(len(list(root.rglob("*.md"))),1)

    def test_karantina(self):
        with TemporaryDirectory() as td:
            dosya = Path(td)
            v = {"title":"Duruşma ertelendi", "ozet":"Yeni açıklama", "date":"2026-12-18T18:00:00+03:00",
                 "kaynak_url":"https://example.org/a"}
            h.gs.md_yaz(str(dosya/"20261218-deneme.md"),v,"Deneme")
            self.assertTrue(d.tekrar(v,"Deneme",[td]))
            self.assertFalse(d.tekrar(dict(v,title="3 kişi tutuklandı"),"Yeni gelişme",[td]))

if __name__ == "__main__":
    unittest.main()
