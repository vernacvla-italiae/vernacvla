"""Legge regionale FVG 22 marzo 1996, n. 15 (Norme per la tutela e la promozione della lingua e della cultura
friulane) in Friulian, from it.wikisource ("Leç regjonâl 22 di Març dal 1996, nr. 15"), aligned with the Italian
text of lexview (testo vigente) article by article and, inside an article, sentence by sentence with the
length-based aligner of _align.py.

    python fetch/lr15_1996_fur.py <data> [--download]

The law was amended many times after the Friulian version was made, and some articles were repealed: a bead is kept
only if its cost is low, the two sides share enough character trigrams and carry the same numbers, so the articles
whose wording changed drop out. Article titles in parentheses are paired too. clean=0, group = article.
"""
import functools, gzip, html, json, re, sys, time, unicodedata, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
FUR = 'Leç regjonâl 22 di Març dal 1996, nr. 15 "Normis pe tutele e pe promotsion de lenghe e de culture furlanis'
ITA = "https://lexview-int.regione.fvg.it/fontinormative/xml/xmlLex.aspx?anno=1996&legge=15"
D = data_dir() / "friulano" / "lr15-1996"

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    q = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                "titles": FUR, "format": "json", "formatversion": 2})
    req = urllib.request.Request("https://it.wikisource.org/w/api.php?" + q, headers=UA)
    page = json.loads(urllib.request.urlopen(req, timeout=120).read())["query"]["pages"][0]
    (D / "raw" / "fur.wiki.gz").write_bytes(gzip.compress(page["revisions"][0]["slots"]["main"]["content"].encode()))
    time.sleep(1)
    (D / "raw" / "it.html.gz").write_bytes(gzip.compress(urllib.request.urlopen(
        urllib.request.Request(ITA, headers=UA), timeout=120).read()))


def articles(lines):
    out, key = {}, None
    for l in lines:
        m = re.fullmatch(r"Art\.\s*(\d+(?:\s*bis)?)\s*", l)
        if m:
            key = re.sub(r"\s+", "", m[1])
            out[key] = []
        elif key:
            out[key].append(l)
    return out


fur = gzip.decompress((D / "raw" / "fur.wiki.gz").read_bytes()).decode()
fur = re.sub(r"\{\{[^{}]*\}\}|'''?|<[^>]+>|^\*+", " ", fur, flags=re.M)
F = articles([" ".join(l.split()) for l in fur.split("\n") if l.strip()])
ita = gzip.decompress((D / "raw" / "it.html.gz").read_bytes()).decode("utf-8", "replace")
ita = re.sub(r'<div class="decorazione">.*?</div>', "", ita, flags=re.S)
ita = html.unescape(re.sub(r"<[^>]+>", "\n", ita[ita.find("TITOLO I\n") if "TITOLO I\n" in ita else 0:]))
ilines = [" ".join(l.split()) for l in ita.split("\n") if l.strip()]
start = max(i for i, l in enumerate(ilines) if re.fullmatch(r"Art\.\s*1", l) and i + 1 < len(ilines) and ilines[i + 1].startswith("("))
ilines = [l for l in ilines[start:] if not re.fullmatch(r"\d+\.|[a-z]\)|\(\d+\)|\d+", l)]   # paragraph numbers, note calls
I = articles(ilines)


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


rows = []
for k, fl in F.items():
    il = I.get(k)
    if not il:
        continue
    il = [l for l in il if not re.match(r"(?i)note|testo|art\. \d+.*(sostituit|abrogat|aggiunt)", l)]
    sa = [s for l in fl for s in sentences(re.sub(r"^[a-z]\)\s*", "", l))]
    sb = [s for l in il for s in sentences(re.sub(r"^[a-z]\)\s*", "", l))]
    for xa, xb, cost in gale_church(sa, sb):
        if not xa or not xb or cost > 6:
            continue
        x, y = " ".join(xa).strip(" ;:"), " ".join(xb).strip(" ;:")
        if dice(x, y) < 0.3 or re.findall(r"\d+", x) != re.findall(r"\d+", y):
            continue
        rows.append(("fur", x, "it", y, "", 0, f"art-{k}"))
write(D, rows)
