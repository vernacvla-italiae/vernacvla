"""Examples with their Italian translation in the it.wikipedia articles on the dialects of Apulia and Calabria and on
Griko (ARTICLES below, with the code each one gets), CC BY-SA 4.0:
(i) an italic dialect form followed by its translation in square brackets, "''vaju'' [vado"]", or in round brackets,
"''vogghiu ma mangiu'' (voglio mangiare)", "''fratu'' («fratello»); round brackets also hold etymologies, variants,
IPA and comments, so a bracket is taken only if it has no italics, Greek, IPA, digits or capitalised Latin etymon, and
does not open with a cue word (lat., dal, anche, oppure, variante, es., ...);
(ii) tables with an "Italiano" column and one or more columns named after the dialect (Catanzarese, Reggino,
Calabrese meridionale, Grico, ...), cell by cell;
(iii) the versions of the Lord's Prayer in the tables or poems of "Padre Nostro" sections, paired line by line with
the Italian liturgical text when they have as many lines (otherwise left out).
Mostly single words and short phrases. clean=0, group = article title.

    python fetch/wikipedia_dialetti_sud.py <data> [--download]
"""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
OUT = data_dir() / "comuni" / "wikipedia-dialetti-sud"
RAW = OUT / "raw" / "articles.json.gz"
ARTICLES = {"Dialetti salentini": "sal", "Dialetto leccese": "sal", "Dialetto brindisino": "sal",
            "Dialetto salentino meridionale": "sal", "Dialetto tarantino": "apu", "Dialetti della Puglia centrale": "apu",
            "Dialetto foggiano": "apu", "Dialetto lucerino": "apu", "Dialetto andriese": "apu",
            "Dialetti calabresi": "cal", "Dialetti calabresi centrali": "cal", "Dialetti calabresi meridionali": "cal",
            "Dialetto reggino": "cal", "Dialetto cosentino": "cal", "Dialetto catanzarese": "cal",
            "Dialetto crotonese": "cal", "Dialetto locrese": "cal", "Dialetto grico": "grk",
            "Dialetto greco-calabro": "grk"}
DIALECT_COL = re.compile(r"(?i)^(?:dialetto |in )?(?:calabrese|catanzarese|reggino|cosentino|crotonese|vibonese|"
                         r"lametino|locrese|salentino|leccese|brindisino|tarantino|barese|foggiano|lucerino|andriese|"
                         r"grico|griko|grecanico|dialetto)\b")
PATER = ["Padre nostro, che sei nei cieli,", "sia santificato il tuo nome,", "venga il tuo regno,",
         "sia fatta la tua volontà,", "come in cielo così in terra.", "Dacci oggi il nostro pane quotidiano,",
         "e rimetti a noi i nostri debiti", "come noi li rimettiamo ai nostri debitori,",
         "e non ci indurre in tentazione,", "ma liberaci dal male.", "Amen."]
CUE = re.compile(r"(?i)^(?:lat\b|latino|lett\b|dal\b|dall|dallo|dalla|deriv|anche\b|oppure|o\b|in alternativa|variante|"
                 r"var\b|es\b|cfr|vedi|v\.|area|zona|dialett|si usa|usato|plurale|pl\b|singolare|sing\b|femminile|"
                 r"maschile|forma|cioè|detto|termine|parola|voce|ecc|greco|gr\b|arabo|francese|spagnolo|"
                 r"napoletano|siciliano|it\b|ital|pronuncia|pron\b|tipico|tipica|presso|nel\b|nella|nei\b|a\b|in\b|"
                 r"tranne|come\b|accanto|sing|ma\b|non\b|con\b|tra\b|fra\b|per\b|da\b|di\b|e\b|ad\b|vale|significa)")
BAD = re.compile(r"''|\[\[|\{\{|[Ͱ-Ͽἀ-῿ːˈˌʃʒəɐɛɔʎɲŋçɹθðʤʧʣʦɟɡɣβχʝ͡<>|=/\d]|\b[A-ZĀĒĪŌŪ]{3,}\b")


def download():
    q = dict(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(ARTICLES),
             redirects=1, format="json", formatversion=2)
    req = urllib.request.Request("https://it.wikipedia.org/w/api.php?" + urllib.parse.urlencode(q), headers=UA)
    d = json.loads(urllib.request.urlopen(req, timeout=120).read())
    pages = {p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in d["query"]["pages"] if "revisions" in p}
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))
    time.sleep(1.1)


def plain(s):
    s = re.sub(r"(?s)<ref.*?</ref>|<ref[^>]*/>|<[^>]+>|\{\{[^{}]*\}\}", " ", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"'{2,}", "", s).replace("’", "'").replace("«", "").replace("»", "").replace('"', "")
    s = s.replace("“", "").replace("”", "")
    return " ".join(html.unescape(s).split()).strip(" ;,.:*#-")


def inline(text):
    """(i): ''X'' [Y] and ''X'' (Y)."""
    text = re.sub(r"(?s)\{\|.*?\|\}|<ref.*?</ref>", " ", text)
    for m in re.finditer(r"''([^'\n\[\]{}|]{2,80}?)''\s*(?:\[([^\[\]\n]{2,80})\]|\(([^()\n]{2,90})\))", text):
        x, y = m[1].strip(), (m[2] or m[3]).strip()
        if BAD.search(y) or BAD.search(x) or CUE.match(y.strip("«»\"“ ")) or re.match(r"^[A-Z]", x) and x.isupper():
            continue
        y = plain(y)
        if not y or len(y.split()) > 14 or len(x.split()) > 14 or y[0].isupper() and not x[0].isupper():
            continue
        yield plain(x), y


def rows_of(table):
    """Header names and rows (lists of cell strings) of a wikitable."""
    head, rows = [], []
    for chunk in re.split(r"\n\|-[^\n]*", table):
        cells, is_head = [], False
        for line in chunk.split("\n"):
            line = line.strip()
            if line.startswith("{|") or line.startswith("|}") or line.startswith("|+"):
                continue
            if line.startswith("!"):
                is_head = True
                cells += [re.sub(r"^[^|\[]*\|(?!\|)", "", c).strip() for c in re.split(r"!!|\|\|", line[1:])]
            elif line.startswith("|"):
                cells += [re.sub(r"^\s*(?:style|align|bgcolor|width|colspan|rowspan)[^|]*\|(?!\|)", "", c).strip()
                          for c in line[1:].split("||")]
            elif cells:
                cells[-1] += "\n" + line
        if is_head and not head:
            head = [plain(c) for c in cells]
        elif cells and not is_head:
            rows.append(cells)
    return head, rows


def tables(text):
    """(ii): Italiano column against the dialect columns."""
    for t in re.findall(r"(?s)\{\|.*?\n\|\}", text):
        head, rows = rows_of(t)
        if "Italiano" not in head:
            continue
        it = head.index("Italiano")
        cols = [k for k, h in enumerate(head) if k != it and DIALECT_COL.match(h)]
        for r in rows:
            if len(r) != len(head):
                continue
            for k in cols:
                x, y = plain(r[k]), plain(r[it])
                if x and y and not BAD.search(x + " " + y):
                    yield x, y


def pater(text):
    """(iii): the Lord's Prayer, line by line with the Italian."""
    for sec in re.findall(r"(?si)\n=+[^=\n]*padre nostro[^=\n]*=+\n(.*?)(?=\n==[^=])", text):
        versions = []
        for t in re.findall(r"(?s)\{\|.*?\n\|\}", sec):
            head, rows = rows_of(t)
            for k in range(len(head)):
                versions.append([plain(r[k]) for r in rows if len(r) == len(head) and plain(r[k])])
        for p in re.findall(r"(?s)<poem>(.*?)</poem>", sec):
            versions.append([plain(l) for l in p.split("\n") if plain(l)])
        lines = [plain(l) for l in re.findall(r"(?m)^:(.*)$", sec)]
        if lines:
            versions.append([l for l in lines if l])
        for v in versions:
            if len(v) == len(PATER) - 1 and not re.match(r"(?i)amen", v[-1]):
                v = v + ["Amen"]
            if len(v) == len(PATER):
                yield from ((x, y.strip(",.")) for x, y in zip(v, PATER) if x.lower().strip(".") != "amen")


def main():
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for title, text in pages.items():
        lang = ARTICLES.get(title)
        if not lang:
            continue
        for f in (inline, tables, pater):
            for x, y in f(text):
                if x.lower() != y.lower():
                    rows.append((lang, x, "it", y, "", 0, title))
    write(OUT, rows)


if __name__ == "__main__":
    main()
