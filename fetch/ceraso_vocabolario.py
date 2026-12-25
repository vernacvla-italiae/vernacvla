"""Entries of Gaetano Ceraso, Vocabolario napoletano-italiano e dizionarietto dei sinonimi, 2nd ed.
(Portici, Caramiello, 1906), each Neapolitan headword or locution with the first Italian equivalent,
from the OCR of the scan of the Biblioteche di Torino on the Internet Archive.

    python fetch/ceraso_vocabolario.py <data> [--download]

An entry is "Neapolitan - Italian, synonyms. Explanation", one a line, wrapped lines joined. Only the
dictionary part is read (from "NAPOLETANO - ITALIANO" to the errata); the Italian lists of the front
matter and the "Dizionarietto dei sinonimi" (Italian only) are left out. The Italian is cut at the
first full stop, bracket or comma, the participle ending of verbs dropped ("Badare-ato" -> "Badare"), the
stress marks the author puts on Italian words removed except a final accent ("Tràpano" -> "Trapano"),
and cross-references ("vedi ...") skipped. The OCR splits the initial of some headwords ("C ecàto")
and misreads italic ones: split initials are joined and headwords with digits or odd capitals are
dropped, and so are pairs with a word unknown elsewhere in the corpus: every Italian word (3 letters
or more, accents ignored) must occur 3 times in the Italian side of the other sources, and every
Neapolitan word twice in the Neapolitan side of the other nap sources. group = initial letter, clean=0.
"""
import gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon
import collections, csv, glob

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "ceraso-vocabolario")
ID = "CerasoVocabolarioNapoletanoItaliano"
RAW = os.path.join(D, "raw", "ceraso.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())

text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
text = text[text.find("NAPOLETANO - ITALIANO"):]
text = text[:text.find("Sinonimi dicomi")]
lines = [ln.strip() for ln in text.split("\n") if ln.strip()]

START = re.compile(r"^[-‘'\"]?\s*([A-ZÀ-Ý]) ?([a-zà-ÿ'’][^-–]{0,45}?)\s+[-–]\s+(.*)$")
entries = []
for ln in lines:
    m = START.match(ln)
    if m:
        entries.append([m.group(1) + m.group(2), m.group(3)])
    elif entries:
        prev = entries[-1][1]
        entries[-1][1] = prev[:-1] + ln if prev.endswith("¬") else prev + " " + ln

# Lexicons to catch misread words: the Italian side of the other sources and the Neapolitan side
# of the other nap sources (this folder left out of both).
DATA = os.path.dirname(os.path.dirname(D))
ITLEX = italian_lexicon(DATA, exclude=[D])
NAPLEX = collections.Counter()
csv.field_size_limit(1 << 30)
for f in glob.glob(os.path.join(DATA, "*", "*", "pairs.tsv")):
    if os.path.abspath(os.path.dirname(f)) == os.path.abspath(D):
        continue
    with open(f, encoding="utf-8", errors="replace") as h:
        for line in h:
            p = line.split("\t")
            if len(p) >= 4 and p[0] == "nap":
                NAPLEX.update(w.lower() for w in WORD.findall(p[1]))


def strip_acc(w):
    return w.translate(str.maketrans("àáèéìíòóùú", "aaeeiioouu"))


ITLEX_NA = collections.Counter()
for w, c in ITLEX.items():
    ITLEX_NA[strip_acc(w)] += c
NAPLEX_NA = collections.Counter()
for w, c in NAPLEX.items():
    NAPLEX_NA[strip_acc(w)] += c


def known(s, lex, n):
    return all(lex[strip_acc(w.lower())] >= n for w in WORD.findall(s) if len(w) >= 3)


HEAD_OK = re.compile(r"[A-ZÀ-Ý]?[a-zà-ÿ'’ ]+(\s*\([a-zà-ÿ ]+\))?")
rows = []
for head, rest in entries:
    head = head.strip(" ,")
    if not HEAD_OK.fullmatch(head) or len(head) < 2:
        continue
    head = re.sub(r"\s*\(([a-zà-ÿ]+)\)$", "", head)  # article in parentheses: "M brellaro (o)"
    if re.match(r"[\[(]?\s*vedi\b", rest, re.I):
        continue
    it = re.split(r"[.;:\[(]|,\s", rest)[0].strip()
    # headwords that the OCR misreads, checked on the page images: "Casa - Casa" (p. 57), a form spelled as
    # its gloss, read as Caso, and Milo (melo) read as Mito
    if (head, it) == ("Caso", "Casa"):
        continue
    head = {"Mito": "Milo"}.get(head, head)
    it = re.sub(r"-(at[oa]|it[oa]|ut[oa]|to|so|nso|sso|a)$", "", it).strip(" ,-")
    if not re.fullmatch(r"[A-ZÀ-Ýa-zà-ÿ'’ ]+", it) or not 1 <= len(it.split()) <= 8:
        continue
    if it.lower() == head.lower():
        continue
    if not known(it, ITLEX_NA, 3) or not known(head, NAPLEX_NA, 2):
        continue
    # Ceraso marks the stress of Italian words ("Tràpano"): only a final accent is kept.
    it = re.sub(r"[àáèéìíòóùú](?=[a-zà-ÿ'’])", lambda m: strip_acc(m.group()), it)
    rows.append(("nap", head, "it", it, "", 0, head[0].upper()))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
