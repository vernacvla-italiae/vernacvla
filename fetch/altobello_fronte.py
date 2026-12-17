"""Glosses of the footnotes of Giuseppe Altobello, Da lu fronte. Lettere de nu campuasciane
(Campobasso, Colitti, 1918), sonnets in the dialect of Campobasso (Molise), from the transcription
of nap.wikisource: each word or phrase marked in the verse with its Italian gloss ("tupanara",
"talpa"; "a la scurdata", "all'improvviso").

    python fetch/altobello_fronte.py <data> [--download]

The note n of a page glosses the words just before <sup>n</sup> in the verse. The gloss does not say
where the glossed phrase starts, so the dialect side is the last words before the mark, as many as
the words of the gloss (1 to 4) without its leading preposition or article when the dialect has
none; a few longer phrases are corrected by hand in FIX. Notes that explain rather than translate
are left out. Only pages proofread (level 3 or 4) are read. clean=0, group = page of the djvu.
"""
import gzip, json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "molisano", "altobello-fronte")
TITLE = "Da lu fronte - Lettere de nu Campuasciane.pdf"
RAW = os.path.join(D, "raw", "pages.json.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    pages, cont = {}, {}
    while True:
        q = {"action": "query", "generator": "allpages", "gapnamespace": 250, "gapprefix": TITLE + "/",
             "gaplimit": 50, "prop": "revisions|proofread", "rvprop": "content", "rvslots": "main",
             "format": "json", **cont}
        req = urllib.request.Request("https://nap.wikisource.org/w/api.php?" + urllib.parse.urlencode(q),
                                     headers=UA)
        d = json.load(urllib.request.urlopen(req, timeout=60))
        for p in d["query"]["pages"].values():
            pages[p["title"]] = (p.get("proofread", {}).get("quality"),
                                 p["revisions"][0]["slots"]["main"]["*"])
        if "continue" not in d:
            break
        cont = d["continue"]
        time.sleep(1)
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    gzip.open(RAW, "wt", encoding="utf-8").write(json.dumps({"pages": pages}, ensure_ascii=False))

# (page, note): dialect side where the rule of the last words gets it wrong
FIX = {("11", "3"): "a lu sprufunne", ("11", "4"): "a la scurdata", ("11", "5"): "nfunne nfunne",
       ("7", "3"): "fraccanne", ("7", "4"): None,   # gloss cut at the page end ("le ha per-")
       ("13", "11"): "quarchià", ("15", "4"): "scròcchene", ("17", "2"): "appena ffore",
       ("9", "7"): "ce cagnatte cera"}
SKIP_IT = re.compile(r"^(cioè|vedi|si dice|così|nome|detto|allude|il soldato|la frase)", re.I)
LEAD = {"il", "lo", "la", "i", "gli", "le", "un", "una", "uno", "di", "a", "in", "nel", "nella", "al", "alla"}

pages = json.loads(gzip.open(RAW, "rt", encoding="utf-8").read())["pages"]
rows = []
for title, (q, t) in pages.items():
    if q not in (3, 4):
        continue
    page = title.rsplit("/", 1)[1]
    t = re.sub(r"<noinclude>.*?</noinclude>", "", t, flags=re.S)
    parts = t.split("_____")
    if len(parts) < 2:
        continue
    verse, notes = parts[0], "".join(parts[1:])
    gl = dict(re.findall(r"<sup>\s*(\d+)\s*</sup>\s*([^<]+)", notes))
    verse = re.sub(r"<br\s*/?>|<center>|</center>|^:+", " ", verse, flags=re.M)
    for m in re.finditer(r"<sup>\s*(\d+)\s*</sup>", verse):
        n = m.group(1)
        if n not in gl:
            continue
        it = gl[n].strip().rstrip(".;, ")
        if SKIP_IT.match(it) or not 1 <= len(it.split()) <= 4:
            continue
        before = re.sub(r"<sup>\s*\d+\s*</sup>", " ", verse[:m.start()])
        words = re.findall(r"[\w'’]+", before)
        k = len(it.split())
        if k > 1 and it.split()[0].lower() in LEAD and k <= len(words) and \
                words[-k].lower() not in LEAD | {"lu", "na", "nu", "de", "dde", "ne"}:
            k -= 1
        dia = FIX.get((page, n), " ".join(words[-k:]))
        if dia is None:
            continue
        rows.append(("mol", dia, "it", it, "", 0, page))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
