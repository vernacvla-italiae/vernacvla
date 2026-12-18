"""The Logudorese sacred play of Giovanni Delogu Ibba (Tragedia in su isclavamentu de su sacrosantu corpus de
Nostru Sennore Iesu Christu, in the Index libri vitae, Villanova Monteleone, 1736), as reprinted by Mario Sterzi
with his literal Italian translation in the facing column (Una sacra rappresentazione in logudorese, ristampata
ed illustrata, Dresden, Gesellschaft für romanische Literatur, Band 11, 1906), from the word coordinates of the
OCR of the Internet Archive scan (Google, Harvard copy) -> sardo/sterzi-delogu-ibba.

    python fetch/sterzi_delogu_ibba.py <data> [--download]

Each page of the play has two columns: on the left the Logudorese verses (speaker labels such as "Cent.:" or
"Rub.:" set out to the left, wrapped verses indented), on the right the Italian prose, with " — " where a verse
ends. The lines are split at the middle of the text block of the page, sorted from the top, and the marginal
stage directions in braces (lines set far right of the column) are dropped; running heads, page numbers and the
signature line are dropped too. A speech starts at a line set out to the left (the lines before the first label
of a page continue the speech of the page before, on both sides); the speeches of the two columns of a page are
paired in order when they are as many and their labels agree, otherwise aligned on their lengths (Gale-Church,
_align.py) keeping the 1-1 beads whose labels agree (first letters, or both numbered soldiers). Inside a speech, when the Italian has as many
segments between dashes as the Logudorese has verses, each verse is a pair; otherwise the whole speech is one.
Only the rectos are read (see below), and a pair is dropped if a word on either side is visibly spoilt by the
OCR (SPOILT); some errors remain ("lesus" for "Iesus", "f atu"), so clean=0; group = leaf of the scan.
--download fetches the djvu.xml (gzipped) into raw/.
"""
import gzip, html, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church

ID = "unasacrarappres00ibbgoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
FIRST, LAST = 30, 117          # pages (leaves of the scan) of the play
# Only the even leaves of the scan (the rectos, odd page numbers) are used: their OCR is good
# (0.91-0.99 of the Logudorese words look like words), while on the versos, scanned with the gutter in shadow,
# the OCR spoils one word in five in ways no filter catches ("Preeiade cussu Bamben" for "Preciade cussu samben").
# a token that the OCR has spoilt: capital inside a word, digit, "ì" (not used by Delogu nor by Sterzi),
# a stray symbol, or a "fl"/"fi" ligature read inside a consonant cluster ("faofln")
SPOILT = re.compile(r"[a-zà-ù][A-Z]|\d|[ìÌ]|[^\w'’.,;:!?()\[\]/ -]|f[il][bcdfglmnpqrstvz]|[bcdfgmnpqrstvz]{4}")
LABEL = re.compile(r"^([^:;]{1,32}?)\s*[:;]\s+(.*)$")


def download(raw):
    url = f"https://archive.org/download/{ID}/{ID}_djvu.xml"
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_bytes(gzip.compress(data))


def pages(xml):
    for i, obj in enumerate(re.findall(r'(?s)<OBJECT[^>]*>(.*?)</OBJECT>', xml)):
        lines = []
        for ln in re.findall(r"(?s)<LINE>(.*?)</LINE>", obj):
            ws = [(tuple(int(v) for v in c.split(",")[:4]), html.unescape(t))
                  for c, t in re.findall(r'<WORD coords="([^"]*)">([^<]*)</WORD>', ln)]
            ws = [w for w in ws if tidy(w[1])]
            if ws:
                x0, x1 = ws[0][0][0], ws[-1][0][2]
                y = max(w[0][1] for w in ws)
                lines.append((y, x0, x1, " ".join(w[1] for w in ws)))
        yield i, lines


def tidy(s):
    s = re.sub(r"\^+\w?|■|»|«|\|", " ", s)
    return " ".join(s.split())


def column(lines, side, page):
    """[(is_label_line, is_wrap, text)] of one column, top to bottom."""
    if not lines:
        return []
    xs = sorted(x0 for _, x0, _, _ in lines)
    # verse/prose indent = the most frequent x0 (within 40 px)
    indent = max(xs, key=lambda v: sum(abs(v - w) <= 40 for w in xs))
    out = []
    for y, x0, x1, t in sorted(lines):
        t = tidy(t)
        if not t or re.fullmatch(r"[\W\d_]*", t):
            continue
        if x0 > indent + 480:      # marginal stage direction in braces
            continue
        out.append((x0 < indent - 50, side == "L" and x0 > indent + 60, t, page))
    return out


def join(lines):
    s = ""
    for t in lines:
        if s.endswith("-") and t[:1].islower():
            s = s[:-1] + t
        else:
            s = (s + " " + t).strip()
    return s


def speeches(rows):
    """Group the column rows into speeches: (label, [verses or prose lines], page); the lines before the first
    label of the page continue a speech of the page before and get the label ""."""
    out = []
    for is_label, is_wrap, t, page in rows:
        m = LABEL.match(t)
        if is_label and m:
            out.append([m.group(1), [[m.group(2)]], page])
        elif not out:
            out.append(["", [[t]], page])
        else:
            if is_wrap or not out[-1][1]:
                out[-1][1][-1].append(t)
            else:
                out[-1][1].append([t])
    return [(lab, [join(v) for v in body], page) for lab, body, page in out]


def key(label):
    k = re.sub(r"[^a-z0-9]", "", label.lower().replace("è", "e"))
    if re.match(r"\d+[a-z]*sol", k):
        return "sol"
    k = re.sub(r"\d", "", k)
    return {"ceot": "cent", "rnb": "rub", "rab": "rub", "eub": "rub", "sub": "rub"}.get(k[:3] + k[3:4], k[:3])


def same(a, b):
    ka, kb = key(a), key(b)
    return ka[:2] == kb[:2]


def pairs(sa, sb):
    """The rows of the aligned speeches of one page."""
    if len(sa) == len(sb) and all(same(a[0], b[0]) for a, b in zip(sa, sb)):
        beads = [([a], [b]) for a, b in zip(sa, sb)]
    else:
        beads, ia, ib = [], 0, 0
        for ga, gb, cost in gale_church([" ".join(v) for _, v, _ in sa], [" ".join(v) for _, v, _ in sb]):
            if len(ga) == 1 and len(gb) == 1 and cost < 8 and same(sa[ia][0], sb[ib][0]):
                beads.append(([sa[ia]], [sb[ib]]))
            ia += len(ga)
            ib += len(gb)
    rows = []
    for [(la, va, pa)], [(lb, vb, _)] in beads:
        if key(la) == "rub":           # stage directions are prose on both sides
            va = [join(va)]
        it = join(vb)
        segs = [x.strip() for x in re.split(r"\s*[—–]\s*|\s+-\s+", it) if x.strip()]
        if len(segs) == len(va) and len(va) > 1:
            rows += [("srd", a, "it", b, "", 0, f"p{pa}") for a, b in zip(va, segs)]
        else:
            rows.append(("srd", " / ".join(va), "it", " ".join(segs), "", 0, f"p{pa}"))
    return [r for r in rows if not SPOILT.search(r[1]) and not SPOILT.search(r[3])]


if __name__ == "__main__":
    data = data_dir()
    out = data / "sardo" / "sterzi-delogu-ibba"
    raw = out / "raw" / f"{ID}_djvu.xml.gz"
    if "--download" in sys.argv:
        download(raw)
    xml = gzip.decompress(raw.read_bytes()).decode("utf-8")
    rows = []
    for i, lines in pages(xml):
        if not FIRST <= i <= LAST:
            continue
        ys = [y for y, *_ in lines]
        top, bottom = min(ys), max(ys)
        body = [l for l in lines if top + 60 < l[0] and not re.search(r"Sterzi|Rappresentazione", l[3])]
        body = [l for l in body if l[0] < bottom - 20 or not re.fullmatch(r"\W*\d+\W*", l[3])]
        if not body:
            continue
        mid = (min(l[1] for l in body) + max(l[2] for l in body)) / 2
        left = [l for l in body if l[1] < mid]
        if i % 2:
            continue
        rows += pairs(speeches(column(left, "L", i)), speeches(column([l for l in body if l[1] >= mid], "R", i)))
    write(out, rows)
