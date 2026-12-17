"""PanLex, Neapolitan words with their Italian equivalents: the expressions of the PanLex language variety nap-002
joined by meaning with the Italian (ita-000) expressions, from the per-language extraction of the PanLex
snapshot of 2024-03-01 on Hugging Face (cointegrated/panlex-meanings, CC0).

    python fetch/panlex_nap.py <data> [--download]

Only nap-002 is used: it is a coherent modern Neapolitan glossary with stress marks ("ventariéllo", "brezza";
"scazzecà", "stuzzicare l'appetito"). The larger nap-000 mixes Wikidata place names, Calabrian and Salentine forms
("picciùni", "preziusu") and meanings reached through synonyms ("munno", "terra"), and nap-001 and nap-003 mix
other varieties on the Italian side, so they are left out. A meaning with more than 3 Italian or 3 Neapolitan
expressions is skipped (a broad synonym set), and so are capitalized names and pairs equal on both sides.
--download keeps the Neapolitan file and only the rows of the Italian file (124 MB, read as a stream) whose
meaning occurs in it. clean=0, group = PanLex meaning id.
"""
import collections, csv, gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "panlex")
RAW = os.path.join(D, "raw")
URL = "https://huggingface.co/datasets/cointegrated/panlex-meanings/resolve/main/data/{}.tsv"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VAR = "nap-002"


def get(lang):
    return urllib.request.urlopen(urllib.request.Request(URL.format(lang), headers=UA), timeout=300)


if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    nap = get("nap").read()
    gzip.open(os.path.join(RAW, "nap.tsv.gz"), "wb").write(nap)
    meanings = {line.split(b"\t")[4] for line in nap.splitlines()[1:]}
    with gzip.open(os.path.join(RAW, "ita-subset.tsv.gz"), "wb") as out:
        for line in get("ita"):
            p = line.split(b"\t")
            if len(p) > 4 and p[4] in meanings:
                out.write(line)

nap, ita = collections.defaultdict(list), collections.defaultdict(list)
for r in csv.reader(gzip.open(os.path.join(RAW, "nap.tsv.gz"), "rt", encoding="utf-8"), delimiter="\t"):
    if len(r) > 5 and r[5] == VAR:
        nap[r[4]].append(r[2])
for r in csv.reader(gzip.open(os.path.join(RAW, "ita-subset.tsv.gz"), "rt", encoding="utf-8"), delimiter="\t"):
    if len(r) > 4:
        ita[r[4]].append(r[2])


def tidy(s):
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("‘", "'")).strip()


rows = []
for m, ns in nap.items():
    its = ita.get(m, [])
    if not its or len(its) > 3 or len(ns) > 3:
        continue
    for n in ns:
        for i in its:
            n2, i2 = tidy(n), tidy(i)
            if n2[:1].isupper() or i2[:1].isupper() or n2.lower() == i2.lower():
                continue
            rows.append(("nap", n2, "it", i2, "", 0, f"panlex-{m}"))
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
