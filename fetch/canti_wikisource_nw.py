"""Folk songs of Lombardy, Piedmont and Liguria from the "cantastoria" project of it.wikisource, each printed in
dialect with an Italian translation under "=== Traduzione ===". The song is taken if its language field or its
regional category puts it in the area (milanese, bustocco and songs of "Canti della Lombardia" without a language:
lmo; bresciano, bergamasco, cremasco: lmo_east; piemontese or "Canti del Piemonte": pms; genovese or "Canti della
Liguria": lij). Dialect and translation are split into stanzas; when both have the same stanzas with the same number
of lines they are paired line by line, when only the stanza count agrees stanza by stanza, otherwise the song is left
out. Placeholder translations ("...") give nothing. clean=0, group = song title.

    python fetch/canti_wikisource_nw.py <data> [--download]
"""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
OUT = data_dir() / "comuni" / "canti-wikisource-nw"
RAW = OUT / "raw" / "songs.json.gz"
CATS = {"Canti della Lombardia": "lmo", "Canti del Piemonte": "pms", "Canti della Liguria": "lij"}
LANGS = [(r"milanes|bustocc|lombard", "lmo"), (r"bresc|bergam|cremasc", "lmo_east"), (r"piemont", "pms"),
         (r"genov|ligur", "lij")]
EAST = {"Sior padrù de l'urelòc": "lmo_east"}             # no language given, eastern forms (padrù, schésa)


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
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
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
    return " ".join(html.unescape(s).replace("’", "'").replace("ś", "s").split())


def stanzas(poem):
    out = []
    for block in re.split(r"\n\s*\n", poem.strip()):
        lines = [plain(l) for l in block.split("\n")]
        lines = [l for l in lines if l]
        if lines:
            out.append(lines)
    return out


if "--download" in sys.argv:
    download()

pages = json.loads(gzip.decompress(RAW.read_bytes()))
rows = []
for title, text in sorted(pages.items()):
    lang = lang_of(text)
    cut = re.search(r"\n=+\s*Traduzione\s*=+", text)
    lang = EAST.get(title, lang)
    if not lang or not cut:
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
