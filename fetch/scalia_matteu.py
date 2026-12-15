"""The Gospel of Matthew in Sicilian (Lu santu Vancelu di Gesù Cristu secunnu Matteu, transl. Luigi Scalia, London
1861, printed for L.-L. Bonaparte), aligned by verse with the Italian Diodati 1885 and the English KJV (ebible.org).

    python fetch/scalia_matteu.py [<data>] [--download]

The scan on Wikimedia Commons (from Google Books, 148 djvu pages, the text on pages 15-140 or so) has no text layer,
so raw/matteu.tsv (chapter, verse, page of the djvu, text) is transcribed by reading the page images; the typographic
space after an apostrophe is dropped ("d' Abramu" -> "d'Abramu"). The transcription is done in parts: the converter
pairs whatever verses the file holds, and the next part starts after its last row (the page column says where).
Scalia follows the Vulgate, whose numbering in Matthew is that of the Diodati and the KJV.
--download only takes Matthew out of the ebible.org zips (comuni/biondelli-figliol-prodigo/raw).
"""
import csv, gzip, io, re, sys, urllib.request, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "siciliano" / "scalia-matteu"
RAW = OUT / "raw"
BIBLES = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"
VPL = {"it": "ita1885", "en": "eng-kjv"}


def download():
    for v in VPL.values():
        fn = RAW / f"{v}-mat.txt.gz"
        if fn.exists():
            continue
        z = BIBLES / f"{v}_vpl.zip"
        data = z.read_bytes() if z.exists() else urllib.request.urlopen(urllib.request.Request(
            f"https://ebible.org/Scriptures/{v}_vpl.zip", headers={"User-Agent": UA}), timeout=300).read()
        lines = [l for l in zipfile.ZipFile(io.BytesIO(data)).read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines()
                 if l.startswith("MAT ")]
        fn.write_bytes(gzip.compress(("\n".join(lines) + "\n").encode("utf-8")))


def bible(v):
    out = {}
    for line in gzip.open(RAW / f"{v}-mat.txt.gz", "rt", encoding="utf-8"):
        m = re.match(r"MAT (\d+):(\d+) (.*)", line)
        if m:
            t = re.sub(r"[\[\]¶]", "", m[3]).strip()
            out[int(m[1]), int(m[2])] = re.sub(r"^(\W*)([^\W\d_]{2,})",
                                               lambda x: x[1] + (x[2].capitalize() if x[2].isupper() else x[2]), t)
    return out


def rows():
    refs = {p: bible(v) for p, v in VPL.items()}
    for r in csv.DictReader(open(RAW / "matteu.tsv", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
        c, v = int(r["chapter"]), int(r["verse"])
        for pivot, ref in refs.items():
            t = ref.get((c, v))
            if t:
                yield "scn", r["text"], pivot, t, "", 0, f"matteu-{c}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
