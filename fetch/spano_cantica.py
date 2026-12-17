"""The Song of Songs in Logudorese (Il Cantico de' Cantici di Salomone volgarizzato in dialetto sardo centrale dal
C. G. S., i.e. Giovanni Spano, London 1861, printed for L.-L. Bonaparte), aligned by verse with the Italian Diodati
1885 and the English KJV (ebible.org).

    python fetch/spano_cantica.py [<data>] [--download]

The text is that of the reprint by Giovanni Lupinu in the Bollettino di Studi Sardi 15 (2022), pp. 61-72, whose PDF
has a native text layer (pdftotext -layout). Page headers, footers and the editor's footnotes ("[Une nel testo.]")
are dropped, the footnote numbers glued to a word are removed, and a word broken by a hyphen at the end of a line is
joined. Spano translates the Vulgate, with the same numbering as Scalia's Sicilian version (siciliano/scalia-cantica):
1:1-16 are 1:2-17 of the Diodati and the KJV, 5:17 is 6:1 and 6:1-12 are 6:2-13.
--download stores the article's text (raw/cantico.txt.gz) and the Song of Songs out of the ebible.org zips
(comuni/biondelli-figliol-prodigo/raw).
"""
import gzip, io, re, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
URL = "https://ojs.unica.it/index.php/BollStudiSardi/article/download/6012/5766"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "sardo" / "spano-cantica"
RAW = OUT / "raw"
BIBLES = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"
VPL = {"it": "ita1885", "en": "eng-kjv"}
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=300).read()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    fn = RAW / "cantico.txt.gz"
    if not fn.exists():
        with tempfile.TemporaryDirectory() as d:
            pdf = Path(d) / "a.pdf"
            pdf.write_bytes(get(URL))
            txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=True).stdout
        fn.write_bytes(gzip.compress(txt))
    for v in VPL.values():
        fn = RAW / f"{v}-song.txt.gz"
        if fn.exists():
            continue
        z = BIBLES / f"{v}_vpl.zip"
        data = z.read_bytes() if z.exists() else get(f"https://ebible.org/Scriptures/{v}_vpl.zip")
        lines = [l for l in zipfile.ZipFile(io.BytesIO(data)).read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines()
                 if l.startswith("SOL ")]
        fn.write_bytes(gzip.compress(("\n".join(lines) + "\n").encode("utf-8")))


def bible(v):
    out = {}
    for line in gzip.open(RAW / f"{v}-song.txt.gz", "rt", encoding="utf-8"):
        m = re.match(r"SOL (\d+):(\d+) (.*)", line)
        if m:
            t = re.sub(r"[\[\]¶]", "", m[3]).strip()
            out[int(m[1]), int(m[2])] = re.sub(r"^(\W*)([^\W\d_]{2,})",
                                               lambda x: x[1] + (x[2].capitalize() if x[2].isupper() else x[2]), t)
    return out


def hebrew(c, v):
    """Vulgate chapter and verse -> those of the Diodati and the KJV."""
    if c == 1:
        return 1, v + 1
    if c == 5 and v == 17:
        return 6, 1
    if c == 6:
        return 6, v + 1
    return c, v


def verses():
    """(chapter, verse, text) of Spano's version."""
    lines = gzip.open(RAW / "cantico.txt.gz", "rt", encoding="utf-8").read().splitlines()
    start = next(i for i, l in enumerate(lines) if "SU CANTICU DE SOS CANTICOS" in l)
    body, note = [], False
    for l in lines[start + 1:]:
        s = l.strip()
        if s == "Indice":
            break
        if not s or "Bollettino di Studi Sardi, anno" in s or re.match(r"\d+\s+GIOVANNI LUPINU$", s) \
                or re.match(r"Il Cantico dei Cantici volgarizzato.*\d+$", s):
            note = False
            continue
        if re.fullmatch(r"\d+", s):  # footnote number, then the note in brackets
            note = True
            continue
        if note or s.startswith("["):
            continue
        body.append(s)
    out, c, v, cur = [], 0, 0, []

    def flush():
        if cur and c:
            t = " ".join(cur)
            t = re.sub(r"(\w)- (\w)", r"\1\2", t)
            t = re.sub(r"(?<=[^\W\d])\d+\b", "", t)  # footnote calls
            t = re.sub(r"^([A-Z’']{2,})(\w*)", lambda m: m[1].capitalize() + m[2], t)  # small caps opening
            out.append((c, v, re.sub(r"\s+", " ", t).strip()))
        cur.clear()

    for s in body:
        m = re.fullmatch(r"CAP\. ([IVX]+)\.", s)
        if m:
            flush()
            c, v = ROMAN[m[1]], 1
            continue
        m = re.match(r"(\d+)\.\s*(\S.*)", s)
        if m and c and int(m[1]) == v + 1:
            flush()
            v = int(m[1])
            s = m[2]
        cur.append(s)
    flush()
    return out


def rows():
    refs = {p: bible(v) for p, v in VPL.items()}
    for c, v, text in verses():
        for pivot, ref in refs.items():
            t = ref.get(hebrew(c, v))
            if t:
                yield "srd", text, pivot, t, "", 0, f"cantico-{c}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
