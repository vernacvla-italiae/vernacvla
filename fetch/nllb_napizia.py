"""English-Sicilian pairs of the NLLB mined bitext (Meta, 2022) rescored by Project Napizia (HF
Napizia/Good-Sicilian-in-NLLB, ODC-BY): the 50,000 pairs with the best Napizia score, of which only
those with score below MAX_SCORE are kept (the score is the negative log probability of the Sicilian
given the English under a Napizia model, so lower is better; above 2.5 about one pair in three is a
loose or wrong translation). Pairs whose "Sicilian" side is Corsican (hè, sò, cù, nantu) are dropped.

    python fetch/nllb_napizia.py <data> [--download]
"""
import csv, gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = ("https://huggingface.co/datasets/Napizia/Good-Sicilian-in-NLLB/resolve/main/"
       "Napizia-scored-NLLB.en-scn/Napizia-scored-NLLB-en-scn_50k-w-scores.csv.gz")
D = data_dir() / "siciliano" / "nllb-napizia"
RAW = D / "raw" / "top50k.csv.gz"
MAX_SCORE = 2.5
CORSICAN = re.compile(r"\b(?:hè|sò|cù|nantu|chì|ghjè|ùn)\b", re.I)

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())

rows = []
with gzip.open(RAW, "rt", encoding="utf-8") as f:
    for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
        en, scn, score = r["English"], r["Sicilian"], float(r["napizia_score"])
        if score >= MAX_SCORE or CORSICAN.search(scn) or en.strip().lower() == scn.strip().lower():
            continue
        rows.append(("scn", scn, "en", en, "", 0, "nllb-napizia"))
write(D, rows)
