"""The Song of Songs in Sicilian (La Cantica di li Cantici di Salamuni, transl. Luigi Scalia, London 1860, printed for
L.-L. Bonaparte), aligned by verse with the Italian Diodati 1885 and the English KJV (ebible.org).

    python fetch/scalia_cantica.py [<data>] [--download]

The scan on Wikimedia Commons (from Google Books) has no text layer and only three pages are transcribed on the
multilingual Wikisource, so raw/cantica.tsv (chapter, verse, page of the djvu, text) was transcribed by reading the
page images, the three Wikisource pages being checked against the images (two words corrected in 4:6); the typographic
space after an apostrophe is dropped ("l' anima" -> "l'anima"). Scalia follows the Vulgate, whose numbering differs
from that of the Diodati and the KJV: 1:1-16 are 1:2-17, 5:17 is 6:1 and 6:1-12 are 6:2-13.
--download only takes the Song of Songs out of the ebible.org zips (comuni/biondelli-figliol-prodigo/raw).
"""
import csv, gzip, io, re, sys, urllib.request, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "siciliano" / "scalia-cantica"
RAW = OUT / "raw"
BIBLES = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"
VPL = {"it": "ita1885", "en": "eng-kjv"}


def download():
    for v in VPL.values():
        fn = RAW / f"{v}-song.txt.gz"
        if fn.exists():
            continue
        z = BIBLES / f"{v}_vpl.zip"
        data = z.read_bytes() if z.exists() else urllib.request.urlopen(urllib.request.Request(
            f"https://ebible.org/Scriptures/{v}_vpl.zip", headers={"User-Agent": UA}), timeout=300).read()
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


def rows():
    refs = {p: bible(v) for p, v in VPL.items()}
    for r in csv.DictReader(open(RAW / "cantica.tsv", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
        c, v = int(r["chapter"]), int(r["verse"])
        for pivot, ref in refs.items():
            t = ref.get(hebrew(c, v))
            if t:
                yield "scn", r["text"], pivot, t, "", 0, f"cantica-{c}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
