"""Hukuk Ekibi kurulumu (Open WebUI 0.13.x, SQLite). Yalnızca standart kütüphane.

PC'de:  cd %USERPROFILE%\\kaya\\hukuk
        %USERPROFILE%\\.local\\bin\\uv.exe run --python 3.11 --no-project install_hukuk.py
Seçenekler: --db YOL (varsayılan %USERPROFILE%\\kaya\\webui-data\\webui.db) | --remove (kaldır; Open WebUI ayarlarını da eski haline getirir) | --dry (yalnızca özet)
            | --restart (Windows: Open WebUI'yi yeniden başlat) | --ayar-yok (Open WebUI yükleme ayarlarına dokunma)
Taranmış PDF / görsel / ses kaydı için ayrıca: ocr_ses_kur.ps1 (ffmpeg'i isteğe bağlı kurar; Gemini/Groq anahtarları zaten PC ortamında).
Yedek: webui.db.yedek5 (varsa webui.db.yedek5-<zaman>). Betik idempotenttir: tekrar çalıştırmak güvenlidir.
"""
import ast, json, os, re, shutil, sqlite3, subprocess, sys, time, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build
import hukuk_prompts as P

TOOL_ID, PIPE_ID = "ictihat_mevzuat", "hukuk_ekibi"
PIPE_ADI = "⚖️ Hukuk Ekibi (6 ajan zinciri)"
TOOL_ADI = "İçtihat ve Mevzuat Aracı"


def arg(n, default=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv and sys.argv.index(n) + 1 < len(sys.argv) else default


def spec_uret(src):
    """Tools sınıfındaki public (async) metodlardan OpenAI fonksiyon şemaları üretir (Open WebUI'nin kendi üreticisine eşdeğer)."""
    tp = {"str": "string", "int": "integer", "float": "number", "bool": "boolean"}
    tree = ast.parse(src)
    out = []
    for cls in [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Tools"]:
        for fn in cls.body:
            if not isinstance(fn, (ast.AsyncFunctionDef, ast.FunctionDef)) or fn.name.startswith("_"):
                continue
            doc = ast.get_docstring(fn) or ""
            aciklama = re.split(r"\n\s*:", doc)[0].strip()
            pdesc = dict(re.findall(r":param (\w+):\s*(.*)", doc))
            props, req = {}, []
            args = fn.args.args[1:]
            defaults = [None] * (len(args) - len(fn.args.defaults)) + list(fn.args.defaults)
            for a, d in zip(args, defaults):
                t = tp.get(getattr(a.annotation, "id", "str"), "string")
                props[a.arg] = {"type": t, "description": pdesc.get(a.arg, a.arg)}
                if d is None:
                    req.append(a.arg)
            out.append({"name": fn.name, "description": aciklama, "parameters": {"type": "object", "properties": props, "required": req}})
    return out


def yedekle(db):
    hedef = db + ".yedek5"
    if os.path.exists(hedef):
        hedef += "-" + time.strftime("%Y%m%d-%H%M%S")
    src = sqlite3.connect(db, timeout=60)
    dst = sqlite3.connect(hedef)
    src.backup(dst)
    dst.close(); src.close()
    return hedef


# Open WebUI yükleme ayarları (config tablosu): taranmış PDF'in "içerik boş" hatasıyla yüklemeden düşmemesi ve ses dosyalarının
# Open WebUI'nin yerel Whisper'ına (indirme + yavaş + Türkçede zayıf) gitmemesi için. Okumayı Hukuk Ekibi kendisi yapar.
OWUI_AYAR = {"rag.bypass_embedding_and_retrieval": True, "audio.stt.supported_content_types": ["audio/x-hukuk-yok"]}


def owui_ayar_uygula(c, geri=False):
    yol = os.path.join(HERE, "hukuk_owui_ayar_onceki.json")
    if geri:
        if not os.path.exists(yol):
            return
        for k, v in json.load(open(yol, encoding="utf-8")).items():
            c.execute("update config set value=?, updated_at=? where key=?", (json.dumps(v), int(time.time()), k))
        os.remove(yol)
        print("Open WebUI yükleme ayarları eski haline getirildi.")
        return
    onceki = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {}
    for k, v in OWUI_AYAR.items():
        r = c.execute("select value from config where key=?", (k,)).fetchone()
        if r is None:
            print("  uyarı: config satırı yok (Open WebUI hiç açılmamış olabilir):", k)
            continue
        onceki.setdefault(k, json.loads(r[0]))
        c.execute("update config set value=?, updated_at=? where key=?", (json.dumps(v), int(time.time()), k))
    json.dump(onceki, open(yol, "w", encoding="utf-8"))
    print("Open WebUI yükleme ayarları güncellendi (taranmış PDF/ses yüklemesi):", list(OWUI_AYAR))


def main():
    db = arg("--db", os.path.expandvars(r"%USERPROFILE%\kaya\webui-data\webui.db"))
    if not os.path.exists(db):
        sys.exit(f"HATA: veri tabanı yok: {db}")
    arac_src = build.birlestir("ictihat_araci.py")
    pipe_src = build.birlestir("hukuk_ekibi.py")
    ast.parse(arac_src); ast.parse(pipe_src)
    specs = spec_uret(arac_src)
    print("araç fonksiyonları:", [s["name"] for s in specs])
    if "--dry" in sys.argv:
        print("kuru çalışma: DB'ye yazılmadı. Araç", len(arac_src), "bayt, pipe", len(pipe_src), "bayt.")
        return
    print("yedek:", yedekle(db))
    c = sqlite3.connect(db, timeout=60)
    c.execute("pragma busy_timeout=60000")
    admin = c.execute("select id from user where role='admin' order by created_at limit 1").fetchone()[0]
    now = int(time.time())
    cols = lambda t: [r[1] for r in c.execute(f"pragma table_info({t})")]

    def ekle(tablo, **row):
        k = cols(tablo)
        row = {a: b for a, b in row.items() if a in k}
        c.execute(f"insert into {tablo} ({','.join(row)}) values ({','.join('?' * len(row))})", list(row.values()))

    def grant(tur, rid):
        c.execute("delete from access_grant where resource_type=? and resource_id=?", (tur, rid))
        for p in ("read", "write"):
            c.execute("insert into access_grant (id,resource_type,resource_id,principal_type,principal_id,permission,created_at) values (?,?,?,?,?,?,?)",
                      (str(uuid.uuid4()), tur, rid, "user", admin, p, now))

    ids_models = [a[0] for a in P.AJANLAR]
    if "--remove" in sys.argv:
        c.execute("delete from tool where id=?", (TOOL_ID,))
        c.execute("delete from function where id=?", (PIPE_ID,))
        for m in ids_models:
            c.execute("delete from model where id=?", (m,))
        for t, i in [("tool", TOOL_ID)] + [("model", m) for m in ids_models]:
            c.execute("delete from access_grant where resource_type=? and resource_id=?", (t, i))
        owui_ayar_uygula(c, geri=True)
        c.commit()
        print("kaldırıldı.")
        return

    # 1) araç
    c.execute("delete from tool where id=?", (TOOL_ID,))
    ekle("tool", id=TOOL_ID, user_id=admin, name=TOOL_ADI, content=arac_src, specs=json.dumps(specs, ensure_ascii=False),
         meta=json.dumps({"description": "Gerçek içtihat (Yargıtay, Danıştay, BAM, AYM) ve mevzuat maddesi arar; uydurma yok.",
                          "manifest": {"title": TOOL_ADI, "version": "1.0", "author": "Kaya"}}, ensure_ascii=False),
         valves=None, created_at=now, updated_at=now, is_active=1)
    grant("tool", TOOL_ID)

    # 2) pipe (Hukuk Ekibi)
    c.execute("delete from function where id=?", (PIPE_ID,))
    ekle("function", id=PIPE_ID, user_id=admin, name=PIPE_ADI, type="pipe", content=pipe_src,
         meta=json.dumps({"description": "Belge(ler)i yükle, \"araştır\" yaz: Tarayıcı → Denetçi → İçtihat → Uyum → Patron. Dilekçe yalnızca \"dilekçeyi yaz\" komutuyla. Belge sınırı yok. Ücretsiz modeller.",
                          "manifest": {"title": "Hukuk Ekibi", "version": "3.0", "author": "Kaya"}}, ensure_ascii=False),
         valves=None, is_active=1, is_global=0, created_at=now, updated_at=now)

    # 3) tek tek seçilebilir 6 ajan
    for mid, ad, base, emoji, aciklama, sistem, aracli in P.AJANLAR:
        c.execute("delete from model where id=?", (mid,))
        meta = {"description": aciklama, "profile_image_url": "/static/favicon.png",
                "capabilities": {"vision": False, "citations": True, "file_upload": True}}
        params = {"system": sistem, "temperature": 0.2}
        if aracli:
            meta["toolIds"] = [TOOL_ID]
            params["function_calling"] = "native"
        ekle("model", id=mid, user_id=admin, base_model_id=base, name=f"{emoji} {ad}", meta=json.dumps(meta, ensure_ascii=False),
             params=json.dumps(params, ensure_ascii=False), created_at=now, updated_at=now, is_active=1)
        grant("model", mid)
    if "--ayar-yok" not in sys.argv:
        owui_ayar_uygula(c)
    c.commit()
    sayi = lambda q, *p: c.execute(q, p).fetchone()[0]
    print("tamam: araç=%d pipe=%d ajan=%d" % (sayi("select count(*) from tool where id=?", TOOL_ID),
          sayi("select count(*) from function where id=?", PIPE_ID), sayi("select count(*) from model where id like 'hukuk-%'")))
    c.close()
    if "--restart" in sys.argv and os.name == "nt":
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-Process open-webui -ErrorAction SilentlyContinue | Stop-Process -Force; "
                        "Start-Process powershell -WindowStyle Hidden -ArgumentList '-ExecutionPolicy Bypass -File C:\\Users\\ad\\kaya\\start-kaya.ps1'"])
        print("Open WebUI yeniden başlatılıyor (30-60 sn sürer).")
    else:
        print("Open WebUI'yi yeniden başlatın (README'ye bakın) ya da tarayıcıda sayfayı yenileyin.")


main()
