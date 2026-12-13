"""The Sardinian proverbs of Giovanni Spano, Proverbj sardi trasportati in lingua italiana (Cagliari,
1871, public domain), each with Spano's Italian translation, from the PDF of the edition of Ilisso
(1997) published on SardegnaCultura (Regione Sardegna).

    python fetch/spano_proverbi.py <data> [--download]

Each proverb is a paragraph: the Sardinian sentence, its Italian translation, then Spano's comment
("Sa cuba mala faghet su binu aghedu. La botte cattiva fa il vino aceto. Metaf. ..."); the pair
kept is the first sentence with the second ("Ital." before an Italian proverb is dropped).
Paragraphs that give a variant of another dialect ("Sett. ...", "Mer. ...") or a cross reference
are left out, and so is the introduction, before the first entry. Mostly Logudorese.
"""
import os, re, subprocess, sys, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "spano-proverbi")
PDF = os.path.join(D, "raw", "spano.pdf")
URL = "https://web.archive.org/web/20230122074118id_/https://www.sardegnacultura.it/documenti/7_4_20060330171336.pdf"

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(PDF), exist_ok=True)
    urllib.request.urlretrieve(URL, PDF)

HEAD = re.compile(r"^[A-ZÀ-Ú][\w’']+, (?:Log|Mer|Sett|Dial)\.")
WORD = re.compile(r"[^\W\d_]+", re.U)
SENT = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-Ú«])")
ABBR = re.compile(r"^(?:Log|Mer|Sett|Gall|Sass|Dial|Lat|Vedi|Ebr|Prov|Cioè|Metaf|Dicesi|Vale|Similit)\b")

def paragraphs():
    """Each PDF page holds two pages of the book side by side: read each half with its layout, a
    proverb starts on an indented line, an entry on a line "Word, Log.; ..."."""
    info = subprocess.run(["pdfinfo", "-f", "1", "-l", "999", PDF], capture_output=True, text=True).stdout
    for n, w, h in re.findall(r"Page\s+(\d+) size:\s+([\d.]+) x ([\d.]+)", info):
        w, h = float(w), float(h)
        halves = [(0, w / 2), (w / 2, w / 2)] if w > h else [(0, w)]
        for x, width in halves:
            out = subprocess.run(["pdftotext", "-layout", "-f", n, "-l", n, "-x", str(int(x)), "-y", "0",
                                  "-W", str(int(width) + 1), "-H", str(int(h) + 1), PDF, "-"],
                                 capture_output=True, text=True).stdout
            cur = []
            for line in out.splitlines():
                if not line.strip() or re.fullmatch(r"\s*\d+\s*", line):
                    continue
                if line.startswith("  ") and len(line) - len(line.lstrip()) > 20:
                    continue                       # running head
                if line.startswith("  ") or HEAD.match(line):
                    if cur:
                        yield "\n".join(cur)
                    cur = []
                cur.append(line.strip())
            if cur:
                yield "\n".join(cur)


rows, seen, started = [], set(), False
for p in paragraphs():
    p = re.sub(r"(\w)-\n(\w)", r"\1\2", p)
    p = " ".join(p.split())
    if HEAD.match(p):
        started = True
        continue
    if not started or "Vedi" in p.split(". ")[0]:
        continue
    s = SENT.split(p)
    if len(s) < 2:
        continue
    sc, it = s[0].strip(), s[1].strip()
    it = re.sub(r"^Ital\.\s*", "", it)
    if ABBR.match(it) or ABBR.match(sc) or "ecc." in sc:
        continue
    if not (2 <= len(WORD.findall(sc)) <= 40 and 2 <= len(WORD.findall(it)) <= 45) or sc == it:
        continue
    if (sc, it) not in seen:
        seen.add((sc, it))
        rows.append(["srd", sc, "it", it, "", "1", ""])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
