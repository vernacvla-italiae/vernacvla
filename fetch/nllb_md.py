"""NLLB-MD (Meta, 2022), English-Friulian in three domains (chat, news, health); CC BY-SA 4.0."""
import os, sys, zipfile
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "friulano", "nllb-md")
SPLIT = ("train", "valid", "test")


def rows():
    for dom in ("chat", "news", "health"):
        z = zipfile.ZipFile(os.path.join(D, "raw", dom + ".zip"))
        for sp in SPLIT:
            base = f"NLLB-MD/{dom}/{sp}.eng_Latn-fur_Latn."
            if base + "fur_Latn" not in z.namelist():
                continue
            fur = z.read(base + "fur_Latn").decode("utf-8").splitlines()
            eng = z.read(base + "eng_Latn").decode("utf-8").splitlines()
            for t, r in zip(fur, eng):
                yield "fur", t, "en", r, "", 1, dom  # official splits dropped: they alone would fill valid and test with English only


write(D, rows())
