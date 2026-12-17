"""Raffaele Danzi, Poesie scelte in dialetto potentino (Potenza, Garramone e Marchesiello, 1912): the footnotes of
the edition that gloss the words and phrases of the poems in Italian ("fenèca: paura", "me farrìa la cannavola: mi
farebbe gola"), from the transcription proofread on it.wikisource (Indice:Danzi - Poesie scelte in dialetto
potentino.djvu, 100%). Public domain (19th-century poems, edition of 1912); transcription CC BY-SA 4.0.

    python fetch/danzi_potentino.py [<data>] [--download]

A note "dialect: Italian" is a pair; the gloss is cut before an explanation (", cioè", "; ", ". ", a parenthesis)
and notes whose gloss is a comment rather than a rendering (a name, "allude", "era", more than 8 words) are left
out. Dialect of Potenza (Lucanian): clean=0, group = djvu page. --download fetches the wikitext into raw/.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
INDEX = "Danzi - Poesie scelte in dialetto potentino.djvu"
COMMENT = re.compile(r"\b(allude|evidente|era|erano|è un|è il|è la|vale|si chiamava|nomignolo|edizione|ecc)\b", re.I)


def download(raw):
    pages, cont = {}, {}
    while True:
        time.sleep(1)
        q = dict(action="query", generator="allpages", gapnamespace=108, gapprefix=INDEX + "/", gaplimit=50,
                 prop="revisions", rvprop="content", rvslots="main", format="json", formatversion=2, **cont)
        d = json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                              timeout=120).read())
        for p in d["query"]["pages"]:
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
        if "continue" not in d:
            break
        cont = d["continue"]
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def tidy(s):
    s = re.sub(r"\{\{[^{}|]*\|[^{}|]*\|([^{}]*)\}\}", r"\1", s)  # {{Ec|wrong|right}}, {{AutoreCitato|x|x}}
    s = re.sub(r"'{2,}|\{\{[^{}]*\}\}|<[^>]+>", "", s)
    return " ".join(s.split()).strip(" .,;:!")


def notes(text):
    """The footnotes of a page: <ref> contents and the numbered sections of the note block."""
    yield from re.findall(r"(?s)<ref[^>/]*>(.*?)</ref>", text)
    for name, body in re.findall(r'(?s)<section begin="?(\w+)"? ?/>(.*?)<section end', text):
        if name.isdigit():
            yield body


def pairs(text):
    for n in notes(text):
        n = tidy(n)
        if n.count(":") != 1 or "<poem" in n:
            continue
        d, it = (x.strip() for x in n.split(":"))
        it = re.split(r",? cioè\b|,? quindi\b|, per\b|; |\. | \(|, \(", it)[0].strip(" .,;")
        if not d or not it or len(d.split()) > 7 or len(it.split()) > 8 or COMMENT.search(d + " " + it) or "«" in it:
            continue
        if re.search(r"\s[A-Z]", it) or d[0].isupper() and it[0].isupper():  # names, not renderings
            continue
        yield d, it


if __name__ == "__main__":
    out = data_dir() / "lucano" / "danzi-potentino"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    rows = []
    for t, text in sorted(pages.items(), key=lambda kv: int(kv[0].rsplit("/", 1)[1])):
        rows += [("luc", d, "it", it, "", 0, t.rsplit("/", 1)[1]) for d, it in pairs(text)]
    write(out, rows)
