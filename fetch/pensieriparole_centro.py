"""Proverbs of Emilia-Romagna, central Italy and Corsica on PensieriParole (user-submitted, mostly 2006-2010),
each written in the dialect with the Italian translation on the next line.

    python fetch/pensieriparole_centro.py <data> [--download]

The page format and the filters are those of pensieriparole_sud.py, whose functions are reused: a proverb is a
<blockquote> with the dialect text, a <br> and the Italian ("Chi va a lèt sanza zèina, tòta la nòt a
s'arvòltla.<br>Chi va a letto senza cena, tutta la notte si rivolta."); blockquotes without a translation
(many proverbs of the Tuscan topics are written only in Italian), explanations and pairs whose second side does
not read as Italian are left out. The variety is that of the topic: bologna, emilia, ferrara, modena, romagna,
mantova and pesaro give eml (Mantuan and Pesarese are filed with the Emilian-Romagnol sources), corsica cos, and
firenze, toscana, lucca, pisa, pistoia, umbria, marche, lazio, roma and rieti cit. Pairs whose two sides differ
only in a few letters (a Tuscan proverb "translated" into the same Italian), and those that explain the sense
(tidy of pensieriparole_sud.py, which also strips glosses), are left out too. clean=0, group =
topic:<proverb id>.
--download fetches every page of each topic (one request a second) into raw/pages.json.gz; pages already
there are not fetched again, so an interrupted run resumes.
"""
import difflib, gzip, json, re, sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from pensieriparole_sud import SITE, get, proverbs, split, italian, tidy

TOPICS = {"bologna": "eml", "emilia": "eml", "ferrara": "eml", "modena": "eml", "romagna": "eml",
          "mantova": "eml", "pesaro": "eml", "corsica": "cos", "firenze": "cit", "toscana": "cit",
          "lucca": "cit", "pisa": "cit", "pistoia": "cit", "umbria": "cit", "marche": "cit", "lazio": "cit",
          "roma": "cit", "rieti": "cit"}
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


def rows(raw):
    pages = json.load(gzip.open(raw / "pages.json.gz", "rt", encoding="utf-8"))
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
            yield TOPICS[topic], a, "it", b, "", 0, f"{topic}:{pid}"


if __name__ == "__main__":
    d = data_dir() / "comuni" / "pensieriparole-centro"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))
