"""Divina Commedia in the Calabrian of Acri by S. Scervini (it.wikisource) and Dante's text (it.wikisource), by tercet.

    python fetch/commedia_scervini.py <data> [--download]

Scervini translates tercet by tercet, so the n-th tercet of a canto renders Dante's n-th tercet; a canto is
used only when both texts have the same number of lines. Only the cantos transcribed on Wikisource at the
time of the download are used (Inferno I in December 2026): --download fetches again the list of the
book and every canto it links (one request a second) into raw/, so a later run picks up new cantos.
"""
import gzip, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

d = data_dir() / "calabrese/commedia-scervini"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BOOK = "La_Divina_Commedia_di_Dante_Alighieri_tradotta_in_dialetto_calabrese"
CANTICHE = {"U mpiernu": "Inferno", "U prigatoriu": "Purgatorio", "U paravisu": "Paradiso"}


def raw(title):
    url = "https://it.wikisource.org/w/index.php?title=%s&action=raw" % urllib.parse.quote(title.replace(" ", "_"))
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def name(cantica, canto):
    return "%s_%s" % (CANTICHE[cantica], canto.split()[-1])


def download():
    (d / "raw").mkdir(parents=True, exist_ok=True)
    index = raw(BOOK).decode("utf-8")
    for cantica, canto in re.findall(r"\{\{testo\|/(U \w+)/(Cantu [IVXL]+)\|", index):
        if cantica not in CANTICHE:
            continue
        time.sleep(1.1)
        cal = raw("%s/%s/%s" % (BOOK, cantica, canto))
        if not cal or "<poem>" not in cal.decode("utf-8"):
            continue
        time.sleep(1.1)
        ita = raw("Divina Commedia/%s/Canto %s" % (CANTICHE[cantica], canto.split()[-1]))
        gzip.open(d / "raw" / ("cal_%s.wiki.gz" % name(cantica, canto)), "wb").write(cal)
        gzip.open(d / "raw" / ("ita_%s.wiki.gz" % name(cantica, canto)), "wb").write(ita)


def verses(path):
    src = gzip.open(path, "rt", encoding="utf-8").read()
    poem = "\n".join(re.findall(r"<poem>(.*?)</poem>", src, re.S))
    poem = re.sub(r"\{\{[Rr]\|\d+\}\}|\{\{§\|[^{}|]*\}\}|<ref.*?</ref>|<[^>]+>|''+", "", poem)
    poem = re.sub(r"\{\{[^{}|]*\|(?:[^{}|]*\|)*([^{}|]*)\}\}", r"\1", poem)  # other templates keep their last argument
    poem = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", poem)
    return [l.strip() for l in poem.splitlines() if sum(c.isalpha() for c in l) >= 3]


def rows():
    for cal in sorted((d / "raw").glob("cal_*.wiki.gz")):
        key = cal.name[4:-8]
        a, b = verses(cal), verses(d / "raw" / ("ita_%s.wiki.gz" % key))
        print(key, len(a), len(b), file=sys.stderr)
        if len(a) != len(b):
            continue
        for i in range(0, len(a), 3):
            yield "cal", " ".join(a[i:i + 3]), "it", " ".join(b[i:i + 3]), "", 0, "%s.%d" % (key, i // 3 + 1)


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(d, rows())
