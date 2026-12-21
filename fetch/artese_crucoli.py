"""Franco Artese, the site francoartese.com: Calabrian of Crucoli (Crotone) with the author's Italian translation ->
calabrese/artese-crucoli:
(i) the "Libro dei proverbi" (about 900 proverbs, pages provb.htm ... provv.htm and the introduction
copprov.htm), each proverb in italics followed by its Italian, in the same paragraph or in the next one
("Jennaru siccu massaru riccu.", "Gennaio secco massaro ricco.");
(ii) the "Libro canzoni" (O Rosa Russa, love and scorn songs, pages listed in coplibro.htm, copcanzamu.htm and
atricanz.htm), each song printed in two columns, dialect and Italian, stanza by stanza: a song is paired stanza
by stanza when the two columns have the same number of stanzas, otherwise left out.
clean=0, group = artese:<page>.

    python fetch/artese_crucoli.py [<data>] [--download]

--download fetches the pages (one every 1.2 s; the site has no robots.txt) into raw/pages.json.gz.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.francoartese.com/"
OUT = data_dir() / "calabrese" / "artese-crucoli"
INDEXES = ("copprov.htm", "coplibro.htm", "copcanzamu.htm", "atricanz.htm")
NAV = {"agg", "atricanz", "biograf", "canzrel2", "copcanz2", "copcanzamu", "copdiz2", "coplibro", "copprov", "disegni",
       "etim", "filastr", "fotoparole", "paes", "index", "libpres", "i"}


def get(page):
    time.sleep(1.2)
    req = urllib.request.Request(BASE + page, headers=UA)
    return urllib.request.urlopen(req, timeout=60).read().decode("cp1252", "replace")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    pages = {}
    for ix in INDEXES:
        pages[ix] = get(ix)
        for h in re.findall(r'href="([^"]+\.htm)"', pages[ix], re.I):
            h = html.unescape(h)
            if h.split(".")[0] not in NAV and "/" not in h and h not in pages:
                pages[h] = None
    for h in [k for k, v in pages.items() if v is None]:
        try:
            pages[h] = get(urllib.parse.quote(urllib.parse.unquote(h)))
        except Exception as e:
            print("skip", h, e, file=sys.stderr)
            pages.pop(h)
    with gzip.open(raw / "pages.json.gz", "wt", encoding="utf-8") as f:
        json.dump(pages, f, ensure_ascii=False)


def text(s):
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", s).strip()


def one(s):
    return re.sub(r"\s+", " ", s).strip()


def proverbs(page):
    ps = re.findall(r"<p\b[^>]*>(.*?)</p>", page, re.S | re.I)
    i = 0
    while i < len(ps):
        p = ps[i]
        m = re.match(r"\s*<em>(.*?)</em>(.*)$", p, re.S | re.I)
        i += 1
        if not m:
            continue
        dia, rest = one(text(m.group(1))), one(text(m.group(2)))
        if not rest:                                    # the Italian in the next non-empty paragraph
            while i < len(ps) and not one(text(ps[i])):
                i += 1
            if i < len(ps) and "<em>" not in ps[i].lower():
                rest = one(text(ps[i]))
                i += 1
        if dia and rest and len(dia.split()) <= 40 and len(rest.split()) <= 40:
            yield dia, rest


def stanzas(cell):
    out = []
    for p in re.findall(r"<p\b[^>]*>(.*?)</p>", cell, re.S | re.I):
        t = one(text(p).replace("\n", " "))
        if t:
            out.append(t)
    return out


def song(page):
    cells = re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", page, re.S | re.I)
    cells = [c for c in cells if len(re.findall(r"<p\b", c, re.I)) >= 2]
    if len(cells) != 2:
        return []
    a, b = stanzas(cells[0]), stanzas(cells[1])
    return list(zip(a, b)) if len(a) == len(b) else []


def rows(raw):
    pages = json.load(gzip.open(raw / "pages.json.gz", "rt", encoding="utf-8"))
    for name, page in pages.items():
        g = "artese:" + urllib.parse.unquote(name).rsplit(".", 1)[0]
        pairs = proverbs(page) if re.match(r"(?:a?prov|copprov)", name) else song(page)
        for dia, ita in pairs:
            yield "cal", dia, "it", ita, "", 0, g


if __name__ == "__main__":
    if "--download" in sys.argv:
        download(OUT / "raw")
    write(OUT, rows(OUT / "raw"))
