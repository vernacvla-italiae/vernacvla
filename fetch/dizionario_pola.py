"""Entries of Barbara Bursić Giudici and Giovanni Orbanich, Dizionario del dialetto di Pola (Rovigno, Centro di
ricerche storiche, Collana degli Atti 31, 2009), the Istro-Venetian of Pola (Pula), from the OCR of the scan on
the Internet Archive (identifier RovignoAtti-31-2009). Not in the public domain: research use only.

    python fetch/dizionario_pola.py <data> [--download]

--download fetches the OCR text (_djvu.txt, one request) into raw/, gzipped. An entry is "headword part-of-speech
Italian equivalent(s). Phrase (Italian translation); phrase (translation). A. variant." ("abàter v. tr. Abbattere,
demolire. No se dèvi abàter (non si deve abbattere)"). Two kinds of pair are kept: (i) the headword with its first
Italian equivalent, (ii) every dialect phrase followed by a translation in parentheses, the phrase being the text
since the previous full stop or semicolon; translations that are notes ("esp. ...", "termine dal ted. ...",
"escl. ...", "fig. ...") are dropped, and cross-references ("abasàr V. basàr") give no pair. The book writes the
voiced s with a letter that the OCR reads as "/" or "J" ("cà/a", "BiJògna", "/e" for "xe") or "f" ("cufina"): a
"/" or "J" inside a word is restored as "s" and the verb form "/e" as "xe", the "f" cannot be told apart from a
real f and stays. The mark "d.p." (popular saying) before a translation is removed. Page headers and the
introduction are skipped. The OCR also reads "xe" as "fe" (restored) and the letters "o" and "l" as "0" and "1"
(restored on both sides), and leaves running heads and stray characters in a few phrases ("1-313", "[", "|"):
those phrases are dropped, as are the phrases of 4 or more words whose translation has less than a third of their
words (it glosses one word of the phrase). clean=0, group = headword.
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "RovignoAtti-31-2009"
D = data_dir() / "veneto" / "dizionario-pola"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))

POS = (r"(?:s\.\s?[mf]\.(?:\s?pl\.)?|s\.\s?f\.\s?o\s?m\.|f\.\s?o\s?m\.|v\.\s?(?:tr|intr|rifl|impers)\.|v\.|agg\.|avv\.|"
       r"inter\.|escl\.|prep\.|cong\.|pron\.|loc\.(?:\s?avv\.)?|num\.|art\.)")
ENTRY = re.compile(rf"^([A-Za-zÀ-ÿ/'’!?]+(?: [a-zà-ÿ/'’]+)?)\s+(?:{POS}|V\.\s)")
GLOSS = re.compile(rf"^[A-Za-zÀ-ÿ/'’!?]+(?: [a-zà-ÿ/'’]+)?\s+{POS}\s*(?:(?:st|bot|zool|mar|fig|scherz|spreg|ant)\.\s*)*"
                   r"([A-Z][^.;:(]*)")
NOTE = re.compile(r"(esp|termine|escl|fig|lett|dal |detto|anche|var|vedi|V\.|cfr|riferito|usat|ted|lat|cro|sl|st\.)",
                  re.I)


def fix(s):
    s = re.sub(r"(?<![\w/])[/J]e\b", "xe", s)
    s = re.sub(r"(?<=[a-zà-ÿ])J(?=[a-zà-ÿ])", "s", s)
    s = re.sub(r"(?<=[A-Za-zÀ-ÿ])/(?=[a-zà-ÿ])|(?<![\w])/(?=[a-zà-ÿ]{2})", "s", s)
    s = re.sub(r"(?<![\w'’])fe\b(?!['’])", "xe", s)       # "xe" read as "fe" ("l'amòr fe òrbo")
    s = re.sub(r"(?<=[a-zà-ÿ])- (?=[a-zà-ÿ])", "", s)  # a line break left inside a word ("pre- sènsa")
    return " ".join(s.split()).rstrip("'’")


def zero(s):
    s = re.sub(r"(?<!\w)0(?!\w)|(?<=[a-zà-ÿ])0\b", "o", s)  # the letter "o" read as "0" ("cativo 0 bon", "n0")
    return re.sub(r"(?<=[‘'’])1\b|\b1(?=[’'])", "l", s)  # and "l" as "1" ("no 'l", "l'Orsa")


JUNK = re.compile(r"[\[\]{}|\\=+]|\d-\d{3}")                # running heads and OCR garbage


text = gzip.open(RAW, "rt", encoding="utf-8").read()
start = text.index("\nabandòn V.")
end = text.index("Monumento di Valter Mocenni")
lines = [l for l in text[start:end].split("\n")
         if not re.search(r"BURSIC GIUDICI|^\s*\d+\s*$|^\s*[a-z]\s*$", l)]
body = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", "\n".join(lines))
entries = []
for para in re.split(r"\n\s*\n", body):
    p = " ".join(para.split())
    if not p:
        continue
    if ENTRY.match(p) or not entries:
        entries.append(p)
    else:
        entries[-1] += " " + p
rows = []
for e in entries:
    head = ENTRY.match(e)
    if not head or re.match(r"^\S+(?: \S+)?\s+V\.\s", e):
        continue
    word = fix(head.group(1)).strip("!?'’")
    m = GLOSS.match(e)
    if m:
        gloss = re.split(r",| - | — ", m.group(1))[0].strip()
        if 1 <= len(gloss.split()) <= 4 and re.fullmatch(r"[A-Za-zÀ-ÿ' ]+", gloss) \
                and gloss.lower() not in ("esp", "termine", "escl", "fig", "var", "detto", "lett", "cfr"):
            rows.append(("vec", word, "it", gloss[0].lower() + gloss[1:], "", 0, word))
        rest = e[m.end():]
    else:
        rest = e[head.end():]
    for q in re.finditer(r"([^;.()]+?)\s*\(([^()]+)\)", rest):
        vec = fix(q.group(1)).strip(" ,-—'’")
        ita = re.sub(r"^d\.\s?p\.,?\s*", "", " ".join(q.group(2).split())).strip(" ,")
        if NOTE.match(ita) or len(vec.split()) < 2 or not vec[:1].isalpha():
            continue
        if re.match(r"(A|V)\.?\s", vec) or "/" in vec:
            continue
        vec, ita = zero(vec), zero(ita)
        if JUNK.search(vec + ita) or len(vec.split()) >= 4 and 3 * len(ita.split()) < len(vec.split()):
            continue                                  # OCR junk, or a gloss of one word of a longer phrase
        rows.append(("vec", vec, "it", ita, "", 0, word))
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")
