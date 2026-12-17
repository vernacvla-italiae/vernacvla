"""R. and J. Colonna d'Istria, Pruverbii di Corsica (Ajaccio, CRDP de Corse, 1996): Corsican proverbs ordered by
French keyword, each followed by its French translation -> corso/colonna-pruverbii.

    python fetch/colonna_pruverbii.py [<data>] [--download]

The PDF was on the Educorsica site of the CRDP (Canopé de Corse), which has moved to Notion; --download takes it from
the Wayback Machine (raw/pruverbii.pdf.gz). The text is read with pdftohtml -xml, which keeps the font of each line:
the proverb is set in Berkeley bold, its translation in Sabon italic, the keyword in Univers Black and the
cross-references "(voir : ...)" in Times. A run of Berkeley lines followed by a run of Sabon lines is one pair;
a proverb listed under more than one keyword is kept once. group = keyword; clean=0 (one proverb a side, the
authors' translation, mostly literal: "Ùn dà salamu à chì hà digià sete." / "Ne donne pas de saucisson à qui a déjà
soif.").
"""
import gzip, html, re, subprocess, sys, tempfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = ("http://web.archive.org/web/20250530093237id_/https://www.educorsica.fr/phocadownload/pdf/ammaniti/"
       "2_pruverbii%E2%80%93di-corsica.pdf")
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "corso" / "colonna-pruverbii"
RAW = D / "raw" / "pruverbii.pdf.gz"


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    if not RAW.exists():
        RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA),
                                                             timeout=600).read()))


def lines():
    """(kind, text) of every line of the book: cos, fr, key or other."""
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(gzip.decompress(RAW.read_bytes()))
        f.flush()
        xml = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", f.name], capture_output=True,
                             check=True).stdout.decode("utf-8", "replace")
    fonts = {m[1]: m[2] for m in re.finditer(r'<fontspec id="(\d+)" size="\d+" family="([^"]+)"', xml)}
    for m in re.finditer(r'<text top="\d+" left="\d+" width="\d+" height="\d+" font="(\d+)">(.*?)</text>', xml):
        fam = fonts.get(m[1], "")
        t = " ".join(html.unescape(re.sub(r"<[^>]+>", "", m[2])).split())
        kind = "cos" if "Berkeley" in fam else "fr" if "Sabon" in fam else "key" if "Univers" in fam else "other"
        yield kind, t


def join(parts):
    s = " ".join(parts)
    return re.sub(r"(\w)- (\w)", r"\1\2", s).replace(" ...", "...").strip()


def rows():
    key, cos, fr = "", [], []

    def flush():
        if cos and fr:
            yield "cos", join(cos), "fr", join(fr), "", 0, key.title()

    for kind, t in lines():
        if kind == "cos":
            if fr:
                yield from flush()
                cos, fr = [], []
            cos.append(t)
        elif kind == "fr":
            if cos:
                fr.append(t)
        elif kind == "key":
            if re.fullmatch(r"[A-ZÀ-Ý'’ ,-]+", t):
                yield from flush()
                cos, fr, key = [], [], t
        # cross-references and page heads are skipped without closing the pair
    yield from flush()


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(write(D, rows()))
