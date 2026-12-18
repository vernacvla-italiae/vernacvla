"""The Wikibooks courses of Sardinian (en.wikibooks "Sardinian", it.wikibooks "Sardo", mostly Logudorese with
some Campidanese forms) and of Sicilian (it.wikibooks "Siciliano per ragazzi"; en.wikibooks "Sicilian" has
no glosses, only tables of forms);
CC BY-SA 4.0. The pairs are the glossed lines "*Aberu = davvero", "::Est sicuru chi est falande abba meda.
= È sicuro che sta piovendo molto." (in "Siciliano per ragazzi" the Italian comes first: "Tu sei = Tu si"),
the cells "Su = il / lo" of the article tables, the two-column tables of days, months, seasons and colours
("Mércuris || Mercoledì") and the example table of "Comparazione", whose cells hold one sentence a <br>.

    python fetch/wikibooks_isole.py <data> [--download]

Alternatives "a / b" give one pair each when both sides have as many, otherwise the first; endings "/-a"
are dropped, notes in brackets, parentheses and <small> too. Numbers written in digits, phonetic rules
("S <> B = R <> B") and grammar formulas ("Prus (più) + agg. = magg.") are left out. Mostly single words:
clean=0, group = book/page. --download fetches the wikitext of every page into raw/pages.json.gz.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BOOKS = (("en.wikibooks", "Sardinian", "srd", "en"), ("it.wikibooks", "Sardo", "srd", "it"),
         ("it.wikibooks", "Siciliano per ragazzi", "scn", "it"))
ITFIRST = {"Siciliano per ragazzi"}
TWOCOL = re.compile(r"(?i)colou?r|giorni|months")


def download(raw):
    pages = {}
    for site, prefix, _, _ in BOOKS:
        q = dict(action="query", generator="allpages", gapprefix=prefix, gaplimit=200, prop="revisions",
                 rvprop="content", rvslots="main", format="json", formatversion=2)
        cont = {}
        while True:
            time.sleep(1)
            url = f"https://{site}.org/w/api.php?" + urllib.parse.urlencode({**q, **cont})
            d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())
            for p in d["query"]["pages"]:
                if "revisions" in p and p["title"].split("/")[0] == prefix:
                    pages[f"{site}|{p['title']}"] = p["revisions"][0]["slots"]["main"]["content"]
            if "continue" not in d:
                break
            cont = d["continue"]
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def clean(s):
    s = re.sub(r"<ref[^>]*>.*?</ref>|<small>.*?</small>|\[[^\]]*\]|\([^)]*\)", " ", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]|]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]+>|\{\{[^}]*\}\}|'{2,}|♦", "", s)
    s = re.sub(r"\s*/\s*-[a-zàèéìòù]+\b", "", s)
    s = re.sub(r"[,;:]\s*$", "", s.strip())
    return " ".join(s.split())


def alts(s):
    return [a.strip() for a in re.split(r"\s*/\s*", s) if a.strip()]


def pairs(a, b):
    """The pairs of two cells with alternatives."""
    a, b = (clean(re.sub(r"(?<=\S)\s{2,}(?=\S)", " / ", x.strip())) for x in (a, b))
    if not a or not b or re.fullmatch(r"[\d\s.,/-]+", b) or re.fullmatch(r"[\d\s.,/-]+", a):
        return []
    if "<>" in a or "+" in a or "+" in b or "→" in a + b:
        return []
    if " " in a or " " in b:   # a sentence or phrase: alternatives only when both are word lists
        if "/" not in a + b:
            return [(a, b)]
    xa, xb = alts(a), alts(b)
    if len(xa) == len(xb):
        return list(zip(xa, xb))
    if any(" " in x for x in xa + xb):   # "Ju/jè/eu/jò sugnu": the alternatives are not whole phrases
        return []
    return [(xa[0], xb[0])]


def rows_of(title, text):
    book = title.split("/")[0]
    out = []
    for line in text.split("\n"):
        m = re.match(r"^\s*[*:#]*\s*(.+?)\s+=\s+(.+)$", line)
        if m and not re.match(r"\s*[*:#]*\s*;", line) and not line.lstrip().startswith(("|", "!", "{")) and "=" not in m.group(2):
            a, b = m.groups()
            if book in ITFIRST:
                a, b = b, a
            out += pairs(a, b)
    # tables
    for tb in re.findall(r"(?s)\{\|(.*?)\n\|\}", text):
        for r in re.split(r"\n\|-[^\n]*", tb):
            cells = []
            for line in r.split("\n"):
                line = line.strip()
                if line.startswith("|") and not line.startswith(("|+", "|}")):
                    cells += [c for c in line[1:].split("||")]
            cells = [re.sub(r'^\s*(?:align|bgcolor|style|width)\s*=[^|]*\|', "", c).strip() for c in cells]
            cells = [c for c in cells if c]
            eq = [c for c in cells if re.search(r"\s=\s", c)]
            if eq and "=" not in "".join(c for c in cells if c not in eq):
                for c in eq:
                    if c.count("=") == 1:
                        out += pairs(*c.split("="))
            elif len(cells) == 2 and TWOCOL.search(title) and not any("=" in c for c in cells):
                out += pairs(*cells)
            elif len(cells) == 3 and title.endswith("Comparazione"):
                sa = re.split(r"<br\s*/?>", cells[1])
                sb = re.split(r"<br\s*/?>", cells[2])
                if len(sa) == len(sb):
                    out += [(clean(x), clean(y)) for x, y in zip(sa, sb)]
    return out


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "wikibooks-isole"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    lang_of = {(s, p): (l, v) for s, p, l, v in BOOKS}
    rows = []
    for key in sorted(pages):
        site, title = key.split("|", 1)
        lang, piv = lang_of[(site, title.split("/")[0])]
        for a, b in rows_of(title, pages[key]):
            rows.append((lang, a, piv, b, "", 0, f"{site.split('.')[0]}:{title}"))
    write(out, rows)
