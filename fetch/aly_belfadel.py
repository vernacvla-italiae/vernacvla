"""Examples of the Grammatica piemontese of Arturo Aly-Belfàdel (Noale, 1933), from the OCR of the copy of the
Università di Padova (PHAIDRA) on the Internet Archive.

    python fetch/aly_belfadel.py <data> [--download]

The grammar, its appendices of a hundred popular comparisons ("Alégher cumè ..."), a hundred witticisms and
"piemontesismi" give each Piedmontese example followed by its Italian in parentheses: "a rabél parèj die cusè (terra,
terra come le zucche)". Only examples after a list number ("4. -"),
an "Es." or a colon are taken: the Piedmontese runs from there to the "(", the Italian is the content of the
parentheses. Kept only if both sides have 2 to 20 words, the Italian is not a note ("letterale", "vedi", a language
name), the Piedmontese has no Italian word of the grammar's prose, no list of single words, no "/" or stray capitals
left by the OCR. The OCR writes ii for ü and a final h for n (bih = bin), fixed here; it also reads some v as o or u
(Traoajé), left as is: clean=0, group = page.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "Grammatica-piemontese-PHAIDRA_o_91461"
OUT = data_dir() / "piemontese" / "aly-belfadel"
RAW = OUT / "raw" / "aly_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))

text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
WORD = re.compile(r"[^\W\d_]+")
NOTE = re.compile(r"^\s*(?:lett|vedi|v\.|cfr|cioè|idem|sic|forse|anche|o\s|oppure|lat|latino|franc|fr\.|prov|ital|it\.|"
                  r"sp\.|spagn|ted|ingl|rum|sicil|tosc|lomb|genov|ven|piem|dial|antico|ant\.|plur|sing|masch|femm)",
                  re.I)
ITAL = re.compile(r"\b(?:il|lo|la|gli|le|un|una|di|del|della|che|non|è|sono|come|per|con|si|mi|ti|ci|ha|ho|a|in|e)\b")
FUNC_END = re.compile(r"\s(?:di|a|da|in|con|per|il|lo|la|le|i|gli|e|o|del|della|un|una|che|non)$")

ITONLY = re.compile(r"\b(?:queste?|questi|questo|forme?|parola|parole|dice|dicono|della|delle|degli|sono|essere|possono|"
                    r"frequentemente|aggiunge|sempre|proposito|originariamente|molto|anche|perchè|perché|chi|sia|"
                    r"significa|vale|detto|frase|esempio|quando|dialetto|piemontese|italiano|nome|verbo|forma)\b", re.I)
DIAL = re.compile(r"\b(?:borgognone|monferrino|fiorentino|francese|provenzale|lombardo|genovese|toscano|latino|"
                  r"letteralmente|sottointeso|sottinteso|dialetto|vale|significa)\b|=", re.I)


def fix(s):
    """Systematic misreadings of the OCR: ii for ü, a final h for n (bih = bin, nèh = nèn)."""
    s = s.replace("ii", "ü").replace("iì", "ü")
    return re.sub(r"(?<=[aeiouàèéìòóùü])h\b", "n", s)


pages = re.split(r"\n\s*-\s*\d+\s*-\s*\n", text)
rows = []
for n, page in enumerate(pages):
    # footnotes: lines from the first "(1) " at the start of a line to the end of the page
    body = re.split(r"\n\s*\(1\)\s", page)[0]
    body = re.sub(r"(\w)[¬-]\s*\n\s*(\w)", r"\1\2", body)
    body = " ".join(body.split())
    for m in re.finditer(r"\(([^()]{3,160})\)", body):
        it = m[1].strip(" ,.;:")
        left = body[:m.start()]
        lead = re.search(r"(?:(?:^|\s)\d+\s*\.\s*-|\bEs\s*\.|:)\s*([^():;.!?]*)$", left)
        if not lead:
            continue                                   # only examples after a list number, "Es." or a colon
        pms = lead[1].strip(" ,.-:;'\"|")
        nw_p, nw_i = len(WORD.findall(pms)), len(WORD.findall(it))
        if not (2 <= nw_p <= 20 and 2 <= nw_i <= 20) or pms.lower() == it.lower():
            continue
        if NOTE.match(it) or re.search(r"\d|[|■*{}\[\]<>]|\.\s*\.", it + " " + pms):
            continue
        if re.search(r"[A-ZÀ-Ü]{3,}", pms + it) or FUNC_END.search(it):
            continue
        if ITAL.search(pms.lower()) and not re.search(r"[ëòéè]|'[lnd]\b|\b(?:cum|cumè|c'a|ant|ëd|ël|na|sun|i)\b", pms):
            continue                                   # Italian prose of the grammar, not a Piedmontese example
        if "/" in pms or re.search(r"\w[A-ZÀ-Ü]", pms) or ITONLY.search(pms) or DIAL.search(it) or pms.count(",") >= 2 or re.search(r"\s-\s|=|\bm\. e f|\bf\.|\bm\.$", pms + " " + it):
            continue
        rows.append(("pms", fix(pms), "it", it, "", 0, f"p{n}"))
write(OUT, rows)
