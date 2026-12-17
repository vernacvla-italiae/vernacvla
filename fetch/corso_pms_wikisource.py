"""Words, phrases and examples of the "Corso elementare di Piemontese", of the "Glossario minimo" and of the
grammar pages of the "Gramàtica piemontèisa" on pms.wikisource (the pages under "Lenga piemontèisa/"), each
Piedmontese item with the Italian given for it; CC BY-SA 4.0, the contributors of pms.wikisource. The
exercises of the Gramàtica and their solutions are in gramatica_esercissi.py and are not read here.

    python fetch/corso_pms_wikisource.py <data> [--download]

The course and the glossary (written in Italian) give (i) the vocabulary lists "* pms = ita" and (ii) the
examples in italics followed by the Italian in parentheses, "''ël ters lìber'' (il terzo libro)" or
"''ël can'' (= il cane)", and (iii) two-column tables of conjugations, Piedmontese | Italian. The grammar
(written in Piedmontese) prints the Piedmontese in bold italics and the Italian in plain italics, on either
side of "=": a line with one "=" whose one side is bold gives a pair. Alternatives after "/" and notes in
parentheses are dropped from the vocabulary lists; items with "+" (morphology sums) are left out. clean=0,
group = page title. --download fetches the wikitext of every page into raw/pages.json.gz.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "piemontese" / "corso-wikisource"
RAW = D / "raw" / "pages.json.gz"
PREFIXES = ("Lenga piemontèisa", "Lenga piemonteisa")
WANT = ("/Corso elementare di Piemontese/", "/Glossario minimo/", "/Gramàtica piemontèisa/Morfologìa",
        "/Gramàtica piemontèisa/Sintassi", "/Gramàtica piemontèisa/Elision", "/Gramàtica piemontèisa/La ë")


def download():
    pages = {}
    for pref in PREFIXES:
        q = dict(action="query", generator="allpages", gapprefix=pref, gaplimit=50, prop="revisions",
                 rvprop="content", rvslots="main", format="json", formatversion=2)
        cont = {}
        while True:
            time.sleep(1)
            url = "https://pms.wikisource.org/w/api.php?" + urllib.parse.urlencode({**q, **cont})
            d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120))
            for p in d.get("query", {}).get("pages", []):
                if "revisions" in p:
                    pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
            if "continue" not in d:
                break
            cont = d["continue"]
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def plain(s):
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]+>|'{2,}|[«»“”\"]", "", s)
    s = re.sub(r"^\s*[-–*#:;]+\s*|^\d+\.\s*", "", s)
    return " ".join(s.split()).strip(" ,;:")


def short(s):
    """First alternative of a vocabulary item, without notes in parentheses."""
    s = re.sub(r"\([^()]*\)", " ", s).split(" / ")[0].split(";")[0]
    return plain(re.sub(r"\s*/-?\w*$", "", s))


ITAL_PAREN = re.compile(r"''([^'][^']*?)''\s*\(\s*=?\s*([^()]{2,120})\)")
GLOSS = re.compile(r"^\*\s*(?:''([^']+)''|([^=']+?))\s*=\s*([^=]+)$")


def course(title, text):
    rev = False                                       # the lists of pronoun groups are Italian = pms
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("=="):
            rev = "GRUPPI PRONOMINALI" in s.upper() or (rev and s.startswith("==="))
        if "+" in s or s.startswith(("{", "|", "!")):
            continue
        m = GLOSS.match(s)
        if m and "''" not in m.group(3):
            a, b = short(m.group(1) or m.group(2)), short(m.group(3))
            yield (b, a) if rev else (a, b)
            continue
        for m in ITAL_PAREN.finditer(s):
            ita = m.group(2)
            if ita.startswith(("lett", "plur", "femm", "masc", "pron", "sing")):
                continue
            yield plain(m.group(1)), plain(ita)
    # conjugation tables of 2 or 4 columns, Piedmontese and Italian side by side in either order: the
    # order is read from the head row (the verb in italics next to its Italian, "''esse'' | essere", or
    # "piemontèis | italiano") and applied to the rows of the same width
    for table in re.findall(r"(?s)\{\|.*?\|\}", text):
        order = None
        for row in table.split("|-"):
            cells = [c.strip() for c in re.split(r"\n\|", "\n" + row.strip().split("\n", 1)[-1]
                                                  if row.lstrip().startswith("{|") else "\n" + row.strip())]
            cells = [c for c in cells if c and not c.startswith("{|")]
            if len(cells) not in (2, 4) or any("colspan" in c for c in cells):
                continue
            heads = [("''" in c) or c.lower().startswith("piemont") for c in cells]
            if order is None:
                if all(heads[k] != heads[k + 1] for k in range(0, len(cells), 2)):
                    order = (len(cells), [k if heads[k] else k + 1 for k in range(0, len(cells), 2)])
                continue
            if order[0] != len(cells):
                continue
            for k in order[1]:
                j = k + 1 if k % 2 == 0 else k - 1
                a, b = plain(re.sub(r"\([^()]*\)", " ", cells[k])), plain(cells[j])
                if a and b and a != b and not re.search(r"nowiki|^es\.|^-|^–|/", cells[k] + "|" + cells[j]):
                    yield a, b


def grammar(title, text):
    for line in text.split("\n"):
        for chunk in re.split(r"(?<=''')\s+(?=''[^'])|<br\s*/?>", line):
            if chunk.count("=") != 1 or "+" in chunk or chunk.lstrip().startswith(("=", "{", "!")):
                continue
            left, right = chunk.split("=")
            lb, rb = "'''" in left, "'''" in right
            if lb == rb:
                continue
            pms, ita = (left, right) if lb else (right, left)
            pms = re.sub(r"\([^()]*\)", " ", pms)
            ita = re.sub(r"\([^()]*\)", " ", ita)
            pms, ita = plain(pms), plain(re.sub(r"^.*?(?:ital\.|lital\.)\s*:?", "", ita))
            if "Verb" in pms or len(pms.split()) > 12 or len(ita.split()) > 12:
                continue
            yield pms, ita


def main():
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for title, text in sorted(pages.items()):
        if not any(w in title for w in WANT) or "Esercissi" in title:
            continue
        text = re.sub(r"(?s)<!--.*?-->", "", text)
        pairs = grammar(title, text) if "Gramàtica" in title else course(title, text)
        for pms, ita in pairs:
            if pms and ita and pms.lower() != ita.lower() and not re.search(r"[=|{}\[\]]", pms + ita):
                rows.append(("pms", pms, "it", ita, "", 0, title.split("/", 1)[1]))
    write(D, rows)


if __name__ == "__main__":
    main()
