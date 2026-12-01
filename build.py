"""Kaynakları birleştirip build/ altına tek dosyalık araç ve pipe üretir (kurulum betiği de bunu kullanır)."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))


def _oku(n):
    return open(os.path.join(HERE, n), encoding="utf-8").read()


def birlestir(ad):
    s = _oku(ad)
    s = s.replace("#@LIB", _oku("hukuk_lib.py"))
    s = s.replace("#@PROMPTS", _oku("hukuk_prompts.py"))
    return s


if __name__ == "__main__":
    out = os.path.join(HERE, "build")
    os.makedirs(out, exist_ok=True)
    for ad in ("ictihat_araci.py", "hukuk_ekibi.py"):
        open(os.path.join(out, ad), "w", encoding="utf-8").write(birlestir(ad))
        print("üretildi:", os.path.join(out, ad), len(birlestir(ad)))
