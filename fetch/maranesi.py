"""Phrases of the Piccolo vocabolario del dialetto modenese colla voce corrispondente italiana of Ernesto Maranesi
(Modena, 1869, 2nd ed., public domain), from the OCR of the Google scan on the Internet Archive.

    python fetch/maranesi.py [<data>] [--download]

Each paragraph of the OCR is an entry or a phrase; a phrase is written "— Modenese phrase — Italian renderings.
Comment." ("— A piov che Dio la manda — Piove a secchie, strapiove, diluvia il cielo."), and the pair kept is the
Modenese phrase with the first Italian rendering (up to the first comma, semicolon or full stop, after a "Fig.").
Headwords (one word with one word, "Dio — Dio") are left out; the commas of the italic Italian, often read as "y"
or "j" ("IndurrCy eccitare"), are restored, and renderings with misread capitals inside a word, or with a side
not starting with a capital (a dash inside an explanation), are left out. The OCR has errors (spaced letters, "^"
for a comma), so the pairs are not clean; group is the headword above the phrase.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

ID = "piccolovocabola01maragoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "maranesi"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))


def paragraphs(text):
    for p in re.split(r"\n\s*\n", text):
        p = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", p)    # words cut at the end of a line
        yield " ".join(p.replace("^", ",").split())


def pairs(text):
    head = ""
    for p in paragraphs(text):
        m = re.match(r"^([A-ZÀ-Ý][^—]{0,30}?)\s+[—-]\s+\S", p)
        if m:
            head = m[1].replace(" ", "") if re.fullmatch(r"(?:\S ){2,}\S", m[1]) else m[1]    # spaced letters
            continue
        m = re.match(r"^—\s*(.+?)\s+—\s*(.+)$", p)
        if not m or "V." in m[2][:4]:
            continue
        it = re.sub(r"[Cc][yj](?=\s|$)", "e,", re.sub(r"^Fig\.\s*", "", m[2]))    # italic commas read as y, j
        it = re.sub(r"(?<=[a-zà-ù])[yj](?=\s|$)", ",", it)
        dial, it = m[1].strip(" ,.;:"), re.split(r"[,;.]", it)[0].strip(" -»")
        if re.search(r"\w[A-Z]|^[^A-ZÀ-Ý]", it) or not dial[:1].isupper():    # misread capitals, text run in
            continue
        if re.search(r"\b\w \w \w\b|[0-9|{}<>]", dial + " " + it):
            continue
        yield dial, it, head


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    rows = [("eml", d, "it", it, "", 0, h) for d, it, h in pairs(text)]
    write(D, rows)
