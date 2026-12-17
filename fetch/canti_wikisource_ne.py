"""Folk songs of Friuli, Veneto, Trieste, Istria and Trentino from the "cantastoria" project of it.wikisource, each
printed in dialect with an Italian translation under "=== Traduzione ===". The song is taken if its language field says
friulano (fur), or, with no language given, if its regional category is "Canti del Friuli-Venezia Giulia" (songs
without a language there are Triestine or Istrian Venetian: vec), "Canti del Veneto" or "Canti del Trentino-Alto
Adige" (vec). Dialect and translation are split into stanzas and paired as in canti_wikisource_nw.py: line by line
when both have the same stanzas with the same number of lines, stanza by stanza when only the stanza count agrees,
otherwise the song is left out. Two songs are skipped (SKIP). clean=0, group = song title.

    python fetch/canti_wikisource_ne.py <data> [--download]
"""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
OUT = data_dir() / "comuni" / "canti-wikisource-ne"
RAW = OUT / "raw" / "songs.json.gz"
CATS = {"Canti del Friuli-Venezia Giulia": "vec", "Canti del Veneto": "vec", "Canti del Trentino-Alto Adige": "vec"}
SKIP = {"Santo Michele",                      # the translation drops the first lines: every pair is shifted
        "Vuoi tu venir Giulietta?"}           # Italian with Lombard lines, not Venetian
LANGS = [(r"friul", "fur"), (r"venet|venezian|triestin|istrian|trentin|bellunes|vicentin|padovan|verones|trevigian",
          "vec")]


def api(**q):
    time.sleep(1.1)
    q.update(format="json", formatversion=2)
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                             timeout=120).read())


def download():
    titles, off = [], 0
    while off is not None:
        d = api(action="query", list="search", srsearch='insource:"Traduzione" insource:"cantastoria"',
                srnamespace=0, srlimit=500, sroffset=off, srprop="")
        titles += [x["title"] for x in d["query"]["search"]]
        off = d.get("continue", {}).get("sroffset")
    pages = {}
    for i in range(0, len(titles), 50):
        d = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[i:i + 50]))
        for p in d["query"]["pages"]:
            if "revisions" in p:
                t = p["revisions"][0]["slots"]["main"]["content"]
                if lang_of(t):
                    pages[p["title"]] = t
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def lang_of(text):
    m = re.search(r"Lingua originale del testo\s*=\s*([^\n|]*)", text)
    lang = m[1].strip().lower() if m else ""
    for pat, code in LANGS:
        if re.search(pat, lang):
            return code
    if lang:
        return None
    for cat, code in CATS.items():
        if re.search(r"\[\[Categoria:" + cat + r"[|\]]", text):
            return code
    return None


def plain(s):
    s = re.sub(r"(?s)<ref.*?</ref>|<ref[^>]*/>", "", s)
    s = re.sub(r"\{\{[Rr]\|[^{}]*\}\}", "", s)
    s = re.sub(r"\{\{AutoreCitato\|[^{}|]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'{2,}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"^\s*:+|\s*\[[^\]]*\]", "", s)
    s = re.sub(r"\s*\([^)]*\)", "", s) if s.count("(") == s.count(")") else s   # translator's glosses
    return " ".join(html.unescape(s).replace("’", "'").split())


def stanzas(poem):
    out = []
    for block in re.split(r"\n\s*\n", poem.strip()):
        lines = [plain(l) for l in block.split("\n")]
        lines = [l for l in lines if l]
        if lines:
            out.append(lines)
    return out


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for title, text in sorted(pages.items()):
        lang = lang_of(text)
        cut = re.search(r"\n=+\s*Traduzione\s*=+", text)
        if not lang or not cut or title in SKIP:
            continue
        src = re.findall(r"(?s)<poem[^>]*>(.*?)</poem>", text[:cut.start()])
        tgt = re.findall(r"(?s)<poem[^>]*>(.*?)</poem>", re.split(r"\n==", text[cut.end():])[0])
        if len(src) != 1 or len(tgt) != 1:
            continue
        a, b = stanzas(src[0]), stanzas(tgt[0])
        for x, y in ((a, b), (b, a)):                      # a closing one-line stanza that the other side lacks
            if len(x) == len(y) + 1 and len(x[-1]) == 1:
                x.pop()
        if len(a) != len(b):
            fa, fb = sum(a, []), sum(b, [])
            if len(fa) != len(fb) or len(fa) < 4:
                continue
            a, b = [fa], [fb]                              # stanzas cut differently, same lines
        for x, y in zip(a, b):
            if len(x) == len(y):
                rows += [(lang, d, "it", i, "", 0, title) for d, i in zip(x, y)]
            else:
                rows.append((lang, " / ".join(x), "it", " / ".join(y), "", 0, title))
    write(OUT, [r for r in rows if r[3].strip(". ") and r[1] != r[3]])
