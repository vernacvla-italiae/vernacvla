"""The Tarantino course of it.wikibooks (https://it.wikibooks.org/wiki/Tarantino), CC BY-SA: words, phrases, proverbs
and short texts with their Italian translation, in the forms the book uses:
(i) "''X'' [Y]" in the grammar pages (Morfologia, Tempi verbali, Fonologia), several on a line ("''l'ome'' [l'uomo]");
(ii) "''X'' = Y" in the lists of Lessico di base;
(iii) "*'''X'''" followed by ":''Y''" in Proverbi and in the Modi di dire of Testi didattici, the explanation after
" : " dropped;
(iv) the two-column table "Frasi utili" of Testi didattici, split at <br> when both cells have the same number of
lines (a row whose cells do not match is left out);
(v) the quiz sentences of Fonologia/Esercizi, "'''X''' (Y)", split at the dashes when both sides have as many parts;
(vi) the paragraph "Presentarsi", sentence by sentence;
(vii) the first six tercets of De Cuia's 'U 'Mbiérne de Dande (1976) that the book quotes, with Inferno I 1-18.
The Padre nostro and the Ave Maria have no Italian on the page and are left out. clean=0, group = page title.

    python fetch/wikibooks_tarantino.py <data> [--download]
"""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
OUT = data_dir() / "pugliese" / "wikibooks-tarantino"
RAW = OUT / "raw" / "pages.json.gz"
PAGES = ["Tarantino", "Tarantino/Fonologia", "Tarantino/Fonologia/Esercizi", "Tarantino/Lessico di base",
         "Tarantino/Morfologia", "Tarantino/Proverbi", "Tarantino/Tempi verbali", "Tarantino/Testi didattici"]
DANTE = ["Nel mezzo del cammin di nostra vita / mi ritrovai per una selva oscura, / ché la diritta via era smarrita.",
         "Ahi quanto a dir qual era è cosa dura / esta selva selvaggia e aspra e forte / che nel pensier rinova la paura!",
         "Tant' è amara che poco è più morte; / ma per trattar del ben ch'i' vi trovai, / dirò de l'altre cose ch'i' v'ho scorte.",
         "Io non so ben ridir com' i' v'intrai, / tant' era pien di sonno a quel punto / che la verace via abbandonai.",
         "Ma poi ch'i' fui al piè d'un colle giunto, / là dove terminava quella valle / che m'avea di paura il cor compunto,",
         "guardai in alto e vidi le sue spalle / vestite già de' raggi del pianeta / che mena dritto altrui per ogne calle."]


def download():
    pages = {}
    for p in PAGES:
        time.sleep(1.1)
        url = "https://it.wikibooks.org/w/index.php?action=raw&title=" + urllib.parse.quote(p)
        pages[p] = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def plain(s):
    s = s.replace("<nowiki>'</nowiki>", "\u2019")
    s = re.sub(r"(?s)<ref.*?</ref>|<ref[^>]*/>|<[^>]+>|\{\{[^{}]*\}\}", " ", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"'{2,}", "", s).replace("\u2019", "'").replace("’", "'").replace("”", "").replace("“", "")
    return " ".join(html.unescape(s).split()).strip(" ;,.:*#-")


def italic_bracket(text):
    """(i): ''X'' [Y]."""
    for m in re.finditer(r"''((?:(?!'').)+)''\s*\[([^\]]+)\]", text):
        yield plain(m[1]), plain(m[2])


def equals(text):
    """(ii): ''X'' = Y on a list line."""
    for line in text.split("\n"):
        m = re.match(r"^\s*[*#]+\s*''(.+?)''\s*=\s*(.+)$", line)
        if m and "/" != plain(m[1]):
            yield plain(m[1]), plain(m[2])


def sayings(text):
    """(iii): *'''X''' then :''Y'' [ : explanation]."""
    lines = text.split("\n")
    for a, b in zip(lines, lines[1:]):
        if re.match(r"^\*\s*'''", a) and b.startswith(":"):
            y = re.split(r"''\s*:|\s:\s", b[1:])[0]
            yield plain(a[1:]), plain(y)


def table(text):
    """(iv): the two-column table of Frasi utili."""
    m = re.search(r"(?s)===Frasi utili===.*?\{\|(.*?)\|\}", text)
    for row in m[1].split("|-")[1:] if m else []:
        cells = [c for c in re.split(r"\n\s*\|", "\n" + row) if c.strip()]
        if len(cells) != 2:
            continue
        a, b = (re.split(r"<br\s*/?>", c) for c in cells)
        if len(a) == len(b):
            for x, y in zip(a, b):
                yield plain(x), plain(y)


def quiz(text):
    """(v): {'''X''' (Y) in the quiz."""
    for m in re.finditer(r"\{'{3,}(.+?)'{3,}\s*\((?:it\.:\s*)?([^)]+)\)", text):
        a, b = m[1].split(" — "), m[2].split(" — ")
        if len(a) == len(b):
            for x, y in zip(a, b):
                yield plain(x), plain(y)


def sentences(s):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", s) if x.strip()]


def presentarsi(text):
    """(vi): the dialect paragraph in quotes and its Italian in italics."""
    m = re.search(r'(?s)===Presentarsi.*?\n"(.+?)"\s*\n+\'\'"(.+?)"\'\'', text)
    if m:
        a, b = sentences(m[1]), sentences(m[2])
        pairs = zip(a, b) if len(a) == len(b) else [(m[1], m[2])]
        for x, y in pairs:
            yield plain(x), plain(y)


def inferno(text):
    m = re.search(r"(?s)'U 'Mbiérne de Dande\" \(tarantino\)===(.*?)\*Fonte", text)
    if not m:
        return
    tercets = [" / ".join(plain(l) for l in re.split(r"<br\s*/?>", t) if plain(l))
               for t in re.split(r"\n\s*\n", re.sub(r"'''\(Livello[^)]*\)'''", "", m[1]))]
    tercets = [t for t in tercets if t.count(" / ") == 2]
    if len(tercets) == len(DANTE):
        yield from zip(tercets, DANTE)


def main():
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for title, text in pages.items():
        for f in (italic_bracket, equals, sayings, table, quiz, presentarsi, inferno):
            for x, y in f(text):
                if x and y and "..." not in x and x.lower() != y.lower():
                    rows.append(("apu", x, "it", y, "", 0, title))
    write(OUT, rows)


if __name__ == "__main__":
    main()
