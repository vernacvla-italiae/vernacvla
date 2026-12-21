"""Venetian, Friulian, Ladin, Cimbrian and Mòcheno examples with their Italian translation in it.wikipedia
(CC BY-SA 4.0) -> comuni/wikipedia-nordest:
(i) the {{Citazione}} templates with lingua=vec, veneto, fur, friulano, lld, ladino, cim, cimbro or mhn, which give
the Italian translation as first parameter and the original as a later one, paired as in wikipedia_citazioni_isole.py
(stanza by stanza, a short stanza line by line, a quotation of up to 3 lines whole); a Ladin quotation gets the code
of the valley its article is about (LLD_OF below) and is left out when the article names no valley;
(ii) the examples of the articles on the varieties themselves (ARTICLES below, with the code each one gets), read as
in wikipedia_dialetti_sud.py: an italic form followed by its translation in square or round brackets, the tables
with an "Italiano" column and dialect columns (a column named after a Ladin valley gets that valley's code, COLS),
and the Lord's Prayer line by line.
Tergestine and the old speech of Muggia (extinct Friulian-type varieties) are filed as fur, as in
comuni/parabola-nordest; the Ladin-Venetian of Agordo and the speech of Non and Sole valleys as lld_misc.
Mostly single words and short phrases. clean=0, group = article title.

    python fetch/wikipedia_nordest.py <data> [--download]

--download finds the articles with CirrusSearch (insource:"lingua=<code>"), adds ARTICLES, and keeps the wikitext of
ARTICLES and of the articles with such a quotation, gzipped, in raw/articles.json.gz (one request a second).
"""
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikipedia_citazioni_isole import api, templates, params, pair
import wikipedia_dialetti_sud as wds

OUT = data_dir() / "comuni" / "wikipedia-nordest"
RAW = OUT / "raw" / "articles.json.gz"
CODES = {"vec": "vec", "veneto": "vec", "fur": "fur", "friulano": "fur", "lld": "lld", "ladino": "lld",
         "cim": "cim", "cimbro": "cim", "mhn": "mhn"}
ARTICLES = {"Lingua veneta": "vec", "Fonologia della lingua veneta": "vec", "Dialetto veneziano": "vec",
            "Dialetto veneto occidentale": "vec", "Dialetto veneto centrale": "vec",
            "Dialetto veneto settentrionale": "vec", "Dialetto alto-vicentino": "vec", "Dialetto lamonese": "vec",
            "Dialetto primierotto": "vec", "Dialetti trentini": "vec", "Dialetto triestino": "vec",
            "Dialetto chioggiotto": "vec", "Dialetto bisiacco": "vec", "Dialetto gradese": "vec",
            "Dialetto fiumano": "vec", "Dialetto goriziano": "vec", "Dialetto pordenonese": "vec",
            "Dialetto veneto udinese": "vec", "Dialetto talian": "vec", "Dialetto veneto coloniale": "vec",
            "Dialetto cipilegno": "vec", "Dialetto pavano": "vec",
            "Lingua friulana": "fur", "Friulano carnico": "fur", "Friulano centro-orientale": "fur",
            "Dialetto friulano orientale": "fur", "Friulano occidentale": "fur", "Dialetto tergestino": "fur",
            "Dialetto muglisano": "fur",
            "Lingua ladina": "lld", "Dialetto badioto": "lld", "Dialetto gardenese": "lld_gherd",
            "Dialetto fassano": "lld_fassan", "Dialetto livinallese": "lld_misc", "Dialetto ampezzano": "lld_misc",
            "Dialetto cadorino": "lld_misc", "Dialetto agordino": "lld_misc", "Dialetto noneso": "lld_misc",
            "Dialetto solandro": "lld_misc",
            "Lingua cimbra": "cim", "Lingua mochena": "mhn"}
# table columns: valley or variety name -> code; None: the code of the article; "-": left out
COLS = [(r"badiot|badioto|marebban|mareo|marô|val badia", "lld"), (r"gherd|gardenese|gröden", "lld_gherd"),
        (r"fasc|fassan|moen|brach|cazet|cazèt", "lld_fassan"),
        (r"fodom|livinallese|anpezan|ampezzano|cadorin|comelic|agordin|zoldan|alie\b|nones|solandr", "lld_misc"),
        (r"friulan|furlan", "fur"), (r"cimbr|lusern|giazza", "cim"), (r"mòchen|mochen", "mhn"),
        (r"venet|venezian|trentin|triestin|veronese|vicentin|padovan|trevigian|bellunese|feltrin|bisiac|gradese|"
         r"chioggiott|istroveneto|fiuman|talian|pordenonese|lamonese|primierott|tergestin|muglisan|rendena|"
         r"fiemme|predazzo|cembran|valsugan|città di trento", None),
        (r"tedesco|german|ingles|frances|spagnol|latin|romancio|sloven|istriot|ipa|grafia|nome", "-")]
# Ladin quotations: the valley of the article
LLD_OF = [(r"(?i)ampezz|cortina|cadore|cadorin|zoldo|fodom|livinal|colle santa lucia|comelic|agord", "lld_misc"),
          (r"(?i)fassa|canazei|fascian|moena|pozza|vigo di|campitello|mazzin|soraga", "lld_fassan"),
          (r"(?i)gardena|gherd|ortisei|urtijëi|selva|santa cristina|batista vinatzer|moroder", "lld_gherd"),
          (r"(?i)badia|marebbe|ladinia|corvara|la villa|san martino in badia|lech dl dragon|gadera|kostner|"
           r"museum ladin|insam", "lld")]
# a quotation whose text is in another variety or not a translation
OTHER = re.compile(r"(?i)latino|tedesco|sloven|croat|istriot|rovignes|romancio")
# pairs found wrong on reading: an institution's name, a Slovene word, a Latin inscription
DROP = {("Dialetto cadorino", "Istituto Ladin de la Dolomites"), ("Dialetto tergestino", "mleko")}
SKIP = {"Pietà (Tiziano)"}
LABEL = re.compile(r"(?i)^(?:plur|masch|femm|sing|neutro|lett|letteralmente|cfr)\b|sillaba|pronuncia|veneto|"
                   r"friulano|ladino|trentino|triestino|veneziano|tedesco|latino|antico|arcaico|rustico|cittadino")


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
    # keep only the articles of ARTICLES and those with a quotation in one of CODES (most hits are {{Lang}} names)
    pages = {t: x for t, x in pages.items() if t in ARTICLES or any(
        CODES.get(params(b)[1].get("lingua", "").strip().lower()) for _, b in templates(x, "citazione"))}
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def lld_code(title, before):
    for pat, code in LLD_OF:
        if re.search(pat, title) or re.search(pat, before):
            return code
    return ARTICLES.get(title) if ARTICLES.get(title, "").startswith("lld") else None


def citations(title, text):
    for start, body in templates(text, "citazione"):
        pos, named = params(body)
        lang = CODES.get(named.get("lingua", "").strip().lower())
        if not lang or len(pos) < 3:
            continue
        before = text[max(0, start - 300):start]
        if lang == "lld":
            lang = lld_code(title, before)
            if not lang:
                continue
        ita = pos[0]
        orig = pos[3] if len(pos) > 3 and pos[3].strip() else next(
            (p for p in pos[2:][::-1] if len(wds.plain(p)) >= 0.4 * len(wds.plain(ita))), "")
        if not orig or OTHER.search(before[-150:]):
            continue
        for x, y in pair(orig, ita):
            yield lang, x, y


def col_code(name, default):
    n = name.lower()
    for pat, code in COLS:
        if re.search(pat, n):
            return default if code is None else (None if code == "-" else code)
    return default if re.match(r"(?:dialetto|ladino|veneto|friulano)\b", n) else None


def tables(text, default):
    """Italiano column against the dialect columns, each column with its own code."""
    for t in re.findall(r"(?s)\{\|.*?\n\|\}", text):
        head, rows = wds.rows_of(t)
        it = next((k for k, h in enumerate(head) if h.lower() in ("italiano", "italiano standard", "in italiano")),
                  None)
        if it is None:
            continue
        de = next((k for k, h in enumerate(head) if h.lower() == "tedesco"), None)
        cols = [(k, col_code(h, default)) for k, h in enumerate(head) if k not in (it, de)]
        for r in rows:
            if len(r) != len(head):
                continue
            for k, code in cols:
                for piv, j in (("it", it), ("de", de)):
                    x, y = wds.plain(r[k]), wds.plain(r[j]) if j is not None else ""
                    if code and x and y and not wds.BAD.search(x + " " + y):
                        yield code, x, piv, y


def main():
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for title, text in sorted(pages.items()):
        if title in SKIP:
            continue
        found = [(lg, x, "it", y) for lg, x, y in citations(title, text)]
        lang = ARTICLES.get(title)
        if lang:
            found += [(lang, x, "it", y) for f in (wds.inline, wds.pater) for x, y in f(text)]
            found += list(tables(text, lang))
        for lg, x, piv, y in found:
            y = re.sub(r"\s*\([^)]*\)", "", y).strip("'‘’") if piv == "de" else y.strip("'‘’")
            if key(x) != key(y) and not LABEL.search(y) and "(" not in x and (title, x) not in DROP:
                rows.append((lg, x, piv, y, "", 0, title))
    write(OUT, rows)


if __name__ == "__main__":
    main()
