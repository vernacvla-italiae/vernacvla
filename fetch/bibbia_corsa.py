"""A Bìbbia, the Corsican Bible of Christian Dubois (bilingual French-Corsican edition, Éditions DCL, 2005), as
published chapter by chapter on projetbabel.org (Genesis, Proverbs, Ecclesiastes, Psalms, Luke, Acts, 1 John), each
Corsican verse beside the French of Louis Segond (1910) -> corso/bibbia-dubois.

    python fetch/bibbia_corsa.py [<data>] [--download]

--download fetches the chapter pages (index.php?livre=<book>&chap=<n>, one request a second, gzipped in raw/; it is
resumable) and the Diodati 1885 and KJV verse files of ebible.org (from comuni/biondelli-figliol-prodigo/raw when
there). In a page each verse is a <div id=cor> with <span class=vers>N</span> and <span class=corse>, followed by
its <div id=fra> with <span class=fra>; section titles (<span class=titre>) are left out. Each verse gives a pair
with the French of the page, and with the Diodati and the KJV of the same reference when the chapter has as many
verses in the three texts (the Segond follows the Hebrew numbering, as the two others do; the few chapters that
differ, mostly in the Psalms, keep only the French). clean=0 (the French is of the same edition, verse for verse,
the Italian and English are other translations of the same verse); group = book chapter.
"""
import gzip, html, io, re, sys, time, zipfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://projetbabel.org/bibbia_corsa/"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "corso" / "bibbia-dubois"
RAW = D / "raw"
BIBLES = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"
VPL = {"it": "ita1885", "en": "eng-kjv"}
BOOKS = {"genese": ("GEN", 50), "proverbes": ("PRO", 31), "ecclesiaste": ("ECC", 12), "psaumes": ("PSA", 150),
         "luc": ("LUK", 24), "actes": ("ACT", 28), "jean1": ("1JN", 5)}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for book, (_, n) in BOOKS.items():
        for c in range(1, n + 1):
            f = RAW / f"{book}-{c:03d}.html.gz"
            if f.exists():
                continue
            time.sleep(1.05)
            f.write_bytes(gzip.compress(get(f"{SITE}index.php?livre={book}&chap={c}")))
            print(book, c, flush=True)
    codes = {b for b, _ in BOOKS.values()}
    for v in VPL.values():
        f = RAW / f"{v}-books.txt.gz"
        if f.exists():
            continue
        z = BIBLES / f"{v}_vpl.zip"
        data = z.read_bytes() if z.exists() else get(f"https://ebible.org/Scriptures/{v}_vpl.zip")
        lines = [l for l in zipfile.ZipFile(io.BytesIO(data)).read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines()
                 if l.split(" ")[0] in codes]
        f.write_bytes(gzip.compress(("\n".join(lines) + "\n").encode("utf-8")))


def bible(v):
    out = {}
    for line in gzip.open(RAW / f"{v}-books.txt.gz", "rt", encoding="utf-8"):
        m = re.match(r"(\w{3}) (\d+):(\d+) (.*)", line)
        if m and m[4].strip():
            out[m[1], int(m[2]), int(m[3])] = re.sub(r"[\[\]¶]", "", m[4]).strip()
    return out


def text(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ").split()).replace(" ;", ";") \
        .replace(" :", ":").replace(" ?", "?").replace(" !", "!")


def verses(page):
    """[(verse number, Corsican, French)] of a chapter page."""
    out = []
    for m in re.finditer(r"(?s)<div id=cor>(.*?)</div>\s*<div id=fra>(.*?)</div>", page):
        cor, fra = m[1], m[2]
        vc = re.search(r"<span class=vers>\s*(\d+)\s*</span>", cor)
        vf = re.search(r"<span class=vers>\s*(\d+)\s*</span>", fra)
        c = re.search(r"(?s)<span class=corse>(.*?)</span>", cor)
        f = re.search(r"(?s)<span class=fra>(.*?)</span>", fra)
        if vc and vf and c and f and vc[1] == vf[1]:
            out.append((int(vc[1]), text(c[1]), text(f[1])))
    return out


def rows():
    bibles = {p: bible(v) for p, v in VPL.items()}
    for book, (code, n) in BOOKS.items():
        for c in range(1, n + 1):
            f = RAW / f"{book}-{c:03d}.html.gz"
            if not f.exists():
                continue
            vs = verses(gzip.decompress(f.read_bytes()).decode("utf-8", "replace"))
            group = f"{code} {c}"
            nums = {v for v, _, _ in vs}
            for v, cos, fra in vs:
                yield "cos", cos, "fr", fra, "", 0, group
            for p, b in bibles.items():
                other = {k[2] for k in b if k[0] == code and k[1] == c}
                if other != nums:
                    continue
                for v, cos, _ in vs:
                    yield "cos", cos, p, b[code, c, v], "", 0, group


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(write(D, rows()))
