"""BOUQuET (HF facebook/bouquet, Meta 2025): sentences and paragraphs in scn, lij, sro (Campidanese, filed under srd) and Ladin (Val Badia, Gherdëina), joined by id with Italian and English; CC BY 4.0.
Official dev/test splits are dropped and the paragraph id is the group, so a paragraph and its sentences never fall on both sides."""
import glob, os, re, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "comuni", "bouquet")
LANGS = {"scn_Latn": "scn", "lij_Latn": "lij", "sro_Latn": "srd", "lld_Latn_badi1244": "lld", "lld_Latn_gard1241": "lld_gherd"}


def fix(t):
    """Undo CSV quoting left in some texts: "a ""b"" c" -> a "b" c."""
    if t.startswith('"') and t.endswith('"') and '""' in t:
        t = t[1:-1].replace('""', '"')
    return t


def texts(lvl, sp, code):
    f = os.path.join(D, "raw", f"data.{lvl}..{sp}.{code}.parquet")
    d = pd.read_parquet(f)
    return {r.uniq_id: (fix(r.src_text), r.par_id) for r in d.itertuples()}


def rows():
    for lvl in ("sentence_level", "paragraph_level"):
        for sp in ("dev", "test"):
            piv = {"it": texts(lvl, sp, "ita_Latn"), "en": texts(lvl, sp, "eng_Latn")}
            for code, lang in LANGS.items():
                for k, (t, par) in texts(lvl, sp, code).items():
                    for p, ref in piv.items():
                        if k in ref:
                            yield lang, t, p, ref[k][0], "", 1, par


write(D, rows())
