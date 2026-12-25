"""Headwords of Giovanni Galvani, Saggio di un glossario modenese, ossia dizionario etimologico storico ed
illustrativo (Modena, 1868; Galvani died in 1873, public domain), from the OCR of the scan on the Internet Archive
-> emiliano/galvani-modenese (lang eml).

    python fetch/galvani_modenese.py [<data>] [--download]

Each article of the glossary opens with the Modenese headword in capitals and its Italian rendering, then the
etymological discussion ("JARFUTLÈR. Borbottare.", "ZERFÒJ. Trifoglio.", "CAVZÈL. Capezzale."); the pair kept is
the headword, in lower case, with the first Italian rendering (up to the first comma or full stop). Headwords cut
by the margin of the scan (opening with an apostrophe or a doubled consonant, "TTACHÈR"), renderings that explain
instead of translating ("Una coppia di...") and renderings with a word unknown to the Italian side of the other
sources (a misreading, as "Yento") are left out. clean=0, group = galvani.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon

ID = "saggiodiunglossa00galv"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "galvani-modenese"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))

WORD = re.compile(r"[^\W\d_]+")
CAP = "A-ZÀ-ÝÈÉÒÓÌÙ"
HEAD = re.compile(rf"^\s*([{CAP}'][{CAP}']+(?:\s+[{CAP}']+)*)\.\s+([{CAP}][a-zà-ù].*)$")
EXPLAIN = re.compile(r"^(?:Una|Uno|Un|Il|Lo|La|Le|Gli|I|Quel|Quella|Colui|Chi|Specie|Sorta|Voce|Detto|Dicesi|"
                     r"Si dice|Nome|Termine|Modo|Così|Per|V|Vedi)\b")
TWO = set("a e o è i il lo la le di da in su un ai al ad ed ne ci si".split())


def pairs(text, lex):
    for l in text.splitlines():
        m = HEAD.match(" ".join(l.split()))
        if not m:
            continue
        head, it = m[1], re.split(r"[,.;:(]|\s+[oe]\s+(?=[A-ZÀ-Ý])", m[2])[0].strip()   # "Mandorleto o Ghianda"
        if head.startswith("'") or re.match(rf"^([^AEIOUÀ-ÝÈÉÒÓÌÙ'])\1", head) or len(head) < 3:
            continue
        if EXPLAIN.match(it) or not 1 <= len(WORD.findall(it)) <= 5:
            continue
        iw = [w.lower() for w in WORD.findall(it)]
        if any(len(w) <= 2 and w not in TWO for w in iw) or any(lex[w] < 3 for w in iw if len(w) >= 3):
            continue
        if re.search(r"[^\w\s']|\d", head + " " + it):
            continue
        yield head.lower(), it[:1].lower() + it[1:]


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    lex = italian_lexicon(DATA, exclude=[D])
    rows = [("eml", h, "it", it, "", 0, "galvani") for h, it in pairs(text, lex)]
    D.mkdir(parents=True, exist_ok=True)
    write(D, rows)
