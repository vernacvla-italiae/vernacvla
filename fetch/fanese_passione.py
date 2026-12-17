"""La pasion de Gesù Crist cum è scrita ti quatre vangèl (G. Tonucci, C. Bertini, M. Ciavaglia, Quaderni del Consiglio
regionale delle Marche 279, Ancona, 2019): the Passion of the four Gospels (Mt 26-27, Mk 14-15, Lk 22-23, Jn 18-19)
translated into the dialect of Fano, aligned by verse with the Diodati 1885 and the KJV -> emiliano/fanese-passione
(lang eml: Fanese is a Gallo-Italic dialect of the northern Marche, with Pesarese, which zuccagni_orlandini.py also
puts under eml).

    python fetch/fanese_passione.py [<data>] [--download]

The text is read from the PDF of the Consiglio regionale (pdftotext -layout). Each Gospel opens with "26: 1"; the
verse numbers are the numbers standing between spaces in sequence (the next verse, or 1 of the next chapter after
"27: 1"), while the footnote calls are glued to a word or a quote mark ("Gesù1", "cunsgnâl»69") and are removed. Per
page, the lines indented by a few spaces (notes running on from the page before) and the trailing blocks of notes
(every line a number or such an indent) are dropped; the quotations, indented much further, are kept. A
verse followed by a gap in the numbering (a verse number glued to a full stop, read as a note) is left out, as is a
verse much longer or shorter than the Italian. The Bible texts are the ebible.org files of
comuni/biondelli-figliol-prodigo/raw (run fetch/biondelli_figliol_prodigo.py --download first). The edition
translates the modern Italian (CEI) text, so the Diodati differs in wording; clean=0, group = book chapter:verse.

The ssl chain of www.consiglio.marche.it lacks its intermediate certificate (Sectigo DV R36), which --download
fetches from crt.sectigo.com, the address the server's certificate gives, to verify the connection.
"""
import gzip, re, ssl, subprocess, sys, tempfile, pathlib, urllib.request, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.consiglio.marche.it/informazione_e_comunicazione/pubblicazioni/quaderni/pdf/279.pdf"
CA = "http://crt.sectigo.com/SectigoPublicServerAuthenticationCADVR36.crt"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "fanese-passione"
RAW = D / "raw" / "quaderno-279.pdf.gz"
BIBLE = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"
BOOKS = {"Matteo": "MAT", "Marco": "MAR", "Luca": "LUK", "Giovanni": "JOH"}     # the codes of the ebible vpl files


def marche_context():
    """An ssl context that trusts the system roots plus the intermediate the server does not send."""
    der = urllib.request.urlopen(urllib.request.Request(CA, headers=UA), timeout=60).read()
    ctx = ssl.create_default_context()
    ctx.load_verify_locations(cadata=ssl.DER_cert_to_PEM_cert(der))
    return ctx


def download_pdf(url, raw):
    raw.parent.mkdir(parents=True, exist_ok=True)
    pdf = urllib.request.urlopen(urllib.request.Request(url, headers=UA), context=marche_context(), timeout=300).read()
    raw.write_bytes(gzip.compress(pdf))


def pdf_text(raw):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(gzip.decompress(raw.read_bytes()))
        f.flush()
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, check=True).stdout.decode()


def body(page):
    """The lines of the text of a page: no indented lines (notes running on), no page number, no trailing notes."""
    blocks, cur = [], []
    for l in page.split("\n"):
        if not l.strip():
            if cur:
                blocks.append(cur)
            cur = []
        elif re.fullmatch(r"\s*[–-]\s*\d+\s*[–-]\s*", l):
            continue
        else:
            cur.append(l)
    if cur:
        blocks.append(cur)
    while blocks and all(re.match(r"\d+\s|\s{2,8}\S", l) for l in blocks[-1]):
        blocks.pop()
    return [l for b in blocks for l in b if not re.match(r"\s{2,8}\S", l)]


def verses(text):
    """(book, chapter, verse, text) of the four Passions."""
    book, lines = None, {}
    for page in text.split("\f"):
        for l in body(page):
            h = re.fullmatch(r"\s*(Matteo|Marco|Luca|Giovanni)\s+\d+\s*-\s*\d+\s*", l)
            if h:
                book = BOOKS[h[1]]
                lines[book] = []
            elif book:
                lines[book].append(l.strip())
    for book, ls in lines.items():
        t = re.sub(r"(\w)-\s+(\w)", r"\1\2", " ".join(ls))           # words cut at the end of a line
        t = re.sub(r"(?<=[^\W\d_])\d+", "", t)                    # note calls glued to a word
        t = " ".join(t.split())
        chap, num, cur, out = None, 0, [], []
        for tok in re.split(r"(\b\d{1,2}:\s?1\b|(?<!\S)\d{1,2}(?=\s)|(?<![\d:])(?<=[»”\"!?.,;:’'])\d{1,3}"
                            r"(?=[\s.,;:!?»”]|$))", t):
            m = re.fullmatch(r"(\d{1,2}):\s?1", tok or "")
            if m:
                out.append((chap, num, " ".join(cur)))
                chap, num, cur = int(m[1]), 1, []
            elif tok and tok.isdigit():
                glued = bool(cur) and not cur[-1].endswith(" ")
                x = int(tok)
                if chap and (x == num + 1 or not glued and num < x <= num + 3):
                    out.append((chap, num, " ".join(cur)))
                    if x > num + 1:
                        out.append((chap, -1, ""))                   # a gap: the verse before it is not taken
                    num, cur = x, []
                # else a note call after a quote mark or a full stop: dropped
            elif tok:
                cur.append(tok)
        out.append((chap, num, " ".join(cur)))
        for i, (c, v, s) in enumerate(out):
            nxt = out[i + 1][1] if i + 1 < len(out) else 0
            if c and v > 0 and nxt != -1 and s.strip():
                yield book, c, v, s.strip()


def bible(v):
    out = {}
    with zipfile.ZipFile(BIBLE / f"{v}_vpl.zip") as z:
        for line in z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
            m = re.match(r"(MAT|MAR|LUK|JOH) (\d+):(\d+) (.*)", line)
            if m:
                out[m[1], int(m[2]), int(m[3])] = m[4].replace("[", "").replace("]", "").replace("¶", "").strip()
    return out


if __name__ == "__main__":
    if "--download" in sys.argv:
        download_pdf(URL, RAW)
    it, en = bible("ita1885"), bible("eng-kjv")
    rows = []
    for book, c, v, s in verses(pdf_text(RAW)):
        ref = it.get((book, c, v))
        if not ref or not 0.5 <= len(s) / len(ref) <= 2:
            continue
        g = f"{book} {c}:{v}"
        rows += [("eml", s, "it", ref, "", 0, g), ("eml", s, "en", en[book, c, v], "", 0, g)]
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")
