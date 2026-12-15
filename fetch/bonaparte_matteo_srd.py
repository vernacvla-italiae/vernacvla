"""The Gospel of Matthew in the two Sardinian versions printed for L.-L. Bonaparte, Logudorese by Giovanni Spano
(London, 1858) and Cagliaritano (Campidanese) by Federigo Abis (London, 1860), both srd, from the text of the
edition of the Centro di Studi Filologici Sardi (Il Vangelo di San Matteo voltato in logudorese e cagliaritano, ed.
B. Petrovszki and G. Lupinu, CUEC), aligned by verse with the Italian Diodati 1885 and the English KJV (ebible.org).

    python fetch/bonaparte_matteo_srd.py [<data>] [--download]

The edition prints the two versions on facing pages, Logudorese on the left (even page numbers) and Cagliaritano on
the right, so the pages of the text layer alternate between the two. A chapter opens with "Capitulu II." or "Cap.
II." and its first verse has no number; a verse starts with its number at the head of a line, and only the next
number in sequence is taken as a verse. The editor's footnotes ("1 [sperderi nel testo.]") and their calls
("Herode,1") are dropped, as are running heads and page numbers; the two verses where a footnote ran into the
text are left out. Both versions follow the Vulgate, whose numbering
of Matthew is that of the Diodati and of the KJV; a verse much longer or shorter than the Italian is left out.
"""
import gzip, io, re, subprocess, sys, tempfile, time, urllib.request, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
PDF = "https://www.filologiasarda.eu/pubblicazioni/pdf/cfsvangeli/03vangelo.pdf"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "sardo" / "bonaparte-matteo"
RAW = OUT / "raw"
BIBLES = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"   # ita1885_vpl.zip, eng-kjv_vpl.zip
VPL = {"it": "ita1885", "en": "eng-kjv"}
HEAD = "Il Vangelo di San Matteo voltato in logudorese e cagliaritano"


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=300).read()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    txt = RAW / "03vangelo.txt.gz"
    if not txt.exists():                     # only the text layer is kept, not the PDF
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "v.pdf"
            pdf.write_bytes(get(PDF))
            out = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, check=True).stdout
        txt.write_bytes(gzip.compress(out))
    for v in VPL.values():                   # Matthew only, from the zips already in comuni/ or from ebible.org
        fn = RAW / f"{v}-matthew.txt.gz"
        if fn.exists():
            continue
        z = BIBLES / f"{v}_vpl.zip"
        data = z.read_bytes() if z.exists() else get(f"https://ebible.org/Scriptures/{v}_vpl.zip")
        lines = [l for l in zipfile.ZipFile(io.BytesIO(data)).read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines()
                 if l.startswith("MAT ")]
        fn.write_bytes(gzip.compress(("\n".join(lines) + "\n").encode("utf-8")))


def bible(v):
    out = {}
    for line in gzip.open(RAW / f"{v}-matthew.txt.gz", "rt", encoding="utf-8"):
        m = re.match(r"MAT (\d+):(\d+) (.*)", line)
        if m:
            t = re.sub(r"[\[\]¶]", "", m[3]).strip()
            out[int(m[1]), int(m[2])] = re.sub(r"^(\W*)([^\W\d_]{2,})",
                                               lambda x: x[1] + (x[2].capitalize() if x[2].isupper() else x[2]), t)
    return out


def roman(s):
    vals, n = {"I": 1, "V": 5, "X": 10, "L": 50}, 0
    for a, b in zip(s, s[1:] + " "):
        n += -vals[a] if vals.get(b, 0) > vals[a] else vals[a]
    return n


def verses(pages):
    """{(chapter, verse): text} of one version, from its pages in order."""
    out, c, v, note = {}, 0, 0, False
    lines = []
    for p in pages:
        for line in p.split("\n"):
            line = " ".join(line.split())
            if not line or line == HEAD or line.isdigit() or line.startswith("Su sanct") or line.startswith("Su sant"):
                continue
            lines.append(line)
    for line in lines:
        m = re.fullmatch(r"(?:Capitulu|Cap\.)\s+([IVXL]+)\.?", line)
        if m:
            c, v, note = roman(m[1]), 1, False
            out[c, v] = ""
            continue
        if not c:
            continue
        if re.match(r"\d+ \[", line):               # editor's footnote, possibly on more lines
            note = "]" not in line
            continue
        if note:
            note = "]" not in line
            continue
        m = re.match(r"(\d+) (.*)", line)
        if m and int(m[1]) == v + 1:
            v = int(m[1])
            out[c, v] = m[2]
        elif out[c, v].endswith("-") and re.search(r"[^\W\d_]-$", out[c, v]):
            out[c, v] = out[c, v][:-1] + line
        else:
            out[c, v] += " " + line
    clean = {}
    for k, t in out.items():
        t = re.sub(r"(?<=[^\W\d_])\d{1,2}(?=[\s,.;:!?»]|$)|(?<=[,.;:!?»])\d{1,2}(?=\s|$)", "", t)   # footnote calls
        t = " ".join(t.split())
        if t:
            clean[k] = t
    return clean


def rows():
    text = gzip.decompress((RAW / "03vangelo.txt.gz").read_bytes()).decode("utf-8")
    pages = text.split("\f")
    body = [p for p in pages[3:] if p.strip()]
    versions = {"logudorese": body[0::2], "cagliaritano": body[1::2]}
    refs = {p: bible(v) for p, v in VPL.items()}
    for name, ps in versions.items():
        vs = verses(ps)
        kept = 0
        for (c, v), t in sorted(vs.items()):
            it = refs["it"].get((c, v))
            if "[" in t:                              # a footnote run into the verse (2 verses)
                continue
            if not it or not 0.6 * len(it) <= len(t) <= 1.7 * len(it):
                continue
            kept += 1
            for pivot, ref in refs.items():
                r = ref.get((c, v))
                if r:
                    yield "srd", t, pivot, r, "", 0, f"matteo-{name}-{c}"
        print(name, len(vs), "verses read,", kept, "kept", file=sys.stderr)


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
