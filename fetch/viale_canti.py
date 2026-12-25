"""The glosses of Salvatore Viale, Canti popolari corsi con note (Bastia, Fabiani, 2nd ed., 1855; Viale died in
1861, public domain), from the OCR of the Google scan (Harvard copy) on the Internet Archive -> corso/viale-canti
(lang cos).

    python fetch/viale_canti.py [<data>] [--download]

The serenades, lullabies and voceri of the book carry numbered markers in the verse ("Cum'elle li stanu ve (1).")
and, at the foot of the same page, the numbered notes that give the Italian ("1 Bene."). Pages are cut at the page
numbers ("— 49 —"); on each page every note is paired with the words before its marker in the verse, taken back
from the marker as many words as the note has (stopping at punctuation and at the start of the line), as in
fetch/giangiacomi_anconitano.py. Only the songs are read (up to the essay "Sopra i canti funebri dei Còrsi"; the
Italian verses after it are left out); notes that comment instead of translating (names of places, people and dogs,
"cioè", "vale", "Nota del Tommaseo"), longer than 6 words, or with a word unknown to the Italian side of
the other sources (a misreading) are left out, and a note of several renderings keeps
the first ("Alla soave, soavemente" -> "Alla soave"). OCR misreadings remain: clean=0, group = viale-p<page>-<n>.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon

ID = "cantipopolarico00unkngoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "corso" / "viale-canti"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))

WORD = re.compile(r"[^\W\d_]+['’]?|['’]?[^\W\d_]+")
PAGE = re.compile(r"^\s*[—-]\s*(\d+)\s*[—-]\s*$")
NOTE_LINE = re.compile(r"^\s*[.'\s]*\d\s+[A-ZÀ-Ý]")
NOTE = re.compile(r"(?:^|(?<=[.!?)]\s))[.'\s]*(\d)\s+([A-ZÀ-Ý][^.]*?\.)")
COMMENT = re.compile(r"(?i)\b(?:nom[ei]|nota|cioè|vale|villaggi|villaggio|monte|fiume|paese|pieve|luogo|cani|cane|"
                     r"dice|detto|dicono|ironico|questa|questo|qui|così|forse|allude|specie|sorta|parola|voce|"
                     r"verso|versi|articolo|sig|tommaseo|cfr|vedi|si dice|come|abitanti|figli|santo|santa|ossia|ovvero)\b")


TWO = set("a e o è i il lo la le li di da in su un ai al ad ed ne ci si mi ti vi se ma tu me te gli".split())


def pages(text):
    """(page number, lines) of the songs, cut at the page numbers."""
    text = text[:text.find("SOPRA I CANTI FUNEBRI")]
    cur, num = [], 0
    for l in text.splitlines():
        m = PAGE.match(l)
        if m:
            yield num, cur
            cur, num = [], int(m[1])
        elif l.strip():
            cur.append(l.replace("’", "'").rstrip())
    yield num, cur


def glosses(lines):
    """{n: gloss} from the note lines at the foot of the page."""
    out = {}
    for l in lines:
        if NOTE_LINE.match(l):
            for m in NOTE.finditer(l.strip()):
                out.setdefault(m[1], m[2].rstrip(". "))
    return out


def before(lines, n):
    """The verse text before the marker (n), on its line."""
    for l in lines:
        if NOTE_LINE.match(l):
            continue
        m = re.search(rf"^(.*?)\s*\(\s*{n}\s*\)", l)
        if m:
            return m[1]
    return None


def pairs(text, lex):
    for num, lines in pages(text):
        for n, g in glosses(lines).items():
            g = re.split(r"[,;:(]", g)[0].strip(" .")
            nw = len(WORD.findall(g))
            if not 1 <= nw <= 6 or COMMENT.search(g) or re.search(r"[^\w\s'!?]|\d", g):
                continue
            iw = [w.lower().strip("'") for w in WORD.findall(g)]
            if any(len(w) <= 2 and w not in TWO for w in iw) or any(lex[w] < 3 for w in iw if len(w) >= 2) or re.search(r"\s(?:che|di|a|da|per|il|la|e|nel|del)$", g):
                continue                                 # a misread note, or one cut short
            v = before(lines, n)
            if v is None:
                continue
            v = re.split(r"[,;:.!?—«»\"()]", v)[-1].strip(" -'")
            ws = WORD.findall(v)
            if len(ws) < nw:
                continue
            # the last nw words of the verse before the marker, with what lies between them
            start = [m.start() for m in WORD.finditer(v)][-nw]
            cos = v[start:].strip()
            if re.search(r"[^\w\s'!?]|\d|(?<!\S)(?![aeiouàèéìòù])\w(?!\S)|\s[A-ZÀ-Ý]|[a-zà-ý][A-ZÀ-Ý]", cos):
                continue
            if cos[:1].islower():
                g = g[:1].lower() + g[1:]
            yield cos, g, f"viale-p{num}-{n}"


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    lex = italian_lexicon(DATA, exclude=[D])
    rows = [("cos", c, "it", g, "", 0, grp) for c, g, grp in pairs(text, lex)]
    D.mkdir(parents=True, exist_ok=True)
    write(D, rows)
