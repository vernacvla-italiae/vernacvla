"""Short prose in the Lombard of Novara and of Massino Visconti on pms.wikisource whose Italian translation is a
subpage of the text (category "Tradussion italian-e"; fetch/poesie_pms_wikisource.py leaves these out because their
paragraphs do not correspond one to one). Each text and its translation are cut into sentences and aligned by
Gale and Church over the whole text (fetch/_align.py, with 1-3 and 3-1 beads), and a bead is kept only if its sides
share enough character trigrams (accents removed), which the many cognates make a check of the alignment.

    python fetch/noarese_prosa.py <data> [--download]

--download stores the wikitext of each text and of its Italian subpage in raw/pages.json.gz. lang lmo (all are in
the categories Noarèis or Massranèis), except Quiga's "Doi sigion d'amor", set in the Biellese and written in Piedmontese
(nen, ëd, a l'heva), which is pms. clean=0, group = text.
"""
import functools, gzip, json, re, sys, time, pathlib, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import LOOSE, gale_church, sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://pms.wikisource.org/w/api.php?"
D = data_dir() / "lombardo" / "noarese-prosa"
LOMBARD = {"Noarèis", "Massranèis"}
PIEDMONTESE = {"Antonio Quiga/Doi sigion d'amor"}          # categorised Massranèis, but Biellese Piedmontese
MIN_DICE = 0.3


def get(**q):
    time.sleep(1.1)
    req = urllib.request.Request(API + urllib.parse.urlencode(dict(q, format="json", formatversion=2)), headers=UA)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    d = get(action="query", list="categorymembers", cmtitle="Categorìa:Tradussion italian-e", cmlimit=500)
    subs = [m["title"] for m in d["query"]["categorymembers"] if m["title"].count("/") >= 2]
    out = {}
    for s in subs:
        par = s.rsplit("/", 1)[0]
        d = get(action="query", prop="revisions|categories", rvprop="content", rvslots="main", cllimit="max", titles=f"{par}|{s}")
        pages = {p["title"]: p for p in d["query"]["pages"]}
        if par not in pages or "revisions" not in pages[par]:
            continue
        out[par] = {"text": pages[par]["revisions"][0]["slots"]["main"]["content"],
                    "it": pages[s]["revisions"][0]["slots"]["main"]["content"],
                    "cats": [c["title"].split(":", 1)[1] for c in pages[par].get("categories", [])]}
    (D / "raw" / "pages.json.gz").write_bytes(gzip.compress(json.dumps(out, ensure_ascii=False).encode()))


def body(w):
    w = re.split(r"'''\s*Tradu|\n==+\s*(?:Manere|Nòte|Note)", w)[0]
    w = re.sub(r"\[\[Categor[^\]]*\]\]|\[\[[^\]|]*\|Artorn\]\]|<ref.*?</ref>|<[^>]+>|^==.*?==\s*$|^-{4,}|'{2,}|\{\{[^}]*\}\}", "", w, flags=re.M | re.S)
    w = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", w)
    w = re.sub(r"(?<=[a-zà-ù.,!?])\d\b", "", w)                 # footnote numbers glued to a word
    return [s for p in re.split(r"\n\s*\n|\n(?=[A-ZÀ-Ü«“\"—-])", w) for s in sentences(" ".join(p.split())) if len(s) > 1]


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


rows = []
for title, p in json.loads(gzip.decompress((D / "raw" / "pages.json.gz").read_bytes())).items():
    if not LOMBARD & set(p["cats"]):
        print("not Lombard:", title, file=sys.stderr)
        continue
    a, b = body(p["text"]), body(p["it"])
    n = 0
    for xa, xb, _ in gale_church(a, b, LOOSE):
        x, y = " ".join(xa).strip(" —-–"), " ".join(xb).strip(" —-–")
        if xa and xb and dice(x, y) >= MIN_DICE and 0.5 <= len(x) / len(y) <= 2:
            rows.append(("pms" if title in PIEDMONTESE else "lmo", x, "it", y, "", 0, title))
            n += 1
    print(title, len(a), len(b), n, file=sys.stderr)
write(D, rows)
