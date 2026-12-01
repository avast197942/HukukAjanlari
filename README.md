> [!WARNING]
> **Bu depo hukuk yapay zekâlarıdır.** Üretilen çıktılar (belge taraması, içtihat araştırması, süre hesabı, değerlendirme, dilekçe taslağı) **hukuki bilgi veya tavsiye değildir**; yalnızca yardımcı taslaktır ve **avukat tarafından doğrulanmadan kullanılamaz.** Nihai sorumluluk avukattadır.

# Hukuk Ajanları — ücretsiz 6 ajanlı Türk hukuku zinciri (Open WebUI)

> ⚠️ **Hukuki tavsiye değildir.** Bu yazılımın ürettiği tüm çıktılar (tarama, içtihat, süre hesabı, değerlendirme, dilekçe taslağı) yardımcı taslaktır; **avukat tarafından doğrulanmadan kullanılamaz.** Nihai sorumluluk avukattadır.

Av. Mehmet Ünver'in ofis bilgisayarında **Open WebUI + LiteLLM** üzerinde çalışan, tamamen **ücretsiz modellerle** (Gemini flash, Groq, OpenRouter — LiteLLM yedekli) işleyen hukuk ajanları zinciri.
İçtihat ve mevzuat resmî/ücretsiz kaynaklardan (UYAP Emsal/bedesten, AYM Karar Bilgi Bankası, mevzuat.gov.tr) **gerçek** olarak çekilir; model karar künyesi **uydurmaz**.

## Çalışma kuralı (v3.0 — 01.12.2026)
1. **Araştırma serbest:** Bir veya birden çok belge/resim/ses yükleyip *"araştır"* (veya *"incele"*, kısa bir talimat) yazdığınızda zincir yalnızca şunları üretir: denetimli tarama özeti → ilgili içtihatlar (Yargıtay/Danıştay/AYM/BAM; künye + resmî link + alıntı) → uyum kontrolü → Patron'un değerlendirmesi ve yapılacak işlemler. **Dilekçe yazılmaz**; çıktının sonunda *Dilekçe için "dilekçeyi yaz" komutunu verin.* notu çıkar.
2. **Dilekçe yalnızca komutla:** Aynı sohbette *"dilekçeyi yaz"*, *"dilekçe yaz"*, *"dilekçe hazırla"*, *"cevap dilekçesi yaz"* gibi açık bir komut verdiğinizde Dilekçe Yazarı çalışır; zincir baştan tekrar çalıştırılmaz, **aynı sohbetteki araştırma çıktıları ve belgeler** kullanılır (Open WebUI yeniden başlatıldıysa önceki asistan mesajındaki araştırma metni kullanılır). Olumsuz ifadeler (*"dilekçe yazma"*, *"dilekçe gerekmiyor"*) komut sayılmaz. İlk mesajda belgeyle birlikte açık komut verilirse önce araştırma, ardından dilekçe yapılır.
3. **Kendi başına adım yok:** Tek tek seçilebilen ajanlar (1–6) ve eski hukuk ajanları dahil hepsinin sistem talimatında *"Kullanıcı açıkça istemedikçe dilekçe veya başka metin yazma; kendi başına adım atma"* kuralı vardır.
4. **Belge sınırı yok:** Aynı anda bir veya birden çok belge (PDF — taranmış dahil, DOCX, UDF, TXT, JPG/PNG, ses kaydı) kabul edilir; belge sayısı, karakter (eski 350.000) ve taranmış sayfa (eski 150) sınırları kaldırıldı. Belgeler **tek tek sırayla** okunur ve her belgeden sonra bellek boşaltılır.
5. **Yargıtay sitesine yalnız kullanıcı onayıyla bağlanır:** Normal rutinde kararlar UYAP Emsal (bedesten) ve AYM'den aranır. `karararama.yargitay.gov.tr` sitesine yalnızca o mesajda açıkça *"Yargıtay'a bağlan"* (veya *"Yargıtay sitesine bağlan"*) dediğinizde bağlanılır; *"bağlanma"* komut sayılmaz. Komut yoksa çıktının sonunda *Yargıtay sitesinden de aramamı isterseniz "Yargıtay'a bağlan" deyin.* notu çıkar. Site yalnız Türkiye bağlantısından yanıt verir; az sorgu yapılır, 429 (çok fazla istek) gelirse arama durur ve uyarı verilir.
6. **Metin belgeleri ve yapıştırılan metin de işlenir (v3.2):** Belge metnini sohbete doğrudan yapıştırıp *"bunu incele"*, *"incele"*, *"araştır"*, *"analiz et"* gibi kısa bir talimat yazmanız yeterli (talimat başta veya sonda olabilir; talimatsız uzun metin de belge sayılır; metni bir mesajda yapıştırıp sonraki mesajda *"bunu incele"* demek de olur). Zincirin tamamı çalışır; "belge bulunamadı" denmez. Komutlar (dilekçe, Yargıtay) yalnızca talimat kısmından okunur — yapıştırılan belgenin içinde geçen "dilekçe hazırla" gibi ifadeler komut sayılmaz.
   **Desteklenen biçimler:** PDF (taranmış dahil) · DOCX · DOC (eski Word, yaklaşık okuma) · ODT · RTF · UDF (UYAP) · TXT, MD, CSV, TSV, JSON, XML, LOG · HTML · EML (e-posta; metin türündeki ekleriyle) · MSG (Outlook, yaklaşık okuma) · JPG/PNG/WEBP/HEIC fotoğraf · ses kayıtları. Metin dosyaları kodlamaya dayanıklı okunur: UTF-8 (BOM'lu/BOM'suz), UTF-16/32, Windows-1254 (Türkçe).
7. **Bellek uyarısı:** RAM kullanımı **%85**'i aşarsa kullanıcıya uyarı verilir (işlem sürer); **%95**'i aşarsa çökmemek için kalan belgeler okunmaz, hangi belgelerin okunmadığı yazılır ve okunanlarla devam edilir (Fonksiyon ayarları: `RAM_UYARI_YUZDE`, `RAM_DUR_YUZDE`). Çok uzun belgelerde ücretsiz modelin bağlam penceresi yetmezse zincir "durdu" der; o zaman belgeleri gruplar hâlinde yükleyin.

## Mevcut kuruluma güncelleme (v2.0 → v3.0)
PC'de, `hukuk` klasörü güncellendikten sonra:
```
cd C:\Users\ad\kaya\hukuk
C:\Users\ad\.local\bin\uv.exe run --python 3.11 --no-project kural_uygula.py --dry
C:\Users\ad\.local\bin\uv.exe run --python 3.11 --no-project kural_uygula.py
```
`kural_uygula.py` önce `webui.db`'nin tarihli yedeğini alır (`webui.db.yedek-kural-<zaman>`), yalnızca pipe kodunu ve ajanların sistem talimatlarını günceller (ad, etiket/grup, araç ayarları korunur), kurulu kod beklenen sürümden farklıysa **durur**. Geri dönüş: Open WebUI kapalıyken `kural_uygula.py --geri <yedek_db>`.
Komut kuralı testi (model çağırmaz, kota harcamaz): `python -m pytest tests/test_komut_akisi.py -q` (pydantic + pytest gerekir).

## Kurulum (PC, tek komut)
1. Bu klasörü (`hukuk`) `C:\Users\ad\kaya\hukuk` altına kopyalayın.
2. PowerShell:
```
cd C:\Users\ad\kaya\hukuk
C:\Users\ad\.local\bin\uv.exe run --python 3.11 --no-project install_hukuk.py --restart
```
   - `webui.db` önce `webui.db.yedek5` olarak yedeklenir; betik tekrar çalıştırılabilir (idempotent).
   - `--restart` Open WebUI'yi yeniden başlatır (30–60 sn). Elle: `Get-Process open-webui | Stop-Process -Force; Start-Process powershell -WindowStyle Hidden -ArgumentList '-ExecutionPolicy Bypass -File C:\Users\ad\kaya\start-kaya.ps1'`
   - Kaldırmak için: `... install_hukuk.py --remove`
3. Ön koşul: LiteLLM açık (127.0.0.1:4000), `LITELLM_MASTER_KEY` ortam değişkeni (zaten start-kaya.ps1 ile veriliyor).

## Kullanım
**Hepsi bir arada:** model listesinden **⚖️ Hukuk Ekibi (6 ajan zinciri)** seçin → bir veya birden çok belgeyi (PDF — **taranmış/resim PDF dahil**, DOCX, **UYAP UDF**, TXT, JPG/PNG fotoğraf, **ses kaydı**) 📎 ile ekleyin → kısa talimat yazın, ör. *"araştır"*, *"istinaf süresini ve gerekçeleri çıkar"*. Dilekçe için ardından *"dilekçeyi yaz"*. Metni doğrudan yapıştırmak da olur.
Zincir sırayla çalışır ve her aşamayı durum çubuğunda gösterir (2 Tarayıcı → 3 Denetçi → 1 İçtihat → 4 Uyum → 5 Patron; 6 Dilekçe yalnızca komutla; toplam ≈ 3–10 dk; ücretsiz modellerin o anki yoğunluğuna bağlı — sayfayı kapatmayın):
1. **Denetimli tarama özeti** (taraflar, kronoloji, talepler, süreler, deliller, zayıf noktalar; denetçi bulguları ve ham tarama açılır kutuda)
2. **İlgili içtihatlar** (künye + resmî link + karar metninden alıntı + uyum/çelişki notu; doğrulanmış mevzuat maddeleri açılır kutuda)
3. **Patron kararı ve yapılacak işlemler** (süreler, riskler, eksikler)
4. **Dilekçe taslağı** — YALNIZCA *"dilekçeyi yaz"* komutuyla (yalnızca doğrulanmış olgu/karar/madde; eksikler `[.....]`; doğrulanamayan atıf varsa ⚠️ uyarı).
Aynı sohbette belge yeniden eklenmezse son belge(ler) kullanılır.

**Tek tek ajanlar** (model listesinde): 🔎 1 İçtihat Araştırmacısı · 📄 2 Belge Tarayıcı · 🧐 3 Tarama Denetçisi · 🔗 4 Uyum Kontrolcüsü · 👔 5 Patron · ✍️ 6 Hukuk Dilekçe Yazarı.
1, 4, 5, 6 "İçtihat ve Mevzuat Aracı"nı kullanır (Yargıtay/Danıştay/BAM/ilk derece: UYAP emsal; AYM bireysel başvuru/norm; kanun maddesi; yedek web).
Eski ajanlar (Hukuk Asistanı, Dilekçe Yazarı, Karar Özetleyici…) olduğu gibi kalır.

## Ayarlar
Yönetici Paneli → Fonksiyonlar → Hukuk Ekibi → ⚙️: `MAHKEMELER` (yargitay,bam,danistay; `aym` ekleyebilirsiniz), `YIL_BASLANGIC` (2018), `SORGU_SAYISI`, `KARAR_SAYISI`, model adları.

## Sınırlar / dikkat
- Ücretsiz model kotaları (Groq dakikalık, Gemini günlük) dolarsa LiteLLM yedeğe düşer; hepsi dolarsa zincir "durdu" der, o ana kadarki bölümler geçerlidir – birkaç dakika sonra tekrar deneyin.
- İçtihat arama kelime eşleşmesidir (anlam araması değil); alıntı kararın o kısmının otomatik seçilmiş hâlidir – **karar metnini linkten okuyup doğrulayın**.
- Süre hesapları yardımcıdır: adli tatil/resmî tatil/tebliğ ayrıntıları için kesin hesap avukata aittir.
- Belge metni kısaltılmaz (sınır yok; `MAX_BELGE_KARAKTER` = 0). Taranmış sayfa/ses okuması için aşağıdaki bölüme bakın (OCR ve ses dökümü hata yapabilir; kritik değerleri asıl belgeden/kayıttan doğrulayın).
- AYM'de yalnız Bireysel Başvuru ve Norm Denetimi aranır; kaynak siteler geçici kapalıysa o kaynak "uyarı" olarak yazılır, zincir sürer.
- Hiçbir veri Grok'a gitmez; belge yalnızca PC'deki LiteLLM üzerinden Gemini/Groq/OpenRouter API'lerine (ücretsiz katman) gönderilir. Çok gizli dosyalarda bunu göz önünde bulundurun.

## Taranmış PDF, fotoğraf ve ses kaydı (ücretsiz: Gemini görüntü + Groq Whisper)
**PDF'i olduğu gibi yükleyin; JPEG'e çevirmenize gerek yok.** Karışık PDF'ler de (bazı sayfalar yazılı, bazıları taranmış) çalışır.
- **Taranmış PDF:** her sayfa tek tek incelenir; metin katmanı olan sayfa doğrudan okunur, metni olmayan (resim) sayfa ücretsiz **Gemini görüntü okumasıyla (OCR)** okunur (varsayılan sıra: `gemini-3.1-flash-lite` → `3.5-flash-lite` → `flash-lite-latest` → `3-flash-preview` → `flash-latest`; birinin günlük kotası dolarsa sonrakine geçer). Türkçe karakterler korunur; okunamayan yer `[okunamadı]`, belirsiz kelime `kelime[?]` yazılır.
- **Fotoğraf/görsel:** JPG, PNG, WEBP, HEIC (sohbete ekleyin veya yapıştırın), TIFF/BMP/GIF yalnızca API ile (Open WebUI arayüzü TIFF'i reddeder → JPG/PNG yapın ya da PDF'e çevirin).
- **Ses kaydı:** WhatsApp sesli mesajı (`.opus`, `.ogg`), `.mp3`, `.m4a`, `.wav`, `.flac`, `.aac`, `.amr` … **Groq Whisper large-v3-turbo** (Türkçe, zaman damgalı); olmazsa large-v3, o da olmazsa Gemini ses. Çıktı `## Ses kaydı dökümü` başlığıyla, `[dk:sn–dk:sn]` zaman damgalıdır. **Konuşmacı ayrımı yapılmaz, isim uydurulmaz.** 24 MB üstü/uzun kayıtlar ffmpeg ile küçültülüp 20 dk'lık parçalara bölünür (ffmpeg kurulumu: `ses_ocr_kur.ps1`).
- **İşaretleme:** okunan sayfalar metinde `[OCR ile okundu — sayfa N]`, sohbette "🖼️ …: OCR ile okundu, sayfa 1-2 (2/2)" notu ve açılır kutuda **okunan ham metin** olarak gösterilir. Ajanlar bu bölümlerdeki isim, no, tarih, tutar ve madde numaralarını daha düşük güvenilirlikte sayar ve "asıl belgeden doğrulanmalı" der; okunamayan sayfa eksiklik olarak raporlanır, tahmin edilmez.
- **Alıntı doğrulama:** OCR/ses kaynaklı belgede «alıntı» kontrolü yaklaşık eşleşmeyi (üçlü kelime dizilerinin ≥%80'i) kabul eder; rakam/tarih farkları yine yakalanır.
- **Sınır yok:** taranmış sayfa sınırı kaldırıldı (bellek koruması RAM uyarısıyla yapılır; çok sayfalı belgede ücretsiz Gemini kotası dolabilir). Yalnızca dökümü görmek için: *"sadece yazıya dök"* / *"sadece oku"* yazın (zincir çalışmaz).
- **Gizlilik:** taranmış sayfa görüntüleri Google Gemini'ye, ses kayıtları Groq'a (yedek: Gemini) gönderilir; hiçbir şey Grok'a gitmez. Ücretsiz Gemini katmanında Google gönderilen içeriği ürün geliştirmede kullanabilir; çok gizli dosyalarda önce kişi adı/TC no gibi bilgileri kapatın ya da bu özelliği kullanmayın. Groq ücretsiz katmanında saatlik ses süresi sınırı vardır (≈ 2 saat/saat).
- **Kota:** Gemini ücretsiz günlük istek kotası modele ve projeye göre sınırlıdır ve PC'deki diğer botlarla ortaktır; bir taranmış PDF ≈ sayfa/4 istektir. Kota dolarsa sayfalar "OKUNAMADI" diye işaretlenir (birkaç saat/ertesi gün tekrar deneyin).
- **Open WebUI ayarı:** `install_hukuk.py` iki ayarı değiştirir (`--ayar-yok` ile atlanır; `--remove` eski hâle döndürür): `RAG bypass embedding/retrieval = açık` (taranmış PDF "içerik boş" hatasıyla yüklemeden düşmesin; belgeler tam metin kullanılır) ve ses dosyalarının Open WebUI'nin yerel Whisper'ına (model indirir, yavaş, Türkçede zayıf) gitmemesi. Tek tek ajanlar (Tarayıcı vb.) bu OCR/ses okumasını **kullanmaz**; taranmış/sesli belgeler için **⚖️ Hukuk Ekibi**'ni kullanın.
- **İsteğe bağlı kurulum:** `ses_ocr_kur.ps1` → ffmpeg (~38 MB indirme, ~100 MB disk, yönetici gerekmez) + canlı deneme (`ocr_ses_dene.py`). Gemini/Groq için kurulum gerekmez (anahtarlar PC'de ortam değişkeni; `start-kaya.ps1` Open WebUI'ye aktarır).
- **Ayar:** Fonksiyon ayarlarında `OCR_MODELLER` (virgülle model sırası) değiştirilebilir.

## Güvenlik
- Depoda API anahtarı, token, şifre, `.env`, `webui.db` veya herhangi bir veri tabanı, müvekkil/dava belgesi ya da sohbet geçmişi **yoktur**. Anahtarlar yalnızca PC'de ortam değişkenidir: `LITELLM_MASTER_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY` (bkz. `.env.example`).

## Notlar
- v2.0 Open WebUI 0.13.3'te gerçek denemeden geçti (UDF/DOCX/taranmış PDF/ses/görsel yükleme → zincir → dilekçe). Başlık/etiket gibi iç görevlerde zincir çalışmaz, hızlı modele yönlendirilir.

## Dosyalar
`kural_uygula.py` v3.0 yerinde güncelleme · `ajanlar/` ajanların sistem talimatları (JSON + MD) · `tests/test_komut_akisi.py` komut kuralı testi · `install_hukuk.py` ilk kurulum · `ses_ocr_kur.ps1` ffmpeg+deneme (isteğe bağlı) · `ocr_ses_dene.py` canlı deneme · `build.py` birleştirici · `hukuk_lib.py` ortak kütüphane (arama, mevzuat, dosya okuma, doğrulama) · `hukuk_prompts.py` 6 ajanın talimatları · `ictihat_araci.py` Open WebUI aracı · `hukuk_ekibi.py` zincir (pipe) · `test_pipe.py` Open WebUI'siz canlı deneme (kendi belgenizle; ücretsiz kota harcar).
