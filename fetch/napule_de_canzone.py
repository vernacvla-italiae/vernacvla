"""Neapolitan songs of napule-de-canzone.com (Natalia Chernega, 2012-), each with the English and the Italian
translation of the site, paired line by line.

    python fetch/napule_de_canzone.py <data> [--download]

Every song has a page per language (<name>_eng.html, <name>_ita.html) listed in texts.html, texts2.html,
testi.html and testi2.html (the lists of Italian-language songs are not used): the Neapolitan text is in
<div class="kvadrat1"> and the translation in <div class="kvadrat2">, a <p> per stanza and a <br> per line.
A stanza is paired line by line when both sides have the same number of lines, else it is left out; songs
whose two sides have a different number of stanzas are left out. Translations are singable or free in places,
so clean=0; group = page name and year. --download fetches the pages (one request a second) and keeps only
the title, the year and the two blocks in raw/pages.json.gz; pages already there are not fetched again, so an
interrupted download resumes.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://www.napule-de-canzone.com/"
LISTS = {"eng": ["texts.html", "texts2.html"], "ita": ["testi.html", "testi2.html"]}
PIVOT = {"eng": "en", "ita": "it"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode(
        "utf-8", "replace")


def block(page, cls):
    m = re.search(r'<div class="%s">(.*?)<div class="translate2?">' % cls, page, re.S)
    if not m:
        m = re.search(r'<div class="%s">(.*?)</div>\s*(?:<div class="kvadrat2"|</div>)' % cls, page, re.S)
    return m.group(1) if m else ""


def download(raw):
    path = raw / "pages.json.gz"
    pages = json.load(gzip.open(path, "rt", encoding="utf-8")) if path.exists() else {}
    names = []
    for lang, lists in LISTS.items():
        for l in lists:
            for n in re.findall(r'href="([a-z0-9_]+_%s\.html)"' % lang, get(SITE + l)):
                if n not in names:
                    names.append(n)
            time.sleep(1)
    print(len(names), "pages", file=sys.stderr)
    for k, n in enumerate(names):
        if n in pages:
            continue
        try:
            p = get(SITE + n)
        except Exception as e:
            print(n, e, file=sys.stderr)
            time.sleep(1)
            continue
        title = re.search(r'<div class="pesnya1">(.*?)</div>', p, re.S)
        pages[n] = {"title": html.unescape(re.sub(r"<[^>]+>|\s+", " ", title.group(1))).strip() if title else "",
                    "nap": block(p, "kvadrat1"), "tr": block(p, "kvadrat2")}
        if k % 25 == 0:
            json.dump(pages, gzip.open(path, "wt", encoding="utf-8"), ensure_ascii=False)
        time.sleep(1)
    json.dump(pages, gzip.open(path, "wt", encoding="utf-8"), ensure_ascii=False)


def stanzas(h):
    h = re.sub(r'<div class="translate2?">.*', "", h, flags=re.S)
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = re.sub(r"</?p[^>]*>|</div>|<div[^>]*>", "\n\n", h)
    h = html.unescape(re.sub(r"<[^>]+>", "", h)).replace("\xa0", " ")
    out = []
    for st in re.split(r"\n\s*\n", h):
        lines = [re.sub(r"\s+", " ", l).strip() for l in st.split("\n")]
        lines = [l for l in lines if l]
        if lines:
            out.append(lines)
    return out


def clean(s):
    return re.sub(r"(?<=\w)\*+|\s*\*+$", "", s).strip(" -–—")   # "Posillipo*" points to a note


def rows(raw):
    pages = json.load(gzip.open(raw / "pages.json.gz", "rt", encoding="utf-8"))
    for n, p in sorted(pages.items()):
        lang = n.rsplit("_", 1)[1][:3]
        a, b = stanzas(p["nap"]), stanzas(p["tr"])
        if not a or len(a) != len(b):
            continue
        year = re.search(r"(?:Year|Anno): (\d{4})", p["title"])
        g = n.rsplit("_", 1)[0] + (":" + year.group(1) if year else "")
        for sa, sb in zip(a, b):
            if len(sa) != len(sb):
                continue
            for x, y in zip(sa, sb):
                x, y = clean(x), clean(y)
                if re.search(r"(?i)rit\.|ritornello|refrain|chorus|^\(?bis\)?$|\d", x + " " + y):
                    continue
                yield "nap", x, PIVOT[lang], y, "", 0, g


if __name__ == "__main__":
    d = data_dir() / "napoletano" / "napule-de-canzone"
    (d / "raw").mkdir(parents=True, exist_ok=True)
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))
