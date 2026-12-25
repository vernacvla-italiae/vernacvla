"""Giacomo De Gregorio, La grecità del dialetto calabrese (Zeitschrift für romanische Philologie 50, 1930):
the headwords of its "Lessico", Calabrian words of Greek origin with De Gregorio's Italian gloss ("Adàfinu
s. m. Alloro", "Afìti s. f. Serpente", "Acciumari v. intr. Dormicchiare"), from the OCR of the scan on the
Internet Archive.

    python fetch/degregorio_grecita.py <data> [--download]

An entry is a paragraph that opens with the headword (and an optional "o" variant), the part of speech
(s. m., s. f., v. intr., v. tr., agg., avv.) and the gloss; the gloss is its first item, up to the first
comma, semicolon or full stop. Glosses that are explanations instead of a translation ("È il russare...",
"Il Marz. addita...", "Voce fanciullesca...") or longer than 4 words are left out, and so are headwords with
OCR letters that Calabrian does not have. As in fetch/dorsa_calabria.py, every word of the gloss must occur
in the Italian side of some source of data/. The Greek of Bova quoted in the entries is not taken (it rarely
has a gloss of its own). Single words, clean=0, group = "degregorio".
"""
import glob, gzip, json, os, re, sys, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "DeGregorioLaGrecitaDelDialettoCalabrese"
OUT = data_dir() / "calabrese" / "degregorio-grecita"
RAW = OUT / "raw" / "degregorio_djvu.txt.gz"
WORD = re.compile(r"[^\W\d_]+")
L = r"[A-Z][a-zàèéìòùáíóú']{2,20}"
HEAD = re.compile(r"^(" + L + r")(?: o (" + L + r"))?\s+(s\.\s?m\.(?:\s?f\.)?|s\.\s?f\.|v\.\s?(?:intr|tr|rifl)\.|agg\.|avv\.)"
                  r"(?:\s?pl\.|\s?pi\.)?\s+(.*)$", re.S)
CUE = re.compile(r"(?i)^(?:è|é|e|il|lo|la|le|i|gli|un|una|uno|si|sono|dicesi|dice|voce|sorta|specie|nome|"
                 r"detto|detta|così|propr|anche|v\.|cfr|marz|da|di|del|della|in|per|che|chi|quel|quello)\b|"
                 r"\b(?:marz|bova|sic|gr|ngr|lat|cfr|ecc|dicesi|voce|v)\b|[0-9()=\"«»„^*]")
BAD_HEAD = re.compile(r"(?i)[kwxy]|q(?!u)|[^aeiouàèéìòùáíóú']{4}")


def lexicon(data):
    """Italian words of all the sources of data/ (Italian side of the pairs with an it pivot)."""
    ita = set()
    for f in glob.glob(os.path.join(data, "*", "*", "pairs.tsv")):
        if f"{os.sep}degregorio-grecita{os.sep}" in f:
            continue
        for l in open(f, encoding="utf-8"):
            p = l.rstrip("\n").split("\t")
            if len(p) > 3 and p[2] == "it":
                ita.update(WORD.findall(p[3].lower()))
    return ita


def paragraphs(text):
    """Paragraphs of the lexicon, hyphenated line ends (also "-" before a space, "¬") joined."""
    out, cur = [], []
    for l in text.split("\n"):
        l = " ".join(l.split())
        if not l:
            if cur:
                out.append(" ".join(cur))
            cur = []
            continue
        if cur and re.search(r"[-¬]$", cur[-1]):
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
            f"https://archive.org/download/{IA}/{urllib.parse.quote(name)}", headers=UA)).read()
        with gzip.open(RAW, "wb") as f:
            f.write(data)
    text = gzip.open(RAW, "rt", encoding="utf-8").read()
    start = text.find("\nLessico")
    ita = lexicon(str(data_dir()))
    rows = []
    for p in paragraphs(text[start:]):
        m = HEAD.match(p)
        if not m:
            continue
        heads = [h for h in (m[1], m[2]) if h]
        gloss = re.split(r"\s*[,;.:]", m[4], maxsplit=1)[0].strip()
        words = WORD.findall(gloss)
        if not words or len(words) > 4 or CUE.search(gloss) or not gloss[:1].isupper():
            continue
        if any(len(w) < 2 or w.lower() not in ita for w in words):
            continue
        gloss = gloss[0].lower() + gloss[1:]
        for h in heads:
            if BAD_HEAD.search(h):
                continue
            rows.append(("cal", h[0] + h[1:].lower(), "it", gloss, "", 0, "degregorio"))
    write(OUT, rows)


if __name__ == "__main__":
    main()
