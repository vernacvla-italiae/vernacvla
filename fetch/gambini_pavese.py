"""Headwords and sub-entries of the Vocabolario pavese-italiano ed italiano-pavese of Carlo Gambini (Pavia,
Fusi, 1850, public domain), from the OCR (tesseract) of the scan on the Internet Archive.

    python fetch/gambini_pavese.py <data> [--download]

Both the Pavese headword and its Italian equivalent are set in capitals (small capitals for the Italian),
then comes the definition in lower case: "BASCÒT. BISCOTTO. Pane cotto due volte."; the sub-entries of an
article follow a long dash in the same form: "— PIÀ SU. RACCOGLIERE.". The pair kept is the headword (or
sub-entry) with the first Italian synonym, both lowered: ("bascòt", "biscotto"), ("pià su", "raccogliere").
Only the Pavese-Italian part is read (the short Italian-Pavese list and the "Aggiunte e correzioni" are left
out). Left out as well: cross references ("V. ..."), the pronunciation notes ("e stretta", "e larga"), Italian
sides not mostly in capitals (the OCR mixes small capitals with lower case, and lower case after the
headword is a definition, not an equivalent), Latin binomials, sub-entries whose Pavese does not share the
first three letters of the headword (a long dash also opens a second Italian sense, "— COMBACIARE. Dicesi
..."), and pairs with an Italian word that is neither in the word list of napolux/paroleitaliane (660,000 forms,
MIT licence, kept in raw/) nor in the Italian side of at least 2 other sources of data/, j read as i (the OCR
misreads small capitals: "BIROCcCETTO"). Pavese sides with letters the OCR invents (x, y, k, w, two accented
vowels in a row) are dropped too. clean=0, group = headword. Pavia is coded lmo (western
Lombard), its dialect sharing many Emilian features.
"""
import collections, gzip, os, re, sys, time, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "data")
D = os.path.join(DATA, "lombardo", "gambini-pavese")
RAW = os.path.join(D, "raw", "gambini.txt.gz")
URL = ("https://archive.org/download/vocabolario-pavese-italiano-ed-italiano/"
       "Vocabolario_pavese_italiano_ed_italiano_djvu.txt")
WORDS = "https://raw.githubusercontent.com/napolux/paroleitaliane/master/paroleitaliane/660000_parole_italiane.txt"
WRAW = os.path.join(D, "raw", "parole_italiane.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    time.sleep(1)
    body = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()
    gzip.open(RAW, "wb").write(body)
    time.sleep(1)
    gzip.open(WRAW, "wb").write(urllib.request.urlopen(urllib.request.Request(WORDS, headers=UA), timeout=300).read())

WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")
NOTE = re.compile(r"\s*\b[eo]\s+(?:stretta|larga|aperta|chiusa)\b\.?", re.I)


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))


def italian_vocab():
    """Words of the Italian side of the other sources, with the number of folders they occur in."""
    seen = collections.defaultdict(set)
    for root, _, files in os.walk(DATA):
        if "pairs.tsv" not in files or os.path.abspath(root) == os.path.abspath(D):
            continue
        with open(os.path.join(root, "pairs.tsv"), encoding="utf-8", errors="replace") as f:
            next(f, None)
            for line in f:
                p = line.split("\t")
                if len(p) > 3 and p[2] == "it":
                    for w in WORD.findall(p[3].lower()):
                        seen[w].add(root)
    words = {w for w, s in seen.items() if len(s) >= 2}
    return words | set(gzip.open(WRAW, "rt", encoding="utf-8").read().lower().split())


ODD = re.compile(r"[xykw\d]|[àèéìòóùîû]{2}|[àèéìòóù][aeiou][àèéìòóù]|uù|ùu|iì|ìi|eè|èe|oò|òo|aà|àa")


def caps(s):
    letters = [c for c in s if c.isalpha()]
    return len(letters) >= 2 and sum(c.isupper() for c in letters) / len(letters) >= 0.75


def clean_side(s):
    s = NOTE.sub("", s)
    s = re.sub(r"[^\w'’ ,]", " ", s).replace("’", "'")
    return " ".join(s.split()).strip(" ,'")


text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
start = text.index("VOCABOLARIO PAVESE-ITALIANO")
end = text.index("AGGIUNTE E CORREZIONI", start)
body = text[start:end].split("\n")[1:]

# paragraphs: blank lines separate them; page furniture (letters, page numbers) is dropped
paras, cur = [], []
for l in body:
    l = l.strip()
    if not l:
        if cur:
            paras.append(cur)
            cur = []
        continue
    if re.fullmatch(r"[\W\d]*[A-ZÀ-Ü]?[\W\d]*|\d+\s+[A-Z]|[A-Z]\s+\d+", l):
        continue
    cur.append(l)
if cur:
    paras.append(cur)

vocab = italian_vocab()


def good_it(s):
    ws = WORD.findall(s)
    return ws and len(ws) <= 5 and all(w in vocab or w.replace("j", "i") in vocab for w in ws)


rows = []
HEAD = re.compile(r"^[\W_]*([^.]{2,60}?)\.\s+(.*)$")
for p in paras:
    t = ""
    for l in p:   # join lines, mending words hyphenated at the line end
        t = t[:-1] + l if re.search(r"\w-$", t) else (t + " " + l if t else l)
    t = re.sub(r"\s+", " ", t)
    m = HEAD.match(t)
    if not m:
        continue
    head, rest = m.groups()
    head = NOTE.sub("", head)
    if not caps(head) or len(head.split()) > 4:
        continue
    rest = NOTE.sub("", rest).lstrip(" .")
    if re.match(r"[VY]\.?\s", rest):
        continue
    heads = [fold(h) and clean_side(h).lower() for h in head.split(",")]
    heads = [h for h in heads if h]
    if not heads:
        continue
    group = heads[0]
    stem = fold(heads[0])[:3]
    mi = re.match(r"([^.]+)\.", rest)
    if mi and caps(mi.group(1)):
        it = clean_side(mi.group(1).split(",")[0]).lower()
        if good_it(it):
            for h in heads[:2]:
                if not ODD.search(h):
                        rows.append(("lmo", h, "it", it, "", 0, group))
    for sm in re.finditer(r"—\s*([^.—]{2,60}?)\.\s*([^.—]{2,80}?)\.", rest):
        x, y = sm.groups()
        if not (caps(x) and caps(y)) or re.match(r"[VY]\s", y):
            continue
        x = clean_side(x).lower()
        if ODD.search(x) or not any(fold(w).startswith(stem) for w in x.split()):
            continue
        it = clean_side(y.split(",")[0]).lower()
        if good_it(it):
            rows.append(("lmo", x, "it", it, "", 0, group))

counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
