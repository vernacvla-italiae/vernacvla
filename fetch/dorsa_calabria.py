"""Vincenzo Dorsa, La tradizione greco-latina nei dialetti della Calabria citeriore (Cosenza, 1876): the
headwords of its two etymological glossaries (words of Greek and of Latin origin of the province of Cosenza)
with Dorsa's Italian gloss ("Pisare, pestare", "Praja, piaggia", "Sapiu, savio"), from the OCR of the
Google scan on the Internet Archive.

    python fetch/dorsa_calabria.py <data> [--download]

An entry is a paragraph that opens with the Calabrian headword and a comma; the gloss is what follows, up to
the first colon, semicolon or full stop, after an optional place ("Meta, nel Castrovillarese, bica"). Only
short glosses (at most 5 words) are kept, without commas (a comma there means a list of variants, as in
"Mucare, mucatu, muffare, muffato") and without the cue words of an explanation ("dicesi", "voce", "specie",
...). The OCR often reads the comma after the italic headword as "y", "j", "^" or "*" ("AbragatUy rauco"), which
is taken as the comma; as in
fetch/scerbo_calabro.py the OCR is checked against the other sources: a pair is kept only when the headword
ends in a vowel and every letter 3-gram of it occurs in the Calabrian side of the other sources of
data/calabrese, and every word of the gloss occurs in the Italian side of some source of data/.
Single words, many of them rare; clean=0, group = "dorsa".
"""
import glob, gzip, json, os, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "latradizionegre00dorsgoog"
OUT = data_dir() / "calabrese" / "dorsa-calabria"
RAW = OUT / "raw" / "dorsa_djvu.txt.gz"
WORD = re.compile(r"[^\W\d_]+")
HEAD = re.compile(r"^([A-Z][a-zàèéìòùA-Z']{2,20}?)(?:[\^*]?\s*,|(?<=[a-zàèéìòùU])[yj^*]\s)\s*(.*)$", re.S)
PLACE = re.compile(r"^(?:\([^)]{2,40}\)\s*,?\s*|(?:in|nel|nella|a|ad)\s+[A-Z][^,:;.]{1,30},\s*)")
VOWEL_END = re.compile(r"^[A-Z][a-zàèéìòù']+[aeiouàèéìòù]$")
CUE = re.compile(r"(?i)^(?:per|di|da|a)\b|\b(?:avv|sing|plur|pret|part|ger|gerundio|in|nel|nella|dicesi|dice|detto|voce|specie|sorta|forma|nome|lat|gr|cioè|chiamasi|vale|usato|"
                 r"significa|propriam|anche|ovvero|onde|come|ecc|v)\b|[0-9()=\"«»^*]")


def strip(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def grams(text, n=4):
    out = set()
    for w in WORD.findall(strip(text)):
        w = "^" + w + "$"
        out.update(w[i:i + n] for i in range(len(w) - n + 1))
    return out


def lexicon(data):
    """Letter 3-grams of the Calabrian side of the other sources of data/calabrese, and the Italian words of
    all the sources of data/ (Italian side of the pairs with an it pivot)."""
    cal, ita = set(), set()
    for f in glob.glob(os.path.join(data, "*", "*", "pairs.tsv")):
        if f"{os.sep}dorsa-calabria{os.sep}" in f:
            continue
        own = f"{os.sep}calabrese{os.sep}" in f
        for l in open(f, encoding="utf-8"):
            p = l.rstrip("\n").split("\t")
            if len(p) > 3:
                if own and p[0] == "cal":
                    cal |= grams(p[1], 3)
                if p[2] == "it":
                    ita.update(WORD.findall(p[3].lower()))
    return cal, ita


def paragraphs(text):
    """Paragraphs of the glossaries, hyphenated line ends joined."""
    out, cur = [], []
    for l in text.split("\n"):
        l = " ".join(l.split())
        if not l:
            if cur:
                out.append(" ".join(cur))
            cur = []
            continue
        if cur and cur[-1].endswith("-"):
            cur[-1] = cur[-1][:-1] + l.split(" ", 1)[0]
            l = l.split(" ", 1)[1] if " " in l else ""
            if not l:
                continue
        cur.append(l)
    if cur:
        out.append(" ".join(cur))
    return out


def main():
    if "--download" in sys.argv:
        os.makedirs(RAW.parent, exist_ok=True)
        files = json.load(urllib.request.urlopen(urllib.request.Request(
            f"https://archive.org/metadata/{IA}/files", headers=UA)))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        data = urllib.request.urlopen(urllib.request.Request(
            f"https://archive.org/download/{IA}/{name}", headers=UA)).read()
        with gzip.open(RAW, "wb") as f:
            f.write(data)
    text = gzip.open(RAW, "rt", encoding="utf-8").read()
    # the glossaries follow the phonology, from the first entry of the Greek one ("Abragatu")
    start = text.find("\nAbragat")
    cal, ita = lexicon(str(data_dir()))
    rows = []
    for p in paragraphs(text[start:]):
        m = HEAD.match(p)
        if not m:
            continue
        head, rest = re.sub(r"U$", "u", m[1]), PLACE.sub("", m[2])
        gloss = re.split(r"\s*[:;.]", rest, maxsplit=1)[0].strip(" ,")
        words = WORD.findall(gloss)
        if not words or len(words) > 5 or "," in gloss or CUE.search(gloss) or gloss[:1].isupper():
            continue
        if not VOWEL_END.match(head) or strip(head) == strip(gloss) or not grams(head, 3) <= cal:
            continue
        if any(len(w) < 2 or w.lower() not in ita for w in words):
            continue
        rows.append(("cal", head[0] + head[1:].lower(), "it", gloss, "", 0, "dorsa"))
    write(OUT, rows)


if __name__ == "__main__":
    main()
