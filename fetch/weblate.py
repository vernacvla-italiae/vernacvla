"""Weblate and Pontoon UI strings, en -> sc/co/scn/nap/fur/pms/vec (huggingface.co/datasets/ayymen); per-project licenses (GPL, MPL ...)."""
import csv, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

csv.field_size_limit(10**8)
FOLDERS = {"sardo": "srd", "corso": "cos", "siciliano": "scn", "napoletano": "nap",
           "friulano": "fur", "piemontese": "pms", "veneto": "vec"}
PH = re.compile(r"_(?=\w)|\{[^{}]*\}|%\d*\$?[sdif@]|&(?=\w)|<[^>]{1,100}>|\\n")


def rows(raw, lang):
    for f in sorted(raw.glob("*.tsv")):
        with open(f, encoding="utf-8", newline="") as h:
            r = csv.reader(h, delimiter="\t")
            next(r)
            for row in r:
                if len(row) >= 2:
                    # UI strings: short, with placeholders; never for valid/test
                    yield lang, PH.sub(" ", row[1]), "en", PH.sub(" ", row[0]), "", 0, f.stem.split(".")[0]


for folder, lang in FOLDERS.items():
    d = data_dir() / folder / "weblate"
    if (d / "raw").is_dir():
        write(d, rows(d / "raw", lang))
