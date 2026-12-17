"""Plant names of Federico Gusumpaur, Vocabolario botanico napoletano con l'equivalente latino ed italiano
(Napoli, 1887), each Neapolitan name with its first Italian name ("Molignàna", "Petronciano"; "Milo sanguigno",
"Melo sanguigno"), from the OCR of the scan on the Internet Archive. The bird names of his 1874 vocabulary are
in gusumpaur_uccelli.py.

    python fetch/gusumpaur_botanico.py <data> [--download]

An entry is "Name s[mf]. Latin name [variety]. Italian name. Other names. Notes." on one or more lines; the lines
are joined, the Latin name is a capitalised genus and a lowercase epithet (with an optional "varietà ..." or
author up to the full stop), and the Italian is the text after it up to the first comma or full stop. The
author's stress marks on Italian words are removed but for a final accent. Cross-references ("Vedi ..."),
entries without a Latin name (the descriptive ones, "Le Morole sono i frutti ..."), names with OCR debris and
pairs with an Italian word not found in the Italian side of the other sources are left out. group = initial
letter, clean=0.
"""
import gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "gusumpaur-botanico")
ID = "GusumpaurVocabolarioBotanico"
RAW = os.path.join(D, "raw", "gusumpaur_botanico.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    import json
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/metadata/{ID}/files", headers=UA)
    name = next(f["name"] for f in json.load(urllib.request.urlopen(req, timeout=120))["result"]
                if f["name"].endswith("_djvu.txt"))
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{urllib.request.quote(name)}", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())

text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
lines = [l.strip() for l in text.split("\n") if l.strip()]
START = re.compile(r"^[A-ZÀ-Ý][\w'’\-ÀàÈèÉéÌìÒòÓóÙù ,]{1,40}?\s*[.,]?\s+(s[mf]\s*[.,]|Vedi\b)")
entries = []
for l in lines:
    if START.match(l):
        entries.append(l)
    elif entries and not l.startswith("Digitized") and not re.fullmatch(r"[—\-\s\d\W]+|[A-Z]\.?", l):
        e = entries[-1]
        entries[-1] = (e[:-1] + l) if e.endswith("-") else e + " " + l
ENTRY = re.compile(r"^([A-ZÀ-Ý][^\s,.]*(?:\s(?:de|d'|'e|'n|e|o|a|[a-zà-ÿ'’\-]+)){0,3}?)\s*[.,]?\s+s[mf]\s*[.,]\s*"
                   r"([A-Z][a-zà-ÿ]+\s+[a-zà-ÿ]+)(?:\s+(?:varietà\s+)?[\w.'\s]{0,25}?)?\s*[.,]\s*([^.,;:]+)")


def unstress(s):
    plain = str.maketrans("àáèéìíòóùú", "aaeeiioouu")
    return re.sub(r"[àáèéìíòóùú](?=[a-zà-ÿ])", lambda m: m.group().translate(plain), s)


ITLEX = italian_lexicon(os.path.dirname(os.path.dirname(D)), exclude=[D])
rows = []
for e in entries:
    m = ENTRY.match(e)
    if not m:
        continue
    nap, it = m.group(1).strip().replace("’", "'"), unstress(m.group(3).strip())
    if not re.fullmatch(r"[A-ZÀ-Ý][a-zà-ÿ'\- ]+", nap) or not re.fullmatch(r"[A-ZÀ-Ýa-zà-ÿ'’ \-]+", it):
        continue
    if any(ITLEX[w.lower()] < 1 for w in WORD.findall(it) if len(w) >= 3):   # misread Italian
        continue
    if re.search(r"[qwkxyj][^u aeiouàèéìòóù]|[a-z][A-Z]", nap) or len(it.split()) > 4 \
            or it.lower().startswith(("vedi", "è ", "il ", "la ", "si ", "pianta", "varietà")):
        continue
    rows.append(("nap", nap, "it", it, "", 0, nap[0]))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
