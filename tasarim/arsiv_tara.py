"""İnceleme dalında salt okunur envanter. Fotoğraf indirmez, yayın izni vermez."""
import collections
import json
import re
import sys
import time
from pathlib import Path

import requests
import yaml

sys.path.insert(0, str(Path("scripts").resolve()))
import gorsel_v2 as g

def envanter():
    durum = collections.Counter()
    yerel = set()
    reels = set()
    for yol in sorted(Path("content").rglob("*.md"), reverse=True):
        s = yol.read_text(encoding="utf-8-sig")
        reels.update(re.findall(r"instagram\.com/(?:gazeteantalyam/)?reel/([\w-]+)", s))
        if yol.parent.name != "haber" or not s.startswith("---"):
            continue
        v = yaml.load(s.split("---", 2)[1], Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}
        sec = v.get("gorsel_secim") or {}
        resim = v.get("gorsel") or ""
        if resim.startswith(g.WEB) and Path("static" + resim).is_file():
            if not yerel:
                print("Alanlar", sorted(v))
            yerel.add(resim)
            durum[(sec.get("surum"), sec.get("durum"), sec.get("tur"))] += 1
    print("Yerel dosya", len(yerel), "durum", durum, "Reels", sorted(reels)[:20])

def tara():
    # Ön eleme. Eşleşme anında tam lisans şablonları ve görüntü tekrar incelenir.
    sonuc = {}
    sorun = 0
    with requests.Session() as oturum:
        oturum.headers["User-Agent"] = g.UA
        for bolge in ["Alanya", "Manavgat", "Kaleiçi", "Konyaaltı", "Kaş Antalya",
                      "Kemer Antalya", "Perge", "Aspendos", "Demre", "Side Antalya",
                      "Patara", "Finike", "Kumluca", "Gazipaşa", "Serik Antalya", "Elmalı Antalya",
                      "Antalya Airport", "Devlet Bahçeli", "Hakan Fidan", "Mansur Yavaş", "Ümit Özdağ",
                      "Muhittin Böcek", "Ümit Uysal", "Antalya Büyükşehir Belediyesi", "Antalya"]:
            for sayfa in range(5 if bolge == "Antalya" else 1):
                q = dict(action="query", generator="search", gsrnamespace=6, gsrlimit=50,
                         gsroffset=sayfa*50, gsrsearch=bolge+" filetype:bitmap hastemplate:cc-zero",
                         prop="imageinfo", iiprop="size|mime|sha1|extmetadata",
                         iiextmetadatafilter="LicenseShortName|AttributionRequired")
                time.sleep(2.5)
                try:
                    j = g._cm(oturum, q)
                    if j.get("error", {}).get("code") == "cirrussearch-too-busy-error":
                        time.sleep(12)
                        j = g._cm(oturum, q)
                    if "error" in j:
                        print("API", j["error"].get("code"))
                        sorun += 1
                        if sorun >= 3:
                            return sonuc
                        break
                except (requests.RequestException, ValueError) as hata:
                    print("Tarama durdu", type(hata).__name__)
                    return sonuc
                pages = j.get("query", {}).get("pages", [])
                for p in pages:
                    ii = (p.get("imageinfo") or [{}])[0]
                    md = ii.get("extmetadata") or {}
                    w, h = ii.get("width", 0), ii.get("height", 0)
                    lis = md.get("LicenseShortName", {}).get("value", "")
                    ad = p["title"].partition(":")[2]
                    if (ii.get("sha1") and w >= 800 and h >= 450 and 1 <= w/h <= 2.75
                            and ii.get("mime") in ("image/jpeg", "image/png", "image/webp")
                            and not g.COMMONS_DISLA.search(ad)
                            and re.fullmatch(r"CC[ -]?0|Public domain|PD", lis, re.I)
                            and str(md.get("AttributionRequired", {}).get("value")).lower() in ("false", "none", "0")):
                        sonuc.setdefault(ii["sha1"], (ad, lis, bolge))
                print(bolge, "sayfa", sayfa, len(pages), "toplam aday", len(sonuc))
                if len(pages) < 50:
                    break
    return sonuc

if __name__ == "__main__":
    envanter()
    adaylar = list(tara().values())
    Path("adaylar.json").write_text(json.dumps(adaylar, ensure_ascii=False, indent=2), encoding="utf-8")
    for ad, lisans, bolge in adaylar:
        print("ADAY", json.dumps([ad, lisans, bolge], ensure_ascii=False))
