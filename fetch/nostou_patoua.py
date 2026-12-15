"""Proverbs and sayings of the Francoprovençal of the upper Val Sangone (Coazze, Giaveno; Piedmont)
from Giuliano Ostorero, Nostou patouà. Proverbi e modi di dire dell'Alta Val Sangone (I quaderni
dell'Ecomuseo dell'Alta Val Sangone, 2010), whose PDF is gone from the site of the Ecomuseo and is
read from the Wayback Machine.

    python fetch/nostou_patoua.py <data> [--download]

Each entry is "- <patouà>" followed, indented, by the literal Italian rendering and then by an
explanation ("- Bèŋ dit, prèst dit / Ben detto, subito detto / Per dire una verità..."). The pair
is the patouà with the literal rendering: the indented lines up to the first one that starts with
a capital letter (the explanation). Entries with two or more patouà variants sharing one rendering,
and renderings that quote the patouà ("lett.") or say "Intraducibile", are left out. clean=0,
group = initial letter.
"""
import gzip, re, subprocess, sys, tempfile, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://web.archive.org/web/20160310031749id_/http://www.cesdomeo.it/doc/nostou_patoua.pdf"
OUT = data_dir() / "francoprovenzale" / "nostou-patoua"
RAW = OUT / "raw" / "nostou_patoua.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    pdf = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=180).read()
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf)
        f.flush()
        txt = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, check=True).stdout
    RAW.write_bytes(gzip.compress(txt))

lines = gzip.open(RAW, "rt", encoding="utf-8").read().split("\n")
entries, cur = [], None
for l in lines:
    if re.fullmatch(r"\s*\d+\s*", l) or "\f" in l:
        continue
    if l.startswith("- "):
        if cur and cur["it"]:
            entries.append(cur)
            cur = None
        if cur is None:
            cur = {"frp": [l[2:].strip()], "it": [], "closed": False}
        else:
            cur["frp"].append(l[2:].strip())         # a second variant
        continue
    if cur is None or not l.strip():
        continue
    if not l.startswith(" "):                          # the patouà goes on at column 0
        if not cur["it"]:
            cur["frp"][-1] += " " + l.strip()
        continue
    s = l.strip()
    if not cur["it"]:
        cur["it"].append(s)
    elif not cur["closed"] and s[:1].islower():
        cur["it"].append(s)                            # the rendering goes on
    else:
        cur["closed"] = True
if cur and cur["it"]:
    entries.append(cur)

rows = []
for e in entries:
    if len(e["frp"]) != 1:
        continue
    frp, it = e["frp"][0], " ".join(e["it"][:1] + [x for x in e["it"][1:]])
    if "lett." in it or it.lower().startswith("intraducibil") or not 1 <= len(it.split()) <= 40:
        continue
    rows.append(("frp", frp, "it", it, "", 0, frp[:1].upper()))
write(OUT, rows)
