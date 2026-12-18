"""Sicilian and Sardinian proverbs with their German translation, from I. and O. von Reinsberg-Düringsfeld,
Sprichwörter der germanischen und romanischen Sprachen vergleichend zusammengestellt (Leipzig, Fries, 1872-1875,
2 volumes, public domain), from the OCR already downloaded by duringsfeld_proverbi.py -> comuni/duringsfeld-isole.

    python fetch/duringsfeld_isole.py [<data>]

The entries are read as in duringsfeld_proverbi.py (whose pairing and filters this converter reuses): a dialect
proverb, the dialect's tag in brackets, a literal German translation. The tags taken are s. and s. C. (Sicilian,
of Catania; scn) and sa., sa. L. and sa. M. (Sardinian, Logudorese and Campidanese; srd), with the OCR's misreading
"Ij." for "L."; the Gallurese ones (sa. S., sa. L., S.) are left out, since Gallurese has no code yet. Most of the
Sardinian proverbs come from Spano and some are in sardo/spano-proverbi with Spano's Italian; here they have the
German of the book. clean=0; group = volume/tag.
"""
import gzip, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import duringsfeld_proverbi as dp
from _tsvout import write

D = dp.DATA / "comuni" / "duringsfeld-isole"
dp.TAG = re.compile(r"\((s\.(?:\s*C\.)?|sa\.(?:\s*(?:L|Ij|Log|M|L\.,\s*M)\.)?)\)")
TAGS = {"s": "scn", "s. C": "scn", "sa": "srd", "sa. L": "srd", "sa. Ij": "srd", "sa. Log": "srd", "sa. M": "srd",
        "sa. L., M": "srd", "sa.L": "srd", "sa.M": "srd", "sa.Ij": "srd", "sa.Log": "srd", "s.C": "scn", "sa. L.,M": "srd"}
dp.TAGS = TAGS
dp.GERMAN = dp.GERMAN - {"die"}           # Sardinian "die" is "day" ("Ogni die non est Pascha")


def norm_tag(t):
    return re.sub(r"\s+", " ", t).replace("sa.", "sa. ").replace("  ", " ").replace("sa. Ij", "sa. L")


def tidy(d, g):
    """Spano's small capitals read as capitals ("SOS duos males", "SU perseverare"), spaces before commas, the OCR's
    block marks, and a proverb of the next language run into the German ("... eine Fliege. £n boca tancada ...")."""
    d = re.sub(r"\b([A-Z]{2,3})\b", lambda m: m[1].lower(), d.replace("■", " "))
    d = d[:1].upper() + d[1:]
    d, g = (" ".join(re.sub(r"\s+([,;:.!?])", r"\1", x).split()) for x in (d, g))
    head, _, tail = g.partition(". ")
    if tail and not any(w in dp.GERMAN for w in dp.words(tail)):
        g = head + "."
    return d, g


if __name__ == "__main__":
    rows = []
    for k, i in enumerate(dp.IDS, 1):
        text = gzip.decompress((dp.RAW / f"{i}_djvu.txt.gz").read_bytes()).decode("utf-8", "replace")
        for lang, d, pv, g, sp, cl, grp in dp.pairs(text, f"vol{k}"):
            vol, tag = grp.split("/", 1)
            d, g = tidy(d, g)
            rows.append((lang, d, pv, g, sp, cl, f"{vol}/{norm_tag(tag).strip()}"))
    D.mkdir(parents=True, exist_ok=True)
    print(write(D, rows))
