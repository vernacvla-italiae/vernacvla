"""The Greek of Bova (Calabria) in Astorre Pellegrini, Il dialetto greco-calabro di Bova (Torino and
Roma, Loescher, 1880, public domain), from the OCR of the Google scan on the Internet Archive.

    python fetch/pellegrini.py <data> [--download]

Two parts of the book are read. (i) The songs (travùdia), proverbs and riddles, each numbered, in
which the Bova text is followed by Pellegrini's Italian translation verse by verse: a numbered
item whose lines split in two halves of equal length, the first Greek and the second Italian, is
aligned line by line and cut into units where both verses end a clause (as in comparetti.py).
(ii) The versions of Luke 15:11-32 and of Genesis 37 and 39-46 in the dialect of Bova (by the
priest Viola and others), numbered by verse, which are aligned with the Italian Diodati 1885 and
the English KJV (ebible.org, public domain); the chapter of the Genesis is read from its heading
or, where the OCR lost it, from the verse numbers starting again. The OCR has errors: clean=0.
"""
import gzip, io, os, re, sys, time, urllib.request, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
ID = "ildialettogreco00pellgoog"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "griko", "pellegrini")
RAW = os.path.join(D, "raw")
VPL = ("ita1885", "eng-kjv")


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read()


if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    with gzip.open(os.path.join(RAW, ID + "_djvu.txt.gz"), "wb") as f:
        f.write(get(f"https://archive.org/download/{ID}/{ID}_djvu.txt"))
    for v in VPL:
        z = zipfile.ZipFile(io.BytesIO(get(f"https://ebible.org/Scriptures/{v}_vpl.zip")))
        books = ("GEN ", "LUK ")
        txt = "".join(l for l in z.read(f"{v}_vpl.txt").decode("utf-8").splitlines(True) if l.startswith(books))
        with gzip.open(os.path.join(RAW, v + "_gen_luk.txt.gz"), "wt", encoding="utf-8") as f:
            f.write(txt)

WORD = re.compile(r"[^\W\d_]+", re.U)
IT = set("il lo la le gli i che di del della dei delle non per con mi ti io è e ed si nel al alla "
         "mio mia tuo tua quando come chi sono sei ha hai era un una uno questo questa quel quella "
         "più ma se tu lui lei egli lo suo sua tutto tutti cosa".split())
GR = set("ce to ta ti na den tos tin tu ton ego esù ene imme ise éne pu 's ja ecino ecini àrte arte "
         "jati tùndo tùndi ótu pòi ".split())
NUM = re.compile(r"^([XLVI]{1,6})\.?\s*(?:\([^)]{1,3}\)\.?)?\s*$")
PAGE = re.compile(r"^[-—–~.* ]*\d{1,3}[-—–~.* ]*$|^[-—–]\s*[\dIVXLi ]+\s*[-—–]$")
NOTE = re.compile(r"^\(\s?[\di*]{1,2}\s?\)|^\{\d\)")
STOP = re.compile(r"[.!?;:]\s*[—-]?\s*$")
JUNK = re.compile(r"[\\<>^{}|■$#@~]|\*\w|\w\*")


def lines():
    return [" ".join(l.split()) for l in gzip.open(os.path.join(RAW, ID + "_djvu.txt.gz"), "rt",
                                                   encoding="utf-8", errors="replace")]


def body(ls):
    """The lines of the text, without page numbers, running heads and footnotes."""
    out, note = [], False
    for l in ls:
        if PAGE.match(l):
            note = False
            continue
        if NOTE.match(l):
            note = True
        if note or not l:
            continue
        out.append(l)
    return out


def tidy(s):
    s = re.sub(r"\(\s?[\w*]{1,2}\s?\)|\{\d\)|\(\d\b", "", s)            # note calls "(3)", "(0"
    m = JUNK.search(s)
    if m and len(WORD.findall(s[:m.start()])) >= 3:
        s = s[:m.start()]                                                # marginalia after the verse
    return " ".join(s.split())


def italian(l):
    ws = [w.lower() for w in WORD.findall(l)]
    return sum(w in IT for w in ws) - sum(w in GR for w in ws)


def units(grk, it):
    a = 0
    for i in range(len(grk)):
        if i == len(grk) - 1 or (STOP.search(it[i]) and re.search(r"[.!?;:,—-]\s*$", grk[i])):
            yield " ".join(grk[a:i + 1]), " ".join(it[a:i + 1])
            a = i + 1


def join(s):
    s = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", s)
    return re.sub(r"\s+([,;:!?.])", r"\1", " ".join(s.split())).strip(" -—.,;:*'")


def songs(ls):
    start = next(i for i, l in enumerate(ls) if l == "TRAVUDIA")
    end = next(i for i, l in enumerate(ls) if l == "TO STAVRÓ.")
    item, cur, kind = None, [], "canti"
    for l in body(ls[start:end]) + ["I."]:
        if NUM.match(l):
            if item:
                yield kind, item, cur
            item, cur = NUM.match(l).group(1), []
            continue
        if "MUTTI" in l:                                  # the proverbs, whose n. I has no number
            if item:
                yield kind, item, cur
            kind, item, cur = "proverbi", "I", []
            continue
        if re.fullmatch(r"[A-Za-z%&\d<(]*[A-Z%&<]{3,}[A-Za-z%&\d<(]*\.?|.*[A-Z]{3,}.*[A-Z]{3,}.*", l):
            continue                                      # running heads "CANTI", "MUTTI"
        l = tidy(l)
        if len(WORD.findall(l)) >= 2 and sum(c.isalpha() for c in l) > 0.6 * len(l):
            cur.append(l)
    if item:
        yield kind, item, cur


def halves(cur, kind):
    """The (Greek, Italian) blocks of an item: 8 Greek verses and their 8 Italian ones for each
    stanza of a song, or else the first and second half of the item, or else runs of Greek lines
    followed by as many Italian lines (the proverbs)."""
    n, it = len(cur), [italian(x) > 0 for x in cur]
    size = 16 if n % 16 == 0 else n if n % 2 == 0 else 0
    if size:
        out = []
        for a in range(0, n, size):
            h = size // 2
            g, i = it[a:a + h], it[a + h:a + size]
            if sum(g) > 0.4 * h or sum(i) < 0.6 * h:
                out = []
                break
            out.append((cur[a:a + h], cur[a + h:a + size]))
        if out:
            return out
    if kind != "proverbi":
        return []
    runs, k = [], 0                                   # runs of lines of the same class
    while k < n:
        j = k
        while j < n and it[j] == it[k]:
            j += 1
        runs.append((it[k], cur[k:j]))
        k = j
    return [(g, i) for (cg, g), (ci, i) in zip(runs, runs[1:]) if not cg and ci and len(g) == len(i)]


def song_pairs(ls):
    for kind, item, cur in songs(ls):
        for g, i in halves(cur, kind):
            for a, b in units(g, i):
                a, b = join(a), join(b)
                na, nb = len(WORD.findall(a)), len(WORD.findall(b))
                if 2 <= na <= 60 and 2 <= nb <= 70 and 0.5 <= nb / na <= 2.5 \
                        and not JUNK.search(a + b) and not re.search(r"\d", a + b):
                    yield a, b, f"{kind} {item}"


ROMAN = dict(I=1, V=5, X=10, L=50)


def roman(s):
    s = s.replace("1", "I")
    return sum(-ROMAN[a] if ROMAN.get(b, 0) > ROMAN[a] else ROMAN[a] for a, b in zip(s, s[1:] + " "))


def verses(ls):
    start = next(i for i, l in enumerate(ls) if "Lue. Cap. XV" in l)
    end = next(i for i, l in enumerate(ls) if i > start and l.startswith("Per economia di spazio"))
    book, chap, prev, cur, out = "LUK", 15, 0, None, {}
    for l in body(ls[start + 1:end]):
        m = re.match(r"^[({]?(?:Genesi, )?Cap\. ([XLVI1]+)", l)
        if m:
            book, chap, prev = "GEN", roman(m.group(1)), 0
            continue
        m = re.match(r"^([\dilI]{1,3})\.{1,3}\s+(.*)", l)
        if m:
            v = int(re.sub(r"[ilI]", "1", m.group(1)))
            if v < prev - 5:                              # a chapter whose heading the OCR lost
                chap, book = chap + 1, book
            if book == "LUK" and v < prev:
                book, chap = "GEN", 37
            prev, cur = v, (book, chap, v)
            out[cur] = [m.group(2)]
        elif cur and not re.fullmatch(r"[A-ZÀ-Ú' .,]{4,}", l):
            out[cur].append(l)
    for k, ls_ in out.items():
        yield k, join(tidy(" ".join(ls_)))


def bible(v):
    out = {}
    for l in gzip.open(os.path.join(RAW, v + "_gen_luk.txt.gz"), "rt", encoding="utf-8"):
        m = re.match(r"(\w+) (\d+):(\d+) (.*)", l)
        if m:
            out[(m.group(1), int(m.group(2)), int(m.group(3)))] = re.sub(r"[\[\]]", "", m.group(4)).strip()
    return out


def main():
    ls = lines()
    rows = [("grk", a, "it", b, "", 0, g) for a, b, g in song_pairs(ls)]
    ita, eng = bible("ita1885"), bible("eng-kjv")
    for (b, c, v), text in verses(ls):
        if JUNK.search(text) or len(WORD.findall(text)) < 3:
            continue
        if (b, c, v) not in ita or not 0.6 <= len(WORD.findall(text)) / len(WORD.findall(ita[(b, c, v)])) <= 1.7:
            continue                                      # two verses run together, or a verse cut
        ref = f"{'Genesi' if b == 'GEN' else 'Luca'} {c}:{v}"
        for pivot, bib in (("it", ita), ("en", eng)):
            if (b, c, v) in bib:
                rows.append(("grk", text, pivot, bib[(b, c, v)], "", 0, ref))
    write(D, rows)


if __name__ == "__main__":
    main()
