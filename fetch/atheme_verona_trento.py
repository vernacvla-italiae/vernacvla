"""AThEME Verona-Trento Corpus (Eurac Research CLARIN Centre, hdl 20.500.12124/53, CC BY-NC-SA 4.0): the
written transcriptions of the answers to the morpho-syntactic questionnaire, each with its Italian stimulus.

    python fetch/atheme_verona_trento.py <data> [--download]

Only the file Metadata/syntax_transcriptions.ods of Metadata.zip is used (the audio is not downloaded).
Varieties kept: Cimbrian of Lusérn (cim), Mòcheno (mhn), Fassan of Soraga (lld_fassan), Fodom (lld_misc),
Venetan of Verona and Trentino of Brentonico and Salorno (vec); Tyrolean and Timau have no code here.
Transcriptions with the fieldworker's marks (doubts "?", gaps "_", pauses "(--)", notes in brackets,
starred forms, unfinished "...", parentheses) are dropped; of "a / b" alternatives the first is kept.
"""
import io, os, re, sys, time, urllib.request, zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "atheme-verona-trento")
R = os.path.join(D, "raw")
URL = ("https://clarin.eurac.edu/repository/xmlui/bitstream/handle/20.500.12124/53/"
       "Metadata.zip?sequence=8&isAllowed=y")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
LANG = {"Cimbrian": "cim", "Mocheno": "mhn", "Fassan": "lld_fassan", "Fodom": "lld_misc", "Venetan": "vec",
        "Trentino (Brentonico)": "vec", "Trentino (Salorno)": "vec"}
BAD = re.compile(r"\?(?!\s*(\\|$))|_|\[|\]|\{|\*|#|\.\.\.|…|=|\(|\)")

T = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
P = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}p"


def download():
    os.makedirs(R, exist_ok=True)
    time.sleep(1)
    data = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read()
    open(os.path.join(R, "Metadata.zip"), "wb").write(data)


def rows(ods):
    """Rows of the first sheet of an .ods, as lists of cell strings."""
    root = ET.fromstring(zipfile.ZipFile(ods).read("content.xml"))
    for r in next(root.iter(T + "table")).iter(T + "table-row"):
        row = []
        for c in r:
            n = min(int(c.get(T + "number-columns-repeated", "1")), 20)
            row += ["\n".join("".join(p.itertext()) for p in c.iter(P))] * n
        yield row + [""] * 8


def dialect(s):
    s = s.replace("\\", " ").strip()
    s = re.split(r"\s/\s?", s)[0]              # "a / b": first version
    if BAD.search(s):
        return ""
    s = re.sub(r"(\w[\w’'-]*)/[\w’'-]+", r"\1", s)  # "hat/iz": first word
    return "" if "/" in s else s.strip(" ,")


def italian(s):
    s = re.sub(r"^\((\w+)\)\s*", r"\1 ", s.strip())    # "(Che) sia povero" -> "Che sia povero"
    s = re.sub(r"\s*\([^)]*\)", "", s)                 # glosses and paraphrases
    return re.sub(r"\s+([.,!?])", r"\1", s).strip()


def main():
    if "--download" in sys.argv:
        download()
    z = zipfile.ZipFile(os.path.join(R, "Metadata.zip"))
    ods = io.BytesIO(z.read("Metadata/syntax_transcriptions.ods"))
    out = []
    for i, r in enumerate(rows(ods)):
        if i == 0:
            continue
        ident, tr, stim, _, _, _, variety = r[:7]
        lang = LANG.get(variety.strip())
        text, ref = dialect(tr), italian(stim)
        if lang and text and ref:
            out.append((lang, text, "it", ref, "", 0, "atheme:" + ident.split("_")[0]))
    write(D, out)


if __name__ == "__main__":
    main()
