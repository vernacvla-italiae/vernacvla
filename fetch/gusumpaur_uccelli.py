"""Bird names of Federico Gusumpaur, Vocabolario ornitologico napolitano-italiano ad uso de'
cacciatori (Napoli, 1874), each Neapolitan name with its first Italian name ("Cardìllo",
"Cardellino"; "Capotortièllo", "Torcicollo"), from the OCR of the Google scan on the Internet Archive.

    python fetch/gusumpaur_uccelli.py <data> [--download]

An entry is "Name s[mf]. Latin binomial Author. Italian name, other names." on one or more lines; the
lines are joined, the Italian is the text after the authority of the Latin name up to the first comma
or full stop, and the author's stress marks on Italian words are removed but for a final accent.
Cross-references ("Vedi ...") and notes are left out, and so are names with OCR debris (digits,
symbols, capitals inside a word) and
pairs with an Italian word not found in the Italian side of the other sources. group = initial letter, clean=0.
"""
import gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "gusumpaur-uccelli")
ID = "vocabolarioorni00gusugoog"
RAW = os.path.join(D, "raw", "gusumpaur.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())

text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
lines = [l.strip() for l in text.split("\n") if l.strip()]
# Entries: a line opening with a capitalised name followed by "s[mf]" or "Vedi" starts a new one.
START = re.compile(r"^[A-ZÀ-Ý][\w'’\-ÀàÈèÉéÌìÒòÓóÙù ,]{1,40}?\s+(s[mf]\s*[.,]|Vedi\b)")
entries = []
for l in lines:
    if START.match(l):
        entries.append(l)
    elif entries and not l.startswith("Nota") and not re.fullmatch(r"[—\-\s\d]+", l):
        e = entries[-1]
        entries[-1] = (e[:-1] + l) if e.endswith("-") else e + " " + l
ENTRY = re.compile(r"^([A-ZÀ-Ý][^\s,]*(?:\s(?:de|'e|'n|e|o|a|[a-zà-ÿ'’\-]+)){0,3}?)\s+s[mf]\s*[.,]\s*"
                   r"(?:È\s|É\s)?([A-Z][a-zà-ÿ]+\s+[a-zà-ÿ]+)\s+([A-Z][\w']{0,8})\s*[.,]\s*([^.,;]+)")


def unstress(s):
    plain = str.maketrans("àáèéìíòóùú", "aaeeiioouu")
    return re.sub(r"[àáèéìíòóùú](?=[a-zà-ÿ])", lambda m: m.group().translate(plain), s)


ITLEX = italian_lexicon(os.path.dirname(os.path.dirname(D)), exclude=[D])
rows = []
for e in entries:
    m = ENTRY.match(e)
    if not m:
        continue
    nap, it = m.group(1).strip(), unstress(m.group(4).strip())
    if not re.fullmatch(r"[A-ZÀ-Ý][a-zà-ÿ'’\- ]+", nap) or not re.fullmatch(r"[A-ZÀ-Ýa-zà-ÿ'’ ]+", it):
        continue
    if any(ITLEX[w.lower()] < 1 for w in WORD.findall(it) if len(w) >= 3):   # misread Italian
        continue
    if re.search(r"[qwkxyj]{1}[^u aeiouàèéìòóù]|[a-z][A-Z]", nap):
        continue
    if len(it.split()) > 4 or it.lower().startswith(("vedi", "è ", "il ", "la ")):
        continue
    rows.append(("nap", nap, "it", it, "", 0, nap[0]))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
