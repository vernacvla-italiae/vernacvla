"""Frate Antonio Maria da Esterzili, Libro de comedias (Sanluri, 1688), the sacred plays in Campidanese verse
(Nativity, Passion, Deposition from the Cross, verses for Easter, Assumption) of the oldest known author in
Campidanese, each verse with the Italian prose translation the edition prints under it, from the PDF with text of
the edition by A. Luca de Martini (Centro di Studi Filologici Sardi, Scrittori sardi, Cagliari, CUEC, 2006) on
filologiasarda.eu.

    python fetch/esterzili_comedias.py <data> [--download]

Each page of the edition has the verses (numbered every five lines at the right margin), the critical apparatus,
and then the Italian translation as running prose, with " / " at the end of each verse, " // " at the end of each
stanza and "|N" after verse N. The words are read with pdftotext -bbox and grouped into lines, and each line is
told by its type size: verse (12.7 pt), translation (11.4 pt), or running head, apparatus and notes (smaller,
dropped); the folio marks "[4v]" are removed. Verses and translation are cut at the line numbers (which start
again with each play or act, a section of its own): a span is kept only when both sides have the same number of
lines in it, 5 to 8 (stanza numbers and stage directions in parentheses left out, note calls removed; speaker
lines such as "Adam." / "Adamo." count on both sides and are skipped), and its lines are paired one to one and
joined into chunks that end a clause (. ; : ! ?) on both sides. The stage directions and a few speeches are in
Spanish: lines that read as Spanish, or carry a Spanish cue ("Dize el primero"), are dropped with their pair.
Campidanese of the 17th century in the spelling of the manuscript ("soly", "luxi", "ddy"), with a literal
translation: clean=0, group = esterzili-<section>-<line>.
--download fetches the PDF and keeps its lines, with their kind (V verse, T translation, N other), gzipped in raw/.
"""
import gzip, os, re, subprocess, sys, tempfile, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

URL = "http://www.filologiasarda.eu/pubblicazioni/pdf/cfscomedias/04comedias.pdf"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "sardo" / "esterzili-comedias"
RAW = D / "raw" / "04comedias.lines.tsv.gz"

WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')


def unescape(t):
    return (t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
            .replace("&apos;", "'"))


if "--download" in sys.argv:
    os.makedirs(RAW.parent, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "p.pdf")
        open(pdf, "wb").write(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
        h = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, text=True).stdout
    with gzip.open(RAW, "wt", encoding="utf-8") as out:
        for pno, page in enumerate(re.findall(r"<page [^>]*>(.*?)</page>", h, re.S), 1):
            rows = {}
            for x0, y0, x1, y1, w in WORD.findall(page):
                rows.setdefault(round(float(y1)), []).append((float(x0), float(y1) - float(y0), unescape(w)))
            for y in sorted(rows):
                ws = sorted(rows[y])
                hs = sorted(h for _, h, _ in ws)
                kind = "V" if hs[len(hs) // 2] > 12.2 else "T" if hs[len(hs) // 2] > 10.3 else "N"
                out.write(f"{pno}\t{kind}\t{round(ws[0][0])}\t{' '.join(w for _, _, w in ws)}\n")

SPA = {"el", "los", "las", "que", "y", "con", "del", "por", "señor", "diziendo", "dize", "sale", "salen", "yo", "mi",
       "muy", "pues", "como", "este", "esta", "es", "una", "al", "se", "en", "ya", "fue", "hizo", "hombre", "qual",
       "quien", "tengo", "otra", "dirá", "razon", "sea", "lo", "le", "son", "ha", "han", "aqui", "mas", "nuestro"}
SRD = {"su", "sa", "is", "ys", "sus", "sas", "sunti", "funti", "ses", "chi", "qui", "cun", "cum", "po", "et", "ddu",
       "ddi", "nosi", "est", "ada", "apu", "seu", "custu", "cussu", "cuddu", "imoy", "mimi", "tui", "naru"}


def spanish(s):
    w = re.findall(r"[a-zñáéíóú]+", s.lower())
    sp, sr = sum(x in SPA for x in w), sum(x in SRD for x in w)
    return sp >= 2 and sp > sr


sard, ital = [], []   # sard: (verse, line number or None); ital: lines of the running translation
for row in gzip.open(RAW, "rt", encoding="utf-8"):
    pno, kind, x, ln = row.rstrip("\n").split("\t", 3)
    ln = re.sub(r"^\[\d+[rv]\]\s*", "", ln).strip()
    if kind == "V":
        m = re.search(r"\s(\d{1,4})$", ln)
        num = None
        if m and int(m.group(1)) % 5 == 0:
            num, ln = int(m.group(1)), ln[:m.start()].strip()
        sard.append((ln, num))
    elif kind == "T":
        ital.append(ln)

# Italian prose -> segments, with the verse number that closes a segment
prose = " ".join(ital)
prose = re.sub(r"(\w)- (\w)", r"\1\2", prose)
segs, marks = [], []
for part in re.split(r"\s*/+\s*", prose):
    m = re.search(r"\|(\d{1,4})\s*$", part)
    part = re.sub(r"\|\d{1,4}|\([^()]*\)", "", part).strip()
    part = re.sub(r"^\d{1,2}\.\s*", "", part).strip()
    if part and not re.fullmatch(r"\(.*\)", part):
        segs.append(part)
    if m and segs:
        marks.append((int(m.group(1)), len(segs)))

# Sardinian verses -> lines, with marks at the numbered lines
lines, smarks = [], []
rubric = False
for st, num in sard:
    if st.startswith("(") or rubric:  # stage direction, perhaps over several lines
        rubric = ")" not in st
        st = ""
    if re.fullmatch(r"\d{1,2}\.|\W*", st):
        st = ""
    if st:
        lines.append(st)
    if num:
        smarks.append((num, len(lines)))


def keyed(ms):
    """(play, number) -> index; the numbering starts again with each play."""
    out, play, last = {}, 0, 0
    for n, i in ms:
        if n < last - 50:
            play += 1
        out[(play, n)] = i
        last = n
    return out


marks, smarks = keyed(marks), keyed(smarks)


def clean(s):
    s = re.sub(r"(?<=[^\W\d_])\d{1,3}\b", "", s)  # note calls
    s = s.replace("’", "'").replace("‹", "").replace("›", "")
    s = re.sub(r"[\x00-\x1f]", "", s)
    return re.sub(r"\s+", " ", s).strip()


FINAL = re.compile(r"[.;:!?][»”\"']*$")
rows, kept, spans = [], 0, 0
for p, n in sorted(k for k in smarks if k in marks and (k[0], k[1] - 5) in smarks and (k[0], k[1] - 5) in marks):
    spans += 1
    a, b = lines[smarks[(p, n - 5)]:smarks[(p, n)]], segs[marks[(p, n - 5)]:marks[(p, n)]]
    if len(a) != len(b) or not 5 <= len(a) <= 8:
        continue
    kept += 1
    a, b = [clean(x) for x in a], [clean(x) for x in b]
    sp = [len(x.split()) <= 2 and x.endswith(".") for x in a]  # speaker lines ("Adam.", "Adamo.")
    if sp != [len(x.split()) <= 2 and x.rstrip(".") == x[:-1] and x[:1].isupper() for x in b]:
        sp = [False] * len(a)
    s = 0
    for j in range(len(a)):
        if sp[j]:
            s = j + 1
            continue
        if j == len(a) - 1 or FINAL.search(a[j]) and FINAL.search(b[j]) or sp[j + 1]:
            x, y = " ".join(a[s:j + 1]), " ".join(b[s:j + 1])
            if not spanish(x) and not re.search(r"\b(Dize|Dizen|Responde|Sale|Salen)\b|^El |\d", x):
                rows.append(("srd", x, "it", y, "", 0, f"esterzili-{p + 1}-{n - 5 + s + 1}"))
            s = j + 1
print(f"spans {spans}, kept {kept}", file=sys.stderr)
write(D, rows)
