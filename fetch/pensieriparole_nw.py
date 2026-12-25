"""Proverbs of Piedmont, Liguria, Lombardy and Ticino on PensieriParole (user-submitted, mostly 2006-2010),
each written in the dialect with the Italian translation on the next line.

    python fetch/pensieriparole_nw.py <data> [--download]

The page format and the filters are those of pensieriparole_sud.py, whose functions are reused: a proverb is a
<blockquote> with the dialect text, a <br> and the Italian ("Chi va a lèt sanza zèina, tòta la nòt a
s'arvòltla.<br>Chi va a letto senza cena, tutta la notte si rivolta."); blockquotes without a translation
(some proverbs are written only in Italian), explanations and pairs whose second side does
not read as Italian are left out. The variety is that of the topic: piemonte and torino give pms, genova and
liguria lij, lombardia, milano, brianza, como, lariano, lecco, pavia, cremona (Cremonese is filed with the
western Lombard sources, as Peri), valtellina and canton-ticino lmo, bergamo, brescia and val-camonica lmo_east.
Pairs whose two sides differ only in a few letters (an Italian proverb "translated" into the same Italian), and
those that explain the sense (tidy of pensieriparole_sud.py, which also strips glosses), are left out too, and so
are the proverbs already in comuni/dialettando or in PacìMT (same text up to case and punctuation), which the
users often copied from there.
clean=0, group = topic:<proverb id>.
--download fetches every page of each topic (one request a second) into raw/pages.json.gz; pages already
there are not fetched again, so an interrupted run resumes.
"""
import difflib, gzip, json, re, sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from pensieriparole_sud import SITE, get, proverbs, split, italian, tidy

TOPICS = {"piemonte": "pms", "torino": "pms", "genova": "lij", "liguria": "lij", "lombardia": "lmo",
          "milano": "lmo", "brianza": "lmo", "como": "lmo", "lariano": "lmo", "lecco": "lmo", "pavia": "lmo",
          "cremona": "lmo", "valtellina": "lmo", "canton-ticino": "lmo", "bergamo": "lmo_east",
          "brescia": "lmo_east", "val-camonica": "lmo_east"}
ADULT = re.compile(r"(?i)espressioni adatte ad un solo pubblico adulto")      # the site's notice, not a proverb


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / "pages.json.gz"
    pages = json.load(gzip.open(path, "rt", encoding="utf-8")) if path.exists() else {}
    for topic in TOPICS:
        first = SITE + topic + "/"
        if "n:" + topic not in pages:
            p = get(first)
            time.sleep(1)
            pages[first] = proverbs(p)
            pages["n:" + topic] = max([int(x) for x in re.findall(r'href="/proverbi/%s/pag(\d+)"' % re.escape(topic), p)] + [1])
        for k in range(2, pages["n:" + topic] + 1):
            url = f"{SITE}{topic}/pag{k}"
            if url not in pages:
                try:
                    pages[url] = proverbs(get(url))
                except Exception as e:                   # a page that fails is left for the next run
                    print(url, e, file=sys.stderr)
                time.sleep(1)
        json.dump(pages, gzip.open(path, "wt", encoding="utf-8"), ensure_ascii=False)
        print(topic, pages["n:" + topic], file=sys.stderr)


def key(s):
    return re.sub(r"\W+", " ", s.lower()).strip()


def elsewhere(data):
    """The proverbs already in Dialettando and PacìMT, which PensieriParole users often copied: (lang, text)."""
    got = set()
    for rel in ("comuni/dialettando", "lombardo/pacimt", "lombardo/pacimt-kimi"):
        for line in open(data / rel / "pairs.tsv", encoding="utf-8"):
            c = line.split("\t")
            got.add(("lmo" if c[0].startswith("lmo") else c[0], key(c[1])))
    return got


def rows(raw):
    pages = json.load(gzip.open(raw / "pages.json.gz", "rt", encoding="utf-8"))
    known = elsewhere(raw.parents[2])
    for url, qs in sorted(pages.items()):
        if url.startswith("n:"):
            continue
        topic = url[len(SITE):].split("/")[0]
        for pid, q in qs:
            p = split(q)
            if not p or not italian(*p):
                continue
            a, b = p
            if re.search(r"(?i)\b(?:significa|vuol dire|si dice|detto|proverbio)\b", b) or len(b) > 3 * len(a):
                continue
            m = re.fullmatch(r"\((.+)\)\.?", b)                  # an Italian side wholly in parentheses
            if m:
                b = m.group(1).strip()
            b = re.sub(r"\s*\([^()]{25,}\)\.?$", "", b)          # a trailing explanation
            b = tidy(a, b)
            if not b or difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() > 0.92 or ADULT.search(a):
                continue
            if (TOPICS[topic][:3], key(a)) in known:
                continue
            yield TOPICS[topic], a, "it", b, "", 0, f"{topic}:{pid}"


if __name__ == "__main__":
    d = data_dir() / "comuni" / "pensieriparole-nw"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))
