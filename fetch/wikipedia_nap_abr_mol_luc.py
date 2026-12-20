"""Neapolitan, Campanian, Abruzzese, Molisan and Lucanian examples with their Italian translation in it.wikipedia
(CC BY-SA 4.0) -> comuni/wikipedia-nap-abr-mol-luc:
(i) the {{Citazione}} templates with lingua=nap or napoletano (songs such as Era de maggio and Torna a Surriento,
Basile, 'A livella, sayings), which give the Italian translation as first parameter and the original as a later one,
paired as in wikipedia_citazioni_isole.py (stanza by stanza, a short stanza line by line, a quotation of up to 3
lines whole);
(ii) the examples of the articles on the dialects of Campania, Abruzzo, Molise and Basilicata (ARTICLES below, with
the code each one gets), read as in wikipedia_dialetti_sud.py: an italic form followed by its translation in square
or round brackets, the tables with an "Italiano" column and a dialect column, and the Lord's Prayer line by line.
Pairs that are not Neapolitan-Italian (a {{Citazione}} in Sicilian or Calabrian filed under lingua=nap, quotations
whose Italian is the original) are dropped by the checks below; DROP lists the few pairs found wrong on reading.
clean=0, group = article title.

    python fetch/wikipedia_nap_abr_mol_luc.py <data> [--download]

--download finds the articles with CirrusSearch (insource:"lingua=nap", "lingua=napoletano"), adds ARTICLES, and keeps
their wikitext, gzipped, in raw/articles.json.gz (one request a second).
"""
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikipedia_citazioni_isole import api, templates, params, pair
import wikipedia_dialetti_sud as wds

OUT = data_dir() / "comuni" / "wikipedia-nap-abr-mol-luc"
RAW = OUT / "raw" / "articles.json.gz"
CODES = ("nap", "napoletano")
ARTICLES = {"Lingua napoletana": "nap", "Dialetto napoletano": "nap", "Grammatica napoletana": "nap",
            "Dialetti campani": "nap", "Dialetti ischitani": "nap", "Dialetto arianese": "nap",
            "Dialetto beneventano": "nap", "Dialetti cilentani": "nap", "Dialetti irpini": "nap",
            "Dialetti dell'Abruzzo": "abr", "Dialetti abruzzesi orientali": "abr", "Dialetto teatino": "abr",
            "Dialetto teramano": "abr", "Dialetto aquilano": "abr", "Dialetti della Marsica": "abr",
            "Dialetti molisani": "mol", "Dialetti lucani": "luc", "Dialetti dell'area appenninica lucana": "luc",
            "Dialetti dell'area metapontina": "luc", "Dialetti dell'area arcaica calabro-lucana": "luc",
            "Dialetto marateota": "luc"}
wds.DIALECT_COL = re.compile(r"(?i)^(?:dialetto |in |lingua )?(?:napoletano|napoletana|campano|irpino|cilentano|"
                             r"ischitano|beneventano|arianese|abruzzese|teatino|chietino|teramano|aquilano|"
                             r"marsicano|avezzanese|pescarese|vastese|lancianese|molisano|campobassano|agnonese|"
                             r"isernino|termolese|lucano|potentino|materano|marateota|dialetto)\b")
# a quotation under lingua=nap whose text is in another variety, or not a translation
OTHER = re.compile(r"(?i)sicilian|calabres|pugliese|garganic|salentin|romanesc|latino|spagnol")
DROP = set()
# quotations under lingua=nap in the dialects of Sora and Isola del Liri (southern Lazio) and of the Gargano, and the
# medieval texts of "Lingua napoletana", whose Italian is a loose paraphrase
SKIP = {"Fonologia del dialetto di Sora", "Lirinia", "Rignano Garganico", "Lingua napoletana"}
# brackets of the dialect articles that hold a grammatical label, an area or a phonetic term instead of a translation
LABEL = re.compile(r"(?i)^(?:plur|masch|femm|sing|neutro)\b|sillaba|abruzzo|molise|campania|basilicata|"
                   r"marsicano|teramano|chietino|aquilano|vastese|napoletano|lucano|pronuncia")


def key(s):
    return re.sub(r"[^a-zà-ÿ]", "", s.lower())


def download():
    titles = set(ARTICLES)
    for code in CODES:
        off = 0
        while off is not None:
            d = api(action="query", list="search", srsearch=f'insource:"lingua={code}"', srlimit=100, sroffset=off,
                    srnamespace=0)
            titles |= {s["title"] for s in d["query"]["search"]}
            off = d.get("continue", {}).get("sroffset")
    pages, titles = {}, sorted(titles)
    for k in range(0, len(titles), 50):
        d = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[k:k + 50]),
                redirects=1)
        pages.update({p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in d["query"]["pages"]
                      if "revisions" in p})
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def citations(text):
    for start, body in templates(text, "citazione"):
        pos, named = params(body)
        if named.get("lingua", "").strip().lower() not in CODES or len(pos) < 3:
            continue
        ita = pos[0]
        orig = pos[3] if len(pos) > 3 and pos[3].strip() else next(
            (p for p in pos[2:][::-1] if len(wds.plain(p)) >= 0.4 * len(wds.plain(ita))), "")
        if not orig or OTHER.search(text[max(0, start - 200):start]):
            continue
        yield from pair(orig, ita)


def main():
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for title, text in sorted(pages.items()):
        found = [] if title in SKIP else [("nap", x, y) for x, y in citations(text)]
        lang = ARTICLES.get(title)
        if lang:
            found += [(lang, x, y) for f in (wds.inline, wds.tables, wds.pater) for x, y in f(text)
                      if not LABEL.search(y) and "(" not in x]
        for lg, x, y in found:
            if key(x) != key(y) and (x, y) not in DROP:
                rows.append((lg, x, "it", y, "", 0, title))
    write(OUT, rows)


if __name__ == "__main__":
    main()
