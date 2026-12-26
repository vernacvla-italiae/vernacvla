"""PanLex, Sicilian and Sardinian words with their Italian and English equivalents: the expressions of the PanLex
language varieties listed in VARS joined by meaning with the Italian (ita-000) and English (eng-000)
expressions, from the per-language extraction of the PanLex snapshot of 2024-03-01 on Hugging Face
(cointegrated/panlex-meanings, CC0). A PanLex meaning belongs to one source, so the expressions joined by it
come from the same bilingual glossary.

    python fetch/panlex_isole.py <data> [--download]

Varieties used, judged from their entries: scn-000 (mixed Sicilian glossaries, "camurrìa", "seccatura";
"addannàrisi", "dannarsi"), scn-001 (a Sicilian glossary with Italian, "tampasiari", "andare in giro a zonzo"),
srd-000 (Sardinian of several standards, LSC, Logudorese and Campidanese, "betare", "versare"), src-000
(Logudorese, "uscràre", "bruciare") and sro-000 (Campidanese, "pintai", "dipingere"); the three Sardinian files
go to sardo/panlex as srd. Left out: sdc-000 (Sassarese) and sdn-000 (Gallurese), which have no code yet. A
meaning with more than 3 expressions on either side is skipped (a broad synonym set), and so are capitalized
names and pairs equal on both sides. --download keeps each language file and only the rows of the Italian and
English files (read as a stream) whose meaning occurs in it, all gzipped in <folder>/panlex/raw. clean=0,
group = PanLex meaning id.
"""
import collections, csv, gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "data")
URL = "https://huggingface.co/datasets/cointegrated/panlex-meanings/resolve/main/data/{}.tsv"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
FILES = {"scn": "siciliano", "srd": "sardo", "src": "sardo", "sro": "sardo"}  # PanLex file: folder
FOLDERS = {"siciliano": "scn", "sardo": "srd"}  # folder: code
VARS = {"scn-000", "scn-001", "srd-000", "src-000", "sro-000"}
csv.field_size_limit(10 ** 7)


def get(lang):
    return urllib.request.urlopen(urllib.request.Request(URL.format(lang), headers=UA), timeout=600)


def raw(folder):
    return os.path.join(DATA, folder, "panlex", "raw")


if "--download" in sys.argv:
    meanings = {}
    for lang, folder in FILES.items():
        os.makedirs(raw(folder), exist_ok=True)
        body = get(lang).read()
        gzip.open(os.path.join(raw(folder), f"{lang}.tsv.gz"), "wb").write(body)
        for line in body.splitlines()[1:]:
            meanings.setdefault(line.split(b"\t")[4], set()).add(folder)
    for piv in ("ita", "eng"):
        outs = {f: gzip.open(os.path.join(raw(f), f"{piv}-subset.tsv.gz"), "wb") for f in FOLDERS}
        for line in get(piv):
            p = line.split(b"\t")
            for folder in meanings.get(p[4], ()) if len(p) > 4 else ():
                outs[folder].write(line)
        for o in outs.values():
            o.close()


def tidy(s):
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("‘", "'")).strip()


def read(path):
    return csv.reader(gzip.open(path, "rt", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)


total = 0
for folder, code in FOLDERS.items():
    dial = collections.defaultdict(list)
    for lang in (l for l, f in FILES.items() if f == folder):
        for r in read(os.path.join(raw(folder), f"{lang}.tsv.gz")):
            if len(r) > 5 and r[5] in VARS:
                dial[r[4]].append(r[2])
    rows = []
    for piv, pcode in (("ita", "it"), ("eng", "en")):
        ref = collections.defaultdict(list)
        for r in read(os.path.join(raw(folder), f"{piv}-subset.tsv.gz")):
            if len(r) > 5 and r[5] == f"{piv}-000":
                ref[r[4]].append(r[2])
        for m, ds in dial.items():
            rs = ref.get(m, [])
            if not rs or len(rs) > 3 or len(ds) > 3:
                continue
            for d in ds:
                for x in rs:
                    d2, x2 = tidy(d), tidy(x)
                    if d2[:1].isupper() or x2[:1].isupper() or d2.lower() == x2.lower():
                        continue
                    rows.append((code, d2, pcode, x2, "", 0, f"panlex-{m}"))
    counts = write(os.path.join(DATA, folder, "panlex"), rows)
    total += sum(counts.values())
print(total, "pairs")
