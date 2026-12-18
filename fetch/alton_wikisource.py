"""Tales of Giovanni Alton (Proverbi, tradizioni e anneddoti delle valli ladine orientali, Innsbruck, 1881) in the
Ladin of Colfosco, as transcribed in modern spelling on the multilingual Wikisource with Alton's Italian version
after the heading "Traduzione", aligned sentence by sentence.

    python fetch/alton_wikisource.py <data> [--download]

The pages are those of Category:Ladin and Category:Multilingual ladin whose author is Alton and which have the
"Traduzione" heading (--download lists them through the API and keeps their wikitext). The Ladin text and the
Italian are each joined into one paragraph and aligned with the length-based aligner of _align.py; beads above
the cost threshold are dropped. The same tales are in ladino/alton in the 1881 spelling, read from the OCR; here
the spelling is the modern one of Val Badia. Alton's version is close but not literal: clean=0, group = title.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://wikisource.org/w/api.php"
D = data_dir() / "ladino" / "alton-wikisource"
RAW = D / "raw" / "pages.json.gz"
TR = re.compile(r"'''+\s*traduzione\s*'''+", re.I)


def api(**p):
    time.sleep(1)
    q = urllib.parse.urlencode(dict(format="json", formatversion=2, **p))
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + "?" + q, headers=UA), timeout=120).read())


if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    titles = set()
    for cat in ("Category:Ladin", "Category:Multilingual ladin"):
        cont = {}
        while True:
            d = api(action="query", list="categorymembers", cmtitle=cat, cmlimit=500, cmnamespace=0, **cont)
            titles.update(m["title"] for m in d["query"]["categorymembers"])
            if "continue" not in d:
                break
            cont = d["continue"]
    titles, pages = sorted(titles), {}
    for i in range(0, len(titles), 50):
        d = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[i:i + 50]))
        for p in d["query"]["pages"]:
            x = p["revisions"][0]["slots"]["main"]["content"] if "revisions" in p else ""
            if re.search(r"author\s*=\s*[^|\n]*Alton", x) and TR.search(x):
                pages[p["title"]] = x
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode()))

pages = json.loads(gzip.decompress(RAW.read_bytes()))


def clean(s):
    s = re.sub(r"\{\{header.*?\}\}", " ", s, flags=re.S)
    s = re.sub(r"<ref.*?</ref>|<[^>]+>|\[\[Category:[^\]]*\]\]|^\s*da \[\[.*$", " ", s, flags=re.M)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s).replace("'''", "").replace("''", "")
    s = s.replace("ʼ", "'").replace("﻿", "")
    ps = [" ".join(p.split()) for p in re.split(r"\n\s*\n", s)]
    return " ".join(p for p in ps if len(p.split()) > 6)      # drops the title line


rows = []
for title, x in sorted(pages.items()):
    sec = re.search(r"section\s*=\s*([^\n|]*)", x)
    if not sec or "Colfosch" not in sec.group(1):
        continue
    lad, ita = TR.split(x, 1)
    for a, b in align_text([clean(lad)], [clean(ita)], max_cost=6.0):
        rows.append(("lld", a, "it", b, "", 0, title))

write(D, rows)
