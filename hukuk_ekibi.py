"""
title: Hukuk Ekibi
author: Kaya
version: 3.2
description: 6 ajanlı Türk hukuku zinciri. Belge(ler)i (bir veya birden çok; taranmış PDF, fotoğraf, ses kaydı, TXT/DOCX/DOC/ODT/RTF/HTML/EML dahil) yükle ya da metni yapıştır → araştırma (Tarayıcı → Denetçi → İçtihat → Uyum → Patron). Dilekçe YALNIZCA "dilekçeyi yaz" komutuyla yazılır; Yargıtay sitesine yalnızca "Yargıtay'a bağlan" komutuyla bağlanılır. Belge sınırı yok; RAM yükselirse uyarır. Ücretsiz modeller (LiteLLM).
"""
import asyncio, base64, gc, hashlib, time as _time
from concurrent.futures import ThreadPoolExecutor
from pydantic import BaseModel, Field
#@LIB
#@PROMPTS

_CACHE = {}  # chat_id -> {"belge": str, "ad": str, "hash": str, "arastirma": dict|None}
_CACHE_EN_COK = 20  # bellekte en çok kaç sohbetin belgesi tutulur (en eskisi silinir)

# ---- Komut kuralı (Av. M. Ünver, 01.12.2026): araştırma serbest, dilekçe YALNIZCA açık komutla
_DILEKCE_KOMUT = re.compile(
    r"dilek[çc]e(?:yi|sini|si|leri|lerini|ler)?(?:\s+tasla[ğg][ıi](?:n[ıi])?)?\s+(?:(?:de|da|şimdi|simdi|artık|artik|hemen|bir|bana|lütfen|lutfen)\s+)*"
    r"(?:yaz|haz[ıi]rla|olu[şs]tur|d[üu]zenle|kaleme\s+al)(?!ma|me|mam|may)")
_DILEKCE_RET = re.compile(r"dilek[çc]e\S*\s+(?:yazma|istemiyorum|gerekmiyor|haz[ıi]rlama)|dilek[çc]esiz")


def _kucuk(t):
    return (t or "").replace("İ", "i").replace("I", "ı").lower()


def dilekce_komutu(talimat):
    """Kullanıcı açıkça dilekçe yazılmasını istedi mi? ('dilekçeyi yaz', 'dilekçe hazırla', 'cevap dilekçesi yaz' ...)."""
    t = _kucuk(talimat)
    return bool(_DILEKCE_KOMUT.search(t)) and not _DILEKCE_RET.search(t)


_YARGITAY_KOMUT = re.compile(r"yarg[ıi]tay(?:'?[ae]|\s+sitesine|\s+karar\s+arama(?:ya|\s+sitesine)?)?\s+(?:de\s+|da\s+|şimdi\s+|simdi\s+|hemen\s+)*ba[ğg]lan(?!ma|may)")


def yargitay_komutu(talimat):
    """Kullanıcı bu mesajda açıkça 'Yargıtay'a bağlan' dedi mi? ('bağlanma' komut sayılmaz)."""
    t = _kucuk(talimat).replace("’", "'").replace("`", "'")
    return bool(_YARGITAY_KOMUT.search(t))


# ---- Yapıştırılan metin: talimatı belge metninden ayır (Av. M. Ünver talimatı 01.12.2026: "bunu incele" denince metin de işlenir)
_TALIMAT_FIIL = re.compile(
    r"(?<![\wçğıöşü])(incele|araştır|arastir|analiz\s+et|değerlendir|degerlendir|bak|oku|özetle|ozetle|tara|kontrol\s+et|yorumla|çıkar|cikar|"
    r"hazırla|hazirla|bul|yaz|bağlan|baglan|gözden\s+geçir|ne\s+diyor|açıkla|acikla)"
    r"(?:ın|in|un|ün|yın|yin|ar\s+m[ıi]s[ıi]n|er\s+m[ıi]s[ıi]n|ır\s+m[ıi]s[ıi]n|ir\s+m[ıi]s[ıi]n|abil[ıi]r\s+m[ıi]s[ıi]n|ebilir\s+misin|sana)?(?![\wçğıöşü])")


def _talimat_mi(p):
    p = (p or "").strip()
    return 0 < len(p) <= 400 and len(p.splitlines()) <= 4 and bool(_TALIMAT_FIIL.search(_kucuk(p)))


def _belge_mi(t, talimatli=True):
    t = (t or "").strip()
    if talimatli:
        return len(t) >= 60 and _kelime_say(t) >= 8
    return len(t) >= 300 and _kelime_say(t) >= 40


def talimat_ayir(mesaj):
    """Mesajı (talimat, yapıştırılan_belge) olarak ayırır. Talimat başta veya sonda olabilir ('bunu incele:' + metin / metin + 'bunu incele').
    Talimat bulunamazsa ve mesaj uzunsa tamamı belge sayılır. Komutlar (dilekçe, Yargıtay) YALNIZCA talimat kısmından okunur."""
    m = (mesaj or "").strip()
    if not m:
        return "", ""
    paras = [x.strip() for x in re.split(r"\n\s*\n", m) if x.strip()]
    satir = [x for x in m.splitlines() if x.strip()]
    adaylar = []
    mc = re.match(r"(.{2,200}?):[ \t]*\n?(.+)$", m, re.S)
    if mc and "\n" not in mc.group(1):
        adaylar.append((mc.group(1), mc.group(2)))
    if len(paras) > 1:
        adaylar += [(paras[0], "\n\n".join(paras[1:])), (paras[-1], "\n\n".join(paras[:-1]))]
    if len(satir) > 1:
        adaylar += [(satir[0], "\n".join(satir[1:])), (satir[-1], "\n".join(satir[:-1]))]
    for t, b in adaylar:
        if _talimat_mi(t) and _belge_mi(b):
            return t.strip().rstrip(":").strip(), b.strip()
    if _belge_mi(m, talimatli=False):
        return "", m
    return m, ""


def _ram_yuzde():
    """Sistem RAM kullanım yüzdesi (psutil yoksa None)."""
    try:
        import psutil
        return float(psutil.virtual_memory().percent)
    except Exception:
        return None


def _onbellek_yaz(cid, **kw):
    d = _CACHE.pop(cid, {})
    d.update(kw)
    _CACHE[cid] = d
    while len(_CACHE) > _CACHE_EN_COK:
        _CACHE.pop(next(iter(_CACHE)))


def _alt(t):
    return re.sub(r"(?m)^##\s+", "### ", t or "")


class Pipe:
    class Valves(BaseModel):
        LITELLM_URL: str = Field(default="http://127.0.0.1:4000/v1", description="LiteLLM adresi")
        LITELLM_KEY: str = Field(default="", description="Boşsa ortam değişkeni LITELLM_MASTER_KEY / OPENAI_API_KEY kullanılır")
        MODEL_UZUN: str = Field(default="uzun-belge", description="Uzun belge modeli (Gemini flash)")
        MODEL_ANA: str = Field(default="ana-model", description="Kısa girdiler için ana model (Groq)")
        UZUN_ESIK_KARAKTER: int = Field(default=14000, description="Girdi bu uzunluğu aşarsa önce uzun-belge denenir")
        MAHKEMELER: str = Field(default="yargitay,bam,danistay", description="Varsayılan arama kaynakları (aym eklenebilir)")
        YIL_BASLANGIC: int = Field(default=2018, description="İçtihatta bu yıldan sonrasını tercih et (0=hepsi)")
        SORGU_SAYISI: int = Field(default=4, description="En çok kaç arama sorgusu")
        KARAR_SAYISI: int = Field(default=3, description="Sorgu ve mahkeme başına karar sayısı")
        MAX_ADAY: int = Field(default=14, description="Uyum kontrolüne giden en çok aday karar")
        MAX_BELGE_KARAKTER: int = Field(default=0, description="Belge metni üst sınırı (0 = SINIRSIZ; Av. M. Ünver talimatı)")
        RAM_UYARI_YUZDE: int = Field(default=85, description="RAM kullanımı bu yüzdeyi aşarsa kullanıcıya uyarı verilir")
        RAM_DUR_YUZDE: int = Field(default=95, description="RAM bu yüzdeyi aşarsa kalan belgeler okunmaz (çökme önlenir), uyarı verilir; okunanlarla devam edilir")
        OCR_MODELLER: str = Field(default="", description="Taranmış sayfa/ses için Gemini modelleri (virgülle, sırayla). Boşsa: gemini-3.1-flash-lite, gemini-3.5-flash-lite, gemini-flash-lite-latest, gemini-3-flash-preview, gemini-flash-latest")

    def __init__(self):
        self.valves = self.Valves()
        self.name = ""

    # -------------------------------------------------------------- yardımcılar
    def _key(self):
        return (self.valves.LITELLM_KEY or os.environ.get("LITELLM_MASTER_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()

    def _modeller(self, girdi_uzunluk, uzun_once=False):
        v = self.valves
        if uzun_once:
            return [v.MODEL_UZUN, v.MODEL_ANA, "nemotron"]
        return [v.MODEL_UZUN, v.MODEL_ANA, "nemotron"] if girdi_uzunluk > v.UZUN_ESIK_KARAKTER else [v.MODEL_ANA, v.MODEL_UZUN, "nemotron"]

    async def _llm(self, sistem, kullanici, max_tokens=7000, ad="", effort="low", rapor=None):
        modeller = self._modeller(len(sistem) + len(kullanici), ad in ("Tarayıcı", "Denetçi", "Dilekçe"))
        t = _time.time()
        metin, m = await asyncio.to_thread(llm, sistem, kullanici, modeller, self.valves.LITELLM_URL, self._key(), max_tokens, 0.2, 420, None, effort)
        if rapor is not None:
            rapor.append(f"{ad}:{m} {int(_time.time() - t)}sn")
        return metin, m

    @staticmethod
    def _temiz(c):
        # Open WebUI belge bağlamını (RAG şablonu) mesaja eklemişse yalnızca asıl kullanıcı sorgusunu al
        c = c or ""
        m = re.search(r"<user_query>\s*(.*?)\s*</user_query>", c, re.S)
        if m:
            return m.group(1).strip()
        if "### Task:" in c and "</context>" in c:
            once = c.split("### Task:")[0].strip()
            sonra = c.rsplit("</context>", 1)[1].strip()
            return (sonra or once)
        return re.sub(r"(?s)<context>.*?</context>", "", c).strip()

    @staticmethod
    def _son_mesaj(body):
        for m in reversed(body.get("messages", [])):
            if m.get("role") == "user":
                c = m.get("content")
                if isinstance(c, list):
                    c = " ".join(p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text")
                return Pipe._temiz((c or "").strip())
        return ""

    def _litellm(self):
        return (self.valves.LITELLM_URL, self._key()) if self._key() else None

    async def _oku(self, raw, ad, emit):
        """Dosyayı (taranmış PDF/görsel/ses dahil) metne çevirir; uzun işlerde ilerleme durumunu bildirir. Dönüş (metin, bilgi)."""
        ilerle = [0]
        v = self.valves
        if v.OCR_MODELLER.strip():
            gemini_modelleri_ayarla(tuple(x.strip() for x in v.OCR_MODELLER.split(",") if x.strip()))
        e = uzanti(ad)
        ocr_tur = e in GORSEL_UZ or e in SES_UZ or e == "pdf"
        gorev = asyncio.create_task(asyncio.to_thread(dosya_oku, raw, ad, lambda n: ilerle.__setitem__(0, n), None, self._litellm()))
        son = None
        while not gorev.done():
            await asyncio.wait({gorev}, timeout=6)
            if not gorev.done() and ocr_tur and ilerle[0] != son:
                son = ilerle[0]
                await emit(f"📖 {ad}: taranmış sayfa/ses okunuyor (Gemini/Groq)… {ilerle[0]} bölüm tamamlandı")
        return gorev.result()

    @staticmethod
    async def _ham(fid):
        """Open WebUI'nin sakladığı özgün dosyayı (bayt) okur; yoksa None."""
        try:
            from open_webui.models.files import Files
            fm = Files.get_file_by_id(fid)
            if asyncio.iscoroutine(fm):
                fm = await fm
            path = getattr(fm, "path", None)
            if path:
                try:
                    from open_webui.storage.provider import Storage
                    path = Storage.get_file(path)
                except Exception:
                    pass
                with open(path, "rb") as fh:
                    return fh.read()
        except Exception:
            return None
        return None

    async def _dosyalar(self, files, emit, body=None):
        """Bir veya birden çok belgeyi SIRAYLA okur (sayı/boyut sınırı yok). Her belgeden sonra bellek boşaltılır;
        RAM RAM_UYARI_YUZDE'yi aşarsa uyarı, RAM_DUR_YUZDE'yi aşarsa kalan belgeler okunmadan uyarı verilir (çökme yerine)."""
        v = self.valves
        parcalar, adlar, notlar, hamlar = [], [], [], []
        isler = []  # [ad, kaynak, data_icerik, ext, medya]; kaynak: ("fid", id) | ("b64", str) | None — bayt ancak sırası gelince okunur
        for it in files or []:
            f = it.get("file") or it
            fid = f.get("id") or it.get("id")
            ad = f.get("filename") or (f.get("meta") or {}).get("name") or it.get("name") or "belge"
            data_icerik = ((f.get("data") or {}).get("content") or "").strip()
            ext = uzanti(ad)
            medya = ext in BELGE_UZ or ext in GORSEL_UZ or ext in SES_UZ  # metin biçimleri de kendi okuyucumuzla (kodlama dayanıklı)
            kaynak = ("fid", fid) if fid and (medya or not data_icerik) else None
            isler.append([ad, kaynak, data_icerik, ext, medya])
        # sohbet mesajına doğrudan eklenmiş görseller (data:image/...;base64,...) — yalnızca SON kullanıcı mesajı
        if body:
            for m in reversed(body.get("messages", [])):
                if m.get("role") != "user":
                    continue
                if isinstance(m.get("content"), list):
                    for k, p in enumerate(m["content"]):
                        if isinstance(p, dict) and p.get("type") == "image_url":
                            u = (p.get("image_url") or {}).get("url", "") if isinstance(p.get("image_url"), dict) else str(p.get("image_url"))
                            mf = re.search(r"/files/([0-9a-fA-F-]{36})", u) if not u.startswith("data:") else None
                            if mf:
                                isler.append([f"görsel-{k + 1}.jpg", ("fid", mf.group(1)), "", "jpg", True])
                                continue
                            mt = re.match(r"data:image/([a-zA-Z0-9.+-]+);base64,(.*)", u, re.S)
                            if mt:
                                isler.append([f"görsel-{k + 1}.{'jpg' if mt.group(1) == 'jpeg' else mt.group(1)}", ("b64", mt.group(2)), "", mt.group(1), True])
                break
        toplam, ram_uyarildi = len(isler), False
        for sira, (ad, kaynak, data_icerik, ext, medya) in enumerate(isler, 1):
            ram = _ram_yuzde()
            if ram is not None and ram >= v.RAM_DUR_YUZDE:
                kalan = [x[0] for x in isler[sira - 1:]]
                notlar.append(f"⚠️ **Bellek (RAM) %{ram:.0f} dolu** — çökmeyi önlemek için kalan {len(kalan)} belge OKUNMADI: {', '.join(kalan)}. "
                              f"Okunan {len(adlar)} belgeyle devam ediliyor. Diğer programları kapatıp kalan belgeleri ayrı bir mesajla yükleyin.")
                await emit(f"⚠️ Bellek %{ram:.0f} dolu: kalan {len(kalan)} belge okunmadı")
                break
            if toplam > 1:
                await emit(f"📄 Belge {sira}/{toplam} okunuyor: {ad}")
            raw = None
            try:
                if kaynak and kaynak[0] == "fid":
                    raw = await self._ham(kaynak[1])
                elif kaynak and kaynak[0] == "b64":
                    raw = base64.b64decode(kaynak[1])
            except Exception:
                raw = None
            txt, bilgi = "", None
            if raw is not None and (medya or not data_icerik):
                try:
                    txt, bilgi = await self._oku(raw, ad, emit)
                except Exception as e:
                    txt = ""
                    notlar.append(f"⚠️ **{ad}** okunamadı: {str(e)[:300]}")
            raw = None  # belge baytlarını bırak
            isler[sira - 1][1] = None
            if not txt and ext not in GORSEL_UZ and ext not in SES_UZ:
                txt = data_icerik
            if txt and bilgi and bilgi.get("tur") != "metin" and _kelime_say(re.sub(r"\[⚠[^\]]*\]", " ", txt)) < 5:
                notlar.append(ocr_ozet(ad, bilgi) + " Bu dosyadan okunabilir metin çıkmadı; " + "; ".join(str(x)[:160] for x in (bilgi.get("notlar") or [])[:1]))
                txt = ""
            if txt:
                parcalar.append(f"### DOSYA: {ad}\n{txt}")
                adlar.append(ad)
                if bilgi:
                    n = ocr_ozet(ad, bilgi)
                    if n:
                        notlar.append(n)
                        hamlar.append((ad, txt))
                    for x in bilgi.get("notlar") or []:
                        notlar.append(f"ℹ️ {ad}: {str(x)[:200]}")
            gc.collect()  # her belgeden sonra belleği boşalt
            ram = _ram_yuzde()
            if ram is not None and ram >= v.RAM_UYARI_YUZDE and not ram_uyarildi:
                ram_uyarildi = True
                notlar.append(f"⚠️ **Bellek (RAM) kullanımı yüksek: %{ram:.0f}** ({sira}/{toplam}. belgeden sonra). İşlem sürüyor; "
                              f"yavaşlama olursa diğer programları kapatın veya belgeleri daha küçük gruplar hâlinde yükleyin.")
                await emit(f"⚠️ Bellek kullanımı yüksek: %{ram:.0f}")
        return "\n\n".join(parcalar), adlar, notlar, hamlar

    @staticmethod
    def _onceki_arastirma(body):
        """Aynı sohbette daha önce üretilmiş Hukuk Ekibi araştırma çıktısını (asistan mesajı) bulur; yoksa ''."""
        for m in reversed((body or {}).get("messages", [])[:-1]):
            if m.get("role") != "assistant":
                continue
            c = m.get("content")
            if isinstance(c, list):
                c = " ".join(p.get("text", "") for p in c if isinstance(p, dict))
            c = c or ""
            if "# ⚖️ Hukuk Ekibi" in c and "## 3. Patron" in c:
                c = re.sub(r"(?s)<details><summary>📖 Okunan ham metin.*?</details>", "", c)
                c = re.sub(r"(?s)<details><summary>📄 Ham tarama.*?</details>", "", c)
                return c.strip()
        return ""

    async def _dilekce(self, talimat, bugun, patron, denetli_temiz, kabul, mev_txt, kaynak_metin, sureler, kullanilan, emit,
                       ek_izinli=None, ek_izin_set=None):
        """6) Dilekçe Yazarı — YALNIZCA kullanıcının açık komutuyla çağrılır."""
        await emit("6/6 Dilekçe Yazarı: dilekçe taslağı yazılıyor (komutunuzla)…")
        izinli_satir = [f"- {kunye(r)}" for r in kabul if r.get("uyum") != "Doğrulanmadı"] + list(ek_izinli or [])
        izinli = "\n".join(izinli_satir) or "(KULLANILABİLİR İÇTİHAT YOK: dilekçede içtihat anma)"
        dilekce, m = await self._llm(DILEKCE, f"BUGÜNÜN TARİHİ: {bugun}\nAVUKAT TALİMATI (açık dilekçe komutu): {talimat}\n\nPATRON KARARI:\n{patron}\n\n"
                                     f"DOĞRULANMIŞ OLGULAR (denetlenmiş tarama):\n{denetli_temiz[:14000]}\n\nKULLANILABİLİR İÇTİHAT (yalnızca bunlar anılabilir; künyeyi aynen yaz):\n{izinli}\n\n"
                                     f"DOĞRULANMIŞ KANUN MADDELERİ:\n{mev_txt}", 9000, "Dilekçe", "medium", sureler)
        kullanilan.append(f"Dilekçe:{m}")
        izin_set = {(r["esas"], r["karar"]) for r in kabul if r.get("esas")} | set(ek_izin_set or ())
        yabanci = [f"{e} E., {k} K." for e, k in atif_esas_karar(dilekce) if (e, k) not in izin_set]
        yeni_tarih = sorted(tarihler(dilekce) - tarihler(kaynak_metin) - tarihler(bugun))
        uyari = ""
        if yabanci:
            uyari += f"\n> ⚠️ **Doğrulanamayan karar atıfı:** {'; '.join(yabanci)} — bu atıf(lar) araştırma kayıtlarında yok; dilekçeden ÇIKARIN veya elle doğrulayın.\n"
        if yeni_tarih:
            uyari += f"\n> ⚠️ Belgede/araştırmada geçmeyen tarih(ler): {', '.join(yeni_tarih)} — kontrol edin.\n"
        return f"## 4. Dilekçe taslağı\n\n{dilekce}\n{uyari}\n"

    # -------------------------------------------------------------- ana akış
    async def pipe(self, body: dict, __user__: dict = None, __files__: list = None, __event_emitter__=None,
                   __metadata__: dict = None, __chat_id__: str = None, __task__=None):
        v = self.valves
        if __task__:  # başlık/etiket/öneri gibi Open WebUI iç görevleri: zinciri çalıştırma, hızlı modele ilet
            try:
                msgs = body.get("messages") or []
                son = msgs[-1].get("content") if msgs else ""
                if isinstance(son, list):
                    son = " ".join(p.get("text", "") for p in son if isinstance(p, dict))
                txt, _ = await asyncio.to_thread(llm, "", str(son), ["hizli-model", v.MODEL_ANA, v.MODEL_UZUN], v.LITELLM_URL, self._key(), 600)
                yield txt
            except Exception:
                yield "Hukuk Ekibi"
            return
        t0 = _time.time()
        kullanilan = []
        sureler = []

        async def emit(msg, done=False):
            if __event_emitter__:
                try:
                    await __event_emitter__({"type": "status", "data": {"description": msg, "done": done}})
                except Exception:
                    pass

        if not self._key():
            yield "⚠️ LiteLLM anahtarı bulunamadı (LITELLM_MASTER_KEY). Fonksiyon ayarlarında LITELLM_KEY doldurun."
            return

        mesaj = self._son_mesaj(body)
        belge, adlar, ocr_notlar, ham_ocr = await self._dosyalar(__files__, emit, body)
        # yapıştırılan metin (dosyasız veya dosyaya ek olarak) belge sayılır; komutlar yalnızca talimat kısmından okunur
        talimat, yapistirilan = talimat_ayir(mesaj)
        if yapistirilan and belge and re.sub(r"\s+", " ", yapistirilan[:300]).strip() in re.sub(r"\s+", " ", belge):
            yapistirilan = ""  # Open WebUI dosya metnini mesaja zaten eklemiş: ikinci kez sayma
        if yapistirilan:
            belge = (belge + "\n\n" if belge else "") + f"### YAPIŞTIRILAN METİN\n{yapistirilan}"
            adlar = list(adlar) + ["(yapıştırılan metin)"]
        komut = dilekce_komutu(talimat)  # dilekçe YALNIZCA açık komutla
        yargitay_izin = yargitay_komutu(talimat)  # Yargıtay sitesi YALNIZCA bu mesajdaki açık "Yargıtay'a bağlan" komutuyla
        if yargitay_izin and not dilekce_komutu(talimat):
            komut = False
        cid = __chat_id__ or (__metadata__ or {}).get("chat_id") or "x"
        bugun = datetime.date.today().strftime("%d.%m.%Y")
        onceki = _CACHE.get(cid) or {}
        b_hash = hashlib.sha256(belge.encode("utf-8", "ignore")).hexdigest() if belge else ""

        # ---- Komut akışı: aynı sohbette araştırma hazırsa zinciri TEKRAR çalıştırmadan yalnızca dilekçeyi yaz
        if komut and not yargitay_izin and (not belge or b_hash == onceki.get("hash")):
            ar = onceki.get("arastirma")
            onceki_metin = "" if ar else self._onceki_arastirma(body)
            if ar or onceki_metin:
                t0 = _time.time()
                yield f"# ⚖️ Hukuk Ekibi — Dilekçe (komutunuzla)\n**Talimat:** {talimat[:300]}  \n_Aynı sohbetteki araştırma ve belgeler kullanıldı: {onceki.get('ad') or 'önceki araştırma çıktısı'}_\n\n"
                try:
                    if ar:
                        yield await self._dilekce(talimat, bugun, ar["patron"], ar["denetli_temiz"], ar["kabul"], ar["mev_txt"],
                                                  ar["kaynak_metin"], sureler, kullanilan, emit)
                    else:
                        izin = atif_esas_karar(onceki_metin)
                        ek = [f"- {x.strip()}" for x in re.findall(r"\*\*K\d+\s*·\s*(.+?)\*\*", onceki_metin)]
                        yield await self._dilekce(talimat, bugun, onceki_metin[:12000], (onceki.get("belge") or onceki_metin)[:14000], [], "(önceki araştırma çıktısındaki mevzuat)",
                                                  onceki_metin + "\n" + (onceki.get("belge") or ""), sureler, kullanilan, emit, ek, izin)
                except HukukHata as e:
                    yield f"\n\n❌ **Dilekçe yazılamadı:** {e}\n\nBiraz sonra tekrar deneyin (ücretsiz model kotası dolmuş olabilir)."
                    await emit("Hata", True)
                    return
                except Exception as e:
                    yield f"\n\n❌ **Beklenmeyen hata:** {type(e).__name__}: {str(e)[:200]}"
                    await emit("Hata", True)
                    return
                yield (f"---\n_Süre: {int(_time.time() - t0)} sn · Aşamalar: {'; '.join(sureler)} · Bu çıktı avukat kontrolü olmadan kullanılmamalıdır._")
                await emit("Dilekçe tamamlandı", True)
                return

        if belge:
            _onbellek_yaz(cid, belge=belge, ad=", ".join(adlar), hash=b_hash, arastirma=None)
        elif onceki.get("belge"):
            belge, adlar = onceki["belge"], [onceki["ad"]]
            yield f"_Önceki yüklenen belge kullanılıyor: {adlar[0]}_\n\n"
        if not belge:  # "bunu incele" ayrı mesajda: aynı sohbette daha önce yapıştırılmış metni kullan
            for mm in reversed((body or {}).get("messages", [])[:-1]):
                if mm.get("role") != "user":
                    continue
                c = mm.get("content")
                if isinstance(c, list):
                    c = " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
                c = self._temiz(c or "")
                _, yb = talimat_ayir(c)
                if not yb and _talimat_mi(talimat) and _belge_mi(c) and not _talimat_mi(c):
                    yb = c.strip()  # "bunu incele" bir önceki mesajdaki metni gösteriyor
                if yb:
                    belge, adlar = f"### YAPIŞTIRILAN METİN\n{yb}", ["(önceki mesajda yapıştırılan metin)"]
                    _onbellek_yaz(cid, belge=belge, ad=adlar[0], hash=hashlib.sha256(belge.encode("utf-8", "ignore")).hexdigest(), arastirma=None)
                    yield "_Önceki mesajınızda yapıştırdığınız metin kullanılıyor._\n\n"
                    break
        if not belge and ocr_notlar:
            yield "📎 **Belge okunamadı.**\n\n" + "\n\n".join(ocr_notlar)
            return
        if not belge:
            yield ("📎 **Belge bulunamadı.** Mesaja bir belge (PDF — taranmış olabilir, DOCX/DOC, ODT, RTF, UDF, TXT/MD/CSV/JSON, HTML, EML e-posta, JPG/PNG fotoğraf, ses kaydı .opus/.ogg/.mp3/.m4a/.wav) ekleyin "
                   "veya belge metnini doğrudan yapıştırın (kısa bir talimatla birlikte, ör. *\"bunu incele:\"* + metin). Talimat örnekleri: "
                   "*\"araştır\"*, *\"istinaf süresini ve gerekçeleri çıkar\"*; dilekçe için ayrıca *\"dilekçeyi yaz\"*.")
            return
        kisaltildi = v.MAX_BELGE_KARAKTER > 0 and len(belge) > v.MAX_BELGE_KARAKTER  # 0 = sınırsız (varsayılan)
        if kisaltildi:
            belge = belge[: v.MAX_BELGE_KARAKTER]
        if len(belge) > 1_500_000:
            ocr_notlar = list(ocr_notlar) + [f"⚠️ Belge(ler) çok uzun ({len(belge):,} karakter). Sınır konmadı; ancak ücretsiz modelin bağlam penceresi yetmezse zincir durabilir — o durumda belgeleri gruplar hâlinde yükleyin."]
        talimat = talimat or "Belgeyi incele: tara, ilgili içtihadı araştır ve yapılacakları belirt."
        dilekce_yaz = komut  # araştırma modunda dilekçe YAZILMAZ

        if ocr_notlar or ham_ocr:
            yield "\n".join(f"> {n}" for n in ocr_notlar) + "\n\n"
            for ad_, t_ in ham_ocr:
                yield f"<details><summary>📖 Okunan ham metin — {ad_} (OCR/ses; kontrol edin)</summary>\n\n{_alt(t_[:40000])}\n</details>\n\n"
        if ham_ocr and re.search(r"(?i)(sadece|yaln[ıi]zca)\s+(yaz[ıi]ya\s+d[öo]k|d[öo]k[üu]m|transkript|ocr|oku\b)", talimat):
            yield "_Yalnızca okuma/döküm istendi; zincir çalıştırılmadı. Devam için talimat yazın (ör. «tara ve dilekçe hazırla»)._"
            return
        yield f"# ⚖️ Hukuk Ekibi\n**Belge:** {', '.join(adlar)} ({len(belge):,} karakter){' — kısaltıldı' if kisaltildi else ''}  \n**Talimat:** {talimat[:300]}\n\n".replace(",", ".")

        belge_blok = f"<belge>\n{belge}\n</belge>"
        try:
            # ---------------- 2) Belge Tarayıcı
            await emit("2/6 Belge Tarayıcı: belge derinlemesine taranıyor…")
            tarama, m = await self._llm(TARAYICI, f"AVUKAT TALİMATI: {talimat}\nBUGÜNÜN TARİHİ: {bugun}\n\n{belge_blok}", 8000, "Tarayıcı", "medium", sureler)
            kullanilan.append(f"Tarayıcı:{m}")

            # ---------------- 3) Tarama Denetçisi (otomatik doğrulama + LLM denetimi)
            await emit("3/6 Tarama Denetçisi: tarama belge metniyle karşılaştırılıyor…")
            top, kayip = alintilari_dogrula(tarama, belge)
            kayip_tarih = tarih_dogrula(re.sub(r"```json.*?```", "", tarama, flags=re.S), belge)
            oto = (f"OTOMATİK DOĞRULAMA RAPORU:\n- «alıntı» sayısı: {top}; belgede bulunamayanlar: {len(kayip)}"
                   + (" (belge OCR/ses kaynaklı: küçük okuma hatalarına karşı yaklaşık eşleşme kabul edildi; rakam/tarih farkları yine de yakalanır)" if ham_ocr else " (birebir aranır)") + "\n" +
                   "".join(f"  * «{q[:160]}»\n" for q in kayip[:15]) +
                   f"- Taramada geçip belgede bulunmayan tarihler (hesaplanmış son günler olabilir): {', '.join(kayip_tarih) or 'yok'}\n")
            denetim, m = await self._llm(DENETCI, f"BUGÜNÜN TARİHİ: {bugun}\n\n{oto}\n<tarama>\n{tarama}\n</tarama>\n\n{belge_blok}", 9000, "Denetçi", "medium", sureler)
            kullanilan.append(f"Denetçi:{m}")
            bulgu = re.split(r"(?m)^##\s*Denetlenmiş tarama", denetim)[0].strip()
            denetli = denetim.split("## Denetlenmiş tarama", 1)[1] if "## Denetlenmiş tarama" in denetim else tarama
            plan = json_blok(denetim) or json_blok(tarama)
            denetli_temiz = re.sub(r"```json.*?```", "", denetli, flags=re.S).replace("## J. ARAMA PLANI", "").strip()
            yield (f"## 1. Denetimli tarama özeti\n\n{_alt(denetli_temiz)}\n\n"
                   f"<details><summary>🧐 Denetçi bulguları ve otomatik doğrulama</summary>\n\n{_alt(bulgu)}\n\n```\n{oto}```\n</details>\n\n"
                   f"<details><summary>📄 Ham tarama (denetim öncesi)</summary>\n\n{_alt(re.sub(r'```json.*?```', '', tarama, flags=re.S))}\n</details>\n\n")

            # ---------------- 1) İçtihat Araştırmacısı (gerçek veri tabanı sorguları)
            await emit("1/6 İçtihat Araştırmacısı: Yargıtay/BAM/Danıştay'da gerçek karar aranıyor…")
            sorgular = [s for s in (plan.get("sorgular") or []) if isinstance(s, dict) and s.get("sorgu")][: v.SORGU_SAYISI]
            if not sorgular:
                q, m = await self._llm("Verilen olgu özetinden içtihat aramak için 3 adet 2-4 kelimelik Türkçe anahtar kelime öbeği üret. Yalnızca satır satır yaz.",
                                       denetli_temiz[:6000], 300)
                sorgular = [{"sorgu": x.strip("-• ").strip(), "mahkeme": v.MAHKEMELER.split(",")} for x in q.splitlines() if x.strip()][:3]
            aday, hatalar, denenen = [], [], []
            gorulen = set()
            for s in sorgular:
                mk = s.get("mahkeme") or v.MAHKEMELER.split(",")
                mk = [mk] if isinstance(mk, str) else mk
                mk = [x.strip().lower() for x in mk if x.strip().lower() in ("yargitay", "bam", "danistay", "aym", "ilkderece")] or v.MAHKEMELER.split(",")
                denenen.append(f"{s['sorgu']} [{', '.join(mk)}]")
                sonuc, hata = await asyncio.to_thread(tum_ara, s["sorgu"], tuple(mk), v.YIL_BASLANGIC, v.KARAR_SAYISI)
                hatalar += hata
                for r in sonuc:
                    key = (r["daire"], r["esas"], r["karar"], r["tarih"])
                    if key in gorulen:
                        continue
                    gorulen.add(key)
                    r["sorgu"] = s["sorgu"]
                    aday.append(r)
            # Yargıtay Karar Arama sitesi — YALNIZCA kullanıcının açık "Yargıtay'a bağlan" komutuyla (az sorgu; 429'da durur)
            yargitay_bilgi = ""
            if yargitay_izin:
                await emit("1/6 İçtihat Araştırmacısı: Yargıtay Karar Arama sitesinde aranıyor (onayınızla)…")
                ybul = 0
                for s in sorgular[:2]:
                    try:
                        ysonuc = await asyncio.to_thread(yargitay_ara, s["sorgu"], v.KARAR_SAYISI)
                    except YargitayHizSiniri as e:
                        hatalar.append(f"Yargıtay sitesi: {e}")
                        break
                    except HukukHata as e:
                        hatalar.append(f"Yargıtay sitesi: {e}")
                        break
                    denenen.append(f"{s['sorgu']} [Yargıtay sitesi]")
                    for r in ysonuc:
                        key = (r["daire"], r["esas"], r["karar"], r["tarih"])
                        if key in gorulen:
                            continue
                        gorulen.add(key)
                        r["sorgu"] = s["sorgu"]
                        aday.insert(0, r)
                        ybul += 1
                yargitay_bilgi = f"_Yargıtay Karar Arama sitesine onayınızla bağlanıldı: {ybul} yeni aday._\n\n"
            aday = aday[: v.MAX_ADAY + (v.KARAR_SAYISI * 2 if yargitay_izin else 0)]
            # mevzuat (doğrulanmış madde metinleri)
            mevzuat = []
            for mv in (plan.get("mevzuat") or [])[:6]:
                try:
                    mevzuat.append(await asyncio.to_thread(mevzuat_madde, mv.get("kanun"), mv.get("madde")))
                except Exception:
                    hatalar.append(f"mevzuat: {mv.get('kanun')} m.{mv.get('madde')} alınamadı")
            mev_txt = "\n\n".join(f"{x['kanun']} m.{x['madde']}: {x['metin'][:1200]}" for x in mevzuat) or "(doğrulanmış madde metni alınamadı)"

            # ---------------- 4) Uyum Kontrolcüsü
            await emit("4/6 Uyum Kontrolcüsü: kararlar belgenin olgularıyla eşleştiriliyor…")
            kabul, uyum_genel = [], ""
            if aday:
                liste = "\n\n".join(f"[K{i+1}] {kunye(r)}\nSorgu: {r['sorgu']}\nAlıntı: «{r['alinti'][:600]}»\nSonuç bölümü: {r['sonuc'][:280]}" for i, r in enumerate(aday))
                uy, m = await self._llm(UYUM, f"BELGENİN DENETLENMİŞ OLGU ÖZETİ:\n{denetli_temiz[:14000]}\n\nİÇTİHAT ADAYLARI (gerçek kayıtlar):\n{liste}", 6000, "Uyum", "low", sureler)
                kullanilan.append(f"Uyum:{m}")
                js = json_blok(uy) or {}
                if not js:
                    mm = re.search(r"\{.*\}", uy, re.S)
                    try:
                        js = json.loads(mm.group(0)) if mm else {}
                    except Exception:
                        js = {}
                uyum_genel = js.get("genel", "")
                for k in js.get("kararlar", []):
                    try:
                        idx = int(str(k.get("no")).strip("K[]")) - 1
                    except Exception:
                        continue
                    if 0 <= idx < len(aday) and k.get("uyum") in ("Uyumlu", "Kısmen", "Çelişkili"):
                        r = dict(aday[idx]); r.update({"kno": idx + 1, "uyum": k["uyum"], "yon": k.get("yon", ""), "gerekce": k.get("gerekce", ""), "kullanim": k.get("kullanim", "")})
                        kabul.append(r)
                if not js:
                    uyum_genel = "⚠️ Uyum değerlendirmesi ayrıştırılamadı; aşağıdaki kararlar ELENMEMİŞ adaylardır, kendiniz değerlendirin."
                    kabul = [dict(r, kno=j + 1, uyum="Doğrulanmadı", yon="", gerekce="", kullanim="") for j, r in enumerate(aday[:8])]

            satirlar = []
            for i, r in enumerate(kabul, 1):
                kn = r.get("kno") or i
                bayrak = {"Uyumlu": "✅", "Kısmen": "🟡", "Çelişkili": "⚠️ ÇELİŞKİLİ", "Doğrulanmadı": "❔"}.get(r["uyum"], "")
                satirlar.append(f"**K{kn} · {kunye(r)}** {bayrak}  \n🔗 {r['link']}  \n"
                                f"> «{r['alinti'][:420]}{' …' if len(r['alinti']) > 420 else ''}»  \n"
                                + (f"*Yön:* {r['yon']} · " if r.get("yon") else "") + (f"*Gerekçe:* {r['gerekce']}  \n" if r.get("gerekce") else "")
                                + (f"*Dilekçede kullanım:* {r['kullanim']}" if r.get("kullanim") else ""))
            bolum2 = "## 2. İlgili içtihatlar\n\n"
            if kabul:
                bolum2 += "\n\n".join(satirlar) + "\n"
            else:
                bolum2 += "Belgeyle uyumlu karar bulunamadı. Denenen sorgular:\n" + "\n".join(f"- {d}" for d in denenen) + "\n"
            if uyum_genel:
                bolum2 += f"\n**Genel değerlendirme:** {uyum_genel}\n"
            if hatalar:
                bolum2 += "\n_Kaynak uyarıları: " + "; ".join(hatalar[:5]) + "_\n"
            bolum2 += (f"\n<details><summary>📚 Doğrulanmış mevzuat metinleri ({len(mevzuat)})</summary>\n\n" +
                       "\n\n".join(f"**{x['kanun']} m.{x['madde']}** — {x['link']}\n\n{x['metin'][:900]}" for x in mevzuat) + "\n</details>\n\n"
                       f"<details><summary>🔎 Elenen/değerlendirilen tüm adaylar ({len(aday)})</summary>\n\n" +
                       "\n".join(f"- K{j + 1} {kunye(r)} — {r['link']}" for j, r in enumerate(aday)) + "\n</details>\n\n")
            if yargitay_izin:
                bolum2 = yargitay_bilgi + bolum2
            yield bolum2

            # ---------------- 5) Patron
            await emit("5/6 Patron: nihai karar ve yapılacak işlemler hazırlanıyor…")
            kul_liste = "\n".join(f"- K{r.get('kno', '')} {kunye(r)} [{r['uyum']}, {r.get('yon', '')}] — {r.get('kullanim', '')}" for r in kabul) or "(uyumlu içtihat bulunamadı)"
            patron, m = await self._llm(PATRON, f"BUGÜNÜN TARİHİ: {bugun}\nAVUKAT TALİMATI: {talimat}\n\nDENETLENMİŞ TARAMA:\n{denetli_temiz[:14000]}\n\n"
                                        f"DENETÇİ BULGULARI:\n{bulgu[:3000]}\n\nUYUMLU İÇTİHATLAR:\n{kul_liste}\n{uyum_genel}\n\nDOĞRULANMIŞ MEVZUAT:\n{mev_txt}", 6000, "Patron", "medium", sureler)
            kullanilan.append(f"Patron:{m}")
            yield f"## 3. Patron kararı ve yapılacak işlemler\n\n{_alt(patron)}\n\n"

            # araştırmayı sohbet önbelleğine kaydet: sonraki "dilekçeyi yaz" komutu zinciri tekrar çalıştırmadan kullanır
            _onbellek_yaz(cid, belge=belge, ad=", ".join(adlar), hash=b_hash or hashlib.sha256(belge.encode("utf-8", "ignore")).hexdigest(),
                          arastirma={"patron": patron, "denetli_temiz": denetli_temiz, "kabul": kabul, "mev_txt": mev_txt,
                                     "kaynak_metin": "\n".join([belge, denetim, patron, mev_txt, " ".join(kunye(r) for r in aday)])})

            # ---------------- 6) Dilekçe Yazarı — YALNIZCA açık komutla
            if not yargitay_izin:
                yield f"> 🔎 {YARGITAY_NOTU}\n\n"
            if not dilekce_yaz:
                yield f"> 📝 **Dilekçe yazılmadı** (araştırma modu). {DILEKCE_NOTU}\n\n"
            else:
                yield await self._dilekce(talimat, bugun, patron, denetli_temiz, kabul, mev_txt,
                                          "\n".join([belge, patron, bugun, " ".join(kunye(r) for r in aday), mev_txt]), sureler, kullanilan, emit)
        except HukukHata as e:
            yield f"\n\n❌ **Zincir durdu:** {e}\n\nYukarıdaki tamamlanan bölümler geçerlidir. Biraz sonra tekrar deneyin (ücretsiz model kotası dolmuş olabilir)."
            await emit("Hata", True)
            return
        except Exception as e:
            yield f"\n\n❌ **Beklenmeyen hata:** {type(e).__name__}: {str(e)[:200]}"
            await emit("Hata", True)
            return
        yield (f"---\n_Süre: {int(_time.time() - t0)} sn · Aşamalar: {'; '.join(sureler)} · Kaynaklar: UYAP Emsal/bedesten, AYM Karar Bilgi Bankası, mevzuat.gov.tr · "
               f"Bu çıktı avukat kontrolü olmadan kullanılmamalıdır._")
        await emit("Hukuk Ekibi tamamlandı", True)
