"""Neapolitan poems and songs of nap.wikisource that have an Italian translation in the "Traduzzione:"
namespace (CC BY-SA 4.0): Salvatore Di Giacomo's Era de maggio, Luna nova and Serenata napulitana, and the
folk songs I muglieri r' americani (Campania), Ma che me n'importe a me che je so' bella (Molise, category
"Canzune mulisane": mol) and Buscia!. The translation
page names its original in {{Traduzzione|<title>}} (the same title when the template has no argument).
Paired line by line when the stanzas have the same lines, else stanza by stanza; lines already in
comuni/canti-wikisource-centro-sud (Buscia! is also on it.wikisource) are left out. clean=0, group = title.

    python fetch/nap_wikisource_traduzzione.py <data> [--download]

--download fetches the wikitext of the namespace (114) and of the originals (one request a second) into
raw/pages.json.gz.
"""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://nap.wikisource.org/w/api.php?"


def api(**q):
    time.sleep(1.1)
    q.update(format="json", formatversion=2)
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                             timeout=120).read())


def content(titles):
    d = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles))
    return {p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in d["query"]["pages"] if "revisions" in p}


def original(title, text):
    m = re.search(r"\{\{Traduzzione\|([^}|]+)", text)
    return m[1].strip() if m else title.split(":", 1)[1]


def download(raw):
    tr = [x["title"] for x in api(action="query", list="allpages", apnamespace=114, aplimit=500)["query"]["allpages"]]
    pages = content(tr)
    pages.update(content(sorted({original(t, x) for t, x in pages.items()})))
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def plain(s):
    s = re.sub(r"(?s)<ref.*?</ref>|<ref[^>]*/>", "", s)
    s = re.sub(r"\{\{[Rr]\|[^{}]*\}\}", "", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'{2,}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"^\s*:+|^\{\{$|^\d+\}\}", "", s)  # also the halves of a {{R|n}} broken over two lines
    return " ".join(html.unescape(s).replace("’", "'").split())


def stanzas(poem):
    out = []
    for block in re.split(r"\n\s*\n", poem.strip()):
        lines = [l for l in (plain(l) for l in block.split("\n")) if l]
        if lines:
            out.append(lines)
    return out


def poem(text):
    return "\n\n".join(re.findall(r"(?s)<poem[^>]*>(.*?)</poem>", text))


def key(s):
    return re.sub(r"[^a-zà-ÿ]", "", s.lower())


if __name__ == "__main__":
    data = data_dir()
    out = data / "napoletano" / "nap-wikisource-traduzzione"
    raw = out / "raw" / "pages.json.gz"
    if "--download" in sys.argv:
        download(raw)
    pages = json.loads(gzip.decompress(raw.read_bytes()))
    known = set()
    f = data / "comuni" / "canti-wikisource-centro-sud" / "pairs.tsv"
    if f.exists():
        known = {key(l.split("\t")[1]) for l in f.read_text(encoding="utf-8").splitlines()[1:]}
    rows = []
    for t, text in sorted(pages.items()):
        if not t.startswith("Traduzzione:") or original(t, text) not in pages:
            continue
        title = original(t, text)
        lang = "mol" if "Canzune mulisane" in pages[title] else "nap"
        a, b = stanzas(poem(pages[title])), stanzas(poem(text))
        if len(b) and len(b[0]) == 1 and len(a) == len(b) - 1:  # a title line on the Italian side only
            b = b[1:]
        if len(a) != len(b):
            fa, fb = sum(a, []), sum(b, [])
            if len(fa) != len(fb):
                print("skipped", title, len(a), len(b), len(fa), len(fb), file=sys.stderr)
                continue
            a, b = [fa], [fb]
        for x, y in zip(a, b):
            if len(x) == len(y):
                rows += [(lang, d, "it", i, "", 0, title) for d, i in zip(x, y)]
            else:
                rows.append((lang, " / ".join(x), "it", " / ".join(y), "", 0, title))
    write(out, [r for r in rows if key(r[1]) not in known])
