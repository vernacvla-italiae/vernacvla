"""PanLex, Piedmontese, Ligurian and western Lombard words with their Italian and English equivalents: the
expressions of the PanLex language varieties listed in VARS joined by meaning with the Italian (ita-000) and
English (eng-000) expressions, from the per-language extraction of the PanLex snapshot of 2024-03-01 on
Hugging Face (cointegrated/panlex-meanings, CC0). A PanLex meaning belongs to one source, so the expressions
joined by it come from the same bilingual glossary.

    python fetch/panlex_nw.py <data> [--download]

Varieties used, judged from their entries: pms-002 (a Piedmontese glossary with u for o and ü, infinitives in
-ée, "scumbinée", "scombinare"), pms-000 (mixed Piedmontese, mostly Wikidata place and person names, which the
filter below removes), lij-000 (Genoese in the spelling with â and û, "deslögiâ", "sloggiare"), lij-001 (a
western Ligurian glossary with u for o, "arevengiarse", "vendicarsi"), lij-002 (Genoese with English glosses
only), lmo-001 (an alpine Lombard glossary with infinitives in -är, "cantär"), lmo-002 (Milanese, "baggianada",
"sciocchezza") and lmo-000 (mostly names). Left out: lmo-003 (Trentino forms, "spudàr", "ciavàr"), lmo-005 and
lmo-006 (dialect forms on the Italian side), the pms-003 to pms-006 Swadesh lists (no Italian or English) and
the Francoprovençal frp-000 (the ORB spelling of Savoy and Switzerland, not the Aosta Valley). A meaning with
more than 3 expressions on either side is skipped (a broad synonym set), and so are capitalized names and pairs
equal on both sides. --download keeps each language file and only the rows of the Italian and English files
(read as a stream) whose meaning occurs in it, all gzipped in <folder>/panlex/raw. clean=0, group = PanLex
meaning id.
"""
import collections, csv, gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "data")
URL = "https://huggingface.co/datasets/cointegrated/panlex-meanings/resolve/main/data/{}.tsv"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
LANGS = {"pms": "piemontese", "lij": "ligure", "lmo": "lombardo"}  # PanLex file: folder
VARS = {"pms-000": "pms", "pms-002": "pms", "lij-000": "lij", "lij-001": "lij", "lij-002": "lij",
        "lmo-000": "lmo", "lmo-001": "lmo", "lmo-002": "lmo"}
csv.field_size_limit(10 ** 7)


def get(lang):
    return urllib.request.urlopen(urllib.request.Request(URL.format(lang), headers=UA), timeout=600)


def raw(lang):
    return os.path.join(DATA, LANGS[lang], "panlex", "raw")


if "--download" in sys.argv:
    meanings = {}
    for lang in LANGS:
        os.makedirs(raw(lang), exist_ok=True)
        body = get(lang).read()
        gzip.open(os.path.join(raw(lang), f"{lang}.tsv.gz"), "wb").write(body)
        for line in body.splitlines()[1:]:
            meanings.setdefault(line.split(b"\t")[4], set()).add(lang)
    for piv in ("ita", "eng"):
        outs = {lang: gzip.open(os.path.join(raw(lang), f"{piv}-subset.tsv.gz"), "wb") for lang in LANGS}
        for line in get(piv):
            p = line.split(b"\t")
            for lang in meanings.get(p[4], ()) if len(p) > 4 else ():
                outs[lang].write(line)
        for o in outs.values():
            o.close()


def tidy(s):
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("‘", "'")).strip()


def read(path):
    return csv.reader(gzip.open(path, "rt", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)


total = 0
for lang, folder in LANGS.items():
    dial = collections.defaultdict(list)
    for r in read(os.path.join(raw(lang), f"{lang}.tsv.gz")):
        if len(r) > 5 and VARS.get(r[5]) == lang:
            dial[r[4]].append(r[2])
    rows = []
    for piv, code in (("ita", "it"), ("eng", "en")):
        ref = collections.defaultdict(list)
        for r in read(os.path.join(raw(lang), f"{piv}-subset.tsv.gz")):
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
                    rows.append((lang, d2, code, x2, "", 0, f"panlex-{m}"))
    counts = write(os.path.join(DATA, folder, "panlex"), rows)
    total += sum(counts.values())
print(total, "pairs")
