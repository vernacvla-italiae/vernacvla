"""Proverbs of Sicily and Sardinia on PensieriParole (user-submitted, mostly 2006-2010), each written in the
dialect with the Italian translation on the next line.

    python fetch/pensieriparole_isole.py <data> [--download]

The page format and the filters are those of pensieriparole_sud.py, whose functions are reused: a proverb is a
<blockquote> with the dialect text, a <br> (or two) and the Italian ("Domo chena misura, domo chena ventura.<br>
<br>Casa senza misura, casa senza fortuna."); blockquotes with one line and no translation (the Sardinia topic
has several proverbs written only in Italian), explanations and pairs whose second side does not read as Italian
are left out. Topic sicilia gives scn, sardegna srd; on the Sardinia topic, proverbs with a Gallurese or
Sassarese mark (the articles "lu", "li", the -ddh- spelling) or a Corsican one ("ghj", "chj", "hè") are left
out, since these varieties have no code here. An Italian side wholly in parentheses loses them, and a trailing
explanation in parentheses ("La pentola guardata non bolle mai (quando una cosa si aspetta ...)") is cut.
clean=0, group = topic:<proverb id>.
--download fetches every page of the two topics (one request a second) into raw/pages.json.gz; pages already
there are not fetched again.
"""
import gzip, json, re, sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from pensieriparole_sud import SITE, get, proverbs, split, italian

TOPICS = {"sicilia": "scn", "sardegna": "srd"}
NORTH = re.compile(r"(?i)\b(?:lu|li|cun lu)\b|ddh|ghj|chj|\bhè\b|\bà\b")  # Gallurese, Sassarese, Corsican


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
            pages["n:" + topic] = max([int(x) for x in re.findall(r'href="/proverbi/%s/pag(\d+)"' % topic, p)] + [1])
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
            if "(" not in a:                                  # a trailing explanation in parentheses
                b = re.sub(r"\s*\([^()]*\)\s*\.?$", "", b) or b
            if re.search(r"(?i)\b(?:significa|vuol dire|si dice|detto|proverbio)\b", b) or len(b) > 3 * len(a):
                continue
            if topic == "sardegna" and NORTH.search(a):
                continue
            yield TOPICS[topic], a, "it", b, "", 0, f"{topic}:{pid}"


if __name__ == "__main__":
    d = data_dir() / "comuni" / "pensieriparole-isole"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))
