"""Piedmontese, Ligurian, Lombard, Francoprovençal and Alpine Occitan quotations with their Italian translation in
it.wikipedia (CC BY-SA 4.0): the {{Citazione}} templates with lingua=pms, piemontese (pms), lij, ligure, genovese
(lij), lmo, lombardo, milanese (lmo), bergamasco, bresciano (lmo_east), frp, francoprovenzale (frp), oc, oci or
occitano (oci_alp), which give the Italian translation as first parameter and the original as a later one ->
comuni/wikipedia-citazioni-nw.

    python fetch/wikipedia_citazioni_nw.py <data> [--download]

As wikipedia_citazioni_isole.py, whose functions this converter uses: --download finds the articles with
CirrusSearch (insource:"lingua=<code>" plus a regex on the parameter) and keeps their wikitext, gzipped, in raw/;
a quotation is paired stanza by stanza, a short stanza line by line, a quotation of at most 3 lines whole. Quotations whose 300 characters before
name another language or region (Provençal, Gascon, Catalan, Savoyard, Swiss, Venetian, Emilian, ...) are left
out, and an Occitan quotation is kept only when its article names the Occitan valleys of Piedmont (Varaita,
Maira, Stura, Vermenagna, Pellice, Chisone, Germanasca, Susa, Frassino) and no troubadour, since most Occitan
quotations of it.wikipedia are troubadours and texts of France. A Lombard quotation is filed as lmo_east when the
beginning of its article (other than the Lingua articles) names the province of Bergamo or Brescia.
clean=0, group = article title.
"""
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikipedia_citazioni_isole import api, templates, params, plain, pair

OUT = data_dir() / "comuni" / "wikipedia-citazioni-nw"
RAW = OUT / "raw" / "articles.json.gz"
LANG = {"pms": "pms", "piemontese": "pms", "lij": "lij", "ligure": "lij", "genovese": "lij", "lmo": "lmo",
        "lombardo": "lmo", "milanese": "lmo", "bergamasco": "lmo_east", "bresciano": "lmo_east", "frp": "frp",
        "francoprovenzale": "frp", "oc": "oci_alp", "oci": "oci_alp", "occitano": "oci_alp"}
OTHER = re.compile(r"(?i)provenzal|guascon|catalan|limosin|linguadoc|trovator|savoiard|svizzer|lionese|venet|"
                   r"emilian|romagnol|friulan|ladin")
ALPINE = re.compile(r"(?i)varaita|maira|valle stura|val stura|vermenagna|pellice|chisone|germanasca|val di susa|"
                    r"valle di susa|valsusa|valli occitane|frassino")
TROUBADOUR = re.compile(r"(?i)trovator|trobador|troubadour")
EAST = re.compile(r"(?i)provincia di (?:bergamo|brescia)|bergamasc|bresciano|bresciana|val camonica|valcamonica")


def download():
    titles = set()
    for code in LANG:
        off = 0
        while off is not None:
            # the phrase search alone also matches "lingua piemontese" in the prose: the regex keeps the parameter
            q = f'insource:"lingua={code}" insource:/lingua *= *{code}[ |}}]/i'
            d = api(action="query", list="search", srsearch=q, srlimit=100, sroffset=off, srnamespace=0)
            if "query" not in d:
                sys.exit(f"{code}: {d}")
            titles |= {s["title"] for s in d["query"]["search"]}
            off = d.get("continue", {}).get("sroffset")
    pages, titles = {}, sorted(titles)
    for k in range(0, len(titles), 50):
        d = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[k:k + 50]))
        pages.update({p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in d["query"]["pages"]
                      if "revisions" in p})
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def citations(text, title=""):
    for start, body in templates(text, "citazione"):
        pos, named = params(body)
        lang = LANG.get(named.get("lingua", "").strip().lower())
        if not lang or len(pos) < 3:
            continue
        ita = pos[0]
        orig = pos[3] if len(pos) > 3 and pos[3].strip() else next(
            (p for p in pos[2:][::-1] if len(plain(p)) >= 0.4 * len(plain(ita))), "")
        if not orig or OTHER.search(text[max(0, start - 300):start] + body):
            continue
        if lang == "oci_alp" and (not ALPINE.search(text) or TROUBADOUR.search(text)):
            continue
        if lang == "lmo" and not title.startswith("Lingua") and EAST.search(text[:3000]):  # Bergamo or Brescia
            lang = "lmo_east"
        for x, y in pair(orig, ita):
            yield lang, x, y


def main():
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for title, text in pages.items():
        rows += [(lang, x, "it", y, "", 0, title) for lang, x, y in citations(text, title) if x.lower() != y.lower()]
    write(OUT, rows)


if __name__ == "__main__":
    main()
