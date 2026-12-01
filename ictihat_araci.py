"""
title: İçtihat ve Mevzuat Aracı
author: Kaya
version: 1.0
description: Gerçek içtihat (Yargıtay, Danıştay, BAM, AYM) ve mevzuat maddesi arar. Ücretsiz, resmî kaynaklar. Uydurma yok: yalnızca dönen kayıtlar atıf olarak kullanılır.
"""
import asyncio
#@LIB
#@PROMPTS

_BASLIK = ("DOĞRULANMIŞ KAYITLAR (resmî veri tabanından gelen gerçek sonuçlar). Atıf olarak YALNIZCA bunları kullan; "
           "listede olmayan karar veya madde yazma.\n")


def _fmt(r, i):
    s = f"[{i}] {kunye(r)}\n    Link: {r['link']}\n    Kaynak: {r['kaynak']}\n"
    if r.get("alinti"):
        s += f"    Alıntı (karar metninden): «{r['alinti']}»\n"
    if r.get("sonuc"):
        s += f"    Sonuç bölümü (otomatik): {r['sonuc'][:300]}\n"
    if r.get("id") and r.get("tur") != "AYM":
        s += f"    karar_id: {r['id']} (ictihat_oku için; mahkeme türü: {r['tur']})\n"
    return s


class Tools:
    def __init__(self):
        pass

    async def ictihat_ara(self, sorgu: str, mahkeme: str = "yargitay", daire: str = "", yil_baslangic: int = 2018, adet: int = 5) -> str:
        """
        Yargıtay, Danıştay, BAM (istinaf) veya ilk derece mahkemesi kararlarında GERÇEK içtihat arar (UYAP emsal / mevzuat.adalet.gov.tr).
        :param sorgu: 2-4 kelimelik anahtar kelime öbeği, örn. "işe iade geçerli neden" veya "kamulaştırmasız el atma"
        :param mahkeme: yargitay, danistay, bam veya ilkderece
        :param daire: isteğe bağlı daire adı, örn. "9. Hukuk Dairesi" (yalnızca yargitay için)
        :param yil_baslangic: bu yıldan sonraki kararlar (0 = hepsi)
        :param adet: sonuç sayısı (1-8)
        :return: künye, link ve karar metninden alıntı içeren gerçek karar listesi
        """
        try:
            r = await asyncio.to_thread(ictihat_ara, sorgu, mahkeme, daire, int(yil_baslangic or 0), max(1, min(int(adet or 5), 8)))
        except HukukHata as e:
            return f"Arama başarısız: {e}. Başka sorgu veya kaynak dene; sonuç uydurma."
        if not r:
            return "Bu sorgu için sonuç bulunamadı. Daha kısa/farklı kelimelerle yeniden dene. (Karar uydurma.)"
        return _BASLIK + "\n".join(_fmt(x, i + 1) for i, x in enumerate(r))

    async def aym_ara(self, sorgu: str, tip: str = "BireyselBasvuru", adet: int = 5) -> str:
        """
        Anayasa Mahkemesi Kararlar Bilgi Bankası'nda bireysel başvuru veya norm denetimi kararı arar.
        :param sorgu: anahtar kelimeler, örn. "mülkiyet hakkı kamulaştırmasız el atma"
        :param tip: BireyselBasvuru veya NormDenetimi
        :param adet: sonuç sayısı (1-8)
        :return: künye, link ve karar konusu özeti
        """
        try:
            r = await asyncio.to_thread(aym_ara, sorgu, tip if tip in ("BireyselBasvuru", "NormDenetimi") else "BireyselBasvuru", max(1, min(int(adet or 5), 8)))
        except HukukHata as e:
            return f"AYM araması başarısız: {e}"
        if not r:
            return "AYM'de sonuç bulunamadı."
        return _BASLIK + "\n".join(_fmt(x, i + 1) for i, x in enumerate(r))

    async def ictihat_oku(self, karar_id: str, mahkeme: str = "yargitay", sorgu: str = "") -> str:
        """
        ictihat_ara sonucundaki bir kararın tam metnini (ilk bölümler) okur.
        :param karar_id: ictihat_ara çıktısındaki karar_id
        :param mahkeme: yargitay, danistay, bam veya ilkderece
        :param sorgu: metinde öne çıkarılacak kelimeler (isteğe bağlı)
        :return: kararın metni (en çok ~9000 karakter)
        """
        tur = {"yargitay": "YARGITAYKARARI", "danistay": "DANISTAYKARAR", "bam": "ISTINAFHUKUK", "ilkderece": "YERELHUKUK"}.get((mahkeme or "").lower(), "YARGITAYKARARI")
        try:
            m = await asyncio.to_thread(karar_metni, karar_id, tur)
        except HukukHata as e:
            return f"Karar okunamadı: {e}"
        a, s = alinti_bul(m, sorgu or "") if sorgu else ("", "")
        return (f"Karar {karar_id} — link: https://mevzuat.adalet.gov.tr/ictihat/{karar_id}\n" +
                (f"İlgili bölüm: «{a}»\n\n" if a else "") + m[:9000] + ("\n[…kısaltıldı…]" if len(m) > 9000 else ""))

    async def mevzuat_madde(self, kanun: str, madde_no: str) -> str:
        """
        Bir kanunun belirli maddesinin güncel metnini resmî mevzuat veri tabanından getirir.
        :param kanun: kanun adı, kısaltması veya numarası, örn. "TBK", "HMK", "6098", "İş Kanunu"
        :param madde_no: madde numarası, örn. "146"
        :return: madde metni ve kaynak linki
        """
        try:
            r = await asyncio.to_thread(mevzuat_madde, kanun, madde_no)
        except HukukHata as e:
            return f"Madde getirilemedi: {e}"
        return f"{r['kanun']} ({r['kanun_no']}) madde {r['madde']}:\n{r['metin']}\nKaynak: {r['link']}"

    async def web_ara(self, sorgu: str, adet: int = 6) -> str:
        """
        İkincil kaynak: genel web araması (DuckDuckGo). Sonuçlar resmî karar sayılmaz; yalnızca ipucu içindir.
        :param sorgu: arama ifadesi
        :param adet: sonuç sayısı
        :return: başlık, link, özet
        """
        try:
            r = await asyncio.to_thread(web_ara, sorgu, max(1, min(int(adet or 6), 10)))
        except Exception as e:
            return f"Web araması başarısız: {type(e).__name__}"
        if not r:
            return "Web sonucu yok."
        return "İKİNCİL KAYNAK (resmî karar değildir, doğrulama gerekir):\n" + "\n".join(f"- {x['baslik']}\n  {x['link']}\n  {x['ozet'][:200]}" for x in r)
