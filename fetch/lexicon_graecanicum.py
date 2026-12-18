"""Phrases of G. Rohlfs, Lexicon Graecanicum Italiae inferioris. Etymologisches Wörterbuch der unteritalienischen
Gräzität (2nd ed., Tübingen, Niemeyer, 1964), from the OCR of the scan on the Internet Archive.

    python fetch/lexicon_graecanicum.py <data> [--download]

The entries are in German, but the examples are quoted with Rohlfs' Italian rendering, each after the siglum
of its area: "bov. (b) su èèno ta maddia 'ti strappo i capelli'", "otr. stàsu kalì 'a rivederci'". A pair is
taken when the text between the siglum (and the optional bracket of villages) and the opening quote has at
least two words; the sigla give the variety: bov. (Greek of Bova) and otr. (Griko of the Salento) grk;
kal., kat., cos., regg. cal; lecc., brind. sal; tar. apu. Left out: lists of variants (a comma in the
dialect side), German words on either side ("auch", "die letzten Früchte..."), sides with digits or OCR
debris (&, %, *, a capital, an umlaut or two accents inside a word, a word opening with two consonants
that are no onset), Italian sides with a word not found in the Italian of the other sources in data/ or
cut at an apostrophe, and pairs already in data/ from the other
works of Rohlfs. The OCR of δ, θ, χ inside Rohlfs' transcription is often wrong: clean=0, group = siglum.
--download fetches the OCR (gzipped) into raw/.
"""
import gzip, re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import data_dir, write
from _periodvocab import italian_lexicon

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://archive.org/download/graecanicum/graecanicum_djvu.txt"
LANG = {"bov": "grk", "otr": "grk", "kal": "cal", "kat": "cal", "cos": "cal", "regg": "cal",
        "lecc": "sal", "brind": "sal", "tar": "apu"}
PAIR = re.compile(r"\b(bov|otr|kal|kat|cos|regg|lecc|brind|tar)\.\s*(?:pian\.\s*)?(?:\([a-z, ]{1,14}\)\s*)?"
                  r"([^'‘’;:.()\[\]\d=]{3,90}?)\s+['‘]([^'’]{3,100})['’](?![^\W\d_])")
GERMAN = re.compile(r"\b(auch|und|der|die|das|den|dem|des|ein|eine|einen|ist|im|zu|zum|mit|von|vgl|siehe|bedeutet|"
                    r"heißt|heisst|wird|nicht|man|sagt|bei|für|oder|wie|als|nach|aus|Bedeutung|id)\b")
BAD = re.compile(r"[&%$#@*<>/\\|«»•®©0-9]|[a-zà-ÿ][A-Z]|ii|[áéíóúàèìòù][^\s]*[áéíóúàèìòù]")
# the OCR of Rohlfs' δ, θ, χ: a capital ("Rrizune", "Kronò"), umlauts, é, or a cluster no word starts with
ONSETS = set("pr pl tr kr kl gr gl dr br bl fr fl vr vl st sp sk sm ts tz dz ps ks nd mb ng nt mp nc nz ch ci "
             "gh gj kj cj sc sf sv ft fs".split())


def ocr_d(d):
    """True when the dialect side shows the OCR of Rohlfs' δ, θ, χ: a capital ("Rrizune"), an umlaut or é, or a
    word opening with two consonants that neither form an onset nor are a double ("kdnni", "dfiaro")."""
    if re.search(r"[A-ZÀ-Þäöüëéï]", d):
        return True
    for w in re.findall(r"[^\W\d_]+", d.lower()):
        c = w[:2]
        if len(c) == 2 and not re.match(r"[aeiouàèìòùáíóú]", c) and not re.match(r".[aeiouàèìòùáíóú]", c) \
                and c[0] != c[1] and c not in ONSETS:
            return True
    return False


ELIDED = re.compile(r"quest|quell|anch|dell|dall|nell|sull|all|coll|[lcdsmtvn]|gl|com|dov|cos|tutt|sant|bell|"
                    r"grand|ch|nessun|qualcun|senz|mezz|cent|tant|quant|ciascun|null|po")
ITWORD = re.compile(r"[^\W\d_]+")


def key(s):
    return re.sub(r"[^a-zà-ÿ]", "", s.lower())


def pairs(text):
    t = re.sub(r"-\s*\n\s*", "", text)          # words hyphenated at the end of a line
    t = re.sub(r"\s*\n\s*", " ", t)
    for sig, d, it in PAIR.findall(t):
        d, it = d.strip(" ,-"), it.strip()
        it = re.sub(r"\b(?:[^\W\d_] ){2,}[^\W\d_]\b", lambda m: m.group(0).replace(" ", ""), it)  # spaced type
        it = re.split(r"\s*[;*]\s*", it)[0].strip(" ,")
        if len(d.split()) < 2 or "," in d or GERMAN.search(d) or GERMAN.search(it) or BAD.search(d) or BAD.search(it):
            continue
        if re.search(r"\b(bov|otr|kal|kat|cos|regg|lecc|brind|tar)\b", it) or ocr_d(d):
            continue
        ws = [w.lower() for w in ITWORD.findall(it)]
        if ws and ELIDED.fullmatch(ws[-1]):  # the Italian cut at an apostrophe ("vino di quest'anno")
            continue
        if not ws or sum(LEX[w] >= 3 for w in ws) < len(ws):   # every word of the Italian side is Italian
            continue
        yield LANG[sig], d, it, sig + "."


if __name__ == "__main__":
    data = data_dir()
    out = data / "griko" / "lexicon-graecanicum"
    raw = out / "raw" / "graecanicum_djvu.txt.gz"
    if "--download" in sys.argv and not raw.exists():
        raw.parent.mkdir(parents=True, exist_ok=True)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read()))
    known = set()  # dialect sides already taken from Rohlfs' other works
    for d in ("salentino/rohlfs-vds", "calabrese/rohlfs-calabrie", "griko/rohlfs-sprichwoerter"):
        f = data / d / "pairs.tsv"
        if f.exists():
            known |= {key(line.split("\t")[1]) for line in f.read_text(encoding="utf-8").splitlines()[1:]}
    LEX = italian_lexicon(data, exclude=[out])
    rows = [(lang, d, "it", it, "", 0, g) for lang, d, it, g in pairs(gzip.decompress(raw.read_bytes()).decode("utf-8"))
            if key(d) not in known]
    write(out, rows)
