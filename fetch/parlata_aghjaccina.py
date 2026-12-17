"""Parlata aghjaccina cittatina è paisana (Parlami Corsu, Ajaccio, 2022): a Corsican-French lexicon of the speech of
Ajaccio and its countryside (southern Corsican), one entry a line, "Abbaghju, essa à l' (s.m.) : Abois, être aux"
-> corso/parlata-aghjaccina.

    python fetch/parlata_aghjaccina.py [<data>] [--download]

--download fetches the PDF of the association (raw/parlata.txt.gz keeps only its text, pdftotext -layout). An
entry is "<Corsican> (<part of speech>) : <French>"; the part of speech is dropped, and so is a Latin name in
brackets. The French headword is given in dictionary order, with what precedes it after a comma ("Bord, à",
"Ruiner, se", "Abois, être aux"): when the part after the comma is a short run of function words it is put back in
front ("à bord", "se ruiner", "être aux abois"); the Corsican side is turned the same way ("Abbaghju, essa à l'" ->
"essa à l'abbaghju"). A Corsican word with several senses gives one pair per sense. Single words and short phrases:
clean=0, group = initial letter.
"""
import gzip, re, subprocess, sys, tempfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://parlamicorsu.corsica/wp-content/uploads/2022/07/PARLATA-AGHJACCINA-CITTATINA-E-PAISANA.pdf"
MARE = "https://parlamicorsu.corsica/wp-content/uploads/2022/07/PARLATA-MARINARESCA-AGHJACCINA.pdf"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "corso" / "parlata-aghjaccina"
RAW = D / "raw" / "parlata.txt.gz"
RAW_MARE = D / "raw" / "marinaresca.txt.gz"
ENTRY = re.compile(r"(.+?)\s*\(([a-z.]+(?:\s*[a-z.]+)*)\)\s*:\s*(.+)")
LATIN = re.compile(r"\s*\([A-Z][a-z]+ [a-z]+[^)]*\)")


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    for url, raw in ((URL, RAW), (MARE, RAW_MARE)):
        if raw.exists():
            continue
        pdf = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600).read()
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(pdf)
            f.flush()
            txt = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, check=True).stdout
        raw.write_bytes(gzip.compress(txt))


def unturn(s):
    """'Bord, à' -> 'à bord', 'Abois, être aux' -> 'être aux abois'; anything else unchanged."""
    m = re.fullmatch(r"([^,]+),\s*([^,]{1,14})", s)
    if not m or len(m[2].split()) > 3:
        return s
    head, front = m[1].strip(), m[2].strip()
    head = low(head)
    sep = "" if front.endswith(("'", "’")) else " "
    return front + sep + head


def low(s):
    """Headwords are capitalised; the lexicon has no proper nouns, so the first letter is lowered."""
    return s[0].lower() + s[1:] if s[:1].isupper() and not s[1:2].isupper() else s


def rows():
    for line in gzip.open(RAW, "rt", encoding="utf-8"):
        line = LATIN.sub("", line.strip())
        m = ENTRY.fullmatch(line)
        if not m:
            continue
        cos, fr = unturn(m[1].strip()), unturn(m[3].strip().rstrip("."))
        group = cos[:1].upper()
        cos, fr = low(cos), low(fr)
        yield "cos", cos, "fr", fr, "", 0, group
    yield from mare()


def mare():
    """The sea lexicon has four two-column glossaries, each opening with its letter A: Corsican-French,
    French-Corsican, Corsican-Italian, Italian-Corsican. The first and the third are taken (the others mirror them);
    columns are three or more spaces apart, Latin names and notes in brackets are dropped, and Corsican variants
    written "Bunita/Palamìta" give one pair each, with the first variant of the other side."""
    section = 0
    for line in gzip.open(RAW_MARE, "rt", encoding="utf-8"):
        if re.fullmatch(r"\s*A\s*", line):
            section += 1
        if section not in (1, 3):
            continue
        m = re.fullmatch(r"(\S.*?\S)\s{3,}(\S.*?)\s*", line.rstrip("\n"))
        if not m or re.fullmatch(r"\d+", m[2]):
            continue
        cos, ref = (re.sub(r"\s*\([^)]*\)", "", x).strip() for x in (m[1], m[2]))
        ref = ref.split("/")[0].strip()
        if not cos or not ref:
            continue
        for c in cos.split("/"):
            c = c.strip()
            if c:
                yield "cos", low(c), "fr" if section == 1 else "it", low(ref), "", 0, \
                    "mare-" + ("fr" if section == 1 else "it")


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(write(D, rows()))
