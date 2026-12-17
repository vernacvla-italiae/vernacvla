"""Parable of the Prodigal Son (Luke 15:11-32) in 14 Friulian versions (Udine, Aviano, Cordenons, Talmassons,
Ampezzo, Luint (two), Lauco, Ligosullo, Sutrio, Pontebba, Gorizia and two without a place), from C. Salvioni, Versioni
friulane della Parabola del Figliuol Prodigo tratte dalle carte Biondelli (1913), OCR of the PHAIDRA (Padova) scan
on the Internet Archive, aligned by verse number with the Diodati 1885 and the KJV.

    python fetch/salvioni_prodigo.py <data> [--download]

A version opens with a Roman numeral and a dash ("VII. — Versione nel dialetto di Ampezzo."), and its verses are
numbered 11 to 32; a verse runs until the next number in sequence, so that footnotes and page furniture (running
heads, page numbers, signatures in capitals) in between are dropped, and footnote calls (a lone digit) and the
editor's queries ("[?]") and notes ("[o alt]", "(NB. ...") are removed, "1'" is read as "l'"; a verse much longer
than the Italian (a footnote run in) is left out. The two Luint versions (VIII and IX) are told apart by their
subheading (ceto civile, popolo); the translator's signature after verse 32 is dropped.
The Bible texts are read from the ebible.org files of comuni/biondelli-figliol-prodigo/raw (run
fetch/biondelli_figliol_prodigo.py --download first). The OCR has some errors, so the pairs are not clean; group is
the version.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "SalvioniFriulaneFigliuolProdigo"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "friulano" / "salvioni-figliol-prodigo"
RAW = D / "raw" / (ID + "_djvu.txt.gz")
BIBLE = data_dir() / "comuni" / "biondelli-figliol-prodigo" / "raw"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA)).read()))

import zipfile


def luke15(v):
    out = {}
    with zipfile.ZipFile(BIBLE / f"{v}_vpl.zip") as z:
        for line in z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
            m = re.match(r"LUK 15:(\d+) (.*)", line)
            if m and int(m[1]) >= 11:
                out[int(m[1])] = re.sub(r"^(\W*)([^\W\d_]{2,})", lambda x: x[1] + (x[2].capitalize() if x[2].isupper()
                                        else x[2]), m[2].replace("[", "").replace("]", ""))
    return out


def versions():
    text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read().replace("’", "'")
    text = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", text)
    cur, name, nxt = None, None, 11
    for line in text.split("\n"):
        line = " ".join(line.split())
        h = re.match(r"^([IVXLl1i]+)\.\s*[—-]+\s*(.+?)\.?$", line)
        if h and ("ialett" in h[2] or "ersione" in h[2] or "furlana" in h[2]):
            if cur:
                yield name, cur
            name, cur, nxt = re.sub(r"^Versione (?:nel|del) ", "", h[2]), {}, 11
            continue
        sub = re.match(r"^[ab]\) Dialetto del(?:l[ao])? (.+?)\.?$", line)
        if sub and cur == {}:
            name += f" ({sub[1]})"
            continue
        if cur is None:
            continue
        if not line:
            if nxt == 33 and re.search(r"[.!?]$", cur[32].rstrip(" _")):    # the parable ends: a signature follows
                cur[32], nxt = cur[32].rstrip(" _"), 34
            continue
        m = re.match(r"^(\d{2})\s*[.,]\s*(.*)", line)
        if m and int(m[1]) == nxt:
            cur[nxt], nxt = m[2], nxt + 1
        elif cur and nxt > 11 and nxt - 1 in cur and not re.fullmatch(r"[\dA-ZÀ-Ý\W]+|\d+\s.*|\[.*|.*SALVIONI.*", line):
            cur[nxt - 1] += " " + line
    if cur:
        yield name, cur


it, en = luke15("ita1885"), luke15("eng-kjv")
rows = []
for name, vs in versions():
    print(name, len(vs), file=sys.stderr)
    for k, t in vs.items():
        t = re.sub(r"(?<=\w)\s?\d(?=[\s,.;:])", "", t)     # footnote calls
        t = re.sub(r"\s*[\[(][^\])]*\?[^\])]*[\])]|\s*\*", "", t)    # editor's queries "[?]", "(o -oit?)"
        t = re.sub(r"\s*-?\s*\[[^\]]*[\])]|\s*\(NB\..*$", "", t)      # editor's notes "[o alt]", "(NB. ..."
        t = re.sub(r"\b1'(?=\s?[^\W\d_])", "l'", t)
        t = " ".join(t.split())
        if len(t) > 1.8 * len(it[k]):    # a footnote run into the verse
            continue
        rows += [("fur", t, "it", it[k], "", 0, name), ("fur", t, "en", en[k], "", 0, name)]
write(D, rows)
