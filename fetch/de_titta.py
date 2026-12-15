"""Cesare De Titta, Canzoni abruzzesi (Lanciano, Carabba, 1919): the footnotes in which the author glosses the
words and phrases of his poems in Italian ("i' t'ajje vište cacchevvóte 'n sonne: io t'ho veduto qualche volta
in sogno"), from the pages transcribed on nap.wikisource (Ennece:Canzoni abruzzesi - De Titta.djvu, 28 of 160
pages in December 2026; the scan on Commons has no text layer, so the rest would need OCR). Public domain (De
Titta, 1862-1933); transcription CC BY-SA 4.0.

    python fetch/de_titta.py <data> [--download]

Each line "dialect: Italian" of a <poem class=note> block is a pair; a gloss given as an alternative in
parentheses ("nen si (o nen ci): non sei") keeps the first form. Dialect of Sant'Eusanio del Sangro (Chieti).
clean=0, group = djvu page. --download fetches the wikitext of the pages into raw/pages.json.gz.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://nap.wikisource.org/w/api.php?"
INDEX = "Canzoni abruzzesi - De Titta.djvu"


def download(raw):
    pages, cont = {}, {}
    while True:
        time.sleep(1)
        q = dict(action="query", generator="allpages", gapnamespace=250, gapprefix=INDEX + "/", gaplimit=50,
                 prop="revisions", rvprop="content", rvslots="main", format="json", formatversion=2, **cont)
        d = json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                              timeout=120).read())
        for p in d["query"]["pages"]:
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
        if "continue" not in d:
            break
        cont = d["continue"]
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def tidy(s):
    s = re.sub(r"'{2,}", "", s)
    return " ".join(s.split()).strip(" .,;")


def pairs(text):
    for block in re.findall(r"(?s)<poem class=\"?note\"?>(.*?)</poem>", text):
        for line in block.split("\n"):
            if ":" not in line:
                continue
            d, it = line.split(":", 1)
            d = re.sub(r"\s*\([^)]*\)", "", d)
            if d.strip() and it.strip():
                yield tidy(d), tidy(re.split(r"\.(?:'')?\s", it)[0])  # a gloss may go on with a note


if __name__ == "__main__":
    data = data_dir()
    out = data / "abruzzese" / "de-titta"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    rows = []
    for t, text in sorted(pages.items(), key=lambda kv: int(kv[0].rsplit("/", 1)[1])):
        rows += [("abr", d, "it", it, "", 0, t.rsplit("/", 1)[1]) for d, it in pairs(text)]
    write(out, rows)
