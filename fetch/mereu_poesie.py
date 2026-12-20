"""The poems of Peppinu Mereu (Tonara 1872-1901), Poesie complete, edited by Giancarlo Porcu with the Italian verse
translation of Giovanni Dettori, Marcello Fois and Alberto Masala (Nuoro, Il Maestrale, 2004), from the PDF with
text that the Regione Sardegna published on SardegnaCultura: the Logudorese of Mereu ("Nanneddu meu",
"Galusè", "A Tonara") on the left page, the Italian on the right, line facing line.

    python fetch/mereu_poesie.py [<data>] [--download]

--download fetches the PDF from the Wayback Machine and keeps in raw/mereu.jsonl.gz only the words of the poem
pages (PDF pages 5-203) in the body type (the page numbers and the footnote calls are smaller), with their box.
Each PDF page holds two book pages; the words are grouped into lines by height and split at the middle of the
page. Lines are grouped into stanzas at the larger vertical gaps, and the line pairs of a stanza are joined into
chunks that end a sentence on both sides (at most 6 lines); the poem numbers are dropped, the titles are kept as
pairs of their own. A chunk whose two sides are the same, or nearly so, is one of the few Italian poems of
Mereu and is dropped. The translation is in verse, close to the line but free within it: clean=0,
group = mereu-p<PDF page>.
"""
import gzip, json, re, subprocess, sys, tempfile, urllib.request
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "sardo" / "mereu-poesie"
RAW = OUT / "raw" / "mereu.jsonl.gz"
NAME = "7_87_20060717173339.pdf"
PAGES = (5, 203)
MID = 326
WORDB = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')
PAGEB = re.compile(r"<page [^>]*>(.*?)</page>", re.S)
ROMAN = re.compile(r"^[IVXLC]+$")
FINAL = re.compile(r"[.!?][»”)\"']*$")


def unescape(s):
    return (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
            .replace("&apos;", "'"))


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    cdx = urllib.request.Request(f"https://web.archive.org/cdx/search/cdx?url=sardegnacultura.it/documenti/{NAME}"
                                 "&filter=statuscode:200&limit=1&fl=timestamp", headers={"User-Agent": UA})
    ts = urllib.request.urlopen(cdx, timeout=120).read().decode().split()[0]
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "m.pdf"
        req = urllib.request.Request(f"https://web.archive.org/web/{ts}id_/http://www.sardegnacultura.it/documenti/"
                                     f"{NAME}", headers={"User-Agent": UA})
        pdf.write_bytes(urllib.request.urlopen(req, timeout=600).read())
        h = subprocess.run(["pdftotext", "-f", str(PAGES[0]), "-l", str(PAGES[1]), "-bbox", str(pdf), "-"],
                           capture_output=True, text=True).stdout
    with gzip.open(RAW, "wt", encoding="utf-8") as out:
        for p, page in enumerate(PAGEB.findall(h), PAGES[0]):
            for x0, y0, x1, y1, w in WORDB.findall(page):
                if float(y1) - float(y0) >= 9:                  # body type only
                    out.write(json.dumps([p, round(float(x0), 1), round(float(y0), 1), unescape(w)],
                                         ensure_ascii=False) + "\n")


def stanzas():
    """(page, [(left, right), ...]) for each stanza, in reading order."""
    words = {}
    for l in gzip.open(RAW, "rt", encoding="utf-8"):
        p, x, y, w = json.loads(l)
        words.setdefault(p, []).append((y, x, w))
    for p in sorted(words):
        lines = {}
        for y, x, w in words[p]:
            key = next((k for k in lines if abs(k - y) < 3), y)
            lines.setdefault(key, []).append((x, w))
        st, last = [], None
        for y in sorted(lines):
            ws = sorted(lines[y])
            left = " ".join(w for x, w in ws if x < MID).strip()
            right = " ".join(w for x, w in ws if x >= MID).strip()
            if last is not None and y - last > 20 and st:      # blank line: a new stanza
                yield p, st
                st = []
            last = y
            if ROMAN.match(left.replace(" ", "")) or ROMAN.match(right.replace(" ", "")):
                continue
            st.append((left, right))
        if st:
            yield p, st


def rows():
    for p, st in stanzas():
        xa, xb = [], []
        for a, b in st:
            if not a or not b:                                 # a line on one side only breaks the chunk
                xa, xb = [], []
                continue
            xa.append(a)
            xb.append(b)
            if (FINAL.search(a) and FINAL.search(b)) or len(xa) >= 6:
                ja, jb = " / ".join(xa), " / ".join(xb)
                xa, xb = [], []
                if SequenceMatcher(None, ja.lower(), jb.lower()).ratio() < 0.8:
                    yield "srd", ja, "it", jb, "", 0, f"mereu-p{p}"
        if xa and len(xa) == len(xb):
            ja, jb = " / ".join(xa), " / ".join(xb)
            if SequenceMatcher(None, ja.lower(), jb.lower()).ratio() < 0.8:
                yield "srd", ja, "it", jb, "", 0, f"mereu-p{p}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
