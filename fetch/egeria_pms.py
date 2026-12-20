"""Piedmontese poems and proverbs of Egeria (W. Müller and O. L. B. Wolff, Raccolta di poesie italiane popolari,
Lipsia, 1829, public domain), djvu pages 237-240 of the Index "Egeria.djvu" on it.wikisource (L'allegria, Le
figlie di Stefano Bronbo, Proverbj piemontesi), with the Italian of the book's footnotes.

    python fetch/egeria_pms.py <data> [--download]

A note rendering a verse or proverb whole ("A taula s'ven nen vec<ref>a tavola non s'invecchia.</ref>")
gives a pair with the text of the line before it (from the previous note on); a note of one or two words
after a word ("Doe femne<ref>donne.</ref>") gives the pair word / note. A note of three words or more is
paired with the text before it only if it has at least 0.7 times as many words and no explanation in
brackets (shorter notes render only part of the line); the 4 verses whose note still renders only part
of them, and 2 glosses that are not Italian ("bleu" / "blò", "brigada" / "quella brigada"), are listed
in DROP.
The other sections of the book (Venetian, Neapolitan, ...) are not transcribed. lang pms, clean=0, group =
egeria-<page>.
"""
import gzip, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "piemontese" / "egeria"
RAW = D / "raw" / "pages.json.gz"
PAGES = range(237, 241)
MIN_SHARE = 0.7    # a note of 3+ words must have this share of the words of the text it is paired with
DROP = {"bleu", "brigada",               # glossed "blò", "quella brigada": not Italian
        "Chi veul d'erussi, ch'a s'ii pia", "Quaicadun, ch'ai voleis piè",   # notes that render only
        "I'aitri avia 'l feu darè", "Ancor tuit mes'ancutì"}                 # part of the verse, or loosely
W = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")


def download():
    q = dict(action="query", prop="revisions", rvprop="content", rvslots="main", format="json", formatversion=2,
             titles="|".join(f"Pagina:Egeria.djvu/{i}" for i in PAGES))
    req = urllib.request.Request("https://it.wikisource.org/w/api.php?" + urllib.parse.urlencode(q), headers=UA)
    d = json.loads(urllib.request.urlopen(req, timeout=120).read())
    pages = {p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in d["query"]["pages"] if "revisions" in p}
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode()))


def plain(s):
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'''?", "", s)
    return " ".join(s.replace("’", "'").split()).strip(" ,;:.!?")


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
        time.sleep(1)
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for t, s in sorted(pages.items()):
        s = re.sub(r"<noinclude>.*?</noinclude>", "", s, flags=re.S)
        for line in s.splitlines():
            line = line.lstrip(":").strip()
            pos = 0
            for m in re.finditer(r"<ref>(.*?)</ref>", line):
                before = plain(re.sub(r"<ref>.*?</ref>", "", line[pos:m.start()]))
                gloss = plain(m[1])
                at_end = not plain(line[m.end():])
                pos = m.end()
                wb, wg = W.findall(before), W.findall(gloss)
                if not wb or not wg:
                    continue
                if len(wg) <= 2 and len(W.findall(plain(line[:m.start()]))) >= 1:
                    word = W.findall(plain(re.sub(r"<ref>.*?</ref>", "", line[:m.start()])))[-1]
                    if word not in DROP:
                        rows.append(("pms", word, "it", gloss, "", 0, "egeria-" + t.rsplit("/", 1)[1]))
                elif len(wg) >= 3 and len(wg) >= MIN_SHARE * len(wb) and "(" not in gloss and before not in DROP:
                    rows.append(("pms", before, "it", gloss, "", 0, "egeria-" + t.rsplit("/", 1)[1]))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")
