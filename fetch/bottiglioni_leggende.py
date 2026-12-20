"""The Sardinian legends of Gino Bottiglioni, Leggende e tradizioni di Sardegna (testi dialettali in grafia
fonetica), Genève, Olschki, 1922 (Biblioteca dell'Archivum Romanicum II, 5): the texts of the Logudorese,
Nuorese and Campidanese localities (book pages 59-157: Berchidda, Bosa, Ozieri, Bono, Nuoro, Cagliari,
Desulo, Iglesias, Terralba and some 40 others), told by local speakers and printed in Bottiglioni's
phonetic spelling ("kustu", "ddoi", "ji") with his literal Italian in the right column.

    python fetch/bottiglioni_leggende.py [<data>] [--download]

--download fetches the hOCR of the Internet Archive scan (leggendeetradizi00bott) and keeps in
raw/words.jsonl.gz only the words of the pages wanted, with their box. On each page the words are grouped
into lines by height and split at the middle of the page into the dialect (left) and Italian (right)
column; the running head is dropped, a short centred line (a Roman numeral or a locality name) closes a text, and so is everything from the first footnote ("1) Narrata da ...")
to the foot of the page. A text runs from one Roman numeral heading to the next, across pages; its two
columns, de-hyphenated, are aligned clause by clause and merged into chunks that end a sentence on both
sides (_align.align_chunks). The Gallurese, Sassarese and Algherese texts of pages 38-58 are left out,
since those varieties have no code. The OCR is poor on the phonetic letters (c with accents, the barred
d), so clean=0; group = bottiglioni-p<book page of the text's start>.
"""
import gzip, html, json, re, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402
from _align import align_chunks  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "sardo" / "bottiglioni-leggende"
RAW = OUT / "raw" / "words.jsonl.gz"
IA = "https://archive.org/download/leggendeetradizi00bott/leggendeetradizi00bott_"
PAGES = (59, 157)
ROMAN = re.compile(r"^[IVXLCl1]{1,7}[\W\dPpr]{0,4}$")
FOOT = re.compile(r"^\W{0,2}[\d'’\-»>\]\)ij]{0,2}\)\s")
HEAD = re.compile(r"Testi\s+dialettali|Bottiglioni")


def download():
    OUT.joinpath("raw").mkdir(parents=True, exist_ok=True)
    get = lambda s: urllib.request.urlopen(urllib.request.Request(IA + s, headers={"User-Agent": UA}), timeout=300)
    pn = json.load(get("page_numbers.json"))["pages"]
    page = {p["leafNum"]: int(p["pageNumber"]) for p in pn if p.get("pageNumber", "").isdigit()}
    hocr = get("hocr.html").read().decode("utf-8")
    with gzip.open(RAW, "wt", encoding="utf-8") as out:
        for leaf, p in enumerate(re.split(r'<div class="ocr_page"', hocr)[1:], 1):
            if not PAGES[0] <= page.get(leaf, 0) <= PAGES[1]:
                continue
            for w in re.finditer(r'<span class="ocrx_word"[^>]*title="bbox (\d+) (\d+) (\d+) (\d+);[^"]*"[^>]*>'
                                 r'(.*?)</span>', p):
                x0, y0, x1, y1, s = w.groups()
                s = html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
                if s:
                    out.write(json.dumps([page[leaf], int(x0), int(y0), int(x1), int(y1), s],
                                         ensure_ascii=False) + "\n")


def lines():
    """(book page, kind, left, right) top to bottom; kind is 'num' for a Roman numeral heading, else 'text'."""
    words = {}
    for l in gzip.open(RAW, "rt", encoding="utf-8"):
        p, x0, y0, x1, y1, s = json.loads(l)
        words.setdefault(p, []).append((y0, y1, x0, x1, s))
    for p in sorted(words):
        ws = words[p]
        left_edge = min(x0 for _, _, x0, _, _ in ws)
        right_edge = max(x1 for _, _, _, x1, _ in ws)
        mid = (left_edge + right_edge) / 2
        rows = []
        for y0, y1, x0, x1, s in sorted(ws):
            yc = (y0 + y1) / 2
            row = next((r for r in rows if abs(r[0] - yc) < 25), None)
            if row is None:
                rows.append([yc, []])
                row = rows[-1]
            row[1].append((x0, x1, s))
        rows.sort()
        height = max(y1 for y0, y1, *_ in ws)
        for i, (yc, row) in enumerate(rows):
            row.sort()
            left = " ".join(s for x0, x1, s in row if (x0 + x1) / 2 < mid)
            right = " ".join(s for x0, x1, s in row if (x0 + x1) / 2 >= mid)
            full = " ".join(s for _, _, s in row)
            if i == 0 and (HEAD.search(full) or re.fullmatch(r"[\d\s.]*", full)):
                continue
            if FOOT.match(full) and yc > height * 0.4:
                break                                            # footnotes to the foot of the page
            centred = row[0][0] > left_edge + 300 and row[-1][1] < right_edge - 300 and len(row) <= 3
            if centred or (ROMAN.match(full.replace(" ", "")) and row[0][0] > left_edge + 300):
                yield p, "num", "", ""
                continue
            yield p, "text", left, right


def join(parts):
    t = " ".join(parts)
    t = re.sub(r"(\w)[-¬]\s+(\w)", r"\1\2", t)                 # hyphenated line ends
    return re.sub(r"\s+", " ", t).strip()


def texts():
    start, left, right = None, [], []
    for p, kind, l, r in lines():
        if kind == "num":
            if left and right:
                yield start, join(left), join(right)
            start, left, right = p, [], []
            continue
        if start is None:
            start = p
        if l:
            left.append(l)
        if r:
            right.append(r)
    if left and right:
        yield start, join(left), join(right)


NOTE = re.compile(r"\s?(?<![\w(])[\dlI']?\d?\)|(?<=\w)\d\)")      # footnote calls: "4)", "l)", "dommu2)"
JUNK = re.compile(r"[*^|<>{}•£$#%~_=\\]|\d{2}")
SPACED = re.compile(r"(?:\b\w\b ){4}")                       # letter-spaced titles
PAGEREF = re.compile(r"\bp\.\s*\d|\bp\.$")
ITA = set("il lo gli della dello delle che non era sono aveva hanno perchè questo questa per con nel alla "
          "più quando trovato".split())
SRD = set("su sa sos sas is ddu dd ddi kk ki ji jristu ssu ssa kun ddoi bbi est fud vud".split())


def tidy(t):
    t = NOTE.sub("", t)
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def rows():
    for p, a, b in texts():
        for x, y in align_chunks(a, b):
            x, y = tidy(x), tidy(y)
            ws = re.findall(r"\w+", x.lower())
            wi = re.findall(r"\w+", y.lower())
            if (JUNK.search(x) or JUNK.search(y) or SPACED.search(x) or SPACED.search(y) or PAGEREF.search(x + " " + y)
                    or "Narrat" in x + y or not ws or sum(w in ITA for w in ws) > max(1, len(ws) // 10)
                    or sum(w in SRD for w in wi) > max(1, len(wi) // 10)):
                continue                                         # OCR debris, or Italian run into the left column
            yield "srd", x, "it", y, "", 0, f"bottiglioni-p{p}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
