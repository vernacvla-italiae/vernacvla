"""Lombard proverbs of Bonifacio Samarani, Proverbi lombardi raccolti ed illustrati (Milano, 1858),
with the Italian rendering printed under each, from the OCR of the University of Michigan copy
scanned by Google on the Internet Archive.

    python fetch/samarani_proverbi.py <data> [--download]

Samarani marks with M the proverbs of the western group (Milanese, Lodigiano, Comasco, Pavese: lmo)
and with B those of the eastern group (Bergamasque, Brescian, Cremasco, Cremonese: lmo_east); the
unmarked ones, common to all, cannot be delimited in the OCR and are left out. Under a proverb
comes either its Italian rendering, often in rhymed verse, or a Tuscan proverb of the same sense
("Tosc."), or straight away the explanation. The paragraph after the proverb is kept as its
translation only if it is about as long as the proverb, ends a sentence, and shares the stems
(first three letters, accents removed) of at least 40% of the words of the proverb and 30% of its
own; rhymed renderings far from the words and explanations fail the test, and a rendering that
reads as Lombard (the second line of a proverb in verse) or as Latin is dropped, and so are
paragraphs holding several proverbs. The OCR misreads ö and ü and some marks: clean=0, group =
section.
"""
import gzip, os, re, sys, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "proverbilombard00samagoog"
OUT = data_dir() / "lombardo" / "samarani-proverbi"
RAW = OUT / "raw" / "samarani.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()))

MARK = re.compile(r"^(M|Jf|If|Af|Uf|il/|i/|B|lì|li)\s?[.,]\s+(?=\S)")
WEST = {"M", "Jf", "If", "Af", "Uf", "il/", "i/"}
HEADER = re.compile(r"^(\d+\s+)?[A-Z][A-Z ,'.]{4,}(\s+\S{1,4})?$")   # running heads, section titles
EXPLAIN = re.compile(r"^(Cioè|Ciò|Dicesi|Dice|È detto|Si |Questo|Questi|Quest|Ed |E |Ma |Per |Il senso|"
                     r"Significa|Vale|Vedi|Così|Cosi|Altri|Anche|Proverbio|Sono|Mostra|Insegna)")


def fold(w):
    w = unicodedata.normalize("NFD", w.lower())
    return "".join(c for c in w if not unicodedata.combining(c))


def stems(s):
    return [fold(w)[:3] for w in re.findall(r"[^\W\d_]+", s) if len(w) >= 3]


def similar(dia, it):
    a, b = stems(dia), set(stems(it))
    return sum(x in b for x in a) / len(a) if a else 0


def paragraphs():
    paras, cur, section = [], [], ""
    lines = gzip.open(RAW, "rt", encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.strip() == "I PROVERBI.")
    for l in lines[start:]:
        l = " ".join(l.split())
        if re.fullmatch(r"[IVXL]+\.", l):
            continue
        if l and HEADER.match(l) and not MARK.match(l):
            if not re.search(r"\d", l) and len(l) > 6:
                section = l.strip(" ,.").title()
            if cur:
                paras.append((section, cur)); cur = []
            continue
        if re.match(r"^\d\s", l) or re.match(r"^\d [A-Z]", l):      # footnotes at the foot of a page
            l = ""
        if not l:
            if cur:
                paras.append((section, cur)); cur = []
            continue
        cur.append(l)
    for section, p in paras:
        text = ""
        for l in p:
            text = text[:-1] + l if re.search(r"\w-$", text) else (text + " " + l).strip()
        yield section, text


def clean(s):
    s = re.sub(r"\{[^}]*\}|\([^)]*\)", " ", s)          # Samarani's glosses of single words
    s = re.sub(r"\s*—\s*e\s*$|\s*—\s*$", "", s)          # "— e": another one follows
    s = re.sub(r"[«»<>•■^*]|\s\d\b", " ", s)
    return " ".join(s.split()).strip(" ,;:")


DIALECT = re.compile(r"(?i)(?<!\w)(el|ol|on|ona|gh'?|g'|minga|pò|pii|l'è|ghe|vor|voi|se pòi|i è|tiit\w*|tut|"
                     r"de|dei|mèi|tòp|semper|nissiin|nissùn)(?!\w)")
LATIN = re.compile(r"(?i)\b(juvat|fortes|metuit|premit|homo|hominis|homini|est|quae|nihil|sunt|ubi)\b")
INNER = re.compile(r"(?:—|-|\s[eo])\s*[eo]?\s*(?:M|B|If|Jf|lì|\?)\s?[.,]\s|\s[MB]\.\s")
rows = []
ps = list(paragraphs())
for i, (section, p) in enumerate(ps[:-1]):
    m = MARK.match(p)
    if not m or INNER.search(p[m.end():]):
        continue                                       # several proverbs in one paragraph
    lang = "lmo" if m.group(1) in WEST else "lmo_east"
    dia = clean(p[m.end():])
    nxt = ps[i + 1][1]
    if MARK.match(nxt) or INNER.search(nxt) or not nxt[:1].isupper():
        continue
    tosc = re.match(r"^To[sc][ce][.,]?\s*", nxt)
    it = nxt[tosc.end():] if tosc else nxt
    it = re.split(r"\s—|\s(?=Cioè|Cosi|Così|Similmente|Questi|Questo|Vuol)", it)[0]
    it = clean(it)
    nd, ni = len(dia.split()), len(it.split())
    if not nd or not ni or EXPLAIN.match(it) or ni > 40 or not 0.6 <= ni / nd <= 1.6:
        continue
    if not re.search(r"[.!?]$", it) or similar(dia, it) < 0.4 or similar(it, dia) < 0.3:
        continue
    if DIALECT.search(it) or LATIN.search(it):
        continue                                       # the second line of a proverb in verse
    rows.append((lang, dia, "it", it, "", 0, section))
write(OUT, rows)
