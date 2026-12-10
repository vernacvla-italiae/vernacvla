"""Minecraft UI strings (HF NetherQuartz/minecraft-translations, Crowdin community translations) for fur, lmo and vec, with en_gb and it_it; license not stated."""
import os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

DATA = sys.argv[1] if len(sys.argv) > 1 else "data"
D = os.path.join(DATA, "comuni", "minecraft")
COLS = {"fur": "fur_it", "lmo": "lmo", "vec": "vec_it"}


def rows():
    for f in ("train", "validation"):
        d = pd.read_parquet(os.path.join(D, "raw", f + ".parquet"))
        for _, r in d.iterrows():
            for lang, col in COLS.items():
                for piv, pc in (("it", "it_it"), ("en", "en_gb")):
                    if isinstance(r[col], str) and isinstance(r[pc], str):
                        yield lang, r[col], piv, r[pc], "", 1, ""


write(D, rows())
