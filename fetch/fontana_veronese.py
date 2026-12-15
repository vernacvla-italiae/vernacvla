"""Il dialetto e la lingua. Antologia vernacola, ed. Vittorio Fontana (Verona, Bettinelli, 1924), a school
reader for passing from the Veronese dialect to Italian, from the transcription on vec.wikisource (CC BY-SA).

    python fetch/fontana_veronese.py [data] [--download]

Pairs come from (i) the two-column tables "Testo / Versione" of the book (the example of a version on
the blackboard, the sonnet "Madona del popolo" stanza by stanza, the numbered sentences of the grammar,
and the dialogue in the Cimbrian of Giazza, line by line, which is the only Cimbrian of the Lessinia we
have), and (ii) the phrases of the "Piccolo Dizionario Vernàcolo Veronese" written "phrase: Italian".
--download fetches the parsed HTML of the 41 subpages (one request a second) into raw/ (gzipped).
"""
import gzip, html, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "data"),
                 "veneto", "fontana-veronese")
RAW = os.path.join(D, "raw")
API = "https://vec.wikisource.org/w/api.php"
BOOK = "Il dialetto e la lingua"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(params):
    url = API + "?" + urllib.parse.urlencode(dict(params, format="json", formatversion=2))
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())


def download():
    os.makedirs(RAW, exist_ok=True)
    titles = [p["title"] for p in get({"action": "query", "list": "allpages", "apprefix": BOOK,
                                        "aplimit": 500})["query"]["allpages"]]
    time.sleep(1)
    for t in titles:
        fn = os.path.join(RAW, re.sub(r"\W+", "_", t[len(BOOK):]).strip("_") or "index")
        if os.path.exists(fn + ".json.gz"):
            continue
        p = get({"action": "parse", "page": t, "prop": "text"})["parse"]
        with gzip.open(fn + ".json.gz", "wt", encoding="utf-8") as f:
            json.dump({"title": p["title"], "text": p["text"]}, f, ensure_ascii=False)
        time.sleep(1)


def txt(x):
    """Plain text of an HTML fragment, footnote marks and page numbers removed, <br> as newline."""
    x = re.sub(r"<sup.*?</sup>|<span[^>]*numeropagina.*?</span>|<style.*?</style>", "", x, flags=re.S)
    x = re.sub(r"<br\s*/?>", "\n", x)
    x = re.sub(r"</(p|div|dd|li)>", "\n", x)
    x = html.unescape(re.sub(r"<[^>]+>", "", x))
    x = re.sub(r"\[p\. \d+( modifica)?\]", "", x)
    return [re.sub(r"\s+", " ", l).strip() for l in x.split("\n") if l.strip()]


def unnote(s):
    """Drop the grammatical notes in parentheses and the "1)" numbering of the grammar sentences."""
    s = re.sub(r"^\d+\)\s*", "", s)
    s = re.sub(r"\s*\((?:[^()]|\([^()]*\))*\)\s*(?=[.!?]?$)", "", s).strip()
    return re.sub(r"\.\.$", ".", s)


def tables(title, text):
    rows, ca, cb = [], [], []
    for tab in re.findall(r'<table class="tabela.*?</table>', text, flags=re.S):
        for tr in re.findall(r"<tr.*?</tr>", tab, flags=re.S):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.S)
            if len(tds) != 2:
                continue
            a, b = txt(tds[0]), txt(tds[1])
            if "Cimbri" in title:  # dialogue: one turn per line, opened by a dash; a page break moves
                ca += [x.strip("— ").strip() for x in a if x.startswith("—")]  # one turn to the next table
                cb += [x.strip("— ").strip() for x in b if x.startswith("—")]
            elif "grammatica" in title:
                if len(a) == len(b):
                    rows += [("vec", unnote(x), "it", unnote(y), "", 0, "fontana:grammatica")
                             for x, y in zip(a, b)]
            elif "Madona" in title and len(a) == 14 and len(b) == 4:  # sonnet against 4 prose stanzas
                cut = [0, 4, 8, 11, 14]
                rows += [("vec", " / ".join(a[cut[i]:cut[i + 1]]), "it", b[i], "", 0, "fontana:madona")
                         for i in range(4)]
    if len(ca) == len(cb):
        rows += [("cim", x, "it", unnote(y), "", 0, "fontana:giazza") for x, y in zip(ca, cb)]
    return rows


def lavagna(text):
    """Esempio di versione sulla lavagna: title and paragraph, dialect then the literal version."""
    body = txt(text)
    i = body.index("Versione letterale e costruzione diretta")
    a = body[i + 1:i + 5]
    return [("vec", a[0], "it", a[1], "", 0, "fontana:lavagna"), ("vec", a[2], "it", a[3], "", 0, "fontana:lavagna")]


def dizionario(text):
    """Phrases written "dialect phrase: Italian" after the headword and its gloss, separated by ";"."""
    rows = []
    body = txt(re.sub(r"<table.*?</table>", "", text, flags=re.S))
    for line in body:
        if not re.match(r"^(?:[A-Z] [―—] )?[A-ZÀ-Ú'’][\wàèéìíòóùú'’ ]{0,30}(?:\([^)]*\))?[:,]", line):
            continue  # entries start with the capitalised headword
        segs = re.split(r";\s*", line)
        if segs[0].count(":") < 2:  # first segment is "Headword: gloss" only
            segs = segs[1:]
        else:
            segs[0] = segs[0].split(":", 1)[1]
        for g in segs:
            m = re.fullmatch(r"\s*[«\"]?([^:«»()]+?)[»\"]?\s*:\s*[«\"]?([^:]+?)[»\"]?\s*", g)
            if not m:
                continue
            a, b = m[1].strip(), m[2].strip()
            parts = a.split(", ")
            if len(parts) > 1 and len(parts[0].split()) == 1:  # "gloss, phrase": drop the Italian gloss
                a = ", ".join(parts[1:])
            b = re.split(r"(?<=[a-zà-ú])\. (?=[A-ZÀ-Ú])", b)[0].rstrip(". ]")
            if a.startswith("da ") or "detto di" in b:  # etymologies, and glosses of an Italian lemma
                continue
            if len(a.split()) < 2 or len(a) > 45 or "." in a or len(b) > 90:
                continue
            rows.append(("vec", a, "it", b, "", 0, "fontana:dizionario"))
    return rows


def main():
    if "--download" in sys.argv:
        download()
        return
    rows = []
    for fn in sorted(os.listdir(RAW)):
        with gzip.open(os.path.join(RAW, fn), "rt", encoding="utf-8") as f:
            p = json.load(f)
        rows += tables(p["title"], p["text"])
        if p["title"].endswith("sulla lavagna"):
            rows += lavagna(p["text"])
        if "Dizionario" in p["title"]:
            rows += dizionario(p["text"])
    write(D, rows)


if __name__ == "__main__":
    main()
