"""The songs of Bova (Calabria, n. I-XXXVIII) in Domenico Comparetti, Saggi dei dialetti greci
dell'Italia meridionale (Pisa, 1866, public domain), each with Comparetti's Italian translation,
from the OCR of the Google scan on the Internet Archive; the songs of Terra d'Otranto of the same
book are in fetch/comparetti.py.

    python fetch/comparetti_bova.py <data> [--download]

As for the songs of Terra d'Otranto, each page prints three blocks one under the other: the text in
Latin letters, a transcription in Greek letters (noise in the OCR) and the Italian translation,
verse by verse. On each page the first block is paired with the last when they have the same
number of lines and the last is Italian, and the lines are cut into units where both verses end a
clause. The OCR has errors: clean=0.
"""
import gzip, json, os, re, sys, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "griko", "comparetti-bova")
ID = "saggideidialett00compgoog"
RAW = os.path.join(D, "raw", "comparetti.txt.gz")
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA})).read()


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    gzip.open(RAW, "wb").write(get(f"https://archive.org/download/{ID}/{name}"))

WORD = re.compile(r"[^\W\d_]+", re.U)
HEAD = re.compile(r"^[\d\s.]*[CG]ANTI\s+DI\s+B\s?[OG0]\s?VA[\d\s.]*$")   # running head "4 CANTI DI BOVA"
NUM = re.compile(r"^([XLVI]+)\.\s*$")                             # song number "XII."
IT = {"il", "la", "lo", "le", "gli", "che", "di", "del", "della", "non", "per", "con", "mi", "io",
      "è", "ed", "si", "nel", "al", "alla", "mio", "mia", "tuo", "tua", "sei", "sono", "ti"}
STOP = re.compile(r"[.!?;:]\s*[—-]?\s*$|—\s*$")

lines = [l.rstrip() for l in gzip.open(RAW, "rt", encoding="utf-8", errors="replace")]
# the first running head after the preface opens the songs, the heading of Corigliano ends them
start = next(i for i, l in enumerate(lines) if l.strip() == "CANTI DI BOVA")
end = next(i for i, l in enumerate(lines) if l.strip() == "CORIGLIANO")

pages, song, cur, blank = [], None, [[]], 0
for l in lines[start:end] + ["CANTI DI BOVA"]:
    s = l.strip()
    if HEAD.match(s):
        pages.append((song, [b for b in cur if b and not re.fullmatch(r"[\d\s.]+", b[0])]))
        cur, blank = [[]], 0
        continue
    if NUM.match(s):
        # a song may start in the middle of a page: close the page there
        pages.append((song, [b for b in cur if b and not re.fullmatch(r"[\d\s.]+", b[0])]))
        cur, blank = [[]], 0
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
    a = 0
    for i in range(len(grk)):
        if i == len(grk) - 1 or (STOP.search(it[i]) and re.search(r"[.!?;:,—-]\s*$", grk[i])):
            yield grk[a:i + 1], it[a:i + 1]
            a = i + 1


def clean(ls):
    t = " ".join(ls)
    t = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", t)
    t = re.sub(r"(?<=[a-zà-ú])y(?=[\s,.;:!?]|$)", ",", t)       # italic "solOy" = "solo,"
    t = " ".join(t.replace("—", " ").split()).strip(" -.,;:")
    return re.sub(r"\s+([,;:!?.])", r"\1", t)


GREEK = re.compile(r"[α-ωΑ-Ωά-ώ]")
rows, seen = [], set()
JUNK = re.compile(r"^[XLVIxlvir1.\s]{1,8}$")                       # a misread song number


def triples(blocks):
    """The (text, translation) pairs of a page: a page holding the end of one song and the start
    of the next has two triples of blocks; a stray last line (running head) is dropped."""
    while blocks and len(blocks[-1]) == 1:
        blocks = blocks[:-1]
    if len(blocks) % 3:
        return
    for k in range(0, len(blocks), 3):
        grk, it = blocks[k], blocks[k + 2]
        if len(grk) == len(it) + 1 and JUNK.match(grk[0]):
            grk = grk[1:]
        yield grk, it


pairs = [(song, grk, it) for song, blocks in pages if song for grk, it in triples(blocks)]
for song, grk, it in pairs:
    words = [w.lower() for w in WORD.findall(" ".join(it))]
    if len(grk) != len(it) or sum(w in IT for w in words) < 0.1 * len(words) \
            or GREEK.search(" ".join(grk + it)) \
            or sum(bool(re.match(r"\W*[A-ZÀ-Ú]", l)) for l in grk) < 0.5 * len(grk):
        continue                       # lost alignment, last block not Italian, or Greek letters
    for g, i in units(grk, it):
        g, i = clean(g), clean(i)
        ng, ni = len(WORD.findall(g)), len(WORD.findall(i))
        if not (2 <= ng <= 60 and 2 <= ni <= 70) or not (0.5 <= ni / ng <= 2.5):
            continue
        if any(c.isdigit() or c in "■|{}[]<>^\\*$%#@" for c in g + i):
            continue
        if (g, i) not in seen:
            seen.add((g, i))
            rows.append(["grk", g, "it", i, "", "0", f"Bova {song}"])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
