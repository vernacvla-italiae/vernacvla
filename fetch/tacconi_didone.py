"""Glosses of the notes of La Didone abbandonata in dialetto romanesco, con antefatto e note (Filippo Tacconi, Roma,
Puccinelli, 1851, public domain), a Romanesco parody of Metastasio, from the OCR of the Google scan on the Internet
Archive -> comuni/tacconi-didone (lang cit).

    python fetch/tacconi_didone.py [<data>] [--download]

The two lists of notes at the end of the book ("Note dell'antefatto", "Note della Didone") give each Romanesco
phrase of the text with its Italian meaning after a dash ("27 Casca propio er cacio in su li maccaroni - Cammina
l'affare proprio per il suo verso", "30 Pijaleve er sgarbello e spiferate - Siedi e favella"). A note is the lines
from its number to the next number; the pair is the text before the first dash and the gloss after it up to the next
dash. Notes that explain rather than translate (a place, a theatre, "Esclamazione romanesca", "Termine di ...") and
glosses that are a single word for a phrase of four words or more are left out. Note 28, which quotes Metastasio's
couplet and its parody, is taken as two pairs. The OCR misreads some letters: the misread words were corrected by hand
(OCR), and the notes still garbled or whose gloss does not translate the phrase are left out (DROP). The pairs are not
clean; group is the list and the number of the note.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

ID = "bub_gb_Qfe6_LTqzx4C"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "tacconi-didone"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))

NUM = re.compile(r"^\W{0,2}(\d{1,3}|HO|Ì7|S)\s*[°*s#]?\s+(?=\S)")
SKIP = re.compile(r"^(?:Una? (?:festa|esclamazione|termine|condanna|pisto)|Esclamazione|Termine|Sono termini|Luogo|"
                  r"Antico|Nome|S'intende|E il Tevere|Banco|Come per dire|Facilità|Si esprime|Cn termine)", re.I)
# words misread by the OCR, corrected by hand (on both sides)
OCR = {"compilo": "compito", "O terminato": "Ho terminato", "funlana": "funtana", "galliue": "galline",
       "spenlia": "spenta", "Moschicra": "Moschiera", "uun": "nun", "slrommolo": "strommolo",
       "insincnta": "insinenta", "chi c più": "chi è più", "m'inqnieto": "m'inquieto", "Dcreto": "Dereto",
       "soverchialo": "soverchiato", "Sbrilluccicanle": "Sbrilluccicante", "carselta": "carsetta",
       "pinnicbino": "pinnichino", "nn panzanera": "un panzanera", "rimpicciarao": "rimpicciamo",
       "stancalo": "stancato", "Inlrappolalla": "Intrappolalla", "Collaudarsene": "Coll'andarsene",
       "Moscbiera": "Moschiera", "sciorlo": "sciorto", "Moscheggiale": "Moscheggiate", "bruito": "brutto",
       "gabbolotlo": "gabbolotto", "doppio faro": "doppio fare", "puree": "purce", "ribarlala": "ribartata",
       "Tala mio": "Tata mio", "stalo": "stato", "Dall'inside": "Dall'insidie", "grngnetto": "grugnetto",
       "Li foglio": "Il foglio", "Beggcrsi": "Reggersi", "Scanncme": "Scanneme", "Uucciditni": "Uccidimi",
       "l'ara serena": "l'aria serena", "che ai nel": "che hai nel", "DI fretta": "Di fretta",
       "guainclla": "guainella", "Se le fornata": "Se l'è fumata", "E partilo": "È partito", "Scmo": "Semo",
       "D'uccidcrmi": "D'uccidermi", "pajonc": "pajone", "ingannalo": "ingannato",
       "rebbrividire": "rabbrividire"}
# notes still garbled, or whose gloss explains or does not translate the phrase
DROP = {"A' chi a Picciò", "Oh da fa cr battuto", "Starno mejo de la palatana", "Ch'er pajaccio nummai m' abrucerebbe",
        "Ciurcinata e scontenta", "Un cinico", "Abbonnato", "E guidareilo", "Varila faccia! Acquavita che birbone",
        "De miodinc", "Fo mosca e bur umbella", "Io spago"}


def notes(text):
    lines = [" ".join(l.split()) for l in text.splitlines() if l.strip()]
    start = next(i for i, l in enumerate(lines) if re.match(r"NO[IT]E DELL'ANTEFATTO", l))
    lst, num, cur = "antefatto", None, ""
    for l in lines[start + 1:]:
        if l.startswith("IMPRIMATUR"):
            break
        if l.startswith("NOTE DELLA DIDONE"):
            if cur:
                yield lst, num, cur
            lst, num, cur = "didone", None, ""
            continue
        if re.match(r"^(?:Digit|\d{2,3}$|ito$|[\W\w]{0,3}$)", l):     # page footers and numbers
            continue
        m = NUM.match(l)
        if m:
            if cur:
                yield lst, num, cur
            num, cur = m[1], l[m.end():]
        else:
            cur += " " + l
    if cur:
        yield lst, num, cur


def clean(s):
    s = s.replace("’", "'").replace("«", "-").replace("•", "-")
    s = re.sub(r"^\(|\)$", "", s.strip(" .,;"))
    s = re.sub(r"(?<=\s)11(?=\s)|^11(?=\s)", "Il", s)               # "11 padre" for "Il padre"
    s = re.sub(r"^lo(?=\s)", "Io", s)
    s = re.sub(r"^Como(?=\s)", "Uomo", s)                           # the OCR reads "Uomo" as "Como"
    s = re.sub(r"^[CJ]n(?=\s)", "Un", s)
    return " ".join(s.split()).strip(" .,;")


def add(rows, lst, num, d, it):
    if not d or not it or SKIP.match(it) or re.search(r"\d|[^\w\s'!?,]", d + it) or d in DROP:
        return
    for a, b in OCR.items():
        d, it = (re.sub(r"(?<!\w)" + re.escape(a) + r"(?!\w)", b, x) for x in (d, it))
    if len(d.split()) >= 4 and len(it.split()) == 1:
        return
    num = {"HO": "110", "Ì7": "17", "S": "8"}.get(num, num)
    rows.append(("cit", d[0].upper() + d[1:], "it", it[0].upper() + it[1:], "", 0, f"{lst} {num}"))


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    rows = []
    for lst, num, note in notes(text):
        note = re.sub(r"(\w)- (\w)", r"\1\2", note)                 # words cut at the end of a line
        if lst == "antefatto" and num == "28":
            m = re.match(r"(.*?catena)\W+(E der .*?appena)\W+.*?(Spenta .*?catena)\W+(Or del .*?appena)", note)
            if m:
                rows += [("cit", clean(m[1]), "it", clean(m[3]), "", 0, f"{lst} 28"),
                         ("cit", clean(m[2]), "it", clean(m[4]), "", 0, f"{lst} 28")]
            continue
        parts = re.split(r"\s+[-•«]\s+|\s+-(?=[A-ZÀ-Ý])|(?<=\w)\s*-\s+(?=[A-ZÀ-Ý])|(?<=[a-z])\.\s+(?=[A-Z])", note)
        if len(parts) < 2:
            continue
        pairs = [(parts[0], parts[2]), (parts[1], parts[3])] if len(parts) == 4 else [(parts[0], parts[1])]
        for d, it in pairs:                          # note 34 glosses two phrases: "a - b - gloss of a - gloss of b"
            add(rows, lst, num, clean(d), clean(it))
    write(D, rows)
