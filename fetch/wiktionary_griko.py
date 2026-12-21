"""Italiot Greek (Griko of the Salento and Greek of Calabria) entries of the English Wiktionary, CC BY-SA 4.0, the
Wiktionary contributors: each headword of "Category:Italiot Greek lemmas" with its English glosses, the usage examples
with their English translation, and the quotations of the "Citations:" pages (taken from the recordings of the
former site glossagrika.it, with an English translation by the editor). kaikki.org has no Italiot Greek extraction
yet, so the wikitext is read through the MediaWiki API.

    python fetch/wiktionary_griko.py [<data>] [--download]

Glosses follow the rules of the other Wiktionary converters: the first item of the gloss, no explanation in
parentheses, no form-of senses, at most 6 words, at most 3 senses a headword (group "gloss"); usage examples and
quotations are sentences (group "example", "citation"). --download fetches the wikitext of the pages (50 a request,
one request a second) into raw/pages.json.gz. Headwords in Greek letters (a few Calabrian entries) and quotations
whose translation is still missing are left out, since grk is written in Latin letters in this set.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://en.wiktionary.org/w/api.php"
CATS = ["Category:Italiot Greek lemmas", "Category:Italiot Greek citations pages"]


def api(**p):
    p.update(format="json", formatversion=2)
    time.sleep(1)
    u = API + "?" + urllib.parse.urlencode(p)
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read())


def download(raw):
    titles = []
    for cat in CATS:
        cont = {}
        while True:
            r = api(action="query", list="categorymembers", cmtitle=cat, cmlimit=500, **cont)
            titles += [m["title"] for m in r["query"]["categorymembers"] if m["ns"] in (0, 114)]
            if "continue" not in r:
                break
            cont = {"cmcontinue": r["continue"]["cmcontinue"]}
    pages = {}
    for i in range(0, len(titles), 50):
        r = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[i:i + 50]))
        for p in r["query"]["pages"]:
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode()))


def plain(s):
    s = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", s)
    s = re.sub(r"\{\{(?:l|m|w|q|qual|qualifier|i|gloss|lb|sense|ng|n-g)\|[^{}]*\}\}", lambda m: "" if m[0].startswith(("{{lb", "{{q", "{{i|", "{{sense")) else m[0].split("|")[-1].rstrip("}"), s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"'''?|<[^>]+>", "", s)
    return " ".join(s.split()).strip()


def section(text):
    i = text.find("==Italiot Greek==")
    if i < 0:
        return ""
    j = re.search(r"\n==[^=]", text[i + 5:])
    return text[i:i + 5 + j.start()] if j else text[i:]


def gloss(line):
    if re.search(r"\{\{[^{}|]*(?:of|form)\|", line):            # form-of senses
        return None
    g = plain(re.sub(r"\([^)]*\)", "", line)).split(";")[0].split(",")[0].strip(" .")
    return g if g and len(g.split()) <= 6 else None


GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")


def rows(pages):
    for lang, text, pivot, ref, split, clean, group in _rows(pages):
        if not GREEK.search(text) and "in progress" not in ref:   # grk is written in Latin letters here
            yield lang, text, pivot, ref, split, clean, group


def _rows(pages):
    for title, text in pages.items():
        if title.startswith("Citations:"):
            lines = [l for l in text.split("\n")]
            for k, l in enumerate(lines):
                if l.startswith("*'''") or l.startswith("* '''"):
                    q = [plain(x[3:]) for x in lines[k + 1:k + 4] if x.startswith("*:")]
                    if len(q) == 3:                               # Griko, French, English
                        yield "grk", q[0], "en", q[2], "", 0, "citation"
                    elif len(q) == 2:
                        yield "grk", q[0], "en", q[1], "", 0, "citation"
            continue
        sec, n = section(text), 0
        for l in sec.split("\n"):
            if re.match(r"#\s", l) and n < 3:
                g = gloss(l[1:])
                if g:
                    n += 1
                    yield "grk", title, "en", g, "", 0, "gloss"
            m = re.match(r"#:\s*\{\{(?:ux|uxi)\|grk-ita\|([^|{}]+)\|(?:t=)?([^|{}]+)", l)
            if m:
                yield "grk", plain(m[1]), "en", plain(m[2]), "", 0, "example"


if __name__ == "__main__":
    d = data_dir() if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
        pathlib.Path(__file__).resolve().parents[2] / "data"
    d = d / "griko" / "wiktionary-griko"
    raw = d / "raw"
    if "--download" in sys.argv or not (raw / "pages.json.gz").exists():
        download(raw)
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    print(write(d, rows(pages)))
