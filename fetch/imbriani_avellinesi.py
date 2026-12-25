"""Glosses of the footnotes of [Vittorio Imbriani], Canti popolari avellinesi (Napoli, 1874, signed "V. I."): the
words and phrases of the folk songs of Avellino that the collector translates in his notes ("Nisciuna, nessuna.",
"Chiagnenno, piangendo.", "Pupella 'nzuccarata, figurina di zucchero."), from the OCR of the Google scan on the
Internet Archive.

    python fetch/imbriani_avellinesi.py <data> [--download]

A note opens with "(n)" at the start of a line and runs to the next note, an empty line or the page number; it is
cut into sentences, and a sentence "Dialect, Italian." is a pair when the dialect side has at most 4 words, each
word of 3 letters or more read at least twice in the book (once in the song, once in the note: a single reading is
an OCR error), not all of them common Italian words, and the Italian side has at most 5 words, each found 3 times
in the Italian side of the other sources. The notes are mostly comparisons with other collections and quotations
of Basile, Cortese and the Galiani dictionary, which these checks leave out; DROP lists the pairs found wrong on
reading. clean=0, group = "avellinesi".
"""
import collections, gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
D = os.path.join(DATA, "napoletano", "imbriani-avellinesi")
ID = "cantipopolariav00igoog"
RAW = os.path.join(D, "raw", ID + ".txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DROP = {"Prièviti e prièvoti", "'Ncredenza", "Vascio"}   # "plurale", "a credilo"; "lasso", misread

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())

text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
text = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", text)
BOOK = collections.Counter(w.lower() for w in WORD.findall(text))
ITLEX = italian_lexicon(DATA, exclude=[D])

notes, cur = [], None
for ln in text.split("\n"):
    ln = " ".join(ln.split())
    m = re.match(r"^\(\s*[0-9Il]{1,2}\s*\)\s*(.*)", ln)
    if m:
        if cur:
            notes.append(cur)
        cur = m.group(1)
    elif cur is not None:
        if not ln or re.match(r"^[—–-]", ln) or "Digitized" in ln:
            notes.append(cur)
            cur = None
        else:
            cur += " " + ln
rows = []
for n in notes:
    for s in re.split(r"(?<=[.;])\s+", n):
        m = re.fullmatch(r"([A-ZÀ-Ý'][\w'’ ]{1,40}?), ([a-zàèéìòù][a-zàèéìòù' ]{1,50}?)[.;]", s.strip())
        if not m:
            continue
        d, i = m.group(1).strip().replace("’", "'"), m.group(2).strip()
        dw, iw = [w.lower() for w in WORD.findall(d)], [w.lower() for w in WORD.findall(i)]
        if len(dw) > 4 or len(iw) > 5 or d in DROP:
            continue
        if any(ITLEX[w] < 3 for w in iw) or any(BOOK[w] < 2 for w in dw if len(w) >= 3):
            continue
        if all(ITLEX[w] >= 20 for w in dw):         # an Italian sentence of the commentary
            continue
        rows.append(("nap", d, "it", i, "", 0, "avellinesi"))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
