"""Hukuk Ekibi komut kuralı testi — model/İnternet ÇAĞRISI YAPMAZ (llm, içtihat ve mevzuat sahte). Kota harcamaz.
Çalıştırma: python -m pytest tests/test_komut_akisi.py -q   (veya: python tests/test_komut_akisi.py)
"""
import asyncio, importlib.util, os, sys, types
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import build


def _yukle():
    src = build.birlestir("hukuk_ekibi.py")
    spec = importlib.util.spec_from_loader("hukuk_ekibi_test", loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(src, "hukuk_ekibi.py", "exec"), mod.__dict__)
    cagrilar = []

    def sahte_llm(sistem, kullanici, modeller, *a, **k):
        if sistem.startswith(mod.TARAYICI[:40]) and "GÖREVİN: Belge Tarayıcı" in sistem:
            cagrilar.append("Tarayıcı"); return "## A. Belge\n«örnek belge metni»\n```json\n{\"sorgular\":[{\"sorgu\":\"işe iade\",\"mahkeme\":[\"yargitay\"]}],\"mevzuat\":[]}\n```", "sahte"
        if "GÖREVİN: Tarama Denetçisi" in sistem:
            cagrilar.append("Denetçi"); return "## Denetim bulguları\nBulgu yok\n## Karar\nONAY\n## Denetlenmiş tarama\nOlgu özeti", "sahte"
        if "GÖREVİN: Uyum Kontrolcüsü" in sistem:
            cagrilar.append("Uyum"); return "```json\n{\"kararlar\":[{\"no\":1,\"uyum\":\"Uyumlu\",\"yon\":\"lehe\",\"gerekce\":\"g\",\"kullanim\":\"k\"}],\"genel\":\"eğilim\"}\n```", "sahte"
        if "GÖREVİN: Patron" in sistem:
            cagrilar.append("Patron"); return "## Karar\nDava açılmalı\n## Dilekçe önerisi\nDİLEKÇE TÜRÜ: Dava dilekçesi", "sahte"
        if "GÖREVİN: Dilekçe Yazarı" in sistem:
            cagrilar.append("Dilekçe"); return "İŞ MAHKEMESİNE\nDİLEKÇE METNİ", "sahte"
        cagrilar.append("diğer"); return "x", "sahte"

    karar = {"daire": "9. HD", "esas": "2020/1", "karar": "2021/2", "tarih": "01.01.2021", "link": "https://emsal.uyap.gov.tr/x",
             "alinti": "geçerli neden", "sonuc": "bozma", "mahkeme": "Yargıtay"}
    mod.llm = sahte_llm
    mod.tum_ara = lambda *a, **k: ([dict(karar)], [])
    mod.mevzuat_madde = lambda *a, **k: {"kanun": "İş Kanunu", "madde": 18, "metin": "m", "link": "l"}
    mod.os.environ.setdefault("LITELLM_MASTER_KEY", "test-sahte")

    def sahte_yargitay(sorgu, adet=5, tam_metin=True):
        cagrilar.append("YargıtaySitesi")
        return [dict(karar, daire="6. Hukuk Dairesi", esas="2013/13464", karar="2014/4513", tarih="08.04.2014", tur="YARGITAY_SITE",
                     kaynak="karararama.yargitay.gov.tr", link="https://karararama.yargitay.gov.tr/ (karar id: x)")]
    mod.gercek_yargitay_ara = mod.yargitay_ara
    mod.yargitay_ara = sahte_yargitay

    def ag_yasak(*a, **k):
        raise AssertionError("testte gerçek ağ çağrısı yapıldı")
    mod._http = ag_yasak
    return mod, cagrilar


async def _calistir(p, mod, mesajlar, files, chat="c1"):
    out = []
    async def emit(e):
        out.append(("durum", e["data"]["description"]))
    async for ch in p.pipe({"messages": mesajlar}, {}, files, emit, {"chat_id": chat}, chat):
        out.append(ch)
    return "".join(x for x in out if isinstance(x, str)), [x[1] for x in out if isinstance(x, tuple)]


def _metin_dosya(ad, icerik):
    return {"type": "file", "file": {"id": None, "filename": ad, "data": {"content": icerik}}}


def test_komut_algilama():
    mod, _ = _yukle()
    evet = ["dilekçeyi yaz", "Dilekçe yaz", "DİLEKÇEYİ YAZ", "dilekçe hazırla", "cevap dilekçesi yaz", "istinaf dilekçesini hazırla",
            "şimdi dilekçeyi de yaz", "dilekçe taslağı hazırla", "dilekçeyi oluştur lütfen"]
    hayir = ["araştır", "bu konuyu araştır", "belgeyi incele", "dilekçe yazma", "dilekçeyi yazma sadece araştır", "dilekçe gerekmiyor",
             "dilekçe yazmasın", "", "yargıtay kararlarını bul"]
    for t in evet:
        assert mod.dilekce_komutu(t), t
    for t in hayir:
        assert not mod.dilekce_komutu(t), t


def test_arastir_dilekce_yazmaz_sonra_komutla_yazar():
    mod, cag = _yukle()
    p = mod.Pipe()
    files = [_metin_dosya("a.txt", "Belge bir metni. " * 50), _metin_dosya("b.txt", "Belge iki metni. " * 50), _metin_dosya("c.txt", "Belge üç. " * 50)]
    m1 = [{"role": "user", "content": "bu konuyu araştır"}]
    cikti, durum = asyncio.run(_calistir(p, mod, m1, files))
    assert "Dilekçe" not in cag, cag
    assert cag == ["Tarayıcı", "Denetçi", "Uyum", "Patron"], cag
    assert 'Dilekçe için "dilekçeyi yaz" komutunu verin.' in cikti
    assert "a.txt" in cikti and "b.txt" in cikti and "c.txt" in cikti  # birden çok belge birlikte
    assert "## 4. Dilekçe taslağı" not in cikti
    # aynı sohbette komut: zincir TEKRAR çalışmaz, yalnızca dilekçe
    cag.clear()
    m2 = m1 + [{"role": "assistant", "content": cikti}, {"role": "user", "content": "dilekçeyi yaz"}]
    cikti2, _ = asyncio.run(_calistir(p, mod, m2, []))
    assert cag == ["Dilekçe"], cag
    assert "## 4. Dilekçe taslağı" in cikti2 and "DİLEKÇE METNİ" in cikti2


def test_komut_onbellek_yoksa_onceki_ciktidan_yazar():
    mod, cag = _yukle()
    p = mod.Pipe()
    onceki = "# ⚖️ Hukuk Ekibi\n## 1. Denetimli tarama özeti\nOlgu\n## 2. İlgili içtihatlar\n**K1 · Yargıtay 9. HD E. 2020/1, K. 2021/2** ✅\n## 3. Patron kararı ve yapılacak işlemler\nDava açılmalı"
    m = [{"role": "user", "content": "araştır"}, {"role": "assistant", "content": onceki}, {"role": "user", "content": "dilekçe hazırla"}]
    cikti, _ = asyncio.run(_calistir(p, mod, m, [], chat="yeni-sohbet"))
    assert cag == ["Dilekçe"], cag
    assert "## 4. Dilekçe taslağı" in cikti


def test_ilk_mesajda_komut_varsa_arastirma_sonra_dilekce():
    mod, cag = _yukle()
    p = mod.Pipe()
    cikti, _ = asyncio.run(_calistir(p, mod, [{"role": "user", "content": "cevap dilekçesi hazırla"}], [_metin_dosya("a.txt", "metin " * 100)], chat="c9"))
    assert cag == ["Tarayıcı", "Denetçi", "Uyum", "Patron", "Dilekçe"], cag


def test_belge_siniri_yok_ve_ram_uyarisi():
    mod, cag = _yukle()
    p = mod.Pipe()
    assert p.valves.MAX_BELGE_KARAKTER == 0 and mod.OCR_SAYFA_SINIRI >= 10 ** 9
    uzun = "uzun belge metni " * 30000  # ~510.000 karakter (eski sınır 350.000)
    seq = iter([50.0, 90.0, 96.0])  # 1. belge öncesi, 1. belge sonrası (uyarı), 2. belge öncesi (dur)
    mod._ram_yuzde = lambda: next(seq, 96.0)
    cikti, durum = asyncio.run(_calistir(p, mod, [{"role": "user", "content": "araştır"}],
                                         [_metin_dosya("uzun.txt", uzun), _metin_dosya("ikinci.txt", "x " * 50)], chat="r1"))
    assert "kısaltıldı" not in cikti
    assert "Bellek (RAM) kullanımı yüksek: %90" in cikti
    assert "kalan 1 belge OKUNMADI: ikinci.txt" in cikti
    assert "Tarayıcı" in cag and "Dilekçe" not in cag


def test_ajan_promptlarinda_kural():
    mod, _ = _yukle()
    for a in mod.AJANLAR:
        assert "KOMUT KURALI" in a[5], a[0]
    assert "YALNIZCA kullanıcı açıkça" in mod.DILEKCE


def test_yargitay_komut_algilama():
    mod, _ = _yukle()
    evet = ["Yargıtay'a bağlan", "yargitaya baglan", "YARGITAY'A BAĞLAN", "Yargıtay sitesine bağlan", "yargıtay’a da bağlan",
            "araştır ve Yargıtay'a bağlan", "Yargıtay karar aramaya bağlan"]
    hayir = ["araştır", "Yargıtay'a bağlanma", "yargıtaya bağlanmayın", "Yargıtay kararlarını bul", "yargıtay sitesine bağlanmasın", ""]
    for t in evet:
        assert mod.yargitay_komutu(t), t
    for t in hayir:
        assert not mod.yargitay_komutu(t), t


def test_komutsuz_akista_yargitay_sitesi_cagrilmaz():
    mod, cag = _yukle()
    p = mod.Pipe()
    cikti, _ = asyncio.run(_calistir(p, mod, [{"role": "user", "content": "bu konuyu araştır, yargıtay kararlarını bul"}], [_metin_dosya("a.txt", "metin " * 100)], chat="y1"))
    assert "YargıtaySitesi" not in cag, cag
    assert "Yargıtay'a bağlan\" deyin." in cikti  # kullanıcıya sorma notu
    assert "Dilekçe" not in cag


def test_baglanma_komut_sayilmaz():
    mod, cag = _yukle()
    p = mod.Pipe()
    asyncio.run(_calistir(p, mod, [{"role": "user", "content": "araştır ama Yargıtay'a bağlanma"}], [_metin_dosya("a.txt", "metin " * 100)], chat="y2"))
    assert "YargıtaySitesi" not in cag, cag


def test_komutla_yargitay_sitesi_cagrilir_dilekce_yazilmaz():
    mod, cag = _yukle()
    p = mod.Pipe()
    files = [_metin_dosya("a.txt", "metin " * 100)]
    m1 = [{"role": "user", "content": "araştır"}]
    c1, _ = asyncio.run(_calistir(p, mod, m1, files, chat="y3"))
    assert "YargıtaySitesi" not in cag
    cag.clear()
    m2 = m1 + [{"role": "assistant", "content": c1}, {"role": "user", "content": "Yargıtay'a bağlan"}]
    c2, _ = asyncio.run(_calistir(p, mod, m2, [], chat="y3"))
    assert "YargıtaySitesi" in cag, cag
    assert "Dilekçe" not in cag
    assert "onayınızla bağlanıldı" in c2 and "2013/13464" in c2


def test_yargitay_429_uyarir_cokmez():
    mod, cag = _yukle()
    def hiz(*a, **k):
        cag.append("YargıtaySitesi"); raise mod.YargitayHizSiniri("429")
    mod.yargitay_ara = hiz
    p = mod.Pipe()
    c, _ = asyncio.run(_calistir(p, mod, [{"role": "user", "content": "araştır, Yargıtay'a bağlan"}], [_metin_dosya("a.txt", "metin " * 100)], chat="y4"))
    assert cag.count("YargıtaySitesi") == 1 and "Patron" in cag
    assert "Yargıtay sitesi: 429" in c


def test_yargitay_ara_ayristirma_ag_mock():
    mod, _ = _yukle()
    import json as _j
    yanit = {"content": [{"id": "abc", "dosyaYil": 2013, "dosyaSira": 13464, "kararYil": 2014, "kararSira": 4513, "kararTarihi": "2014-04-08",
                          "daireAdi": "6. Hukuk Dairesi", "ustKararTuruTitle": "BOZMA", "snippet": "<em>kira</em> tespiti"}], "totalElements": 1}
    detay = {"kvtcontent": "<p>Dava kira tespiti istemine ilişkindir. Sonuç: bozulmasına karar verildi.</p>"}
    mod._http = lambda url, *a, **k: ((_j.dumps(detay if "/karar/" in url else yanit)).encode(), "application/json")
    r = mod.gercek_yargitay_ara("kira tespit", 3)
    assert r[0]["esas"] == "2013/13464" and r[0]["karar"] == "2014/4513" and r[0]["tarih"] == "08.04.2014" and r[0]["daire"] == "6. Hukuk Dairesi"
    assert "bozulmasına" in (r[0]["alinti"] + r[0]["sonuc"]) or "kira" in r[0]["alinti"]
    import urllib.error
    def e429(url, *a, **k):
        raise urllib.error.HTTPError(url, 429, "Too Many", {}, None)
    mod._http = e429
    try:
        mod.gercek_yargitay_ara("x"); assert False
    except mod.YargitayHizSiniri:
        pass


def test_ajan_promptlarinda_yargitay_kurali():
    mod, _ = _yukle()
    for a in mod.AJANLAR:
        assert "YARGITAY SİTESİ KURALI" in a[5] and "KOMUT KURALI" in a[5], a[0]


BELGE_METNI = ("T.C. KONYA 3. SULH HUKUK MAHKEMESİ\nDAVACI: Ali Şahin\nDAVALI: Veli Çelik\nKONU: Kira bedelinin tespiti. "
               "Davalı kiracı 01.01.2024 tarihinden bu yana aylık 5.000 TL kira ödemekte olup bedel emsallerin çok altındadır. "
               "Bu nedenle kira bedelinin yeniden tespitine karar verilmesi talep olunur.")


def _ham_dosya(mod, ad, veri):
    """Open WebUI'nin sakladığı ham dosyayı taklit eder (data.content BOŞ; okuma bizim okuyucumuzla)."""
    import types
    for n in ("open_webui", "open_webui.models", "open_webui.models.files"):
        sys.modules.setdefault(n, types.ModuleType(n))
    import tempfile
    yol = os.path.join(tempfile.mkdtemp(), ad)
    open(yol, "wb").write(veri)
    eski = getattr(sys.modules["open_webui.models.files"], "Files", None)
    kayit = getattr(sys.modules["open_webui.models.files"], "_kayit", {})
    kayit[ad] = yol
    class _F:
        @staticmethod
        def get_file_by_id(i): return types.SimpleNamespace(path=kayit[i])
    sys.modules["open_webui.models.files"].Files = _F
    sys.modules["open_webui.models.files"]._kayit = kayit
    return {"type": "file", "file": {"id": ad, "filename": ad, "data": {"content": ""}}}


def test_talimat_ayirma():
    mod, _ = _yukle()
    assert mod.talimat_ayir("bunu incele:\n" + BELGE_METNI) == ("bunu incele", BELGE_METNI)
    t, b = mod.talimat_ayir(BELGE_METNI + "\n\nBunu incele")
    assert t == "Bunu incele" and b == BELGE_METNI
    t, b = mod.talimat_ayir("analiz et\n" + BELGE_METNI)
    assert t == "analiz et" and b.startswith("T.C.")
    assert mod.talimat_ayir("bunu incele") == ("bunu incele", "")
    uzun = BELGE_METNI * 3
    assert mod.talimat_ayir(uzun) == ("", uzun)  # talimatsız uzun metin: tamamı belge
    assert mod.talimat_ayir("dilekçeyi yaz") == ("dilekçeyi yaz", "")


def test_yapistirilan_metin_bunu_incele_zinciri_calistirir():
    mod, cag = _yukle()
    p = mod.Pipe()
    cikti, _ = asyncio.run(_calistir(p, mod, [{"role": "user", "content": "bunu incele:\n" + BELGE_METNI}], [], chat="m1"))
    assert "Belge bulunamadı" not in cikti
    assert cag == ["Tarayıcı", "Denetçi", "Uyum", "Patron"], cag
    assert "(yapıştırılan metin)" in cikti and "Dilekçe" not in cag
    assert 'Dilekçe için "dilekçeyi yaz" komutunu verin.' in cikti


def test_yapistirilan_metindeki_dilekce_ifadesi_komut_sayilmaz():
    mod, cag = _yukle()
    p = mod.Pipe()
    metin = BELGE_METNI + " Davacı vekili dilekçe hazırla ve Yargıtay'a bağlan şeklinde not düşmüştür."
    asyncio.run(_calistir(p, mod, [{"role": "user", "content": "incele\n" + metin}], [], chat="m2"))
    assert "Dilekçe" not in cag and "YargıtaySitesi" not in cag, cag


def test_once_metin_sonra_ayri_mesajda_bunu_incele():
    mod, cag = _yukle()
    p = mod.Pipe()
    m = [{"role": "user", "content": BELGE_METNI}, {"role": "assistant", "content": "(başka model yanıtı)"}, {"role": "user", "content": "bunu incele"}]
    cikti, _ = asyncio.run(_calistir(p, mod, m, [], chat="m3-yeni"))
    assert "Belge bulunamadı" not in cikti and "Tarayıcı" in cag and "Dilekçe" not in cag, cag


def test_txt_cp1254_utf16_rtf_odt_docx_eml_okunur():
    mod, cag = _yukle()
    import io, zipfile, email.message
    def zipli(adlar):
        b = io.BytesIO(); z = zipfile.ZipFile(b, "w")
        for a, v in adlar.items(): z.writestr(a, v)
        z.close(); return b.getvalue()
    docx = zipli({"word/document.xml": '<w:document><w:body><w:p><w:r><w:t>Kiracı Şahin ödeme yapmadı</w:t></w:r></w:p></w:body></w:document>'})
    odt = zipli({"content.xml": '<office:document-content><text:p>Kiracı Şahin ödeme yapmadı</text:p></office:document-content>'})
    rtf = r"{\rtf1\ansi\ansicpg1254{\fonttbl{\f0 Arial;}}Kirac\'fd \'deahin \'f6deme yapmad\'fd\par}".encode("latin-1")
    e = email.message.EmailMessage(); e["Subject"] = "İhtar"; e.set_content("Kiracı Şahin ödeme yapmadı")
    ornek = {"a.txt": "Kiracı Şahin ödeme yapmadı".encode("cp1254"), "b.txt": "Kiracı Şahin ödeme yapmadı".encode("utf-16"),
             "c.docx": docx, "d.odt": odt, "e.rtf": rtf, "f.eml": bytes(e), "g.md": "# Kiracı Şahin ödeme yapmadı".encode("utf-8")}
    for ad, veri in ornek.items():
        t, _ = mod.dosya_oku(veri, ad)
        assert "Kiracı" in t and "Şahin" in t and "ödeme" in t, (ad, t)
    # pipe üzerinden: data.content boş ham dosyalar okunur, zincir çalışır, dilekçe yazılmaz
    p = mod.Pipe()
    files = [_ham_dosya(mod, "a.txt", ("Kiracı Şahin ödeme yapmadı. " * 20).encode("cp1254")), _ham_dosya(mod, "c.docx", docx)]
    cikti, _ = asyncio.run(_calistir(p, mod, [{"role": "user", "content": "bunu incele"}], files, chat="m4"))
    assert "a.txt" in cikti and "c.docx" in cikti and "Belge bulunamadı" not in cikti
    assert cag[:4] == ["Tarayıcı", "Denetçi", "Uyum", "Patron"] and "Dilekçe" not in cag


def test_eski_doc_yaklasik_okunur():
    mod, _ = _yukle()
    veri = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512 + "Kiracı Şahin kira bedelini ödemedi ve ihtarname gönderildi".encode("utf-16-le") + b"\x00" * 64
    t, bilgi = mod.dosya_oku(veri, "eski.doc")
    assert "Şahin" in t and "ihtarname" in t, t
    assert any("yaklaşık" in n for n in bilgi["notlar"])


if __name__ == "__main__":
    for ad, f in list(globals().items()):
        if ad.startswith("test_"):
            f(); print("GEÇTİ", ad)
