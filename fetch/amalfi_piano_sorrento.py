"""Glosses of the footnotes of Gaetano Amalfi, Canti del popolo di Piano di Sorrento (Milano, Brigola, 1883): the
words and phrases of the folk songs of Piano di Sorrento (Naples) that the collector translates in his notes
("Chiazza, piazza.", "Vasille, baci.", "Mellechelle, bricciole."), from the OCR of the scan on the Internet
Archive.

    python fetch/amalfi_piano_sorrento.py <data> [--download]

The notes of a song are printed one after the other, each opened by "(n)" and closed by a dash; the text is cut at
every "(n)" and the first sentence of each piece of the form "Dialect, Italian." is a pair when the dialect side has
at most 4 words, each word of 3 letters or more read at least twice in the book or used by the other Neapolitan
sources, not all of them common Italian words, and the Italian side has at most 5 words, each found 3 times in the
Italian side of the other sources. Notes that give variants, compare other collections or explain customs do not
have that form or fail the checks; DROP lists the pairs found wrong on reading. clean=0, group = page.
"""
import collections, gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
D = os.path.join(DATA, "napoletano", "amalfi-piano-sorrento")
ID = "canti_del_popolo_di_piano_di_sorrento"
RAW = os.path.join(D, "raw", ID + ".txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DROP = {"Abbie", "Gno la", "Cascione", "Tene", "Chiatta", "Nio", "Chiano"}   # OCR errors or comments, found on reading

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())


def nap_lexicon():
    """Word counts of the Neapolitan side of the other nap sources."""
    c = collections.Counter()
    base = os.path.join(DATA, "napoletano")
    for f in sorted(os.listdir(base)):
        path = os.path.join(base, f, "pairs.tsv")
        if f == os.path.basename(D) or not os.path.exists(path):
            continue
        for ln in open(path, encoding="utf-8"):
            parts = ln.split("\t")
            if len(parts) > 1:
                c.update(w.lower() for w in WORD.findall(parts[1]))
    return c


text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
text = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", text).replace("’", "'")
BOOK = collections.Counter(w.lower() for w in WORD.findall(text))
ITLEX = italian_lexicon(DATA, exclude=[D])
NAPLEX = nap_lexicon()

rows, page = [], 0
for ln_block in re.split(r"\n\s*\n", text):
    for m in re.finditer(r"(?m)^\s*[—–-]?\s*(\d{1,3})\s*[—–-]\s*$|^\s*[—–-]\s*(\d{1,3})\s*$", ln_block):
        n = int(m.group(1) or m.group(2))
        if page < n <= page + 25 or (not page and n <= 20):
            page = n
    block = " ".join(ln_block.split())
    for piece in re.split(r"\(\s*[\dIl,;:]{1,2}\s*\)", block)[1:]:
        m = re.match(r"\s*([A-ZÀ-Ý'][\w' ]{1,40}?)\s*,\s*([a-zàèéìòù][a-zàèéìòù' ]{1,50}?)\s*(?:[.;]|—|$)", piece)
        if not m:
            continue
        d, i = m.group(1).strip(), re.sub(r"^qui vale ", "", m.group(2).strip())
        dw, iw = [w.lower() for w in WORD.findall(d)], [w.lower() for w in WORD.findall(i)]
        if not dw or len(dw) > 4 or not iw or len(iw) > 5 or d in DROP:
            continue
        if any(ITLEX[w] < 3 for w in iw):
            continue
        if not all(len(w) < 3 or BOOK[w] >= 2 or NAPLEX[w] >= 2 for w in dw):
            continue
        if all(ITLEX[w] >= 20 for w in dw):         # an Italian sentence of the commentary
            continue
        rows.append(("nap", d, "it", i, "", 0, f"p{page}"))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
