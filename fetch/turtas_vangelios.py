"""The Sunday and feast-day Gospels of Advent and Christmas in the Sardinian of Bitti (Logudorese-Nuorese), translated
by Raimondo Turtas (1931-2018) and published by Gloria Turtas, "Prèicas in sardu: le traduzioni in sardo bittese dei
Vangeli domenicali e festivi di Raimondo Turtas" (Bollettino di Studi Sardi 10, 2017, pp. 5-22), aligned by verse
with the Italian Diodati 1885 and the English KJV (ebible.org).

    python fetch/turtas_vangelios.py [<data>] [--download]

The article's PDF has a native text layer (pdftotext -layout). Each reading opens with its heading and reference
("De sas dominicas de Aventu sa prima. Matzeu 24, 37-44."), the editor numbered the verses inside the text
("37. «Comente est istatu ..."), and the liturgical opening before the first number ("In cussu tempus, Gesùs naraiat
a sos dissìpulos suos:") is dropped, since it is not in the Bible verse. A number is taken as a verse only when it
lies in the ranges of the heading and follows the previous verse; page headers, footers and footnotes are dropped
and words broken by a hyphen at the end of a line are joined. Readings printed twice give the same pairs, which the
writer drops.
--download stores the article's text (raw/vangelios.txt.gz) and the four Gospels out of the ebible.org zips
(comuni/biondelli-figliol-prodigo/raw).
"""
import gzip, io, re, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
URL = "https://ojs.unica.it/index.php/BollStudiSardi/article/download/4832/4852"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "sardo" / "turtas-vangelios"
RAW = OUT / "raw"
BIBLES = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"
VPL = {"it": "ita1885", "en": "eng-kjv"}
BOOKS = {"Matzeu": "MAT", "Marcu": "MRK", "Luca": "LUK", "Juanne": "JHN"}
HEAD = re.compile(r"\b(Matzeu|Marcu|Luca|Juanne) (\d+), ([\d\-. ]+\d)")


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=300).read()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    fn = RAW / "vangelios.txt.gz"
    if not fn.exists():
        with tempfile.TemporaryDirectory() as d:
            pdf = Path(d) / "a.pdf"
            pdf.write_bytes(get(URL))
            txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=True).stdout
        fn.write_bytes(gzip.compress(txt))
    for v in VPL.values():
        fn = RAW / f"{v}-gospels.txt.gz"
        if fn.exists():
            continue
        z = BIBLES / f"{v}_vpl.zip"
        data = z.read_bytes() if z.exists() else get(f"https://ebible.org/Scriptures/{v}_vpl.zip")
        lines = [l for l in zipfile.ZipFile(io.BytesIO(data)).read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines()
                 if l[:4] in ("MAT ", "MRK ", "LUK ", "JHN ")]
        fn.write_bytes(gzip.compress(("\n".join(lines) + "\n").encode("utf-8")))


def bible(v):
    out = {}
    for line in gzip.open(RAW / f"{v}-gospels.txt.gz", "rt", encoding="utf-8"):
        m = re.match(r"(\w{3}) (\d+):(\d+) (.*)", line)
        if m:
            out[m[1], int(m[2]), int(m[3])] = re.sub(r"[\[\]¶]", "", m[4]).strip()
    return out


def body():
    """The lines of the appendix, without page furniture and footnotes."""
    lines = gzip.open(RAW / "vangelios.txt.gz", "rt", encoding="utf-8").read().splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip() == "I testi")
    out, note = [], False
    for l in lines[start + 1:]:
        s = l.strip()
        if not s:
            note = False
            continue
        if re.match(r"Prèicas in sardu: .*\d+$", s) or re.match(r"\d+\s+GLORIA TURTAS$", s) \
                or "Bollettino di Studi Sardi" in s:
            continue
        if re.fullmatch(r"\d+", s):
            note = True
            continue
        if note or re.fullmatch(r"\[.*\]", s) or re.match(r"Annu [ABC]", s):
            continue
        out.append(s)
    return out


def readings():
    """(book, chapter, set of verses, text) for each reading."""
    out, cur, lines = [], None, body()
    for i in range(len(lines) - 1):  # a heading broken after the book name
        if re.search(r"\b(Matzeu|Marcu|Luca|Juanne)$", lines[i]):
            lines[i], lines[i + 1] = lines[i] + " " + lines[i + 1], ""
    for s in lines:
        if not s:
            continue
        s = re.sub(r"(\d)\.\d+$", r"\1.", s)  # footnote call after the reference
        m = HEAD.search(s)
        if m and (s.endswith(".") or re.search(r"\.\d+$", s) or "(" in s):
            if cur:
                out.append(cur)
            vs = set()
            for a in re.split(r"\.\s*", m[3]):
                if "-" in a:
                    x, y = a.split("-")
                    vs |= set(range(int(x), int(y) + 1))
                elif a.strip():
                    vs.add(int(a))
            cur = [BOOKS[m[1]], int(m[2]), vs, []]
            continue
        if cur is None:
            continue
        if not cur[3] and not re.search(r"\d+\. ", s) and len(s) < 90 and not s.startswith(("In cussu", "1.")):
            continue  # the second line of a heading that broke before the reference
        cur[3].append(s)
    if cur:
        out.append(cur)
    res = []
    for book, ch, vs, ls in out:
        t = " ".join(ls)
        t = re.sub(r"(\w)- (\w)", r"\1\2", t)
        res.append((book, ch, vs, t))
    return res


def verses():
    for book, ch, vs, t in readings():
        last, cuts = 0, []
        for m in re.finditer(r"(?<![\d,])(\d{1,2})\.\s", t):
            n = int(m[1])
            if n in vs and n > last:
                cuts.append((m.start(), m.end(), n))
                last = n
        for i, (a, b, n) in enumerate(cuts):
            end = cuts[i + 1][0] if i + 1 < len(cuts) else len(t)
            yield book, ch, n, re.sub(r"^In cussu tempus, ", "", t[b:end].strip())


def rows():
    refs = {p: bible(v) for p, v in VPL.items()}
    for book, ch, v, text in verses():
        for pivot, ref in refs.items():
            r = ref.get((book, ch, v))
            if r:
                yield "srd", text, pivot, r, "", 0, f"{book.lower()}-{ch}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
