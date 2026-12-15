"""'L Testament Neuv de Nossëgnour Gesù-Crist tradout in lingua piemontèisa (London, 1834; the Waldensian New
Testament in Piedmontese), from the OCR of the scan of the Biblioteca civica of Turin (shelf mark G IX 1540) on the
Internet Archive, aligned by verse with the Italian Diodati 1885 and the English KJV (ebible.org, public domain).

    python fetch/testament_neuv_1834.py <data> [--download]

The OCR keeps the verse numbers at the start of the lines but not reliably the book and chapter headings, and the
running heads repeat "CAP. N." on every page. So the numbered verses are taken as a sequence of (number, text) and
aligned with the sequence of the verses of the 27 books by a monotone path (banded dynamic programming) that rewards
equal numbers and the character trigrams the two texts share (names and cognates); a verse is kept only if its number
matches and its text shares enough trigrams with the Diodati verse. The first verse of each chapter (printed without
number under a drop capital and after the chapter summary) and a verse whose text runs into a chapter heading are
left out. Page numbers, running heads and signatures are removed and words cut at the end of a line are joined (the
hyphen of an enclitic, "basé-lou", is kept), and the 1 read for the article l is fixed. OCR errors are left in: clean=0, group = book chapter.
"""
import functools, gzip, re, sys, time, unicodedata, urllib.request, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "l-testament-neuv-de-nossegneour-gesu-crist-tradout-in-lingua-piemonteisa"
OCR = "G_IX_1540_djvu.txt"
DATA = data_dir()
D = DATA / "piemontese" / "testament-neuv-1834"
VPL = {"it": "ita1885", "en": "eng-kjv"}
SHARED = DATA / "lombardo" / "bonaparte-matteo" / "raw"   # the same ebible files, downloaded by bonaparte_matteo.py
NT = "MAT MAR LUK JOH ACT ROM 1CO 2CO GAL EPH PHI COL 1TH 2TH 1TI 2TI TIT PHM HEB JAM 1PE 2PE 1JO 2JO 3JO JUD REV".split()
BAND, MIN_DICE = 400, 0.22


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()


if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    f = D / "raw" / (OCR + ".gz")
    if not f.exists():
        f.write_bytes(gzip.compress(get(f"https://archive.org/download/{IA}/{OCR}")))
    for v in VPL.values():
        if not (SHARED / f"{v}_vpl.zip").exists() and not (D / "raw" / f"{v}_vpl.zip").exists():
            (D / "raw" / f"{v}_vpl.zip").write_bytes(get(f"https://ebible.org/Scriptures/{v}_vpl.zip"))


def bible(v):
    path = SHARED / f"{v}_vpl.zip" if (SHARED / f"{v}_vpl.zip").exists() else D / "raw" / f"{v}_vpl.zip"
    out = {}
    for line in zipfile.ZipFile(path).read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"(\w{3}) (\d+):(\d+) (.*)", line)
        if m and m[1] in NT:
            out[m[1], int(m[2]), int(m[3])] = recase(re.sub(r"[\[\]]", "", m[4]).strip())
    return out


def recase(s):
    """The capitals that open a paragraph of the Diodati ("OR gli Apostoli", "E ALL'ANGELO")."""
    m = re.match(r"((?:[A-ZÀ-Ü']+\b\W*){1,3})", s)
    if not m or not re.search(r"[A-ZÀ-Ü]{2}", m[1]):
        return s
    head = re.sub(r"[A-ZÀ-Ü]{2,}", lambda w: w[0].lower(), m[1])
    return (head[:1].upper() + head[1:] + s[m.end():]) if len(s) > m.end() else s


ENCLITIC = re.compile(r"(?:s?se|lou|la|le|li|ie|je|ne|ve|me|te|ne|i|ij|lo|ia|sse|-)\b", re.I)
CAP = re.compile(r"^\W*[CG][AÀ][PF]\b")


def noise(l):
    """Page numbers, running heads, signatures, the spaced capitals of the titles."""
    s = l.strip()
    if not s or re.fullmatch(r"[\W\d]{0,8}|.{0,3}", s):
        return True
    letters = [c for c in s if c.isalpha()]
    return len(s) < 30 and sum(c.isupper() for c in letters) > 0.7 * len(letters)


def segments():
    """[(number, text, ends_at_heading)] in order: the text of each numbered line up to the next number."""
    L = gzip.decompress((D / "raw" / (OCR + ".gz")).read_bytes()).decode("utf-8").replace("\xad\n", "").split("\n")
    out, cur = [], None
    for l in L:
        s = l.strip().replace("\xad", "")
        m = re.match(r"(\d{1,2})\s+(\S.*)", s)
        if m and not noise(s):
            if cur:
                out.append(cur)
            cur = [int(m[1]), [m[2]], False]
            continue
        if cur is None:
            continue
        if CAP.match(s):
            cur[2] = True        # a running head or the heading of the next chapter: decided later
            cur[1].append("\x00")
            continue
        if noise(s):
            continue
        cur[1].append(s)
    out.append(cur)
    res = []
    for k, (n, lines, cap) in enumerate(out):
        nxt = out[k + 1][0] if k + 1 < len(out) else 0
        if cap and nxt <= n:     # the chapter ended inside this segment: keep the text before the heading
            lines = lines[:lines.index("\x00")]
        lines = [x for x in lines if x != "\x00"]
        text = ""
        for x in lines:
            if text.endswith("-") and x[:1].islower() and not ENCLITIC.match(x):
                text = text[:-1] + x
            else:
                text = (text + " " + x).strip()
        text = re.sub(r"(?<=\s)1(?=\s|[’'])|(?<=[’'])1(?=\s)", "l", " " + text)   # "a 1 ha", "’1" for the article l
        res.append((n, " ".join(text.split()), cap and nxt <= n))
    return res


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return frozenset(t[i:i + 3] for i in range(len(t) - 2))


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def align(segs, keys, it):
    """Monotone path through (segment, verse) maximising the matches of equal numbers, each worth 1 + 2 * Dice."""
    n, m = len(segs), len(keys)
    S, P = {}, {}
    for i in range(n + 1):
        lo, hi = max(0, i * m // n - BAND), min(m, i * m // n + BAND)
        for j in range(lo, hi + 1):
            if i == j == 0:
                S[0, 0] = 0.0
                continue
            best, arg = -1.0, None
            if (i - 1, j) in S and S[i - 1, j] > best:
                best, arg = S[i - 1, j], (1, 0)
            if (i, j - 1) in S and S[i, j - 1] > best:
                best, arg = S[i, j - 1], (0, 1)
            if i and j and (i - 1, j - 1) in S and segs[i - 1][0] == keys[j - 1][2]:
                v = S[i - 1, j - 1] + 1 + 2 * dice(segs[i - 1][1], it[keys[j - 1]])
                if v > best:
                    best, arg = v, (1, 1)
            if arg:
                S[i, j], P[i, j] = best, arg
    out, i, j = [], n, m
    while i or j:
        di, dj = P[i, j]
        if di and dj:
            out.append((i - 1, j - 1))
        i, j = i - di, j - dj
    return out[::-1]


it, en = bible(VPL["it"]), bible(VPL["en"])
keys = sorted(it, key=lambda k: (NT.index(k[0]), k[1], k[2]))
segs = segments()
rows, matched = [], 0
for i, j in align(segs, keys, it):
    n, text, cut = segs[i]
    k = keys[j]
    matched += 1
    if cut or k[2] == 1 or dice(text, it[k]) < MIN_DICE or not 0.5 <= len(text) / len(it[k]) <= 2:
        continue
    group = f"{k[0]} {k[1]}"
    rows.append(("pms", text, "it", it[k], "", 0, group))
    if k in en:
        rows.append(("pms", text, "en", en[k], "", 0, group))
print(len(segs), "numbered segments,", matched, "matched to a verse,", len(rows) // 2, "kept", file=sys.stderr)
write(D, rows)
