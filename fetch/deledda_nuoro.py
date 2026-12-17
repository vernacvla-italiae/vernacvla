"""Grazia Deledda, Tradizioni popolari di Nuoro in Sardegna (Rivista delle tradizioni popolari italiane, 1893-94):
the Nuorese curses, oaths, proverbs, nicknames, lauds, poems, lullabies, laments and riddles that Deledda printed in
two columns, Nuorese on the left and her Italian on the right ("Sos benes de campana comente benin bana." / "I beni
di campana come vengono vanno."), from the hOCR of the Internet Archive scans, whose word boxes give the columns.

    python fetch/deledda_nuoro.py [<data>] [--download]

The pages of each section are those of the it.wikisource index (where the text is not transcribed yet); only those
pages are fetched, by byte range of the hOCR file. A line is in two columns when a word box in the middle of the
text block stretches over the gutter (the OCR extends each box to the next word); the left part is Nuorese and the
right part Italian. Lines that start right of the middle continue the Italian, short lines that start on the left
continue the Nuorese while an item is open, and a line across the whole block (Deledda's comments) closes the item.
An item ends also at a new number ("4. Sa die bona ... 4. Il giorno buono"). The OCR has errors: clean=0, group =
section."""
import gzip, html, json, re, sys, time, urllib.error, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
ITEM = {"I": "rivistadelletradizionipopolariitalia00annoI", "II": "rivistadelletradizionipopolariitalia00annoII"}
SECTIONS = [  # (volume, first page, last page, section), djvu pages of the it.wikisource index (leaf = page - 1)
    ("I", 662, 670, "bestemmie"), ("I", 750, 751, "giuramenti"), ("I", 829, 838, "proverbi"),
    ("I", 901, 906, "nomi"), ("II", 23, 27, "laude"), ("II", 103, 106, "poesie"),
    ("II", 227, 237, "filastrocche"), ("II", 259, 264, "berbos"), ("II", 354, 362, "superstizioni"),
    ("II", 427, 476, "indovinelli"),
]
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "sardo/deledda-nuoro"
RAW = OUT / "raw"


def get(url, rng=None, tries=4):
    """IA answers 500 or hangs now and then: retry after a pause (the download resumes from the pages it has)."""
    time.sleep(1)
    h = {"User-Agent": UA}
    if rng:
        h["Range"] = "bytes=%d-%d" % rng
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=120).read()
    except (urllib.error.URLError, TimeoutError):
        if not tries:
            raise
        time.sleep(30)
        return get(url, rng, tries - 1)


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for vol, ident in ITEM.items():
        base = f"https://archive.org/download/{ident}/{ident}"
        pi = RAW / f"pageindex-{vol}.json.gz"
        if not pi.exists():
            pi.write_bytes(get(base + "_hocr_pageindex.json.gz"))
        index = json.load(gzip.open(pi))
        for v, a, b, name in SECTIONS:
            if v != vol:
                continue
            for page in range(a, b + 1):
                fn = RAW / f"{vol}-{page:03d}.html.gz"
                if not fn.exists():
                    _, _, start, end = index[page - 1]
                    fn.write_bytes(gzip.compress(get(base + "_hocr.html", (start, end - 1))))
        print(vol, "done", file=sys.stderr)


def lines(fn):
    """[(words, x0, x1)] of one page, words = [(x0, x1, text)]."""
    s = gzip.decompress(fn.read_bytes()).decode("utf-8")
    out = []
    for l in re.findall(r'<span class="ocr_line".*?</span>\s*</span>', s, flags=re.S):
        ws = [(int(a), int(c), html.unescape(t).strip())
              for a, b, c, d, t in re.findall(r'class="ocrx_word"[^>]*title="bbox (\d+) (\d+) (\d+) (\d+)[^"]*">([^<]*)<', l)]
        ws = [w for w in ws if w[2]]
        if ws:
            out.append((ws, ws[0][0], ws[-1][1]))
    return out


def join(parts):
    s = " ".join(parts)
    s = re.sub(r"(\w)[-¬]\s+(\w)", r"\1\2", s)  # words broken at the end of a line
    return re.sub(r"\s+", " ", s).strip()


def tidy_it(t):
    """Deledda's explanations after the rendering ("... col carro. (Chi ...)") and her glosses in brackets go."""
    t = re.sub(r"\s*\[[^\]]*\]", "", t)
    t = re.sub(r"(?<=[.!?;:,])\s*\(.*$", "", t)
    return t.strip()


def wide(w):
    """The OCR box of the last word before the gutter stretches to the next column."""
    return (w[1] - w[0]) > 45 * len(w[2]) + 180


def page_items(fn):
    """[(nuorese, italian)] of one page: the two columns are read as two streams, cut into items at the numbers and
    at the lines across the block; numbered items are paired by number, unnumbered ones by order."""
    L = lines(fn)
    body = [l for l in L if len(l[0]) > 2]
    if not body:
        return []
    left = sorted(l[1] for l in body)[len(body) // 10]
    right = sorted(l[2] for l in body)[-len(body) // 10 - 1]
    width = right - left
    lo, hi = left + 0.3 * width, left + 0.7 * width
    starts = sorted(ws[k + 1][0] for ws, _, _ in L for k in range(len(ws) - 1) if wide(ws[k]) and lo < ws[k][1] < hi)
    colx = starts[len(starts) // 10] if starts else left + 0.5 * width  # the gutter; the OCR may start a box later
    streams = ([], [])  # per side: list of [number, [texts], segment]
    seg = 0

    def add(side, words):
        t = " ".join(w[2] for w in words)
        m = re.match(r"^[*%\W]{0,2}(\d{1,3})(?:\s*[.,]\s*|\s+(?=[A-ZÀ-Ü]))", t)  # "4. Sa die", stanzas "9 A cuss'amena"
        st = streams[side]
        if m or not st or st[-1][2] != seg:
            st.append([int(m[1]) if m else None, [], seg])
            t = t[m.end():] if m else t
        st[-1][1].append(t)

    for ws, x0, x1 in L:
        if len(ws) == 1 and re.fullmatch(r"\W*\d*\W*", ws[0][2]) or not lo - 0.4 * width < x0 < right:
            continue  # page numbers, running heads, marginal noise
        k = next((k + 1 for k in range(len(ws) - 1) if -50 < ws[k + 1][0] - colx < 230 and
                  (wide(ws[k]) or re.match(r"\W{0,2}\d{1,3}[.,]$", ws[k + 1][2]))), None)
        if k:
            add(0, ws[:k])
            add(1, ws[k:])
        elif x0 > colx - 60:
            add(1, ws)
        elif x1 < colx + 60 and (streams[0] and streams[0][-1][2] == seg or re.match(r"\W{0,2}\d{1,3}[.,]?$", ws[0][2])):
            add(0, ws)
        else:  # prose across the block (or a single short line): a barrier
            seg += 1
    out = []
    def numbered(st):  # a number read twice on a page (a misread one) pairs nothing
        ns = [i[0] for i in st if i[0] is not None]
        return {i[0]: i for i in st if i[0] is not None and ns.count(i[0]) == 1}
    lnum, rnum = numbered(streams[0]), numbered(streams[1])
    for n in sorted(set(lnum) & set(rnum)):
        out.append((join(lnum[n][1]), join(rnum[n][1])))
    for sg in sorted({i[2] for i in streams[0]}):
        a = [i for i in streams[0] if i[2] == sg and i[0] is None]
        b = [i for i in streams[1] if i[2] == sg and i[0] is None]
        if len(a) == len(b) and not any(i[0] is not None for i in streams[0] + streams[1] if i[2] == sg):
            out += [(join(x[1]), join(y[1])) for x, y in zip(a, b)]
    return out


EMBEDDED = re.compile(r"(?:^|\s)[•*]?\d[\d*HIl»]{0,2}\s?[.,]?\s+\S|\s[•*]\w{1,3}[.,]")


def rows():
    for vol, a, b, name in SECTIONS:
        n = 0
        for page in range(a, b + 1):
            fn = RAW / f"{vol}-{page:03d}.html.gz"
            for sar, ita in page_items(fn):
                if len(sar.split()) < 2 or not re.search(r"[a-z]", sar) or EMBEDDED.search(sar + " " + ita):
                    continue  # two items run together where the OCR lost a number
                sar, ita = re.sub(r"\s+\W?\d\W?$", "", sar), re.sub(r"\s+\W?\d\W?$", "", ita)  # note calls
                if re.match(r"\W*TRADIZIONI\b", sar):
                    continue  # the running head of the journal, read as an item
                if not (sar[:1].isupper() and ita[:1].isupper()):
                    continue  # the tail of an item whose head was lost: every item starts with a capital
                a, b = len(sar.split()), len(ita.split())
                if a + b >= 16 and not 0.6 <= a / b <= 1.7:
                    continue  # a stanza cut by the page on one side only
                n += 1
                yield "srd", sar, "it", tidy_it(ita), "", 0, f"deledda-{name}"
        print(name, n, file=sys.stderr)


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
