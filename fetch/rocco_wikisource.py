"""E. Rocco, Vocabolario del dialetto napolitano (Napoli, Chiurazzi, 1882-91), the first volume (A - CAN)
as transcribed on it.wikisource (Indice:Vocabolario del dialetto napolitano (Rocco 1882, A - CAN).djvu),
pages proofread at level 3 or 4 only (153 of the 208 pages there in December 2026, letters A and B and
the start of C). Public domain (Rocco, 1811-1892); transcription CC BY-SA 4.0.

    python fetch/rocco_wikisource.py <data> [--download]

An entry is "'''Headword''', '''Variant'''. Italian gloss, Synonym. Author. Work. 1. 2. quotation...": the
pair is the first headword and the first item of the gloss ("Autariello", "Altarino"). The gloss is
dropped when it is a reference ("Lo stesso che", "V.") or one of the abbreviations of the quoted authors
(a word that the book puts before a number, as "Fas. Ger. 13. 2."). The locutions of the entries
"''Rompere no becchiero co quarcuno'' vale Aver con lui familiarità" (also with "per", "significa") are
pairs too. The many literary quotations have no translation and are left out. clean=0, group = page.
--download fetches the wikitext of the pages into raw/pages.json.gz.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
from collections import Counter
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
PREFIX = "Vocabolario del dialetto napolitano (Rocco"
REF = re.compile(r"(?i)^(lo stesso|la stessa|gli stessi|le stesse|v\b|vedi|accr|dim|pegg|vezz|sup|plur|femm|"
                 r"masc|agg|avv|sost|verb|part|term|voce|detto|dicesi|si dice|modo|maniera|per\b|vale\b|così|in\b|secondo|fig\b|n\b|"
                 r"forse|interposto|usato|usasi|nome)")
CUT = {"sign", "pl", "fig", "ecc", "ant", "lat", "gr", "fr", "sp", "prov", "volg", "met", "tosc", "dim", "accr", "cioè"}  # a gloss cut at an abbreviation


def download(raw):
    pages, cont = {}, {}
    while True:
        time.sleep(1)
        q = dict(action="query", generator="allpages", gapnamespace=108, gapprefix=PREFIX, gaplimit=50,
                 prop="revisions", rvprop="content", rvslots="main", format="json", formatversion=2, **cont)
        d = json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                              timeout=120).read())
        for p in d["query"]["pages"]:
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
        if "continue" not in d:
            break
        cont = d["continue"]
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def body(t):
    if not re.search(r'pagequality level="[34]"', t):
        return ""
    t = re.sub(r"(?s)<noinclude>.*?</noinclude>|<ref>.*?</ref>", "", t)
    t = re.sub(r"\{\{[Pp]t\|[^|{}]*\|([^{}]*)\}\}", r"\1", t)
    t = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>", "", t)
    return t


def abbreviations(texts):
    """Words the book puts before a number (the sigla of the quoted works: Fas. Ger. 13. 2.)."""
    c = Counter()
    for t in texts:
        for m in re.finditer(r"\b([A-Z][a-zà-ù]{0,9})\.\s+(?:[A-Z][a-zà-ù]{0,9}\.\s+){0,2}(?:[IVX]+\.\s+)?\d", t):
            c[m.group(1)] += 1
    return {w for w, n in c.items() if n >= 3}


def first(g):
    return g.split(",")[0].strip()


def pairs(text, abbr):
    for para in text.split("\n\n"):
        para = " ".join(para.split())
        m = re.match(r"'''([^']+)'''(?:\s*,\s*'''[^']+''')*\s*\.\s*(.*)", para)
        if m:
            head, rest = m.group(1).split(",")[0].strip(" ,."), m.group(2)
            g = re.match(r"([^.]+?)\.(?:\s|$)", rest)
            if g:
                gloss = g.group(1).split(";")[0].strip()
                if gloss.split() and gloss.split()[-1] in abbr:
                    gloss = " ".join(gloss.split()[:-1])
                w = gloss.split()[0].strip(",") if gloss.split() else ""
                if (gloss and gloss[0].isupper() and not REF.match(gloss) and w not in abbr
                        and not re.search(r"\d|''|\(", gloss) and len(gloss.split(",")[0].split()) <= 6
                        and gloss.split()[-1] not in CUT):
                    yield head, first(gloss)
        for m in re.finditer(r"''([^']{3,80})''\s+(?:vale|per|significa)\s+([A-Z][^.;]{2,80})[.;]", para):
            loc, it = m.group(1).strip(" ,."), m.group(2).strip()
            if it.split()[0].strip(",") not in abbr:
                yield loc, it


def main():
    d = data_dir() / "napoletano/rocco-wikisource"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    texts = {k: body(v) for k, v in pages.items()}
    abbr = abbreviations(texts.values())
    rows = []
    for k in sorted(texts, key=lambda k: int(k.rsplit("/", 1)[1])):
        rows += [("nap", a, "it", b, "", 0, f"p{k.rsplit('/', 1)[1]}") for a, b in pairs(texts[k], abbr)]
    write(d, rows)


if __name__ == "__main__":
    main()
