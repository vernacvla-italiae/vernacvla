"""Proverbs of Apulia, the Salento and Calabria on PensieriParole (user-submitted, mostly 2006-2010), each written
in the dialect with the Italian translation on the next line.

    python fetch/pensieriparole_puglia_calabria.py <data> [--download]

The page format and the filters are those of pensieriparole_sud.py, whose functions are reused (split, italian,
tidy): a proverb is a <blockquote> with the dialect text, a <br> and the Italian; blockquotes without a
translation, explanations and pairs whose second side does not read as Italian are left out, and the Italian
loses glosses in brackets and what follows "cioè". The variety is that of the topic: puglia, bari, barletta,
foggia and taranto apu (on the puglia topic, which mixes the whole region, a proverb with -ddh- or with two words
ending in -u and at most one ending in -e is taken as Salentine), salento sal, calabria, reggio-calabria,
vibo-valentia and pazzanese (Pazzano, Reggio Calabria) cal. Explanations that echo enough words of the proverb
to pass the filters were read by eye and are listed in DROP. clean=0 (some translations are free); group = topic:<proverb id>.
--download fetches every page of each topic (one request a second) into raw/pages.json.gz; pages already there
are not fetched again.
"""
import gzip, json, re, sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from pensieriparole_sud import SITE, get, proverbs, split, italian, tidy

TOPICS = {"puglia": "apu", "bari": "apu", "barletta": "apu", "foggia": "apu", "taranto": "apu", "salento": "sal",
          "calabria": "cal", "reggio-calabria": "cal", "vibo-valentia": "cal", "pazzanese": "cal"}
# Read by eye (all 429 pairs left by the filters, 2026-12-21): the Italian explains the sense, says something else
# or drops part of the proverb, while echoing enough of its words to pass tidy.
DROP = set("""
calabria:28668 calabria:28664 calabria:28662 calabria:28658 calabria:28656 calabria:28652 calabria:28630
calabria:28629 calabria:28627 calabria:28626 calabria:28625 calabria:28622 calabria:28621 calabria:28620 calabria:28617
calabria:28616 calabria:28613 calabria:28612 calabria:28610 calabria:28609 calabria:28600 calabria:28595 calabria:28135
calabria:28134 calabria:28132 calabria:28127 calabria:28122 calabria:28121 calabria:28120 calabria:28118 calabria:28116
calabria:28115 calabria:29154 calabria:29153 calabria:29151 calabria:29150 calabria:29149 calabria:29144 calabria:29142
calabria:29139 calabria:29138 calabria:29136 calabria:28777 calabria:28775 calabria:28765 calabria:28741 calabria:28711
calabria:28708 calabria:28702 calabria:28693 calabria:28691 calabria:28690 calabria:28689 calabria:28684 calabria:28681
calabria:28679 foggia:76800 pazzanese:48011 puglia:51746 puglia:51744 puglia:51741 puglia:51737 puglia:51736
puglia:50645 puglia:67127 puglia:62572 puglia:62564 puglia:62563 puglia:62561 puglia:62560 puglia:62195 puglia:60234
puglia:59349 puglia:56303 puglia:29403 puglia:29404 reggio-calabria:48075 salento:52877 salento:52870 salento:52842
taranto:52938 taranto:52933 taranto:52929 taranto:52928 taranto:52927 vibo-valentia:53847 vibo-valentia:53845
vibo-valentia:53831 vibo-valentia:53774 vibo-valentia:53764
""".split())


def lang(topic, a):
    """The code of the topic; on the puglia topic a proverb with -ddh- or with final -u and no final -e is Salentine."""
    if topic == "puglia":
        w = re.findall(r"\w{3,}", a.lower())
        if "ddh" in a.lower() or (sum(x.endswith("u") for x in w) >= 2 and sum(x.endswith("e") for x in w) <= 1):
            return "sal"
    return TOPICS[topic]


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
            n = re.findall(r'href="/proverbi/%s/pag(\d+)"' % re.escape(topic), p)
            pages["n:" + topic] = max([int(x) for x in n] + [1])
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
            b = re.sub(r"^\((.*)\)\.?$", r"\1", b)            # the whole Italian in parentheses
            if re.search(r"(?i)\b(?:significa|vuol dire|si dice|detto|proverbio)\b", b) or len(b) > 3 * len(a):
                continue
            b = tidy(a, b)
            if b and f"{topic}:{pid}" not in DROP:
                yield lang(topic, a), a, "it", b, "", 0, f"{topic}:{pid}"


if __name__ == "__main__":
    d = data_dir() / "comuni" / "pensieriparole-puglia-calabria"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))
