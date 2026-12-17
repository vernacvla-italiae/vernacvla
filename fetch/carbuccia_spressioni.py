"""Corsican idioms with their English and French equivalents from A. Carbuccia, Sottu u sguardu di l'altri.
Spressioni idiomatiche (ADECEC, Cervioni, 1987), a digital PDF on the site of the ADECEC: each idiom is a triple
"C : Hè dirittu cum'è un pinu." / "I : He's as straight as an arrow." / "F : Il est droit comme un I." (the first
one spelled out as CORSU, INGLESE, FRANCESE). Each triple gives a cos-fr and a cos-en pair; the equivalents are
idioms of the other language more than translations, so clean=0; group = section and number of the idiom.
The text of the PDF (pdftotext) is kept gzipped in raw/.

    python fetch/carbuccia_spressioni.py <data> [--download]
"""
import gzip, re, subprocess, sys, tempfile, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.adecec.net/parutions/pdf/sottu-u-sguardu-di-l%27altri.pdf"
OUT = data_dir() / "corso" / "carbuccia-spressioni"
RAW = OUT / "raw" / "sottu-u-sguardu-di-l-altri.txt.gz"
TAG = {"C": "cos", "CORSU": "cos", "I": "en", "INGLESE": "en", "F": "fr", "FRANCESE": "fr"}


def download():
    with tempfile.TemporaryDirectory() as d:
        pdf = pathlib.Path(d) / "a.pdf"
        pdf.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read())
        text = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, check=True).stdout
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(text))


def rows():
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8").replace("’", "'")
    section, n, cur, last = "", 0, {}, None

    def flush():
        if "cos" in cur:
            for piv in ("fr", "en"):
                if cur.get(piv):
                    yield "cos", cur["cos"], piv, cur[piv], "", 0, f"{section}/{n}"

    for line in text.split("\n"):
        line = " ".join(line.split())
        if not line or line.startswith(("file:", "Document sans titre")):
            last = None
            continue
        m = re.match(r"(C|I|F|CORSU|INGLESE|FRANCESE)\s*:\s*(.*)", line)
        if m:
            lang = TAG[m[1]]
            if lang == "cos":
                yield from flush()
                cur, n = {}, n + 1
            cur[lang], last = m[2], lang
        elif re.fullmatch(r"[A-ZÀ-Ý' ]{4,}", line):
            yield from flush()
            cur, section, n, last = {}, line.title(), 0, None
        elif last and len(line) < 80:          # a rendering broken over two lines
            cur[last] += " " + line
    yield from flush()


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    print(write(OUT, ((l, a.strip(), p, b.strip(), s, c, g) for l, a, p, b, s, c, g in rows())))
