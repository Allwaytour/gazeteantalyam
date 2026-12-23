"""Kaynak karşılaştırması ve üslup denetimi. Üretim anahtarı kullanmaz."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from yazi_orneklem import h, hd, ornekler


class YazimTest(unittest.TestCase):
    def test_alinti_korunur(self):
        kaynak = 'Başkan “Toplamda 12 işçi alınacak” dedi.'
        a = {"metin": kaynak}
        self.assertEqual(hd.iyilestir(a)[0],a)
        self.assertFalse(hd.denetle(a,kaynak))
        self.assertIn("doğrudan alıntı kaynakta bulunamadı",
            hd.denetle({"metin":kaynak.replace("alınacak","alınmayacak")},kaynak))
        self.assertIn("kapanmayan tırnak", hd.denetle({"metin":kaynak.replace("”","")},kaynak))

    def test_sade(self):
        a = {"metin":"Toplamda 8 sporcu geldi. Aykut Kaya konu ile ilgili olarak açıklamalarda bulundu."}
        b, _ = hd.iyilestir(a)
        self.assertEqual(b["metin"],"Toplam 8 sporcu geldi. Aykut Kaya konuyla ilgili açıklama yaptı.")
        self.assertEqual(hd.iyilestir(b)[0],b)
        self.assertEqual(hd.iyilestir({"metin":"Veriler farkı gözler önüne serdi."})[0]["metin"],
                         "Veriler farkı gösterdi.")

    def test_etkinlik_suresi(self):
        for n in ("üç", "12", "yirmi iki"):
            ilk = {"metin":f"Festival {n} gün boyunca renkli görüntülere sahne olacak."}
            self.assertEqual(hd.iyilestir(ilk)[0]["metin"],f"Festival {n} gün sürecek.")
        for s in ("Meydan gün boyunca renkli görüntülere sahne olacak.",
                  "Organizatör “Festival üç gün boyunca renkli görüntülere sahne olacak” dedi."):
            self.assertEqual(hd.iyilestir({"metin":s})[0]["metin"],s)

    def test_kaynakta_yanit_yoksa_yanitsiz_kaldi_deme(self):
        k = "Sakinler yolun ne zaman açılacağını sordu."
        a = {"metin":"Belediyeden henüz bir açıklama yapılmadı."}
        b = {"spot":"Belediye soruya yanıt vermedi."}
        self.assertIn("açıklama yapılmadığı kaynakta belirtilmiyor", hd.denetle(a,k))
        self.assertTrue(hd.atif(b,k))
        self.assertFalse(hd.atif(a,k+" Belediye açıklama yapmadı."))
        self.assertFalse(hd.atif(b,k+" Soruya cevap verilmedi."))
        self.assertTrue(hd.atif(a,k+" Soruya cevap verilmedi."))
        self.assertFalse(hd.atif({"metin":"Belediye açıklama yaptı."},k+" Belediye açıklama yaptı."))

    def test_uretim_girdisi(self):
        haber = {"baslik":"Seçmeler yarın başlıyor", "kaynak":"Deneme", "kategori":"Spor"}
        k = 'Yüzme seçmeleri Antalya’da düzenlenecek. “Yarın başlıyoruz” açıklaması yapıldı.'
        with patch.object(h, "gemini_json", return_value={"uygun": False}) as yaz:
            self.assertFalse(h.yz_yaz(haber,k)["uygun"])
        talimat, veri = yaz.call_args.args[0].split("\n\nKAYNAK VERİSİ\n",1)
        self.assertIn("Seçmelerde branş",talimat)
        self.assertIn("henüz açıklama yapılmadı",talimat)
        self.assertNotIn("<KONU_NOTU>",talimat)
        self.assertEqual(json.loads(veri),dict(metin=k,baslik=haber["baslik"],yayinci="Deneme"))
        self.assertEqual(yaz.call_count,1)

    def test_tekrar(self):
        s = "Antalya'da otobüsler yarın iki saat farklı güzergâh kullanacak."
        devam = "Yol çalışması sırasında otobüsler, ana cadde yerine hastanenin doğusundaki yan yoldan hareket edecek."
        a = {"spot":s,"metin":s+"\n\n"+devam}
        self.assertEqual(hd.iyilestir(a)[0]["metin"],devam)
        self.assertEqual(hd.iyilestir(dict(a,metin=s))[0]["metin"],s)
        self.assertFalse(hd.iyilestir(dict(a,metin=s.replace("iki","üç")+" "+devam))[1])

    def test_yetkili(self):
        kaynak="Antalya Milletvekili Aykut Kaya, ithalatın durdurulmasını istedi."
        self.assertTrue(hd.denetle({"metin":"Yetkililer, ithalatın durdurulmasını istedi."},kaynak))
        self.assertTrue(hd.denetle({"spot":"Kaya, ithalatın durdurulmasını istedi."},kaynak))
        self.assertTrue(hd.denetle({"spot":"Mecliste konuşan Kaya, vergi artışı istedi."},"Kaya kürsüde konuştu."))
        self.assertFalse(hd.denetle({"metin":kaynak},kaynak))

    def test_anlam(self):
        for bas, son in (("Yol kapatılmadı","Yol kapatıldı"), ("Kararı reddetti","Kararı kabul etti"),
                         ("Ek sefer planlandı","Ek sefer başladı")):
            self.assertTrue(hd.kalem_kontrol({"metin":bas},{"metin":son}))
        self.assertFalse(hd.kalem_kontrol({"baslik":"Yol kapatılmadı"},{"baslik":"Yol kapatılmadı."}))

    def test_tutar(self):
        for kaynak, yazi in (("1 bin 350 dolar","1.350 dolar"),("50.500 TL","50 bin 500 lira"),
                             ("1 milyon 300 bin 8 TL","1.300.008 Türk lirası"),
                             ("en az yarısının","en az yüzde 50"), ("Saat 17.05","Saat 17:05")):
            self.assertFalse(hd.denetle({"metin":yazi},kaynak),(kaynak,yazi))
        for x in ("780 TL","780 avro","780 bin dolar","1.350 dolar","780 kilogram"):
            self.assertTrue(hd.denetle({"metin":x},"780 dolar ve 1.350 TL. Vergi görüşüldü."), x)

    def test_aralik(self):
        kaynak = "Yarışma 17–20 Aralık 2026 tarihlerinde düzenleniyor."
        self.assertFalse(hd.denetle({"metin":"17 Aralık'ta başladı. 20 Aralık'ta bitecek."}, kaynak))
        self.assertTrue(hd.denetle({"metin":"17 Kasım'da başladı."}, kaynak))

    def test_teklif(self):
        bir = "Antalya Milletvekili Mustafa Erdem, asgari ücretin 50 bin 500 lira olmasını istedi."
        iki = "Yeni Parti Antalya Milletvekili Mustafa Erdem asgari ücret için 50.500 TL önerdi."
        self.assertTrue(hd.oneri_imza(bir))
        self.assertEqual(hd.oneri_imza(bir),hd.oneri_imza(iki))
        for farkli in (iki.replace("Mustafa","Ahmet"),iki.replace("50.500","51.500"),iki+" Öneri kabul edildi."):
            self.assertNotEqual(hd.oneri_imza(bir),hd.oneri_imza(farkli))

    def test_tutuklama_talebi_karar_degildir(self):
        k = "Şüpheli tutuklama talebiyle mahkemeye sevk edildi."
        a = {"baslik": "Şüpheli tutuklandı"}
        for kaynak in (k, k+" Şüpheli tutuklanmadı.", "Şüphelinin tutuklanması istendi."):
            self.assertIn("tutuklama talebi karar gibi yazılmış",hd.denetle(a,kaynak))
        self.assertFalse(hd.durum({"metin": k}, k))
        self.assertIn("tutuklama talebi karar gibi yazılmış",
                      hd.denetle(a, a["baslik"]+"\n"+k, kaynak_govdesi=k))
        for karar in ("Şüpheli tutuklandı.", "Mahkeme tutuklama talebini kabul etti.",
                      "Şüphelinin tutuklanmasına karar verildi."):
            self.assertFalse(hd.durum(a, k+" "+karar), karar)

    def test_ucret_teklifinin_tutari_korunsa_da_sonucu_degismez(self):
        k = "Asgari ücret 28 bin 75 TL oldu. Vekil, asgari ücretin 50 bin 500 lira olmasını istedi."
        for f in ("baslik", "spot", "metin"):
            a = {f:"Asgari ücret 50.500 TL olarak belirlendi."}
            self.assertIn("asgari ücret önerisi karar gibi yazılmış", hd.denetle(a,k))
            self.assertFalse(hd.durum(a, k+" Komisyon toplandı. Asgari ücret 50 bin 500 lira oldu."))
        self.assertFalse(hd.durum({"baslik":"Asgari ücret 28.075 lira oldu"}, k))
        self.assertFalse(hd.durum({"baslik":"Vekil asgari ücret için 50.500 TL önerdi"}, k))

    def test_bulten(self):
        self.assertIn("tutuklama",hd.konu_notu({"baslik":"Asayiş", "kategori":"Asayiş"},""))
        self.assertIn("ölçü birimi",hd.konu_notu({"baslik":"Alanya'da domates","kategori":"Ekonomi"},""))
        self.assertIn("Seçmelerde",hd.konu_notu({"baslik":"Yüzme", "kategori":"Spor"},""))
        self.assertTrue(h.KOSE_RE.search("https://example.org/yazi/kent-ve-turizm"))

    def test_ozet_secimi(self):
        kaynak = "Yüzme yarışları Konyaaltı havuzunda yarın başlayacak. "*12
        konu = "Yüzme yarışları yarın Konyaaltı havuzunda başlayacak. Kulüpler de yarışacak."
        for spot,alinir in ((konu,True),("En son haberler için bizi takip edin. Ailenizin gazetesi burada.",False)):
            with patch("trafilatura.bare_extraction",return_value=SimpleNamespace(text=kaynak,description=spot)):
                self.assertEqual(spot in h.kaynak_ayikla("örnek"),alinir)
        with patch("trafilatura.bare_extraction",return_value=SimpleNamespace(text="Kısa",description=konu)):
            self.assertEqual(h.kaynak_ayikla("örnek"),"Kısa")

    def test_ornekler(self):
        for a in ornekler().values():
            self.assertFalse(hd.bicim(a),a["baslik"])
            self.assertFalse(hd.dil("\n".join(a.values())))

    def test_ilce_etiketi_ayri(self):
        metin = "Antalya'da yüzme yarışları yarın başlıyor."
        self.assertFalse(hd.ilce_var("Kepez",metin,h.ILCE_ESLER))
        self.assertTrue(hd.denetle({"metin":"Kepez'de yüzme yarışları yarın başlıyor."},metin))
        self.assertTrue(hd.ilce_var("Serik","Belek'te düzenlendi.",h.ILCE_ESLER))

    def test_hatali_haber_gorsele_gitmez(self):
        h1 = {"baslik":"Şüpheli tutuklandı", "kategori":"Asayiş", "ilce":"",
              "ts":1797580800,"link":"https://example.org/test","kaynak":"Test","ozet":""}
        k = "Antalya'da bir kişi gözaltına alındı. Şüpheli tutuklama talebiyle mahkemeye sevk edildi."
        a = {"baslik":h1["baslik"],"spot":"Antalya'da bir kişi gözaltına alındı.",
             "metin":"Şüpheli mahkemeye sevk edildi."}
        with TemporaryDirectory() as td, patch.object(h,"BEKLEYEN",td), \
             patch.object(h,"HABER_KLASOR",str(Path(td)/"haber")), \
             patch.object(h.kalite,"KARANTINA",str(Path(td)/"incele")), \
             patch.object(h,"gemini_json",return_value=dict(a,kaynak_kontrol=[])), \
             patch.object(h,"gorsel_bul") as foto:
            r = h.kalite_v2_isle(h1,a,k,h1["link"],None,{"gorsel_yok":0,"karantina":0},{})
            self.assertEqual(r["durum"],"karantina",r)
            self.assertIn("tutuklama talebi karar gibi yazılmış",r["kalite"]["engeller"])
            foto.assert_not_called()
            self.assertFalse(list((Path(td)/"haber").glob("*.md")))

    def test_duzenleme_ve_kuyruk(self):
        h1 = {"baslik":"Antalya'da yüzme yarışları başladı", "kategori":"Spor", "ilce":"Kepez",
              "ts":1797580800,"link":"https://example.org/haber","kaynak":"Test","ozet":""}
        a = {"baslik":h1["baslik"],"spot":"Antalya'da düzenlenen yarışlara 12 sporcu katıldı.",
             "metin":"Yüzme yarışları pazar günü sona erecek. İlçelerden gelen öğrenciler tribünlerde yer aldı."}
        with TemporaryDirectory() as td, patch.object(h,"BEKLEYEN",td), \
             patch.object(h,"HABER_KLASOR",str(Path(td)/"haber")), \
             patch.object(h.kalite,"KARANTINA",str(Path(td)/"incele")), \
             patch.object(h,"gemini_json",return_value=dict(a,kaynak_kontrol=[])), \
             patch.object(h,"gorsel_bul",return_value=(None,{"sonuc":"deneme"})) as foto:
            r = h.kalite_v2_isle(h1,a,a["spot"]+"\n"+a["metin"],h1["link"],None,{"gorsel_yok":0,"karantina":0},{})
            self.assertEqual(r["durum"],"gorsel_bekliyor",r)
            v,_ = h.gs.md_oku(str(next(Path(td).glob("*.md"))))
            self.assertEqual(v["ilceler"],[])
            self.assertFalse(foto.call_args.args[0]["ilce"])


if __name__ == "__main__":
    unittest.main()
