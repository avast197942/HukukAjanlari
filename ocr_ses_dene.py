"""Kurulum sonrası kısa deneme (gerçek ücretsiz Gemini + Groq çağrısı yapar, ~10 sn). Anahtarlar yazdırılmaz.
PC:  uv run --python 3.11 --no-project --with pypdf --with pillow ocr_ses_dene.py
Çıkış kodu 0 = görsel okuma (Gemini) ve ses dökümü (Groq Whisper) çalışıyor."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
if os.name == "nt":  # kullanıcı ortam değişkenlerini kayıt defterinden de oku (yeni açılmış kabukta yoksa)
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment")
        for n in ("GEMINI_API_KEY", "GROQ_API_KEY", "LITELLM_MASTER_KEY"):
            if not os.environ.get(n):
                try:
                    os.environ[n] = winreg.QueryValueEx(k, n)[0]
                except OSError:
                    pass
    except Exception:
        pass
import hukuk_lib as H

print("GEMINI_API_KEY:", "var" if os.environ.get("GEMINI_API_KEY") else "YOK", "| GROQ_API_KEY:", "var" if os.environ.get("GROQ_API_KEY") else "YOK")
print("ffmpeg:", H.ffmpeg_bul() or "yok (yalnızca .amr/.aac/.wma ve 24 MB üstü ses için gerekli)")
ok = True
t = time.time()
try:
    txt, b = H.dosya_oku(open(os.path.join(HERE, "ornek", "dene_gorsel.png"), "rb").read(), "dene_gorsel.png")
    print(f"[GÖRSEL/OCR {time.time() - t:.0f} sn] {b.get('ocr_sayfalar')} ->", " | ".join(txt.splitlines()[1:3]))
    ok &= "ÇAĞRI" in txt.upper() or "CAGRI" in txt.upper()
except Exception as e:
    print("[GÖRSEL/OCR] HATA:", e); ok = False
t = time.time()
try:
    txt, b = H.dosya_oku(open(os.path.join(HERE, "ornek", "dene_ses.opus"), "rb").read(), "dene_ses.opus")
    print(f"[SES {time.time() - t:.0f} sn] model={b.get('ocr_model')} ->", " ".join(txt.splitlines()[2:4]))
    ok &= "kurulum" in txt.lower()
except Exception as e:
    print("[SES] HATA:", e); ok = False
try:
    import pypdf  # noqa
    t = time.time()
    txt, b = H.dosya_oku(open(os.path.join(HERE, "ornek", "karisik.pdf"), "rb").read(), "karisik.pdf")
    print(f"[PDF karışık {time.time() - t:.0f} sn] sayfa={b['sayfa']} OCR sayfalar={b['ocr_sayfalar']} (beklenen: [2])")
    ok &= b["ocr_sayfalar"] == [2]
except ImportError:
    print("[PDF] pypdf yok, atlandı (--with pypdf ile çalıştırın)")
except Exception as e:
    print("[PDF] HATA:", e); ok = False
print("SONUÇ:", "TAMAM" if ok else "BAŞARISIZ")
sys.exit(0 if ok else 1)
