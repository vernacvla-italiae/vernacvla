"""Francoprovençal sentences with their Italian translation from "Patoué eun secotse", the conversation manual of
PatoisVdA, the site of the Guichet linguistique of the Region of the Aosta Valley (patoisvda.org), in the varieties
of Aosta and Aymavilles: each recorded sentence is printed as a heading with its Italian under it. fetch/patoisvda.py
reads only the pages with a table, so these chapters are not in francoprovenzale/patoisvda.

    python fetch/patoisvda_frasi.py <data> [--download]

--download fetches the index page of the manual and the chapters it links (/it/patoue-eun-secotse-...), one request
every 3 s, into raw/ (gzipped); chapters already saved are not fetched again. A pair is an <h4 class="h6"> heading
(Francoprovençal) and the <small> paragraph under it (Italian); the explanation in parentheses that follows the
translation of an idiom is dropped. The same heading-and-caption layout is used elsewhere on the site for the titles
and descriptions of recordings, which are not translations, so only the manual's chapters are read. Pairs already
in francoprovenzale/patoisvda are left out. lang frp, clean=0, group = chapter.
"""
import gzip, html, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://www.patoisvda.org"
INDEX = "/it/manuale-di-conversazione-in-francoprovenzale/"
D = data_dir()
OUT = D / "francoprovenzale" / "patoisvda-frasi"
RAW = OUT / "raw"
CHAPTER = re.compile(r'href="(/it/patoue-eun-secotse-[^"#?]+)"')
CARD = re.compile(r'<h4 class="h6[^"]*">(.*?)</h4>\s*<p>\s*<small>(.*?)</small>', re.S)


def get(path):
    time.sleep(3)
    return urllib.request.urlopen(urllib.request.Request(SITE + path, headers=UA), timeout=120).read()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    index = get(INDEX).decode("utf-8", "replace")
    for path in dict.fromkeys(CHAPTER.findall(index)):
        f = RAW / (path.strip("/").split("/")[-1] + ".html.gz")
        if not f.exists():
            f.write_bytes(gzip.compress(get(path)))


def clean(s):
    s = html.unescape(re.sub(r"<br\s*/?>", " ", s))
    return " ".join(re.sub(r"<[^>]+>", " ", s).split())


def known():
    p = D / "francoprovenzale" / "patoisvda" / "pairs.tsv"
    return {l.split("\t")[1] for l in open(p, encoding="utf-8")} if p.exists() else set()


def rows():
    old = known()
    for f in sorted(RAW.glob("patoue-eun-secotse-*.html.gz")):
        for frp, it in CARD.findall(gzip.open(f).read().decode("utf-8", "replace")):
            frp, it = clean(frp), clean(it)
            it = re.sub(r"\s*\((?:[^()]{25,})\)\s*\.?$", "", it).strip()   # the explanation of an idiom
            if frp and it and frp not in old:
                yield "frp", frp, "it", it, "", 0, f.name[:-8]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
