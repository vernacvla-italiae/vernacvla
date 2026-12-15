"""Parable of the Prodigal Son (Luke 15:11-32) in four Corsican versions of 1838-1845 (Ajaccio, the countryside of
Ajaccio, Vico, Bastia) from C. Salvioni, Versioni sarde, corse e caprajese della parabola del figliuol prodigo tratte
dalle carte Biondelli (1913), OCR of the PHAIDRA (Padova) scan on the Internet Archive, aligned by verse number with
the Diodati 1885 and the KJV.

    python fetch/salvioni_prodigo_cos.py [<data>] [--download]

The Corsican versions are headed "A. (Dialetto di Ajaccio)" to "F. (Dialetto di Sartene)"; only A to D number their
verses (the second Bastia version and the Sartene one are free renderings without numbers and are left out, as are
the Capraia version, which has no verse numbers, and the Sardinian versions of the same booklet). A verse starts with
its number at the head of a line, read with the usual OCR confusions (IL = 11, 2H = 28, 80 = 30), and runs until the
next number in sequence (when a number is not read, the verse before it, which took it in, is dropped); footnotes (a line starting with an asterisk, a bracket or a parenthesised call) are skipped
until the next verse, and running heads, page numbers and signatures in capitals are dropped. Footnote calls, the
editor's notes in brackets and asterisks are removed, and a verse much longer or shorter than the Italian (a missed
number, a footnote run in) is left out. The Bible texts are read from comuni/biondelli-figliol-prodigo/raw (run
fetch/biondelli_figliol_prodigo.py --download first). The OCR has errors, so no pair is clean; group is the version.
"""
import gzip, re, sys, pathlib, urllib.request, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

ID = "Versioni-sarde-corse-e-caprajese-della-parabola-del-figliuol-prodigo-tratte-dall-PHAIDRA_o_79974"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "corso" / "salvioni-figliol-prodigo"
RAW = D / "raw" / "salvioni_sarde_corse_djvu.txt.gz"
SAME = {"1": "1lIiL!", "2": "2", "3": "38", "4": "4", "5": "5So6", "6": "6", "7": "7", "8": "83H", "9": "9", "0": "0O8"}
NUMBERED = "ABCD"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))



def luke15(bible, v):
    """Luke 15:11-32 of an ebible.org VPL file (as in salvioni_prodigo.py, which runs on import)."""
    out = {}
    with zipfile.ZipFile(bible / f"{v}_vpl.zip") as z:
        for line in z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
            m = re.match(r"LUK 15:(\d+) (.*)", line)
            if m and int(m[1]) >= 11:
                out[int(m[1])] = re.sub(r"^(\W*)([^\W\d_]{2,})", lambda x: x[1] + (x[2].capitalize() if x[2].isupper()
                                        else x[2]), m[2].replace("[", "").replace("]", ""))
    return out


def is_verse(tok, n):
    tok = tok.replace(" ", "")
    return len(tok) == 2 and all(c in SAME[d] for c, d in zip(tok, str(n)))


def furniture(line):
    """Running heads, page numbers, signatures: mostly capitals and digits."""
    letters = [c for c in line if c.isalpha()]
    return not letters or sum(c.isupper() for c in letters) >= 0.5 * len(letters) or "SALV" in line


def versions(text):
    text = text.replace("’", "'")
    text = text[text.index("Dialetto di Ajaccio") - 10:text.index("dialetto dell'isola di Capraia")]
    text = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", text)
    cur, name, nxt, note = None, None, 11, False
    for line in text.split("\n"):
        line = " ".join(line.split())
        h = re.match(r"^([A-F])[.,]\s*[(\[]\s*Dialetto d\S+ (?:la )?(.+?)\s*[)\]]", line)
        if h:
            if cur:
                yield name, cur
            name, cur, nxt, note = h[2].replace("- ", " ").replace("dì", "di"), ({} if h[1] in NUMBERED else None), 11, False
            continue
        if cur is None or not line:
            continue
        m = re.match(r"^(\S{1,2}|\S \S)\s*[.,*:-]\s+(.*)", line)
        if m and is_verse(m[1], nxt):
            cur[nxt], nxt, note = m[2], nxt + 1, False
        elif m and nxt < 32 and is_verse(m[1], nxt + 1):    # a number not read: the verse before took it in
            cur.pop(nxt - 1, None)
            cur[nxt + 1], nxt, note = m[2], nxt + 2, False
        elif re.match(r"^(\*|\[|\{|\(\s*\S{1,2}\s*\)|\S{1,2}\s*\[)", line):
            note = True
        elif cur and not note and not furniture(line):
            cur[nxt - 1] += " " + line
    if cur:
        yield name, cur


if __name__ == "__main__":
    bible = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"
    it, en = luke15(bible, "ita1885"), luke15(bible, "eng-kjv")
    rows = []
    for name, vs in versions(gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()):
        kept = 0
        for k, t in vs.items():
            t = re.sub(r"\s*\[[^\]]*\]?|\s*\(\s*[\d*a-z%]\s*\)|\*", "", t)    # editor's notes, footnote calls
            t = re.sub(r"(?<=\w)\s?\d(?=[\s,.;:])", "", t)
            t = " ".join(t.split())
            if not 0.6 * len(it[k]) <= len(t) <= 1.6 * len(it[k]):
                continue
            kept += 1
            rows += [("cos", t, "it", it[k], "", 0, name), ("cos", t, "en", en[k], "", 0, name)]
        print(name, len(vs), "verses read,", kept, "kept", file=sys.stderr)
    write(D, rows)
