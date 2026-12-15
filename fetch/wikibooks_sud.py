"""The Wikibooks courses of Neapolitan (en.wikibooks "Neapolitan", it.wikibooks "Napoletano") and of the
dialect of Pizzone, Isernia (en.wikibooks "Pizzonese", code mol); CC BY-SA 4.0. Every table whose header
names the dialect (Napulitano, Napoletano, Neapolitan, Pizzonese) and Italian or English gives one pair a
row: words, phrases of the weather and greetings pages and the sayings of "Modi di dire"/"expressions",
for which the literal translation is taken. The verb lists "*[[...|verb]] ''gloss''" of the Pizzonese
book are pairs too; conjugation tables (pronoun, form) are left out.

    python fetch/wikibooks_sud.py <data> [--download]

A cell with alternatives separated by "/" keeps the first one; a short cell (a word list) keeps the
first of comma-separated synonyms on both sides. IPA in brackets and notes in parentheses are dropped.
clean=0, group = book/page. --download fetches the wikitext of every page into raw/pages.json.gz.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BOOKS = (("en.wikibooks", "Neapolitan", "nap"), ("it.wikibooks", "Napoletano", "nap"),
         ("en.wikibooks", "Pizzonese", "mol"))
DIAL = re.compile(r"(?i)^(napul|napol|neapol|pizzon)")
PIV = {"italiano": "it", "italian": "it", "english": "en"}


def download(raw):
    pages = {}
    for site, prefix, _ in BOOKS:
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


def cell(c):
    c = re.sub(r'^[^|\[]*?(?:align|bgcolor|style|width)\s*=[^|]*\|(?!\|)', "", c.strip())
    c = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]|]*)\|?\]\]", r"\1", c)
    c = re.sub(r"<[^>]+>|\{\{[^}]*\}\}|'{2,}", "", c)
    return " ".join(c.split())


def tables(t):
    for m in re.finditer(r"(?s)\{\|(.*?)\n\|\}", t):
        out = []
        for r in re.split(r"\n\|-[^\n]*", m.group(1)):
            cells = []
            for line in r.split("\n"):
                line = line.strip()
                if line.startswith("|") and not line.startswith("|+"):
                    cells += [cell(c) for c in line[1:].split("||")]
                elif line.startswith("!"):
                    cells += [cell(c) for c in line[1:].split("!!")]
            if cells:
                out.append(cells)
        if out:
            yield out


def tidy(s, short):
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", s)
    s = s.split("/")[0]
    if short:
        s = s.split(",")[0].split(";")[0]
    s = re.sub(r"\s+(?:f|m|pl|sing)\.?$", "", " ".join(s.split()))
    return s.strip(" ,;:-")


def pairs(title, text, code):
    for tb in tables(text):
        head = [h.lower() for h in tb[0]]
        di = [i for i, h in enumerate(head) if DIAL.match(h)]
        pv = [(i, PIV[h.split()[0]]) for i, h in enumerate(head) if h and h.split()[0] in PIV]
        if not di or not pv:
            continue
        lit = [x for x in pv if "letteral" in head[x[0]] or "literal" in head[x[0]]]
        i, piv = (lit or pv)[0]
        for r in tb[1:]:
            if len(r) != len(head):
                continue
            a, b = r[di[0]], r[i]
            short = len(a.split()) <= 4 and len(b.split()) <= 4
            yield code, tidy(a, short), piv, tidy(b, short)
    for m in re.finditer(r"(?m)^\*\s*\[\[[^|\]]*\|([^|\]]+)\|?\]\]\s*''([^'\n]+)''", text):
        yield code, tidy(m.group(1), True), "en", tidy(m.group(2), True)


def main():
    d = data_dir() / "comuni/wikibooks-sud"
    if "--download" in sys.argv:
        download(d / "raw")
    pages = json.loads(gzip.decompress((d / "raw/pages.json.gz").read_bytes()))
    rows = []
    for key, text in sorted(pages.items()):
        site, title = key.split("|", 1)
        code = next(c for s, p, c in BOOKS if s == site and title.split("/")[0] == p)
        group = f"{site.split('.')[0]}:{title}"
        rows += [(c, a, p, b, "", 0, group) for c, a, p, b in pairs(title, text, code)
                 if a.lower() != b.lower() and b not in ("--", "-")]
    write(d, rows)


if __name__ == "__main__":
    main()
