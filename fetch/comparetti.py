"""The Griko songs of Terra d'Otranto in Domenico Comparetti, Saggi dei dialetti greci dell'Italia
meridionale (Pisa, 1866, public domain), each with Comparetti's Italian translation, from the OCR
of the Google scan on the Internet Archive.

    python fetch/comparetti.py <data> [--download]

The book prints each page of a song three times, one block under the other: the Griko text in Latin
letters, a transcription in Greek letters (which the OCR turns into noise) and the Italian
translation, verse by verse. Only the songs of Corigliano, Martano and Calimera (n. XXXIX-XLIII)
are read; those of Bova (Calabria, n. I-XXXVIII) and the two letters in prose from Calimera (n.
XLIV-XLV, whose lines do not correspond) are left out. On each page the first block is paired with
the last when they have the same number of lines, and the lines are cut into units where both
verses end a clause. The OCR has errors: clean=0.
"""
import json, os, re, sys, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "griko", "comparetti")
ID = "saggideidialett00compgoog"
RAW = os.path.join(D, "raw", "comparetti.txt")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{name}", RAW)

WORD = re.compile(r"[^\W\d_]+", re.U)
PLACES = {"COR": "Corigliano", "MART": "Martano", "LIM": "Calimera", "CAHM": "Calimera"}
HEAD = re.compile(r"^[\d\s.e]*[A-ZÀ-Ú. ]{6,}[\d\s.]*$")      # running head "46 CORIGLIANO"
NUM = re.compile(r"^([XLVI]+)\.\s*$")                          # song number "XL."
IT = {"il", "la", "lo", "le", "gli", "che", "di", "del", "della", "non", "per", "con", "mi", "io",
      "è", "ed", "si", "nel", "al", "alla", "mio", "mia", "tuo", "tua"}
STOP = re.compile(r"[.!?;:]\s*[—-]?\s*$|—\s*$")

lines = [l.rstrip() for l in open(RAW, encoding="utf-8", errors="replace")]
start = next(i for i, l in enumerate(lines) if l.strip() == "CORIGLIANO")
end = next(i for i, l in enumerate(lines) if l.strip() == "NOTE")

# pages: the running heads split the text; a page is a list of blocks (runs of lines separated by
# two or more blank lines), a block a list of lines
pages, place, song, cur, blank = [], None, None, [[]], 0
for l in lines[start:end] + ["END HEAD"]:
    s = l.strip()
    if HEAD.match(s) and not NUM.match(s):
        pages.append((place, song, [b for b in cur if b and not re.fullmatch(r"[\d\s.]+", b[0])]))
        cur, blank = [[]], 0
        for k, v in PLACES.items():
            place = v if k in s.upper() else place
        continue
    if NUM.match(s):
        song = NUM.match(s).group(1)
        continue
    if not s:
        blank += 1
        continue
    if blank >= 2:
        cur.append([])
    blank = 0
    cur[-1].append(s)


def units(grk, it):
    """Cut two verse blocks of equal length where both lines end a clause."""
    a = b = 0
    for i in range(len(grk)):
        if i == len(grk) - 1 or (STOP.search(it[i]) and re.search(r"[.!?;:,—-]\s*$", grk[i])):
            yield grk[a:i + 1], it[b:i + 1]
            a = b = i + 1


def clean(ls):
    t = " ".join(ls)
    t = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", t)
    t = " ".join(t.replace("—", " ").split()).strip(" -.,;:")
    return re.sub(r"\s+([,;:!?.])", r"\1", t)


rows, seen = [], set()
for place, song, blocks in pages:
    if not place or len(blocks) < 3:
        continue
    grk, it = blocks[0], blocks[-1]
    words = [w.lower() for w in WORD.findall(" ".join(it))]
    if len(grk) != len(it) or sum(w in IT for w in words) < 0.1 * len(words) \
            or sum(bool(re.match(r"\W*[A-ZÀ-Ú]", l)) for l in grk) < 0.5 * len(grk):
        continue                       # lost alignment, last block not Italian, or prose
    for g, i in units(grk, it):
        g, i = clean(g), clean(i)
        ng, ni = len(WORD.findall(g)), len(WORD.findall(i))
        if not (2 <= ng <= 60 and 2 <= ni <= 70) or not (0.5 <= ni / ng <= 2.5):
            continue
        if sum(c.isdigit() or c in "■|{}[]<>^\\*" for c in g + i) > 0:
            continue
        if (g, i) not in seen:
            seen.add((g, i))
            rows.append(["grk", g, "it", i, "", "0", f"{place} {song}"])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
