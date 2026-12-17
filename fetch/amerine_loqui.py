"""Amerine loqui. Il dialetto nelle campagne di Amelia (Umbria) negli anni '50 e '60 (texts of Maria Chierichini,
notes of Umberto Cerasi, Amelia, 1983): the glossary under each dialogue, each dialect word or phrase with its
Italian -> comuni/amerine-loqui (lang cit).

    python fetch/amerine_loqui.py [<data>] [--download]

The book gathers the dialogues in the dialect of the countryside of Amelia that "Emmeccì" wrote for the weekly
"La Voce" in 1953-1967; under each, after the date of the issue ("(13 gennaio 1954)"), Cerasi's note lists the
dialect forms with their Italian, "term : Italian ;" ("sosornano : russano; scionno: sveglio", "pe lo mejo : (per la
maggior parte)"). The note is read from the OCR of the Internet Archive (djvu text) up to the next blank line or
page number; a gloss that names a place, a person, a firm or a custom (località, Frazione, marca, attore, ...), one
that only describes ("intrad.", "abbr.", "modo di dire"), and a gloss in brackets longer than four words are left
out; "(stà per ...)", "per ..." and the quotes are stripped, and a bracketed comment after the Italian is cut. The
glosses are the editor's, often looser than a translation, so clean=0; group = the date of the dialogue.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://archive.org/download/amerine-loqui/Amerine%20loqui_djvu.txt"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "amerine-loqui"
RAW = D / "raw" / "amerine-loqui_djvu.txt.gz"
DATE = re.compile(r"\((\d{1,2}\s+[a-z]+\s+19\d\d)\)\s*$")
NAMES = re.compile(r"località|frazione|marca|attore|emporio|ministro|pastificio|\bbar\b|chiesa|palazzo|via |"
                   r"intrad|abbr\.|modo di dire|proverbio|imprecazione|abitanti|cognome|nome|soprannome|"
                   r"santo|santi|paese|fiume|monte|ospedale", re.I)


def notes(text):
    """(date, note text) of each dialogue."""
    lines = text.splitlines()
    for i, l in enumerate(lines):
        m = DATE.match(l.strip())
        if not m:
            continue
        j, out = i + 1, []
        while j < len(lines) and not lines[j].strip():           # blank lines before the note
            j += 1
        while j < len(lines):
            s = lines[j].strip()
            if not s or re.fullmatch(r"\d+", s) or re.match(r"\(\d\)", s):
                break
            out.append(s)
            j += 1
        t = re.sub(r"(\w)[-‐]\s+(\w)", r"\1\2", " ".join(out))
        yield m[1], t


def gloss(g):
    g = g.strip().strip(".,").strip()
    g = re.sub(r"^\((.*)\)$", r"\1", g).strip() if g.startswith("(") and g.count("(") == 1 else g
    g = re.sub(r"^(?:st[àa] per|sia per|per|cioè,?)\s+", "", g, flags=re.I)
    g = re.sub(r"\s*\(.*?\)\s*", " ", g).strip()               # a comment after the Italian
    g = re.sub(r"\s*\(.*$", "", g)                              # one the note leaves open
    g = g.replace("“", "").replace("”", "").replace('"', "").strip(" ,.")
    return re.sub(r"\s0\s", " o ", g)


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()))
    rows = []
    for date, t in notes(gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")):
        for item in re.split(r"\s*;\s*", t):
            m = re.match(r"(.+?)\s*:\s*(.+)$", item)
            if not m:
                continue
            term, g = m[1].strip(" '\"“”*’‘."), m[2]
            if NAMES.search(g) or ":" in g:
                continue
            br = g.strip().startswith("(")
            g = gloss(g)
            if not g or (br and len(g.split()) > 4) or len(term.split()) > 12:
                continue
            term = re.sub(r"^[\"'*’‘]+|^1\s", "", term).strip()
            rows.append(("cit", term, "it", g, "", 0, date))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")
