"""Egidio Bellorini, Canti popolari amorosi raccolti a Nuoro (Bergamo, 1893): 718 love songs of Nuoro (mutos,
battorinas and other canthoneddas) and the mutos of two local poets in appendix, numbered, with a literal prose
translation of each song at the end of the volume, from the OCR of the Internet Archive scan.

    python fetch/bellorini_nuoro.py <data> [--download]

The songs are read from the OCR lines with their coordinates: the footnotes, set in a smaller type at the foot of
the page, are cut where the first note starts, the left column (told apart by the widest gap between the starts of
the lines) is read before the right one, and a song runs from its
number ("365 .") to the next; headings in capitals and page numbers are dropped. The translation is read from the
plain OCR, where each song starts with its number ("12. - Dentro di Capparedda — (che ne) vedo un moro ...") and
the verse lines are separated by dashes ("—", "=" before the repeated first line, which the OCR also reads as "zz",
"rz", "_"). A number misread by the OCR is
taken as the one after the previous song. A pair is a whole song with its translation, kept when the translation has
as many lines as the song, give or take one, and shares enough letter trigrams with it (below a high bar, more than
with the songs before and after: a check on the numbering). As Bellorini explains, words in round brackets are literal and better
left out, and words in square brackets are added for the Italian; the brackets are resolved that way. OCR errors stay:
clean=0; group = song number.
"""
import gzip, html, os, re, sys, unicodedata, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "bellorinicantipopolariamorosi"
BASE = f"https://archive.org/download/{ID}/BelloriniCantiPopolariAmorosi"
OUT = data_dir() / "sardo" / "bellorini-nuoro"
RAW_LINES = OUT / "raw" / "lines.tsv.gz"
RAW_TEXT = OUT / "raw" / "djvu.txt.gz"


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600).read()


def download():
    OUT.joinpath("raw").mkdir(parents=True, exist_ok=True)
    x = get(BASE + "_djvu.xml").decode("utf-8")
    rows = []
    for n, page in enumerate(x.split("<OBJECT")[1:]):
        w = re.search(r'width="(\d+)"', page)[1]
        for line in re.findall(r"<LINE>(.*?)</LINE>", page, re.S):
            ws = re.findall(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>(.*?)</WORD>', line, re.S)
            if ws:
                hs = sorted(int(a[1]) - int(a[3]) for a in ws)
                text = " ".join(html.unescape(t).strip() for *_, t in ws)
                rows.append(f"{n}\t{w}\t{min(int(a[0]) for a in ws)}\t{min(int(a[3]) for a in ws)}\t"
                            f"{hs[len(hs) // 2]}\t{' '.join(text.split())}")
    RAW_LINES.write_bytes(gzip.compress("\n".join(rows).encode("utf-8")))
    RAW_TEXT.write_bytes(gzip.compress(get(BASE + "_djvu.txt")))


NUM = re.compile(r"\s*([\dSIlO]{0,2}\d[\dSIlO]{0,2})\s*[.,]\s*(\(.{0,4}\))?\s*$")


def numbered(items):
    """{song number: body} from (number as read by the OCR, body) in order. S, O, I, l are read as 5, 0, 1; a
    number out of sequence (not within 5 of the previous one, and not followed by the next two) is taken as the one
    after the previous song, unless the next number is that one, in which
    case it was no song number (a misread line) and its body goes with the previous song."""
    def val(tok):
        tok = tok.translate(str.maketrans("SOIl", "5011"))
        return int(tok) if tok.isdigit() else None
    out, prev = {}, 0
    for k, (tok, body) in enumerate(items):
        n = val(tok)
        after = [val(t) for t, _ in items[k + 1:k + 3]]
        if n is not None and n > prev and after == [n + 1, n + 2]:
            pass                                        # two numbers in sequence after it: a gap in the book
        elif n is None or not prev < n <= prev + 5:
            nxt = val(items[k + 1][0]) if k + 1 < len(items) else None
            if nxt == prev + 1 and prev in out:
                out[prev] = out[prev] + body
                continue
            n = prev + 1
        out[n], prev = body, n
    return out


def songs():
    pages = {}
    for line in gzip.decompress(RAW_LINES.read_bytes()).decode("utf-8").split("\n"):
        n, w, x, y, h, t = line.split("\t")
        pages.setdefault(int(n), []).append((int(w), int(x), int(y), int(h), t))
    seq = []
    for n in sorted(pages):
        p = pages[n]
        if any("TRADUZIONE DEI MUTOS" in r[4] for r in p):
            break
        hs = sorted(r[3] for r in p)
        med = hs[len(hs) // 2]
        notes = [r[2] for r in p if re.match(r"\s*\(\s*[\dIl]{1,2}\s*[)>]", r[4]) and r[3] < 0.9 * med]
        cut = min(notes, default=10 ** 6)
        body = sorted((r for r in p if r[2] < cut), key=lambda r: r[2])
        if body and NUM.match(body[0][4]):
            body = body[1:]                             # the page number
        xs = sorted(r[1] for r in body)
        gap, mid = max(((b - a, (a + b) / 2) for a, b in zip(xs, xs[1:])), default=(0, 0))
        mid = mid if gap > 150 else 10 ** 6             # the columns are told apart by the widest gap in x
        seq += [r for r in body if r[1] < mid] + [r for r in body if r[1] >= mid]
    items, started = [], False
    for r in seq:
        t = r[4]
        m = NUM.match(t)
        if m:
            if not started and m[1] != "1":
                continue
            started = True
            items.append((m[1], []))
            continue
        if not items or re.fullmatch(r"[A-Z0-9 .,;:'’!?()\-—]+", t) or re.match(r"\s*[—-]\s*\d+\s*[—-]", t):
            continue
        t = re.sub(r"\(\s*[\dIl]{1,2}\s*[)>]?|[■•*]", " ", t).replace("’", "'")
        t = " ".join(t.split()).strip(" ,")
        if len(re.sub(r"[^A-Za-zàèìòù]", "", t)) >= 3 and len(t) <= 50 and not re.match(r"[|(]|Cfr|V\. ", t):
            items[-1][1].append(t)
    return numbered(items)


def translations():
    text = gzip.decompress(RAW_TEXT.read_bytes()).decode("utf-8")
    text = text[text.index("TRADUZIONE DEI MUTOS"):]
    text = text[:text.index("AGGIUNTE E CORREZIONI")]
    text = re.sub(r"AVVERTENZA.*?dubbia\.", " ", text, flags=re.S)
    keep = []
    for line in text.split("\n"):
        s = line.strip()
        if not s or re.fullmatch(r"[—-]\s*\d+\s*[—-]", s) or re.fullmatch(r"[A-ZÀÈÌÒÙ' .,;:!?’\-]+|[a-z ]+", s) \
                and not re.search(r"[—=]", s):
            continue
        keep.append(s)
    text = "\n".join(keep)
    text = re.sub(r"[¬-]\n(?=[a-zàèìòù])", "", text)
    text = " ".join(text.split())
    parts = re.split(r"(?:^|\s)([\dIlSO]{0,2}[\dIl][\dIlSO]{0,2})\s?[.\-]\s*-\s", text)
    return numbered([(tok, " " + body) for tok, body in zip(parts[1::2], parts[2::2])])


def italian(t):
    t = re.sub(r"\(\?\)|\([^()]*\)", " ", t)
    t = re.sub(r"\[([^\]]*)\]", r"\1", t)
    lines = [" ".join(x.split()).strip(" ,.;:") for x in re.split(r"\s[—=]\s?|\s?[—=]\s|:=|z=|i=|\s(?:zz|rz|r=|re:|_)\s", t)]
    return [x for x in lines if re.search(r"[a-z]{2}", x)]


def grams(s):
    """Letter trigrams with accents dropped, every vowel as "a" and doubled letters single."""
    s = unicodedata.normalize("NFD", s.lower())
    s = re.sub(r"[^a-z ]", " ", "".join(c for c in s if not unicodedata.combining(c)))
    s = " ".join(re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiouy]", "a", s)).split())
    return {s[i:i + 3] for i in range(len(s) - 2)}


def rows():
    tr = {n: italian(t) for n, t in translations().items()}
    sg = songs()
    g_s = {n: grams(" ".join(v)) for n, v in sg.items()}
    g_t = {n: grams(" ".join(v)) for n, v in tr.items()}

    def sim(a, b):
        return len(a & b) / max(1, min(len(a), len(b)))
    for n, lines in sorted(sg.items()):
        if n not in tr or len(lines) < 2 or abs(len(tr[n]) - len(lines)) > 1:
            continue
        s0 = sim(g_s[n], g_t[n])
        near = [sim(g_s[n], g_t[m]) for m in (n - 1, n + 1) if m in g_t]
        near += [sim(g_s[m], g_t[n]) for m in (n - 1, n + 1) if m in g_s]
        if s0 >= 0.45 or s0 >= 0.35 and s0 > max(near, default=0):
            yield "srd", " / ".join(lines), "it", " / ".join(tr[n]), "", 0, str(n)


if "--download" in sys.argv:
    download()
write(OUT, list(rows()))
