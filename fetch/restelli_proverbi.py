"""Proverbs and proverbial phrases of Eugenio Restelli, I proverbi milanesi raccolti, ordinati e spiegati, coll'aggiunta
delle frasi e de' modi proverbiali più in uso nel dialetto milanese (Milano, 1885, public domain), from the word
coordinates of the OCR of the University of Toronto scan on the Internet Archive (_djvu.xml).

    python fetch/restelli_proverbi.py [<data>] [--download]

The book has two layouts, told apart page by page from the coordinates.
(i) The proverbs: each Milanese proverb starts at the left margin of the page, its wrapped lines and its variants
    (joined by "— e", "— o") are indented by about 100 pixels, and the Italian equivalent or explanation, when there
    is one, is indented by about 250 pixels under the proverb it belongs to. The Italian is paired with the last
    proverb above it and with the variants chained to that proverb by "— e"/"— o"; proverbs with no Italian of
    their own are left out.
(ii) The phrases (the second part): Milanese phrase in the left column and Italian in the right one, on the same
    lines; the right column starts where the lines holding only Italian start, and a run of spaces in the OCR marks
    the gap between the columns.
The Italian goes up to the first " — " (what follows is a Latin or Tuscan parallel or a comment) and to the first
full stop; Italian sides that are an explanation ("Dicesi di chi...", "Si dice...", "Modo ironico...") are left out.
The OCR has errors, so the pairs are not clean; group = page of the scan.
"""
import gzip, html, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

ID = "iproverbimilanes00rest"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "lombardo" / "restelli-proverbi"
RAW = D / "raw" / f"{ID}_djvu.xml.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.xml"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))

WORD = re.compile(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>(.*?)</WORD>', re.S)
EXPL = re.compile(r"(?i)(?:si\s+dice|dicesi|dicono|diciamo|detto|per\s+dire|per\s+indicare|modo|maniera|frase|si\s+usa|"
                  r"usasi|si\s+applica|applicasi|vale|cioè|quando|di\s+chi|a\s+chi|allude|esprime|così|cosi|"
                  r"significa|accenna|locuzione|espressione|proverbio|lo\s+stesso|v\.|vedi|qui|questo|questa|e\s+|"
                  r"o\s+|ed\s+|anche|equivale|parlando|parlasi|riferito|in\s+senso|nel\s+senso|nota|intendesi|"
                  r"vuol\s+dire|vuolsi|ad\s+indicare|indica|ironicamente|scherzevolmente|ironico|p[eo]r\s+\w+are|alludesi|"
                  r"lamento|sciocca|nei|essa|esso|egli|essi|perch[èé]|perocchè|poichè|giacchè|sentenza|motto|"
                  r"consiglio|avvertimento|osservazione|ad\s+\w+are|a\s+\w+are|in\s+\w+are|si\s+suol|suolsi)\b")
JOIN = re.compile(r"\s+—\s+(?:e|o|ed|ossia|oppure)(?:\s+quindi)?\s*$")


def lines(page):
    for ln in re.findall(r"<LINE>(.*?)</LINE>", page, re.S):
        ws = [(int(a), int(b), int(c), int(d), html.unescape(t)) for a, b, c, d, t in WORD.findall(ln)]
        if ws:
            yield ws


def text(ws):
    return " ".join(w[4].strip() for w in ws)


def italian(s):
    s = " ".join(s.split())
    s = re.split(r"\s[—-]{1,2}\s", s)[0]
    s = re.split(r"(?<=[^A-Z\s])\.\s|;|:", s + " ")[0].strip(" .,;:")
    if not s[:1].isupper() or EXPL.match(s) or re.search(r"\d|[«»\"™*&°<>=^~|\\/_]|-$", s):
        return ""
    return s


def milanese(s):
    s = " ".join(s.split()).strip(" .,;:")
    if not s[:1].isupper() or re.search(r"\d|[«»\"™*&()\[\]°<>=^~|\\/_]|-$", s) or s.isupper():
        return ""
    return s


def dehyphen(parts):
    out = ""
    for p in parts:
        if out.endswith("-") and p[:1].islower():
            out = out[:-1] + p
        else:
            out = (out + " " + p).strip()
    return out


def proverbs(ls, margin, pno):
    """Layout (i): yields (milanese, italian, page)."""
    chain, cur, it, last = [], [], [], "mil"
    for ws in ls:
        off, t = ws[0][0] - margin, text(ws)
        if off >= 180:                                   # Italian
            if last == "mil":
                it = [t]
            else:
                it.append(t)
            last = "it"
            continue
        if last == "it" and it:                           # an Italian block ended: pair it
            yield from ((m, dehyphen(it)) for m in chain + [dehyphen(cur)] if m)
            chain, cur, it = [], [], []
        if off < 50 and not (cur and JOIN.search(cur[-1])):
            chain, cur = [], [t]                          # a new proverb
        elif cur and JOIN.search(cur[-1]):
            chain.append(JOIN.sub("", dehyphen(cur)))     # a variant chained by "— e"
            cur = [t]
        else:
            cur.append(t)                                  # a wrapped line
        last = "mil"
    if last == "it" and it:
        yield from ((m, dehyphen(it)) for m in chain + [dehyphen(cur)] if m)


def phrases(ls, margin, split):
    """Layout (ii): yields (milanese, italian)."""
    mil, it = [], []
    for ws in ls:
        cut = next((k for k, w in enumerate(ws) if w[0] >= split - 30 or k and w[0] >= split - 150
                    and re.search(r"\S\s{2,}$", ws[k - 1][4])), len(ws))
        left, right = ws[:cut], ws[cut:]
        if left and left[0][0] - margin < 40:
            if mil and it:
                yield dehyphen(mil), dehyphen(it)
            mil, it = [], []
        if left:
            mil.append(text(left))
        if right:
            it.append(text(right))
    if mil and it:
        yield dehyphen(mil), dehyphen(it)


if __name__ == "__main__":
    x = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    rows = []
    for pno, page in enumerate(re.findall(r"<OBJECT.*?</OBJECT>", x, re.S)):
        ls = [ws for ws in lines(page) if not re.fullmatch(r"[\W\d]*", text(ws))]
        ls = [ws for ws in ls if not text(ws).isupper()]      # headings of the chapters
        if len(ls) < 5:
            continue
        width = max(w[2] for ws in ls for w in ws)
        margin = sorted(ws[0][0] for ws in ls)[len(ls) // 10]
        # two columns: lines that start in the right half (the Italian going on alone), and words followed by a
        # run of spaces and then by a word in the right half (the gap between the columns)
        half = width * 0.45
        right_only = sorted(ws[0][0] for ws in ls if ws[0][0] >= half)
        gaps = sorted(b[0] for ws in ls for a, b in zip(ws, ws[1:]) if b[0] >= half and re.search(r"\S\s{2,}$", a[4]))
        if len(right_only) + len(gaps) >= max(4, len(ls) // 4):
            split = right_only[len(right_only) // 2] if right_only else gaps[len(gaps) // 2]
            pairs = phrases(ls, margin, split)
        else:
            pairs = proverbs(ls, margin, pno)
        for m, i in pairs:
            for v in re.split(r"\s+—\s+(?:e|o)\s+", m):
                v, it = milanese(v), italian(i)
                if v and it and v.lower() != it.lower():
                    rows.append(("lmo", v, "it", it, "", 0, f"p{pno}"))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")
