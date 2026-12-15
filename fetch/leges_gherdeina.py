"""Texts of law in Gherdëina Ladin translated by the Provincia autonoma di Bolzano and transcribed on it.wikisource,
aligned with their Italian text on it.wikisource article by article and, inside an article, sentence by sentence
with the length-based aligner of _align.py: the Italian Constitution ("Costituzion dla Republica Taliana"), the
Alpine Convention of 1991 ("Cunvenzion dla Elpes") and the provincial law of Bolzano 19 September 2008, n. 7 on
farm holidays ("Regulamentazion dla feries sun l luech da paur").

    python fetch/leges_gherdeina.py <data> [--download]

The articles of the Constitution changed after the translation was made (constitutional laws of 2012-2023: articles
9, 33, 41, 56, 57, 58, 59, 81, 97, 117, 119) and article 116 (whose Italian has a later wording) are left out; the
footnotes of the Ladin text (amendment notes) are cut. A bead is kept if its cost is low, the two sides share some
character trigrams and carry the same numbers. clean=0, group = document-article.
"""
import functools, gzip, json, re, sys, time, unicodedata, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DOCS = {  # key: (Ladin title, Italian title, Ladin heading, Italian heading, articles to skip)
    "costituzion": ("Costituzion dla Republica Taliana", "Italia, Repubblica - Costituzione",
                    r"^(?:Art\.\s*(\d+)|([IVX]+)\.)\s*$", r"^=+\s*(?:Art\.\s*(\d+)|([IVX]+))\s*=+$",
                    {9, 33, 41, 56, 57, 58, 59, 81, 97, 116, 117, 119}),
    "elpes": ("Cunvenzion dla Elpes", "Convenzione delle Alpi",
              r"^(?:Articu?l\s*(\d+)|(Preambul))\b.*$", r"^(?:Articolo\s*(\d+)|(Preambolo))\b.*$", set()),
    "agriturismo": ("Lege provinziela di 19 de setëmber dl 2008, n. 7 - Regulamentazion dla feries sun l luech da paur",
                    "Legge provinciale (Bolzano) 19 settembre 2008, n. 7 - Disciplina dell'agriturismo",
                    r"^(\d+)\.(?=\s*\()", r"^Art\.\s*(\d+)\b", set()),
}
D = data_dir() / "ladino" / "leges-gherdeina"

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for doc, (tl, ti, *_) in DOCS.items():
        for k, t in (("lld_gherd", tl), ("it", ti)):
            q = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                        "titles": t, "format": "json", "formatversion": 2})
            req = urllib.request.Request("https://it.wikisource.org/w/api.php?" + q, headers=UA)
            page = json.loads(urllib.request.urlopen(req, timeout=120).read())["query"]["pages"][0]
            text = page["revisions"][0]["slots"]["main"]["content"]
            (D / "raw" / f"{doc}-{k}.wiki.gz").write_bytes(gzip.compress(text.encode()))
            time.sleep(1)


def clean(s):
    s = re.sub(r"^\s*=.*$|^\s*(?:TITUL|PERT|Sezion|DESPUSIZIONS)\b.*$|^[^a-zà-ÿ]*$", " ", s, flags=re.M)  # headings
    s = re.sub(r"<br\s*/?>|<[^>]+>|'''?|\{\{[^{}]*\}\}|^[:*]+\s*", " ", s, flags=re.M)
    return " ".join(s.split())


def sections(text, head):
    """{key: text}: articles 'Art. N' and the transitional provisions 'I'..'XVIII'."""
    out, key, buf = {}, None, []
    for line in text.split("\n"):
        m = re.match(head, line.strip())
        if m:
            if key:
                out[key] = clean("".join(buf))
            key, buf = next(g for g in m.groups() if g), [line.strip()[m.end():] + "\n"]
        elif key:
            buf.append(line + "\n")
    if key:
        out[key] = clean("".join(buf))
    return out


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


rows = []
for doc, (_, _, hl, hi, skip) in DOCS.items():
    lld = gzip.decompress((D / "raw" / f"{doc}-lld_gherd.wiki.gz").read_bytes()).decode()
    ita = gzip.decompress((D / "raw" / f"{doc}-it.wiki.gz").read_bytes()).decode()
    lld = re.split(r"\n\s*1\s+L (?:art|coma)\b", lld)[0]                       # the footnotes
    lld = re.sub(r"^(?!Art|\d+\.)(.*?(?<=[.;:a-zë]))\s*\d{1,2}\)?\s*$", r"\1", lld, flags=re.M)  # footnote calls
    lld = re.sub(r"Bollettino Ufficiale n\. [^\n]*?\d{4} \d+", " ", lld)        # running heads of the BU
    A, B = sections(lld, hl), sections(ita, hi)
    for k in A:
        if k not in B or (k.isdigit() and int(k) in skip):
            continue
        sa, sb = ([x for part in re.split(r"\s(?=:?\(\d{1,2}\)\s)", T[k]) for x in sentences(part)] for T in (A, B))
        if not sa or not sb:
            continue
        for xa, xb, cost in gale_church(sa, sb):
            if not xa or not xb or cost > 6:
                continue
            x, y = (re.sub(r"(?:^|\s)[a-h]\.$", "", " ".join(z)).strip() for z in (xa, xb))   # list letters
            x, y = (re.sub(r"^(?::?\(\d{1,2}\)|\d{1,2}\.)\s+", "", z) for z in (x, y))     # paragraph numbers
            if dice(x, y) < 0.2 or re.findall(r"\d+", x) != re.findall(r"\d+", y):
                continue
            rows.append(("lld_gherd", x, "it", y, "", 0, f"{doc}-{k}"))
write(D, rows)
