"""Tommaso Pischedda, Canti popolari dei classici poeti sardi tradotti ed illustrati (Sassari, 1854): poems of the
Sardinian poets of the 18th and early 19th century, each page of Sardinian followed by a page with Pischedda's
Italian verse translation, stanza by stanza, from the OCR with word coordinates of the Internet Archive scan
(Google Books).

    python fetch/pischedda_canti.py <data> [--download]

A Sardinian page is paired with the Italian page after it, whose lines translate it line by line. The verse lines
of the two pages (numbers, running heads and footnotes dropped) are aligned in order on the letter trigrams they
share, skipping a line where the OCR split or merged one, and runs of linked lines are cut into pieces of 2 to 4
lines (at a full stop of the Sardinian when there is one); a piece is kept if its two sides share enough letter
trigrams. Pages in Gallurese or Sassarese (articles lu, la, li instead of su, sa, sos, sas, is) are left out,
since those varieties have no code yet, and so are Latin pages. Logudorese and Campidanese both go under srd. The
OCR errors stay and the translation is in verse: clean=0; group = page of the Sardinian.
--download stores only the lines with their coordinates (raw/lines.tsv.gz).
"""
import gzip, html, os, re, sys, unicodedata, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "cantipopolaride00piscgoog"
OUT = data_dir() / "sardo" / "pischedda-canti"
RAW = OUT / "raw" / "lines.tsv.gz"


def download():
    OUT.joinpath("raw").mkdir(parents=True, exist_ok=True)
    url = f"https://archive.org/download/{ID}/{ID}_djvu.xml"
    x = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600).read().decode("utf-8")
    rows = []
    for n, page in enumerate(x.split("<OBJECT")[1:]):
        for line in re.findall(r"<LINE>(.*?)</LINE>", page, re.S):
            ws = re.findall(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>(.*?)</WORD>', line, re.S)
            if ws:
                text = " ".join(html.unescape(t).strip() for *_, t in ws)
                rows.append(f"{n}\t{min(int(a[0]) for a in ws)}\t{min(int(a[3]) for a in ws)}\t{' '.join(text.split())}")
    RAW.write_bytes(gzip.compress("\n".join(rows).encode("utf-8")))


def words(s):
    return re.findall(r"[a-zàèéìòóùú']+", s.lower())


def lang(lines):
    """'srd', 'nsrd' (Gallurese or Sassarese), 'la', 'it' or ''."""
    w = words(" ".join(lines))
    if len(w) < 6 if len(lines) > 4 else len(w) < 3:
        return ""
    if sum(x.endswith(("um", "orum", "arum", "ibus", "que", "ae")) for x in w) > 0.06 * len(w):
        return "la"
    srd = sum(x.endswith(("u", "us", "os", "as", "is")) or x in ("su", "sa", "sos", "sas", "is", "de", "cun", "cum")
              for x in w)
    it = sum((x.endswith(("o", "e")) and len(x) > 2) or x in ("il", "del", "non", "della", "nel", "per", "che", "di")
             for x in w)
    if srd > it:
        north = sum(x in ("lu", "la", "li", "di") for x in w)
        south = sum(x in ("su", "sa", "sos", "sas", "is", "de") for x in w)
        return "nsrd" if north > south else "srd"
    return "it" if it > srd * 1.5 else ""


def grams(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = re.sub(r"[^a-z ]", " ", "".join(c for c in s if not unicodedata.combining(c)))
    s = " ".join(re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiouy]", "a", s)).split())
    return {s[i:i + 3] for i in range(len(s) - 2)}


def clean(s):
    s = re.sub(r"[\^•■|«»<>*]|\(\s*[\d*]\s*\)", " ", s).replace("’", "'").replace("‘", "'")
    return " ".join(s.split()).strip(" -—,.")


def verse(page):
    """The verse lines of a page, top to bottom, without numbers, page heads and footnotes."""
    out = []
    for r in sorted(page, key=lambda r: r[2]):
        if re.match(r"\s*\(?\s*[\d*Il]\s*\)", r[3]) and out:
            break                                   # footnotes to the end of the page
        if len(re.sub(r"[^A-Za-zàèìòù]", "", r[3])) >= 4 and not re.fullmatch(r"[A-Z .,'-]+", r[3]):
            out.append(clean(r[3]))
    return out


def align(a, b):
    """Monotonic alignment of two lists of lines (1-1, 1-0, 0-1) on letter-trigram overlap; the 1-1 links."""
    ga, gb = [grams(x) for x in a], [grams(y) for y in b]
    n, m, skip = len(a), len(b), -0.15
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if i == j == 0:
                continue
            cands = []
            if i and j:
                s = len(ga[i - 1] & gb[j - 1]) / max(1, min(len(ga[i - 1]), len(gb[j - 1])))
                cands.append((best[i - 1][j - 1] + s, (i - 1, j - 1)))
            if i:
                cands.append((best[i - 1][j] + skip, (i - 1, j)))
            if j:
                cands.append((best[i][j - 1] + skip, (i, j - 1)))
            best[i][j], back[i][j] = max(cands)
    links, i, j = [], n, m
    while i or j:
        pi, pj = back[i][j]
        if pi == i - 1 and pj == j - 1:
            links.append((i - 1, j - 1))
        i, j = pi, pj
    return links[::-1]


def chunks(a, b):
    """Runs of consecutive 1-1 links cut at a full stop of the Sardinian (2 lines at least) or at 4 lines."""
    out, cur = [], []
    for i, j in align(a, b):
        if cur and (i != cur[-1][0] + 1 or j != cur[-1][1] + 1):
            out.append(cur)
            cur = []
        cur.append((i, j))
        if len(cur) >= 4 or len(cur) >= 2 and re.search(r"[.!?;:]$", a[i]):
            out.append(cur)
            cur = []
    out.append(cur)
    return [[(a[i], b[j]) for i, j in c] for c in out if len(c) >= 2]


def rows():
    pages = {}
    for line in gzip.decompress(RAW.read_bytes()).decode("utf-8").split("\n"):
        n, x, y, t = line.split("\t")
        pages.setdefault(int(n), []).append((int(n), int(x), int(y), t))
    for n in sorted(pages):
        if n + 1 not in pages:
            continue
        a, b = pages[n], pages[n + 1]
        if lang([r[3] for r in a]) != "srd" or lang([r[3] for r in b]) != "it":
            continue
        for c in chunks(verse(a), verse(b)):
            x, y = [p for p, _ in c], [q for _, q in c]
            g1, g2 = grams(" ".join(x)), grams(" ".join(y))
            if lang(x) == "srd" and lang(y) == "it" and len(g1 & g2) / max(1, min(len(g1), len(g2))) >= 0.35:
                yield "srd", " / ".join(x), "it", " / ".join(y), "", 0, f"p{n}"


if "--download" in sys.argv:
    download()
write(OUT, list(rows()))
