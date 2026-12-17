"""Example sentences of "A lingua corsa", the Corsican course of G. Batti (www.gbatti-alinguacorsa.fr): the pages
of phrases, grammar and vocabulary give tables of class "exemple" whose header names each column with a flag
(Français, Corsu, and on some pages Italiano, added by readers of the site), one sentence per row ("Mon père est
parti ce matin." / "U mo babbu hè partutu stamane."); the pages of phrases have an Italian twin under
phrases/italien/. Each row gives a cos-fr or cos-it pair; the Corsican cell is the one of class "corse" (on some
pages the rows do not follow the order of the header). Of "A = B" (two ways to say it) the first is kept; rows with
slashed variants ("L'insalata / A insalata ...") are left out. lang cos, clean=0,
group = page.

    python fetch/batti_frase.py <data> [--download]

The site's robots.txt asks for a crawl delay of 60 seconds, so --download walks the site one page a minute
(the links of each page under the site, .htm only) and keeps each page gzipped in raw/; it is resumable: pages
already in raw/ are read from there and not fetched again.
"""
import gzip, html, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://www.gbatti-alinguacorsa.fr/"
START = ["phrases/phrases.htm", "grammaire/grammaire.htm", "vocabulaire/vocabulaire.htm", "index.htm", ""]
OUT = data_dir() / "corso" / "batti-frase"
RAW = OUT / "raw"
DELAY = 61


def fname(path):
    return RAW / ((path.replace("/", "__") or "index") + ".gz")


def get(path):
    f = fname(path)
    if f.exists():
        return gzip.decompress(f.read_bytes()).decode("latin-1"), False
    try:
        b = urllib.request.urlopen(urllib.request.Request(SITE + path, headers=UA), timeout=120).read()
    except urllib.error.HTTPError:
        b = b""
    f.write_bytes(gzip.compress(b))
    return b.decode("latin-1"), True


def text(page):
    """The site is in windows-1252 with HTML entities."""
    try:
        page = page.encode("latin-1").decode("cp1252")
    except UnicodeError:
        pass
    return page


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    todo, seen = list(START), set()
    while todo:
        path = todo.pop(0)
        if path in seen:
            continue
        seen.add(path)
        page, fetched = get(path)
        print(("fetched " if fetched else "cached ") + (path or "/"), flush=True)
        base = SITE + path
        for href in re.findall(r'href="([^"#?]+\.html?)"', page, re.I):
            u = urllib.parse.urljoin(base, href)
            if u.startswith(SITE) and "calendar" not in u and "guestbook" not in u:
                p = u[len(SITE):]
                if p not in seen and p not in todo:
                    todo.append(p)
        if fetched:
            time.sleep(DELAY)


def cell(s):
    s = re.sub(r"(?i)<br\s*/?>", " ", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ").replace("’", "'")
    return " ".join(s.split())


def rows():
    for f in sorted(RAW.glob("*.gz")):
        page = text(gzip.decompress(f.read_bytes()).decode("latin-1"))
        group = f.name[:-3].replace("__", "/")
        for table in re.findall(r'(?is)<table[^>]*class="exemple"[^>]*>(.*?)</table>', page):
            head = re.search(r"(?is)<thead.*?</thead>", table)
            if not head:
                continue
            cols = []
            for th in re.findall(r"(?is)<th[^>]*>(.*?)</th>", head[0]):
                h = th.lower()
                cols.append("fr" if "fran" in h else "cos" if "cors" in h else "it" if "ital" in h else None)
            if "cos" not in cols:
                continue
            for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", table[head.end():]):
                raw = re.findall(r"(?is)<td[^>]*>(.*?)</td>", tr)
                if len(raw) != len(cols):
                    continue
                # the cell of class "corse" is the Corsican one: on some pages the rows do not follow the header
                k = [j for j, r in enumerate(raw) if re.search(r'class="corse"', r)]
                c = k[0] if len(k) == 1 else cols.index("cos")
                others = [l for l in cols if l in ("fr", "it")]
                d = {"cos": cell(raw[c])}
                for j, r in enumerate(raw):
                    if j != c:
                        lang = cols[j] if cols[j] in ("fr", "it") else (others[0] if len(others) == 1 else None)
                        if lang:
                            d[lang] = cell(r)
                d = {l: re.sub(r"\s+\d+$", "", x) for l, x in d.items()}            # footnote numbers
                cos = d["cos"].split(" = ")[0].strip()                             # "A = B": two ways to say it
                if not re.search(r"[^\W\d_]{2}", cos) or " / " in cos or len(cos) > 300:
                    continue
                for piv in ("fr", "it"):
                    if d.get(piv) and re.search(r"[^\W\d_]{2}", d[piv]):
                        yield "cos", cos, piv, d[piv], "", 0, group


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(write(OUT, rows()))
