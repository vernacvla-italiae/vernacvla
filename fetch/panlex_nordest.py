"""PanLex, Venetian, Friulian and Fascian Ladin words with their Italian equivalents: the expressions of the PanLex
language varieties vec-000, fur-000 and lld-000 joined by meaning with the Italian (ita-000) expressions, from the
per-language extraction of the PanLex snapshot of 2024-03-01 on Hugging Face (cointegrated/panlex-meanings, CC0).
Same reading as panlex_nap.py.

    python fetch/panlex_nordest.py <data> [--download]

lld-000 is Fascian (infinitives in -èr and -îr, "pitochèr" / "elemosinare", "tossîr" / "tossire"; about 1,200 of
its expressions are also phrases of DILF, ladino/dilf), so it is filed as lld_fassan; the small lld-001, lld-002
and lld-003 (300 words of other valleys, not labelled) are left out. A meaning with more than 3 expressions on
either side is skipped (a broad synonym set), and so are capitalized names (Wikidata place and person names) and
pairs equal on both sides. PanLex reaches many meanings through other languages, so the aggregate varieties
carry wrong links ("prosciuto" / "radioamatore", through English "ham"), Italian sides that are dialect words
("lardéllu", "vicinu") and, in fur-000, words of other languages; only pairs whose two sides share at least 30%
of their letter trigrams are kept ("niora" / "nuora", "sepolîr" / "seppellire"), and Italian sides ending in -u,
-ù, -à, a full stop (abbreviations) or an apostrophe are dropped. This keeps about a third of the joined pairs.
--download keeps the three files and only the rows of the Italian file (124 MB, read as a stream) whose meaning
occurs in them, in veneto/panlex/raw. clean=0, group = PanLex meaning id.
"""
import collections, csv, gzip, os, re, sys, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
RAW = os.path.join(DATA, "veneto", "panlex", "raw")
URL = "https://huggingface.co/datasets/cointegrated/panlex-meanings/resolve/main/data/{}.tsv"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VARS = {"vec-000": ("vec", "veneto"), "fur-000": ("fur", "friulano"), "lld-000": ("lld_fassan", "ladino")}


def get(lang):
    return urllib.request.urlopen(urllib.request.Request(URL.format(lang), headers=UA), timeout=600)


if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    meanings = set()
    for lang in ("vec", "fur", "lld"):
        b = get(lang).read()
        gzip.open(os.path.join(RAW, lang + ".tsv.gz"), "wb").write(b)
        meanings |= {line.split(b"\t")[4] for line in b.splitlines()[1:]}
    with gzip.open(os.path.join(RAW, "ita-subset.tsv.gz"), "wb") as out:
        for line in get("ita"):
            p = line.split(b"\t")
            if len(p) > 4 and p[4] in meanings:
                out.write(line)

dia = {v: collections.defaultdict(list) for v in VARS}
ita = collections.defaultdict(list)
for lang in ("vec", "fur", "lld"):
    for r in csv.reader(gzip.open(os.path.join(RAW, lang + ".tsv.gz"), "rt", encoding="utf-8"), delimiter="\t"):
        if len(r) > 5 and r[5] in VARS:
            dia[r[5]][r[4]].append(r[2])
for r in csv.reader(gzip.open(os.path.join(RAW, "ita-subset.tsv.gz"), "rt", encoding="utf-8"), delimiter="\t"):
    if len(r) > 4:
        ita[r[4]].append(r[2])


def grams(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = " " + re.sub(r"[^a-z ]", "", s) + " "
    return {s[k:k + 3] for k in range(len(s) - 2)}


def sim(a, b):
    ga, gb = grams(a), grams(b)
    return 2 * len(ga & gb) / (len(ga) + len(gb) or 1)


def tidy(s):
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("‘", "'")).strip()


for var, (code, folder) in VARS.items():
    rows = []
    for m, ns in dia[var].items():
        its = ita.get(m, [])
        if not its or len(its) > 3 or len(ns) > 3:
            continue
        for n in ns:
            for i in its:
                n2, i2 = tidy(n), tidy(i)
                if n2[:1].isupper() or i2[:1].isupper() or n2.lower() == i2.lower() or sim(n2, i2) < 0.3 \
                        or re.search(r"[uùà.']$", i2):
                    continue
                rows.append((code, n2, "it", i2, "", 0, f"panlex-{m}"))
    D = os.path.join(DATA, folder, "panlex")
    os.makedirs(D, exist_ok=True)
    counts = write(D, rows)
    print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
