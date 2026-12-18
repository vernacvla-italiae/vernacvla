"""The Book of Ruth and the Gospel of Matthew in Sicilian, translated by Luigi Scalia for L.-L. Bonaparte
(Lu libru di Rut, London 1860; Lu santu Vancelu di Gesù Cristu secunnu Matteu, London 1861), from the digital
edition of the British & Foreign Bible Society on YouVersion (bible.com version 2764, "Rut, la Cantica di li
Cantici, e Matteu 1861"), aligned by verse with the Italian Diodati 1885 and the English KJV (ebible.org).

    python fetch/bfbs_scalia.py [<data>] [--download]

--download fetches the 4 chapters of Ruth and the 28 of Matthew (one request a second) into raw/scn.tsv.gz
(book, chapter, verse, text) and takes the two books out of the ebible.org zips kept in
comuni/biondelli-figliol-prodigo/raw. The Song of Songs of the same edition is left out (siciliano/scalia-cantica
has it), and so are the verses of Matthew already transcribed by hand in siciliano/scalia-matteu. Scalia translates
the Vulgate, whose verse numbering in these two books is that of the Diodati and the KJV: clean=0,
group = rut-<chapter> / matteu-<chapter>; the one exception is Matthew 17, where the edition numbers in the Vulgate
way (its 17:14 is 17:14-15 of the Diodati, and the verses after it are one behind).
"""
import csv, gzip, io, re, sys, time, urllib.request, zipfile
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "siciliano" / "bfbs-scalia"
RAW = OUT / "raw"
BIBLES = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"
DONE = DATA / "siciliano" / "scalia-matteu" / "raw" / "matteu.tsv"
VPL = {"it": "ita1885", "en": "eng-kjv"}
BOOKS = {"RUT": 4, "MAT": 28}
NAME = {"RUT": "rut", "MAT": "matteu"}


class Verses(HTMLParser):
    """Text of the cat*_content spans, keyed by the data-usfm of the verse span that holds them."""

    def __init__(self):
        super().__init__()
        self.stack, self.verses = [], {}

    def handle_starttag(self, tag, attrs):
        if tag != "span":
            return
        a = dict(attrs)
        cls = a.get("class") or ""
        usfm = a.get("data-usfm") if cls.endswith("_verse") else None
        content = cls.endswith("_content")
        parent = next((u for u, _ in reversed(self.stack) if u), None)
        self.stack.append((usfm or parent, content))

    def handle_endtag(self, tag):
        if tag == "span" and self.stack:
            self.stack.pop()

    def handle_data(self, data):
        if self.stack and any(c for _, c in self.stack):
            usfm = self.stack[-1][0]
            if usfm:
                self.verses[usfm] = self.verses.get(usfm, "") + data


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    rows = []
    for book, n in BOOKS.items():
        for c in range(1, n + 1):
            req = urllib.request.Request(f"https://www.bible.com/bible/2764/{book}.{c}.SCN", headers={"User-Agent": UA})
            p = Verses()
            p.feed(urllib.request.urlopen(req, timeout=120).read().decode("utf-8"))
            for usfm, t in p.verses.items():
                b, ch, v = usfm.split(".")
                rows.append((b, ch, v, re.sub(r"\s+", " ", t).strip()))
            time.sleep(1.1)
    with gzip.open(RAW / "scn.tsv.gz", "wt", encoding="utf-8") as f:
        for r in rows:
            f.write("\t".join(r) + "\n")
    for v in VPL.values():
        z = BIBLES / f"{v}_vpl.zip"
        data = z.read_bytes() if z.exists() else urllib.request.urlopen(urllib.request.Request(
            f"https://ebible.org/Scriptures/{v}_vpl.zip", headers={"User-Agent": UA}), timeout=300).read()
        lines = [l for l in zipfile.ZipFile(io.BytesIO(data)).read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines()
                 if l[:4] in ("RUT ", "MAT ")]
        (RAW / f"{v}-rut-mat.txt.gz").write_bytes(gzip.compress(("\n".join(lines) + "\n").encode("utf-8")))


def bible(v):
    out = {}
    for line in gzip.open(RAW / f"{v}-rut-mat.txt.gz", "rt", encoding="utf-8"):
        m = re.match(r"(RUT|MAT) (\d+):(\d+) (.*)", line)
        if m:
            t = re.sub(r"[\[\]¶]", "", m[4]).strip()
            out[m[1], int(m[2]), int(m[3])] = re.sub(
                r"^(\W*)([^\W\d_]{2,})", lambda x: x[1] + (x[2].capitalize() if x[2].isupper() else x[2]), t)
    return out


def scn_clean(t):
    t = re.sub(r"([’'])\s+(?=\w)", r"\1", t)          # "l’ autru" -> "l’autru", as in scalia-cantica
    return re.sub(r"\s+([,;:.!?])", r"\1", t).strip()


def rows():
    done = set()
    if DONE.exists():
        for r in csv.DictReader(open(DONE, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            done.add((int(r["chapter"]), int(r["verse"])))
    refs = {p: bible(v) for p, v in VPL.items()}
    for line in gzip.open(RAW / "scn.tsv.gz", "rt", encoding="utf-8"):
        b, c, v, t = line.rstrip("\n").split("\t")
        c, v = int(c), int(v)
        if b == "MAT" and (c, v) in done:
            continue
        for pivot, ref in refs.items():
            if (b, c) == ("MAT", 17) and v >= 14:
                r = " ".join(ref.get((b, c, w), "") for w in ((14, 15) if v == 14 else (v + 1,))).strip()
            else:
                r = ref.get((b, c, v))
            if r:
                yield "scn", scn_clean(t), pivot, r, "", 0, f"{NAME[b]}-{c}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
