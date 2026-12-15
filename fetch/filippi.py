"""Corsican sentences and sayings with their French translation, from J. M. Filippi, Recueil de
sentences et dictons usités en Corse avec traduction et lexique (Paris, 1906), OCR of the Toronto
scan on the Internet Archive -> corso/filippi-sentences.

    python fetch/filippi.py <data> [--download]

The collection writes one saying a line, "Corsican — French" ("Manghia u to stentu — Mange ton
gain"), with the end of a long saying on the following lines. A line holding a long dash opens a
new pair unless the open pair has no dash yet (the Corsican ran over the line); lines without a
dash continue the open pair. Only the sayings are taken, not the lexicon that follows them (single
words). Pairs with characters the OCR misread (digits, brackets) are left out, but misreadings
remain on both sides: clean=0, group = page.
"""
import gzip, json, os, re, sys, time, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "corso", "filippi-sentences")
ID = "recueildesentenc00filiuoft"
RAW = os.path.join(D, "raw", ID + "_djvu.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    time.sleep(1)
    url = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    with open(RAW, "wb") as f:
        f.write(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()))

DASH = re.compile(r"\s+[—–]+\s+|\s+-{2,}\s+")
lines = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read().splitlines()
start = next(i for i, l in enumerate(lines) if l.startswith("U  sole  luce"))
end = next(i for i, l in enumerate(lines) if i > start and l.strip() == "LEXIQUE")

entries, page = [], 1
body = []
for l in lines[start:end]:
    l = " ".join(l.split())
    m = re.fullmatch(r"[—–-]+\s*(\d+)\s*[—–-]*", l)
    if m:
        page = int(m.group(1))
    elif l and re.search(r"[^\W\d_]{2}", l):
        body.append((l, page))
dashed = lambda s: bool(DASH.search(" " + s + " "))
for k, (l, page) in enumerate(body):
    nxt = body[k + 1][0] if k + 1 < len(body) else ""
    opened = entries and dashed(entries[-1][0])
    if dashed(l) and not l.startswith(("—", "–")):
        new = not entries or opened                   # else the Corsican of the open pair ran over
    else:                                             # a saying whose Corsican runs over the line
        new = bool(opened and not dashed(l) and (l[:1].isupper() or l[:1] == "'")
                   and re.search(r"[.!?]$", entries[-1][0]) and dashed(nxt) and not nxt[:1].isupper())
    if new or not entries:
        entries.append([l, page])
    else:
        prev = entries[-1][0]
        entries[-1][0] = prev[:-1] + l if re.search(r"[^\W\d_]-$", prev) else prev + " " + l


def clean(s):
    s = s.replace("’", "'").replace("\\»", "").replace("\\", "")
    s = re.sub(r"\s+([,;:.!?])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip(" ,;-—")


rows, seen = [], set()
for text, page in entries:
    parts = DASH.split(" " + text + " ")
    if len(parts) != 2:
        continue                                      # no dash, or two pairs run together
    co, fr = re.sub(r"^[^\w']+", "", clean(parts[0])), clean(parts[1])
    # frequent misreadings of the French side: "Tautre" (l'autre), "Ics" (les), "el" (et), "lls" (Ils)
    fr = re.sub(r"(?<= )T(?=[aeiouéèêh][a-zéèêàù])", "l'", fr)
    fr = re.sub(r"\bIcs\b", "les", re.sub(r"\bel\b", "et", re.sub(r"^lls\b", "Ils", fr)))
    if re.search(r"ii|[a-zà-ÿ][A-ZÀ-Ý]|\b(?:[b-zB-HJ-Z]|[^\W\d_]{1,2}\.)\s", fr.replace(" y ", " ")):
        continue                                      # letters the OCR could not read
    if len(re.findall(r"[^\W\d_]+", co)) < 2 or len(re.findall(r"[^\W\d_]+", fr)) < 2:
        continue
    if re.search(r"[\d\[\]{}|<>*#@^~_=+/»«■•]", co + fr) or not 1 / 2.5 <= len(co) / len(fr) <= 2.5:
        continue
    if (co, fr) in seen:
        continue
    seen.add((co, fr))
    rows.append(["cos", co, "fr", fr, "", "0", f"p{page}"])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
