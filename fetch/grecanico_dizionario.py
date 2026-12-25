"""Words of the Greek of Calabria from the "Dizionario Grecocalabro" web app (Γκρεκάνικο, a public site whose
data are served by grecanico-backend.onrender.com/api), with their Italian: the Grecanico-Italian entries
("nistègo", "digiunare") and the Italian-Grecanico ones ("anima", "spichì, zzichì"), the latter imported from
a spreadsheet ("Fonte: Foglio1, riga ...").

    python fetch/grecanico_dizionario.py <data> [--download]

--download reads /api/lemmas page by page (50 entries a page, one request a second) into raw/lemmas.json.gz;
the pages already read are kept in raw/pages/ until the end, so an interrupted download resumes.
Grecanico-Italian: the headword with the first sense of the gloss (up to ";"), without parentheses, when the
gloss has at most 6 words and is not figurative ("fig."). Italian-Grecanico: the headword without its
parentheses with the first Grecanico form, i.e. the text before the first comma, "/" or "(" once the part of
speech or usage ("pl.", "num.ord.", "v.", "temp.") is taken away; entries with numbered senses ("1. prep. ...") or cross-references ("vedi ...") are left out, and an inverted
headword is put back in order ("coraggio, farsi" -> "farsi coraggio").
The first 9 entries (demonstration rows with invented examples in Modern Greek spelling) are left out.
clean=0; group = gr-it|it-gr.
"""
import gzip, json, os, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://grecanico-backend.onrender.com/api/lemmas?limit=50&page={}"
OUT = data_dir() / "griko" / "grecanico-dizionario"
RAW = OUT / "raw" / "lemmas.json.gz"
POS = re.compile(r"^(?:[a-z]{1,8}\.(?:[a-z]{1,8}\.)?\s*)+")   # "v.", "num.ord.", "pass.", "temp."


def download():
    pages = OUT / "raw" / "pages"
    os.makedirs(pages, exist_ok=True)
    p, n = 1, 1
    while p <= n:
        f = pages / f"{p}.json"
        if not f.exists():
            time.sleep(1.1)
            data = urllib.request.urlopen(urllib.request.Request(API.format(p), headers=UA), timeout=120).read()
            json.loads(data)["data"]
            f.write_bytes(data)
        n = json.loads(f.read_text())["meta"]["pages"]
        p += 1
    lemmas = {}
    for f in pages.glob("*.json"):
        for x in json.loads(f.read_text())["data"]:
            lemmas[x["id"]] = x
    with gzip.open(RAW, "wt", encoding="utf-8") as g:
        json.dump(sorted(lemmas.values(), key=lambda x: x["id"]), g, ensure_ascii=False)
    for f in pages.glob("*.json"):
        f.unlink()
    pages.rmdir()


def unparen(s):
    """Without parentheses and without the number of a homograph ("digiuno1")."""
    return re.sub(r"(?<=[^\W\d])\d+\b", "", re.sub(r"\s+", " ", re.sub(r"\([^()]*\)", " ", s))).strip(" ,;.")


def gr_it(x):
    gloss = (x["translation"] or "").strip()
    if not gloss or gloss.startswith("fig.") or re.match(r"\d", gloss):
        return
    word, gloss = unparen(x["word"]), unparen(gloss.split(";")[0])
    if word and gloss and len(gloss.split()) <= 6 and " " not in word:
        yield "grk", word, "it", gloss, "", 0, "gr-it"


def it_gr(x):
    tr = (x["translation"] or "").strip()
    if not tr or re.match(r"\d", tr):
        return
    tr = re.sub(r"^\(/[^)]*\)\s*", "", tr)                 # "(/part.pass./ di stravònno) stravomèno"
    tr = POS.sub("", re.sub(r"^/[^/]*/\s*", "", tr))
    first = re.split(r",|/|\(", tr)[0].strip(" .;")
    word = unparen(x["word"])
    m = re.match(r"(.+?), ((?:\w+\s?){1,3})$", word)
    if m:   # "coraggio, farsi" -> "farsi coraggio"
        word = f"{m[2].strip()} {m[1]}"
    if first.startswith("vedi ") or "," in word:
        return
    if first and word and len(first.split()) <= 3 and len(word.split()) <= 3 and not re.search(r"\d", first):
        yield "grk", first, "it", word, "", 0, "it-gr"


def main():
    if "--download" in sys.argv:
        download()
    rows = []
    for x in json.load(gzip.open(RAW, "rt", encoding="utf-8")):
        if x["id"] <= 9:
            continue
        rows += list(gr_it(x) if x["direction"] == "GR_IT" else it_gr(x))
    print(write(OUT, rows))


if __name__ == "__main__":
    main()
