"""Sebastiano Rizza, Appunti di grammatica pignolese (2012-2013): the example sentences of four notes on the
grammar of the Gallo-Italic dialect of Pignola (Potenza), each written in the dialect with the author's Italian
in quotes ("Aggë vistë a ta sirë 'ho visto tuo padre'"): l'articolo, il pronome personale, il pronome
possessivo (Internet Archive, uploaded by the author) and le preposizioni (from his site U laccë,
digilander.libero.it/cultura.popolare, now gone, through the Wayback Machine).

    python fetch/rizza_grammatica.py <data> [--download]

The examples are the indented lines of the text layer of the PDFs (pdftotext -layout); a line that goes on
without its closing quote, or that ends with a literal sense, is joined to the next one, and a ’ between
letters is an apostrophe. Phonetic transcriptions in square brackets and the alternatives "(o ...)" are
dropped from the dialect side; when Rizza gives the literal sense ("[lett. '...']") before the figurative one,
the literal one is taken; etymologies in parentheses are dropped. Footnotes, which quote other dialects, are
not indented like the examples and are left out. Rows where prose of the notes leaks into the pair (a conjugation
heading "b) ...", an etymology "<", a "~" variant, a footnote call) are dropped; in the Italian the paradigm
notation of the grammar is reduced to one rendering ("compramelo, -la, -li, -le" -> "compramelo", "tuo/-a
cognato/-a" -> "tuo cognato", "lui/lei" -> "lui") and a stray dialect ë is read as e. clean=0, group = note.
"""
import gzip, re, subprocess, sys, tempfile, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SRC = {
    "grammatica-articoli": "https://archive.org/download/grammatica-articoli/grammatica-articoli.pdf",
    "grammatica-pronome01": "https://archive.org/download/grammatica-pronome01/grammatica-pronome01.pdf",
    "grammatica-pronome02": "https://archive.org/download/grammatica-pronome02/grammatica-pronome02.pdf",
    "grammatica-preposizioni": "http://web.archive.org/web/2020id_/https://digilander.libero.it/cultura.popolare/"
                               "pignola/dialettopignolese/grammatica-preposizioni.pdf",
}
CLOSE = re.compile(r"’(?!\w)")                           # a closing quote, not an apostrophe
EX = re.compile(r"^ {12,}(\S.*)$")
PAIR = re.compile(r"([^‘’]+?)\s*(?:[\[(]lett\.\s*‘([^’]+)’[\])]\s*)?‘([^’]+)’")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for name, url in SRC.items():
        time.sleep(5)
        with tempfile.NamedTemporaryFile(suffix=".pdf") as pdf:
            pdf.write(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read())
            pdf.flush()
            txt = subprocess.run(["pdftotext", "-layout", pdf.name, "-"], capture_output=True, check=True).stdout
        (raw / f"{name}.txt.gz").write_bytes(gzip.compress(txt))


def lines(text):
    """The example lines, a line without its closing quote joined to the next."""
    buf = ""
    for l in text.split("\n"):
        m = EX.match(l)
        if buf:
            buf += " " + l.strip()
        elif m and "‘" in m.group(1):
            buf = m.group(1)
        else:
            continue
        if (buf.count("‘") <= len(CLOSE.findall(buf)) and not buf.rstrip().endswith("’]")) or len(buf) > 400:
            yield buf
            buf = ""


def side(s):
    s = re.sub(r"[\[(]lett\.\s*$", "", s)                    # a literal sense with no other rendering
    s = re.sub(r"\[[^\]]*\]", " ", s)                       # phonetics
    s = re.sub(r"\((?:o|anche|lat\.|<|pl\.|m\.|f\.)[^)]*\)", " ", s)
    s = re.sub(r"(?<=[^\W\d])\d+\b|(?<!\S)\d+(?!\S)", "", s)  # footnote calls
    s = re.sub(r"^[\d\s~]+", "", s)
    s = re.sub(r"\s+([!?,.])", r"\1", " ".join(s.split()))
    return s.strip(" ,;:~-‚")


LEAK = re.compile(r"<|~|’\d|^[a-z]\) |corrisponde|Passato remoto")


def one(s, it=False):
    """The first rendering of a paradigm: gender/number tails and slash alternatives dropped."""
    if it:
        s = re.sub(r"(?:,\s*-\w+)+$", "", s)                 # compramelo, -la, -li, -le
        s = re.sub(r"\s*\([^()]*/[^()]*\)", "", s)           # ce la (li/le) diede
        s = re.sub(r"(?:/| )-\w+\b", "", s)                   # mio -a, tuo/-a
        a, _, b = s.partition("/")
        if b and "/" not in b and len(a.split()) == len(b.split()) > 1:
            s = a                                              # suo cognato/sua cognata
        s = s.replace("ë", "e")
    s = re.sub(r"\b(\w+)(?:/\w+)+", r"\1", s)                # lui/lei, U/a
    return " ".join(s.split())


def pairs(text):
    for l in lines(text):
        l = re.sub(r"\s+", " ", l)
        l = re.sub(r"(?<=\w)’(?=\w|’)", "\x01", l)           # apostrophes, not closing quotes
        l = re.sub(r"\((?:lat|<|germ|cfr|da|v)\b[^()]*\)", " ", l)  # etymologies, which quote Latin
        for m in PAIR.finditer(l):
            d, lit, it = m.group(1), m.group(2), m.group(3)
            d = side(re.sub(r"^(?:ma|e|o|,|;)\s+", "", d.strip(" ,;")))
            if (not d or re.search(r"\b(?:lat|it|cfr|germ|sost|forma|ammessa|ant)\.|perifrasi|valore|signific", d)
                    or d[0].islower() and len(d.split()) == 1):
                continue
            d, it = d.replace("\x01", "’"), side(lit or it).replace("\x01", "’")
            if LEAK.search(d) or LEAK.search(it):
                continue
            yield one(d), one(it, True)


if __name__ == "__main__":
    data = data_dir()
    out = data / "lucano" / "rizza-grammatica"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    rows = []
    for name in SRC:
        text = gzip.decompress((raw / f"{name}.txt.gz").read_bytes()).decode("utf-8")
        rows += [("luc", d, "it", it, "", 0, name) for d, it in pairs(text)]
    write(out, rows)
