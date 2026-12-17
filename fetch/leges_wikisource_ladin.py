"""Two texts of law in Ladin on it.wikisource that leges_gherdeina.py does not take: the provincial law of Bolzano
1 June 1995, n. 13 on the teaching of Ladin in the secondary schools of the Ladin valleys, with its annex (the
syllabus), in Val Badia Ladin ("Lege provinziala dl 1. de jügn dl 1995, n. 13"), aligned with the Italian page of the
same law; and the legislative decree 22 May 2001, n. 262 in Gherdëina Ladin, whose translation quotes each Italian
passage it inserts into older decrees and gives the Ladin in parentheses after it ("... ferma la loro entrata in
vigore". (La region y la provinzia ...)), so each quotation is paired with its parenthesis.

    python fetch/leges_wikisource_ladin.py <data> [--download]

The law is cut into its sections (article 1, objectives, method, syllabus of the classes I to V) on both sides and
each section is aligned sentence by sentence with the length-based aligner of _align.py; a bead is kept if its cost
is low and the two sides share some character trigrams and carry the same numbers. The Gherdëina version of the annex
printed on the Italian page is an OCR too damaged to use. clean=0, group = document-section.
"""
import functools, gzip, json, re, sys, time, unicodedata, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = {
    "lp13-lld": "Lege provinziala dl 1. de jügn dl 1995, n. 13 Introduziun dl insegnamënt dl lingaz ladin tles scores "
                "secundares de secundo degré",
    "lp13-it": "Legge provinciale (Bolzano) 1 giugno 1995, n. 13 Insegnamento del ladino",
    "dlgs262-lld_gherd": "Decret Legislatif dl 22 de mei 2001, n. 262 Normes de atuazion dl Statut speziel per la "
                         "Region Trentin-Südtirol",
}
D = data_dir() / "ladino" / "leges-wikisource"

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for k, t in PAGES.items():
        q = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                    "titles": t, "format": "json", "formatversion": 2})
        req = urllib.request.Request("https://it.wikisource.org/w/api.php?" + q, headers=UA)
        page = json.loads(urllib.request.urlopen(req, timeout=120).read())["query"]["pages"][0]
        (D / "raw" / f"{k}.wiki.gz").write_bytes(gzip.compress(page["revisions"][0]["slots"]["main"]["content"].encode()))
        time.sleep(1.1)


def raw(k):
    return gzip.decompress((D / "raw" / f"{k}.wiki.gz").read_bytes()).decode().replace("’", "'")


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


# section headings, in the same order on both sides
HEADS = {"lld": [r"^Art\. 1 \(1\)", r"^1\. Obietifs", r"^2\. Indicaziuns", r"^3\. Indicaziuns", r"^Iª tlassa",
                 r"^IIª tlassa", r"^IIIª tlassa", r"^IVª tlassa", r"^Vª tlassa", r"^\[\[Categoria"],
         "it": [r"^Art\. 1\s*$", r"^Art\. 1 Obiettivi", r"^Art\. 2 Indicazioni", r"^Art\. 3\s*$", r"^I classe",
                r"^II classe", r"^III classe", r"^IV classe", r"^V classe", r"^\[\[Categoria"]}
NAMES = ["art1", "obiettivi", "metodo", "programma", "classe1", "classe2", "classe3", "classe4", "classe5"]


def sections(text, heads):
    lines = text.split("\n")
    starts = [next(i for i, l in enumerate(lines) if re.match(h, l.strip())) for h in heads]
    out = []
    for a, b in zip(starts, starts[1:]):
        s = "\n".join(lines[a:b])
        s = re.sub(r"^(?:Art\. \d\s*|\d\. \w+.*|[IV]+ª tlassa|[IV]+ classe|Indicazioni programmatiche|Top|"
                   r"Il comma 1 .*|Publicada .*|\d\)\s*|ALLEGATO A|Programma di ladino .*)$", " ", s, flags=re.M)
        s = re.sub(r"(?<=[\w.])\d\)", " ", s)                              # note calls 1) 2)
        s = re.sub(r"([a-zà])\.([A-ZÈÉ])", r"\1. \2", s)                      # sentences glued without a space
        out.append(" ".join(s.split()))
    return out


rows = []
A, B = sections(raw("lp13-lld"), HEADS["lld"]), sections(raw("lp13-it"), HEADS["it"])
for name, ta, tb in zip(NAMES, A, B):
    sa = [x for part in re.split(r"\s(?=\(\d\)\s)", ta) for x in sentences(part)]
    sb = [x for part in re.split(r"\s(?=\(\d\)\s)", tb) for x in sentences(part)]
    for xa, xb, cost in gale_church(sa, sb):
        if not xa or not xb or cost > 6:
            continue
        x, y = (re.sub(r"^\(\d\)\s+", "", " ".join(z)) for z in (xa, xb))
        if dice(x, y) < 0.25 or re.findall(r"\d+", x) != re.findall(r"\d+", y):
            continue
        rows.append(("lld", x, "it", y, "", 0, f"lp13-1995-{name}"))

t = " ".join(raw("dlgs262-lld_gherd").split())
for m in re.finditer(r'"([A-Z][^"]{30,}?)"\s*(?:\.\s*)?\(((?:Articul [\w-]+\.\s*)?[A-Z][^()]{30,}?)\)', t):
    it_, lld = m[1].strip(), m[2].strip()
    it_ = re.sub(r"^Art\.\s*[\w-]+(?:\.|\s*–)\s*", "", it_)
    lld = re.sub(r"^Articul\s*[\w-]+\.\s*", "", lld)
    for xa, xb, cost in gale_church(sentences(lld), sentences(it_)):
        if xa and xb and cost <= 6:
            rows.append(("lld_gherd", " ".join(xa), "it", " ".join(xb), "", 0, "dlgs262-2001"))
write(D, rows)
