"""Headwords and locutions of Giuseppe Olivieri, Dizionario genovese-italiano (Genova, Ferrando, 1851,
2nd edition; public domain), from the OCR of the Google scan on the Internet Archive.

    python fetch/olivieri_genovese.py <data> [--download]

Each entry is a paragraph "Genoese headword. Italian equivalent, synonyms, definition." with the
headword in small capitals, and locutions are entries of their own ("Appunta i pumelli. Abbottonare,
affibbiare."); the pair kept is the headword or locution with the first Italian equivalent (up to the
first comma, semicolon, colon or full stop). The OCR misreads the small capitals often, so a
headword (lowercased; a capital A after lowercase letters at its end is the accented à of the
infinitives, "AppillA" = "appillà") is kept only when every letter trigram of it occurs at least 3
times in the Genoese of ligure/casaccia, ligure/frisoni and ligure/paganini-domestico; the Italian equivalent must be made of words that occur at least twice in
the Italian of the book. Cross references ("V."), grammatical notes and equivalents longer than 6
words are left out. clean=0 (OCR), group = headword.
"""
import collections, csv, gzip, json, os, re, sys, urllib.parse, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
D = os.path.join(DATA, "ligure", "olivieri-genovese")
ID = "dizionariogenov00olivgoog"
RAW = os.path.join(D, "raw", "olivieri.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    with gzip.open(RAW, "wb") as f:
        f.write(get(f"https://archive.org/download/{ID}/{urllib.parse.quote(name)}"))

# letter trigrams of the Genoese we already have
TRI = collections.Counter()
for src in ("casaccia", "frisoni", "paganini-domestico"):
    p = os.path.join(DATA, "ligure", src, "pairs.tsv")
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            for w in r["text"].lower().split():
                w = f"^{w.strip('.,;:!?')}$"
                TRI.update(w[i:i + 3] for i in range(len(w) - 2))


def genoese(s):
    for w in s.split():
        w = f"^{w}$"
        if any(TRI[w[i:i + 3]] < 3 for i in range(len(w) - 2)):
            return False
    return True


lines = [l.rstrip() for l in gzip.open(RAW, "rt", encoding="utf-8", errors="replace")]
start = next(i for i, l in enumerate(lines) if l.startswith("Abbacchin."))
paras, cur = [], []
for l in lines[start:]:
    s = l.strip()
    if not s:
        if cur:
            paras.append(" ".join(cur))
            cur = []
    elif re.fullmatch(r"[A-Z]{2,4}|\d+|\W+|\d*\s*[A-Z]{2,4}\s*\d*|.{1,2}", s):
        continue                                      # running heads ("APP 21"), page numbers
    else:
        cur.append(s)
paras.append(" ".join(cur))
paras = [re.sub(r"(\w)[-¬]\s+(\w)", r"\1\2", p) for p in paras]   # words cut at the end of a line

WORD = re.compile(r"[^\W\d_]+", re.U)
FREQ = collections.Counter(w.lower() for p in paras for w in WORD.findall(p))
L = "a-zàèéìòóùæçâêîôûüë'"
U = L.upper().replace("'", "")
HEAD = re.compile(rf"^([A-Z][{L}{U}]+(?: [{L}{U}]+){{0,4}})\. ([A-ZÀ-Ú][^.;:]*)")
rows = []
for p in paras:
    m = HEAD.match(p)
    if not m:
        continue
    head, it = m.group(1), m.group(2)
    if re.search(r"[a-zà-ü]A$", head):
        head = head[:-1] + "à"                        # the accented à read as a capital
    head = head.lower()
    if re.match(r"(?:V\.|Vedi|Lo stesso|Si dice|Dicesi|Detto|Voce|Term|Sost|Agg|Avv|Verb|Part)", it):
        continue
    it = re.split(r"[,(]", it)[0].strip()
    it = re.sub(r"\s+(?:sost|agg|avv|verb|part|fig|plur|pl|met|ass|neut|att)$", "", it)   # an abbreviation before "."
    it = it[0].lower() + it[1:]
    ws = WORD.findall(it)
    if not 1 <= len(ws) <= 6 or re.search(r"[^\w\s'’]", it) or re.search(r"[a-zà-ù][A-ZÀ-Ü]", it):
        continue
    if any(FREQ[w.lower()] < 2 or len(w) == 1 and w.lower() not in "aeiod" for w in ws):
        continue                                       # a word misread by the OCR
    if len(head) < 3 or not genoese(head) or head == it.lower():
        continue
    rows.append(("lij", head, "it", it, "", "0", head.split()[0]))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write
write(D, rows)
