"""Kutuda (veya PC'de) zinciri dosyasız Open WebUI olmadan sınar: python3 test_pipe.py ornek/ornek_fesih.udf "talimat" """
import asyncio, os, sys, importlib.util, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build
src = build.birlestir("hukuk_ekibi.py")
spec = importlib.util.spec_from_loader("hukuk_ekibi", loader=None)
mod = importlib.util.module_from_spec(spec)
exec(compile(src, "hukuk_ekibi.py", "exec"), mod.__dict__)


async def main(path, talimat, out):
    p = mod.Pipe()
    p.valves.LITELLM_URL = os.environ.get("LITELLM_URL", "http://127.0.0.1:4000/v1")
    ad = os.path.basename(path)
    # Open WebUI yokken: Files.get_file_by_id(...).path taklidi; data.content BOŞ (Open WebUI taranmış PDF/görsel/ses için boş veya çöp verir)
    import types
    for n in ("open_webui", "open_webui.models", "open_webui.models.files"):
        sys.modules.setdefault(n, types.ModuleType(n))
    class _F:
        @staticmethod
        def get_file_by_id(i): return types.SimpleNamespace(path=path)
    sys.modules["open_webui.models.files"].Files = _F
    files = [{"type": "file", "file": {"id": "t1", "filename": ad, "data": {"content": ""}}}]
    durumlar = []

    async def emit(e):
        durumlar.append(e["data"]["description"]); print("  [durum]", e["data"]["description"], flush=True)

    body = {"messages": [{"role": "user", "content": talimat}]}
    t0 = time.time(); parcalar = []
    async for ch in p.pipe(body, {}, files, emit, {"chat_id": "t1"}, "t1"):
        parcalar.append(ch); print(f"  [+{int(time.time()-t0)}s] parça {len(ch)} karakter", flush=True)
    open(out, "w", encoding="utf-8").write("".join(parcalar))
    print("TAMAM", int(time.time() - t0), "sn ->", out)

asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "Belgeyi tara ve gerekli işlemleri ve dilekçeyi hazırla", sys.argv[3] if len(sys.argv) > 3 else "/tmp/cikti.md"))
