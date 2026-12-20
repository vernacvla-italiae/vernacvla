"""Emilian, Romagnol, Romanesco and Corsican quotations with their Italian translation in it.wikipedia (CC BY-SA
4.0): the {{Citazione}} templates with lingua=eml, egl, rgn (Emilian and Romagnol), romanesco, co or cos (Corsican),
which give the Italian translation as first parameter and the original as a later one -> comuni/
wikipedia-citazioni-centro.

    python fetch/wikipedia_citazioni_centro.py <data> [--download]

As wikipedia_citazioni_isole.py, whose functions this converter uses: --download finds the articles with
CirrusSearch (insource:"lingua=<code>") and keeps their wikitext, gzipped, in raw/; a quotation is paired stanza by
stanza, a short stanza line by line, a quotation of at most 3 lines whole. Quotations whose 300 characters before
mention Gallurese or Sassarese (Corsican-like varieties of Sardinia, filed by some articles under lingua=co) are
left out. clean=0, group = article title.
"""
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikipedia_citazioni_isole import api, templates, params, plain, pair

OUT = data_dir() / "comuni" / "wikipedia-citazioni-centro"
RAW = OUT / "raw" / "articles.json.gz"
LANG = {"eml": "eml", "egl": "eml", "rgn": "eml", "romanesco": "cit", "co": "cos", "cos": "cos"}
OTHER = re.compile(r"(?i)gallur|sassares|maddalenin|algheres|tabarchin")


def download():
    titles = set()
    for code in LANG:
        off = 0
        while off is not None:
            d = api(action="query", list="search", srsearch=f'insource:"lingua={code}"', srlimit=100, sroffset=off,
                    srnamespace=0)
            titles |= {s["title"] for s in d["query"]["search"]}
            off = d.get("continue", {}).get("sroffset")
    pages, titles = {}, sorted(titles)
    for k in range(0, len(titles), 50):
        d = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[k:k + 50]))
        pages.update({p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in d["query"]["pages"]
                      if "revisions" in p})
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def citations(text):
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
        for x, y in pair(orig, ita):
            yield lang, x, y


def main():
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for title, text in pages.items():
        rows += [(lang, x, "it", y, "", 0, title) for lang, x, y in citations(text) if x.lower() != y.lower()]
    write(OUT, rows)


if __name__ == "__main__":
    main()
