"""Glosses of the footnotes of Luigi Molinaro Del Chiaro, Canti popolari raccolti in Napoli, con
varianti e confronti nei varii dialetti, 2nd ed. (Napoli, Lubrano, 1916): each word or phrase of the
songs with the Italian the collector gives ("(7) Màmmeta, tua madre.", "(8) Te scorna, ti rompe le
corna."), from the OCR of the scan of the University of Toronto on the Internet Archive.

    python fetch/molinaro_canti.py <data> [--download]

A note is "(n) Dialect, Italian." at the start of a line. Notes that are variants, references or
comments ("Variante:", "Cfr.", "Vedi", names of authors and places, "X per Y") are left out, the
Italian is cut at the first full stop or semicolon and must be at most 6 words, all of them found in
the Italian side of the other sources (3 times or more, so that misread words are dropped).
Notes on places and people ("una delle piazze di Napoli") and dialect forms with a word read only
once in the book (the note repeats a word of the song, so a single reading is an OCR error) are
dropped too. Comparisons with other dialects are in the body of the book, not in these notes. clean=0,
group = page of the book (from the running page numbers; the notes before the first one are on page 3).
The notes listed in DROP were found misread or not a translation on reading them, and FIX corrects
three clear misreadings.
"""
import gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "molinaro-canti")
ID = "cantipopolarirac00moliuoft"
RAW = os.path.join(D, "raw", "molinaro.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())

text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
text = re.sub(r"[ \t]+", " ", text)
FREQ = __import__("collections").Counter(w.lower() for w in WORD.findall(text))
ITLEX = italian_lexicon(os.path.dirname(os.path.dirname(D)), exclude=[D])
NOTE = re.compile(r"^\((\d+)\) ([^,\n]{2,45}), ([^\n]{2,90})$")
SKIP = re.compile(r"^(Variante|Cfr|Vedi|V\.|Canti|Canto|Questo|Questa|Dicesi|Si |È |E'|Nel |Nella |Il |La |"
                  r"Lo |Gli |Le |I |Op\.|Pag|Voi)|\d|[\[\]{}<>^\\/|*«»\"]|\bper\b")
# notes checked by eye: misread or not a translation ("Lassate", "lasciò"), and clear misreadings
DROP = {"Nnn", "Di' rane", "Lassate", "Amme", "Piideia", "E minane", "nte", "Spanto", "Cresce",
        "Ess' 'esse", "Bilie", "Sengo"}
FIX = {"l'iella": "Tiella", "Morello": "'Mbrello", "Canee": "Cauce"}
page, rows = "", []
for ln in text.split("\n"):
    ln = ln.strip()
    m = re.fullmatch(r"[—–-]\s*\W?\s*(\d{1,3})\s*[—–-]", ln)
    if m:
        page = m.group(1)
        continue
    m = NOTE.match(ln)
    if not m:
        continue
    dia, it = m.group(2).strip(" '’"), re.split(r"[.;:(]", m.group(3))[0].strip(" ,")
    if SKIP.search(dia) or len(dia.split()) > 5 or not 1 <= len(it.split()) <= 6:
        continue
    if not re.fullmatch(r"[A-Za-zà-ÿÀ-Ý'’ ,]+", it) or it[:1].isupper():
        continue
    if any(ITLEX[w.lower()] < 3 for w in WORD.findall(it) if len(w) >= 3):
        continue
    it = re.sub(r"^lo stesso che ", "", it)
    if re.match(r"(una? |presso|così|cosi|questo|questa|perchè|perché|vedi|sorta|specie|nome|detto|"
                r"dove|il popolo|ital\b|op\b|cit\b|pag\b|canzone|forse)", it) or " forse " in it:
        continue
    if sum(w[:1].isupper() for w in dia.split()) > 1 or re.search(r"[a-zà-ÿ][A-ZÀ-Ý]|^[A-Z]{2}|W ", dia):
        continue
    if any(FREQ[w.lower()] < 2 for w in WORD.findall(dia) if len(w) >= 3):   # not in the song: misread
        continue
    if dia.lower() == it.lower():
        continue
    if dia in DROP:
        continue
    rows.append(("nap", FIX.get(dia, dia), "it", it, "", 0, page or "3"))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
