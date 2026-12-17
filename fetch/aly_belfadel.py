"""Examples of the Grammatica piemontese of Arturo Aly-Belfàdel (Noale, 1933), from the OCR of the copy of the
Università di Padova (PHAIDRA) on the Internet Archive.

    python fetch/aly_belfadel.py <data> [--download]

The grammar, its appendices of a hundred popular comparisons ("Alégher cumè ..."), a hundred witticisms and
"piemontesismi" give each Piedmontese example followed by its Italian in parentheses: "a rabél parèj die cusè (terra,
terra come le zucche)". Only examples after a list number ("4. -"),
an "Es." or a colon are taken: the Piedmontese runs from there to the "(", the Italian is the content of the
parentheses. Kept only if both sides have 2 to 20 words, the Italian is not a note ("letterale", "vedi", a language
name), the Piedmontese has no Italian word of the grammar's prose, no list of single words, no "/" or stray capitals
left by the OCR, and only if the Italian shares a word root with the Piedmontese (comments of the witticisms and
grammar notes do not) and does not repeat it; an explanation after "cioè" or ";" is cut. The OCR writes ii for ü,
an h after a vowel for n (bih = bin, 'h = 'n), rri for m (curri = cum) and u or o for v (Traoajé, Auar), fixed in fix();
other misreadings remain: clean=0, group = page.
"""
import difflib, gzip, re, sys, pathlib, unicodedata, urllib.request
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


V = "aeiouàèéìòóù"


def fix(s):
    """Systematic misreadings of the OCR: ii for ü, an h after a vowel for n (bih = bin, Luhghin = Lunghin, 'h = 'n), m read as rri
    (curri = cum), v read as u or o between vowels or before a vowel at the start of a word (Traoajé = Travajé,
    Auar = Avar, ua = va)."""
    s = s.replace("ii", "ü").replace("iì", "ü")
    s = re.sub(r"(?<=[aeiouàèéìòóùü])h(?=\b|[bcdfgklmnpqrstvz])", "n", s)
    s = re.sub(r"([’'])\s*h\b", r"\1n", s)
    s = re.sub(r"\bcurri\b", "cum", s)
    s = re.sub(rf"(?<=[{V}{V.upper()}])[uo](?=[{V}])", "v", s)
    return re.sub(rf"\b([uoUO])(?=[{V}])", lambda m: "v" if m[1].islower() else "V", s)


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if c.isalpha() and ord(c) < 128)


def related(pms, it):
    """The Italian translates the Piedmontese: some word of 3 letters or more of the Italian shares its first
    letters or most letters with a word of the Piedmontese (Pjèn cum n'ou, pieno come un uovo); a comment ("Doro
    dormìa, ...", "su cui son molti orefici") shares none. An Italian that repeats the Piedmontese (a sa è strasà,
    sa e strasà) is not a translation either."""
    pw = [plain(w) for w in WORD.findall(pms) if len(plain(w)) >= 2]
    iw = [plain(w) for w in WORD.findall(it) if len(plain(w)) >= 3]
    if len(iw) >= 2 and sum(w in pw for w in iw) >= 2 / 3 * len(iw):
        return False
    pw = ["come" if w in ("cum", "cume") else w for w in pw]
    return any(p[:min(3, len(p), len(q))] == q[:min(3, len(p), len(q))] or
               len(p) >= 3 and difflib.SequenceMatcher(None, p, q).ratio() >= 0.6 for p in pw for q in iw)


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
        it = re.split(r",?\s+(?:cioè|il che)\b|\s*;", it)[0].strip(" ,")       # explanation after the rendering
        pms = fix(pms)
        if len(WORD.findall(it)) < 2 or re.search(r"[.,]\s*[.,]|\b(?:invece di|ecc)\b", it) or not related(pms, it):
            continue
        rows.append(("pms", pms, "it", it, "", 0, f"p{n}"))
write(OUT, rows)
