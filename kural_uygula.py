"""Komut kuralı + belge sınırı kaldırma güncellemesi (v3.0) — mevcut kuruluma YERİNDE uygular. Yalnızca standart kütüphane.

Ne yapar (Open WebUI 0.13.x, SQLite):
  1) webui.db'nin tarihli yedeğini alır (webui.db.yedek-kural-YYYYmmdd-HHMMSS) ve eski pipe kodunu yedek klasörüne yazar.
  2) 'hukuk_ekibi' pipe kodunu v3.0 ile değiştirir (araştırma serbest, dilekçe yalnızca açık komutla, belge sınırı yok, RAM uyarısı).
     Kayıtlı valve'larda MAX_BELGE_KARAKTER varsa 0 (sınırsız) yapılır; diğer valve'lar korunur.
  3) 6 ajanın (hukuk-*) YALNIZCA params.system alanını günceller (ad, etiket, grup, araç ayarları korunur).
  4) Eski hukuk ajanlarının (hukuk-asistani, dilekce-yazari, karar-ozetleyici) sistem talimatının sonuna komut kuralını ekler (bir kez).
  5) Open WebUI dosya sayısı/boyutu sınırı (rag.file.max_count / rag.file.max_size) tanımlıysa kaldırır (null); önceki değer yedeklenir.
Güvenlik: Kurulu pipe kodu beklenen sürümden (v2.0 kutu kopyası) farklıysa DURUR (başkası değiştirmiş olabilir). Bilerek geçmek için --zorla.

PC'de:  cd %USERPROFILE%\\kaya\\hukuk
        %USERPROFILE%\\.local\\bin\\uv.exe run --python 3.11 --no-project kural_uygula.py --dry      (önce kuru deneme)
        %USERPROFILE%\\.local\\bin\\uv.exe run --python 3.11 --no-project kural_uygula.py
Seçenekler: --db YOL | --dry | --zorla | --geri YEDEK_DB (yedekten geri dön; Open WebUI kapalıyken)
"""
import ast, hashlib, json, os, shutil, sqlite3, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build
import hukuk_prompts as P

PIPE_ID = "hukuk_ekibi"
ESKI_HASH = {"78cd9e824a8a5da4d7800a7e560d2e2a44f0af59e31c1e797a18e769456ce6fa",  # v2.0 (18.11.2026 kurulumu)
             "ea1bca871ceb6732439c1dcb2ff8a575443160b7e3dd630e665e8d532346367e"}  # v3.1 (01.12.2026 kurulumu)
ESKI_HUKUK_AJANLARI = ("hukuk-asistani", "dilekce-yazari", "karar-ozetleyici")
EK_KURAL = ("\n\nKOMUT KURALI (Av. Mehmet Ünver): Kullanıcı açıkça istemedikçe dilekçe veya başka bir metin YAZMA; kendi başına adım atma. "
            "Belge/resim/ses yüklenip 'araştır' denirse yalnızca araştır (varsa Yargıtay/Danıştay/AYM/BAM kararlarını künye ve linkiyle ver) ve değerlendir; "
            "en sona '" + P.DILEKCE_NOTU + "' notunu koy. Dilekçe yalnızca 'dilekçeyi yaz', 'dilekçe yaz', 'dilekçe hazırla' gibi açık komutla yazılır.")
EK_YARGITAY = ("\n\nYARGITAY SİTESİ KURALI (Av. Mehmet Ünver): Kullanıcı açıkça \"Yargıtay'a bağlan\" demedikçe karararama.yargitay.gov.tr sitesine bağlanma; "
               "normal rutini uygula (UYAP Emsal/bedesten, AYM, mevzuat). Yargıtay sitesi gerekli görünürse önce kullanıcıya sor: '" + P.YARGITAY_NOTU + "'")
DOSYA_SINIR_ANAHTAR = ("rag.file.max_count", "rag.file.max_size")


def arg(n, default=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv and sys.argv.index(n) + 1 < len(sys.argv) else default


def sha(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()


def main():
    db = arg("--db", os.path.expandvars(r"%USERPROFILE%\kaya\webui-data\webui.db"))
    if "--geri" in sys.argv:
        y = arg("--geri")
        if not y or not os.path.exists(y):
            sys.exit("HATA: yedek dosyası yok")
        shutil.copy2(y, db)
        print("geri yüklendi:", y, "->", db, "(Open WebUI'yi yeniden başlatın)")
        return
    if not os.path.exists(db):
        sys.exit(f"HATA: veri tabanı yok: {db}")
    yeni = build.birlestir("hukuk_ekibi.py")
    ast.parse(yeni)
    c = sqlite3.connect(db, timeout=60)
    c.execute("pragma busy_timeout=60000")
    r = c.execute("select content, valves from function where id=?", (PIPE_ID,)).fetchone()
    if not r:
        sys.exit("HATA: 'hukuk_ekibi' pipe kurulu değil. Önce install_hukuk.py ile kurun.")
    eski, valves = r
    h = sha(eski)
    if h == sha(yeni):
        print("pipe zaten v3.0 (kod aynı).")
    elif h not in ESKI_HASH and "--zorla" not in sys.argv:
        sys.exit(f"DUR: kurulu pipe kodu beklenen sürümden farklı (sha256 {h[:12]}…). Başka bir değişiklik olabilir; "
                 "kontrol edin. Yine de uygulamak için --zorla ekleyin (eski kod yedeklenir).")
    modeller = {m: c.execute("select params from model where id=?", (m,)).fetchone() for m in [a[0] for a in P.AJANLAR] + list(ESKI_HUKUK_AJANLARI)}
    print("bulunan ajanlar:", [m for m, v in modeller.items() if v], "| eksik:", [m for m, v in modeller.items() if not v])
    if "--dry" in sys.argv:
        print("kuru çalışma: hiçbir şey yazılmadı. Yeni pipe", len(yeni), "bayt.")
        return
    ts = time.strftime("%Y%m%d-%H%M%S")
    yedek_db = f"{db}.yedek-kural-{ts}"
    while os.path.exists(yedek_db):
        ts += "x"; yedek_db = f"{db}.yedek-kural-{ts}"
    dst = sqlite3.connect(yedek_db); c.backup(dst); dst.close()
    yd = os.path.join(HERE, f"yedek_kural_{ts}"); os.makedirs(yd, exist_ok=True)
    open(os.path.join(yd, "hukuk_ekibi_onceki.py"), "w", encoding="utf-8").write(eski or "")
    onceki = {"valves": valves, "models": {m: (v[0] if v else None) for m, v in modeller.items()}, "config": {}}
    print("yedek DB:", yedek_db, "| yedek klasör:", yd)
    now = int(time.time())
    try:
        vv = json.loads(valves) if valves else None
    except Exception:
        vv = None
    if isinstance(vv, dict) and vv.get("MAX_BELGE_KARAKTER"):
        vv["MAX_BELGE_KARAKTER"] = 0
        valves = json.dumps(vv, ensure_ascii=False)
    c.execute("update function set content=?, valves=?, updated_at=? where id=?", (yeni, valves, now, PIPE_ID))
    yeni_sistem = {a[0]: a[5] for a in P.AJANLAR}
    for m, v in modeller.items():
        if not v:
            continue
        params = json.loads(v[0] or "{}")
        if m in yeni_sistem:
            params["system"] = yeni_sistem[m]
        else:
            if "KOMUT KURALI" not in (params.get("system") or ""):
                params["system"] = (params.get("system") or "") + EK_KURAL
            if "YARGITAY SİTESİ KURALI" not in params["system"]:
                params["system"] += EK_YARGITAY
        c.execute("update model set params=?, updated_at=? where id=?", (json.dumps(params, ensure_ascii=False), now, m))
    for k in DOSYA_SINIR_ANAHTAR:
        try:
            rr = c.execute("select value from config where key=?", (k,)).fetchone()
        except sqlite3.OperationalError:
            break
        if rr and rr[0] not in (None, "null", ""):
            onceki["config"][k] = rr[0]
            c.execute("update config set value=?, updated_at=? where key=?", ("null", now, k))
            print("dosya sınırı kaldırıldı:", k, "(önceki:", rr[0], ")")
    json.dump(onceki, open(os.path.join(yd, "onceki_ayarlar.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    c.commit()
    # doğrulama
    icerik = c.execute("select content from function where id=?", (PIPE_ID,)).fetchone()[0]
    ast.parse(icerik)
    ok_pipe = sha(icerik) == sha(yeni) and "def dilekce_komutu" in icerik
    ok_model = all(all(x in json.loads(c.execute("select params from model where id=?", (m,)).fetchone()[0]).get("system", "")
                       for x in ("KOMUT KURALI", "YARGITAY SİTESİ KURALI")) for m, v in modeller.items() if v)
    c.close()
    print(f"doğrulama: pipe yeni sürüm={'TAMAM' if ok_pipe else 'HATA'} · ajan talimatları={'TAMAM' if ok_model else 'HATA'}")
    if not (ok_pipe and ok_model):
        sys.exit(f"HATA: doğrulama başarısız. Geri dönmek için Open WebUI kapalıyken: kural_uygula.py --geri \"{yedek_db}\"")
    print("Bitti. Open WebUI'de sayfayı yenileyin; değişiklik görünmezse Open WebUI'yi yeniden başlatın (README).")


main()
