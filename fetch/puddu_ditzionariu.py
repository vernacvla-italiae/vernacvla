"""Headwords of the Ditzionàriu de sa limba e de sa cultura sarda of Mario Puddu (Condaghes, 2000; online
edition of the Regione Sardegna, ditzionariu.nor-web.eu) with their Italian and English translations
("àba 1" / "nònna", "grandmother"; "chessòne" / "macchióne di lentìschio", "lentisk brushland").

    python fetch/puddu_ditzionariu.py <data> [--download]

The online dictionary lists its entries letter by letter, 20 a page (/leghe/<letter>/<page>). An entry
gives the headword in large bold, its part of speech, variants, a definition and examples in Sardinian
only, and for part of the entries a "Tradutziones" block with links /tradutzione/<language>/<word> in
French, English, Spanish, Italian and German. The pairs kept are the headword (the homograph number
taken off; two forms given together, "abbacài, abbacàre", each paired on its own) with each Italian and
each English translation, notes in brackets taken out and the stress marks of the Italian ("nònna",
"dóve") removed except on the last letter. Entries without translations give nothing, and so do the
variants and the Sardinian definitions and examples (no translation). Headwords are Logudorese,
Campidanese and the other Sardinian forms of the dictionary, all filed under srd; group = puddu-<letter>.

--download fetches the pages (one request a second) and keeps in raw/pages.jsonl.gz, gzipped, only the
headword, part of speech and translations of each entry; pages already there are not fetched again, so an
interrupted run resumes where it stopped.
"""
import gzip, html, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "puddu-ditzionariu")
RAW = os.path.join(D, "raw", "pages.jsonl.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://ditzionariu.nor-web.eu/leghe/"
LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "L", "M", "N", "O", "P", "R", "S", "T", "TZ", "U",
           "V", "X", "Z"]
BOX = re.compile(r'class="shadow-z-1 wordbox">(.*?)</div>', re.S)
HEAD = re.compile(r'<strong style="font-size: large;"\s*>(.*?)</strong>\s*(?:<em>(.*?)</em>)?', re.S)
TRANS = re.compile(r'href="/tradutzione/(\w+)/([^"]+)"')
LAST = re.compile(r'/leghe/[A-Z]+/(\d+)"')


def get(url):
    for attempt in range(5):
        try:
            t = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
            time.sleep(1)
            return t.decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                sys.exit(f"HTTP {e.code}, stopping")
            time.sleep(30 * (attempt + 1))
        except OSError:
            time.sleep(30 * (attempt + 1))
    sys.exit("too many errors, run again later")


def parse(page):
    out = []
    for m in BOX.finditer(page):
        body = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S)
        h = HEAD.search(body)
        if not h:
            continue
        t = {}
        for lang, word in TRANS.findall(body):
            t.setdefault(lang, []).append(html.unescape(urllib.parse.unquote(word)).strip())
        out.append({"h": html.unescape(re.sub(r"<[^>]+>", "", h.group(1))).strip(),
                    "pos": html.unescape(re.sub(r"<[^>]+>", "", h.group(2) or "")).strip(" ,"), "t": t})
    return out


def pages():
    if not os.path.exists(RAW):
        return
    with gzip.open(RAW, "rt", encoding="utf-8") as g:
        try:
            for line in g:
                if line.endswith("\n"):
                    yield json.loads(line)
        except (EOFError, gzip.BadGzipFile):
            pass


def download():
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    have = {(p["l"], p["p"]) for p in pages()}
    last = {p["l"]: p["n"] for p in pages() if p["p"] == 1}
    for letter in LETTERS:
        if (letter, 1) not in have:
            t = get(BASE + letter)
            n = max([int(x) for x in LAST.findall(t)] or [1])
            with gzip.open(RAW, "at", encoding="utf-8") as g:
                g.write(json.dumps({"l": letter, "p": 1, "n": n, "e": parse(t)}, ensure_ascii=False) + "\n")
            last[letter] = n
        todo = [p for p in range(2, last[letter] + 1) if (letter, p) not in have]
        print(letter, last[letter], "pages,", len(todo), "to fetch", file=sys.stderr)
        for p in todo:
            e = parse(get(f"{BASE}{letter}/{p}"))
            with gzip.open(RAW, "at", encoding="utf-8") as g:
                g.write(json.dumps({"l": letter, "p": p, "e": e}, ensure_ascii=False) + "\n")


def italian(w):
    """Puddu marks the stress of Italian words ("nònna", "dóve"): only a final accent is kept."""
    out = []
    for tok in re.split(r"(\W+)", w):
        body = unicodedata.normalize("NFD", tok[:-1])
        body = unicodedata.normalize("NFC", re.sub("[\u0300\u0301]", "", body))
        out.append(body + tok[-1:] if tok else tok)
    return "".join(out)


def rows():
    for pg in pages():
        for e in pg["e"]:
            heads = [h.strip(" .;") for h in re.sub(r"\s+\d+$", "", e["h"]).split(",")]
            for head in heads:                      # "abbacài, abbacàre": the Campidanese and Logudorese forms
                if head and not re.search(r"\d", head):
                    yield from pairs(head, e, pg["l"])


def pairs(head, e, letter):
    for lang, pivot in (("italianu", "it"), ("ingresu", "en")):
        for w in e["t"].get(lang, []):
            if w.count("(") != w.count(")"):       # a note split at its comma: "dóve (in logu"
                continue
            w = re.sub(r"\s*\([^)]*\)", "", w).strip(" ,.;…")
            if pivot == "it":
                w = italian(w)
            if w:
                yield "srd", head, pivot, w, "", 0, "puddu-" + letter.lower()


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
