"""Phrases of Il dialetto corso nella parlata balanina of Tommaso Alfonsi (Livorno, Giusti, 1932; Alfonsi died in
1947, so the book is in the public domain), a Corsican (Balagna) to Italian dictionary with the French in brackets,
from the OCR of the scan on the Internet Archive.

    python fetch/alfonsi.py [<data>] [--download]

Most entries gloss a single word ("Arracumandà — a. raccomandare (recommander)"); the pairs kept are the Corsican
phrases inside the entries, written "Corsican phrase, Italian (French)" or "Corsican phrase: Italian."
("Stà in cuccuricù, stare in alto (être perché)", "Minà u pane: rimenar la pasta."). A candidate is kept only when
the Corsican side contains the headword (its first letters), starts with a capital, holds no Italian-only word
(il, gli, della, ...) and no comment ("si dice", "detto", "usato"), and the Italian side starts lowercase; pairs
with OCR capitals inside the Corsican ("CatiUa", "Abbèdeci I esci"), an Italian side that is a Corsican variant of
the headword or that stops on an article are dropped; when
the Corsican side is "phrase, Italian" the part after the comma is taken as the Italian. The single-word glosses,
the grammar in front and the list of French loans at the end are left out. The OCR has errors (accents, "U" for
the article "u", which is restored); the misread words left in the pairs were corrected by hand against the
OCR context and the headword (FIX below: "A mi campii" -> "A mi campu", "cader nelle inani" -> "cader nelle
mani"), and the pairs that could not be restored or whose Italian covers half of the phrase are dropped. Group is the
headword, with its misreadings corrected the same way (HEAD).
"""
import gzip, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

ID = "AlfonsiDialettoCorsoNellaParlataBalanina"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "corso" / "alfonsi"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))

# "phrase, Italian (French)" and "phrase: Italian."
P1 = re.compile(r"(?:^|(?<=[.;:—)}!?]\s))([^.;:—(){}!?]{4,90}?)(?:,|:|\.)\s+([^.;:—(){}]{3,90}?)\s*[({]")
P2 = re.compile(r"(?:^|(?<=[.;—)}!?]\s))([^.;:—(){}!?]{4,90}?):\s+([^.;:—(){}]{3,90}?)(?=\s*(?:[.;—]|$))")
ITA = re.compile(r"\s-\s|\b(?:il|gli|della|delle|dello|degli|che ha|dove|quando)\b")
COMMENT = re.compile(r"\b(?:si dice|dicono|detto|vale|usato|significa|in alcuni|anche|per es|cioè|dal|da|freq|"
                     r"modo di dire|voce|francese|italiano|latino)\b", re.I)


# (Corsican, Italian) as read -> corrected pair, or None to drop it
FIX = {
    ("Accatizzà uno fifa", "provocare, suscitare una lite"): None,
    ("Acqua acitòsa", "acqua d'Orezza"): None,
    ("Bicchieri a calgre", "bicchiere a calice"): None,
    ("Imbinazzatu e imbinatuag", "avvinazzato"): None,
    ("Incrattalini e incrasfulessi", "arrostirsi"): None,
    ("Francò a mare, francò u pozza", "traversare il mare"): None,
    ("Andà a raffronto", "andare incontro"): ("Andà a l'affrontu", "andare incontro"),
    ("Arènte au niuru", "rasente il muro"): ("Arènte au muru", "rasente il muro"),
    ("Batte in manu", "cader nelle inani"): ("Batte in manu", "cader nelle mani"),
    ("In d’un bulu", "in un bttimo"): ("In d’un bulu", "in un attimo"),
    ("A mi campii", "me la godo"): ("A mi campu", "me la godo"),
    ("Bcje a cannèlla", "bere a garganella"): ("Beie a cannèlla", "bere a garganella"),
    ("Dà capti", "dar retta"): ("Dà capu", "dar retta"),
    ("Tene a capti", "tenere informato"): ("Tene a capu", "tenere informato"),
    ("Guardò in catarrócchiu", "guardare di sbieco"): ("Guardà in catarrócchiu", "guardare di sbieco"),
    ("A ciuttata di u soie", "il tramonto del sole"): ("A ciuttata di u sole", "il tramonto del sole"),
    ("Impiuvicalu di pruni", "irto di pruni"): ("Impiuvicatu di pruni", "irto di pruni"),
    ("Acqua impazzata", "acqua stagnante"): ("Acqua impuzzata", "acqua stagnante"),
    ("Un cè pinseru", "non c'ò pericolo"): ("Un c'è pinseru", "non c'è pericolo"),
    ("Alegru cume un picchia", "allegro come un galletto"): ("Alegru cume un picchiu", "allegro come un galletto"),
    ("Francò o pozza", "traversare il mare"): ("Francà u pozzu", "traversare il mare"),
    ("Purtà un anno a uno", "esser più anziano di un anno, esser nato un anno prima"):
        ("Purtà un annu a unu", "esser più anziano di un anno, esser nato un anno prima"),
    ("Avè u capu incippatii", "avere il capo inceppato"): ("Avè u capu incippatu", "avere il capo inceppato"),
    ("In ran", "in fila"): ("In rangu", "in fila"),
    ("Tagliò a razzicone", "tagliare alla radice"): ("Taglià a razzicone", "tagliare alla radice"),
    ("Dossi rumenu", "darsi attorno, sbrogliarsi"): ("Dassi rumenu", "darsi attorno, sbrogliarsi"),
    ("Povaru scannata o in canna", "povero in canna"): ("Povaru scannatu o in canna", "povero in canna"),
    ("Esse scema d’una cosa", "andarne matto"): ("Esse scemu d’una cosa", "andarne matto"),
    ("L’ag'gfhiu spulicàtu", "ho vinto tutto il suo"): ("L’agghiu spulicàtu", "ho vinto tutto il suo"),
    ("Stantà u pone", "guadagnarsi il pane a furia di lavoro"):
        ("Stantà u pane", "guadagnarsi il pane a furia di lavoro"),
    ("Rompe u stecca", "romperla con uno"): ("Rompe u steccu", "romperla con uno"),
    ("Mette anu a l’altimi strepiti", "menere uno alle ultime strette"):
        ("Mette unu a l’ultimi strèpiti", "mettere uno alle ultime strette"),
    ("A tempo", "in tempo"): ("A tempu", "in tempo"),
    ("Esse dì tìg'iu", "mostrarsi energico"): ("Esse di tigiu", "mostrarsi energico"),
    ("Dì pezzi di tono", "dirne di colte e di crude, insolentire"):
        ("Dì pezzi di tonu", "dirne di colte e di crude, insolentire"),
    ("Ette in traccia di", "essere in via di, esser dietro a"):
        ("Esse in traccia di", "essere in via di, esser dietro a"),
}
# headwords as read -> corrected
HEAD = {"AcitÒSU": "Acitòsu", "Affrónto": "Affróntu", "Bótti!": "Bóttu", "Bultulòne • vultulòne": "Bulu",
        "Calg^": "Càlice", "Capti": "Capu", "Catarrt^chiu (a)": "Catarròcchiu (a)",
        "Facitòg-hia (altrove facitura) f": "Facitòghia", "Fattòg-hia": "Fattòghia", "Francò": "Francà",
        "Occhi U": "Occhiu", "Picchili": "Picchiu", "PÒZZU": "Pòzzu", "Rangm": "Rangu",
        "Razz icòne": "Razzicòne", "Scannati!": "Scannatu", "Scéma": "Scému", "Sciarli": "Sciaru",
        "Spulig'à": "Spulicà", "Strèpiti!": "Strèpitu", "Tèmpi!": "Tèmpu", "Tónti": "Tónu"}


def fixed(rows):
    for c, i, h in rows:
        r = FIX.get((c, i), (c, i))
        if r:
            yield r[0], r[1], HEAD.get(h, h)


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if c.isalpha() and ord(c) < 128)


def bad(c, i, head):
    """OCR damage and non-translations: a capital inside a word or starting a later word ("CatiUa", "Abbèdeci I
    esci", "Fà Tanchètta" with l' read as T or V), an Italian side that repeats a Corsican form of the entry
    ("Pane curcullinu, scruccullinu") or stops on an article ("non si sente un")."""
    ws = [w.strip(",!?") for w in c.split()]
    if any(re.search(r"\w[A-ZÀ-Ý]", w) or (k and re.fullmatch(r"[A-ZÀ-Ý]|[TV]\w+", w)) for k, w in enumerate(ws)):
        return True
    forms = {plain(w) for w in re.split(r"[\s•■(),]+", head) if len(plain(w)) >= 4}
    if forms & {plain(w) for w in re.split(r"[\s,']+", i)}:
        return True
    return bool(re.search(r"\b(?:un|il|lo|la|gli|le)$", i))


def entries(text):
    """The dictionary entries, from "A — articolo" to the list of French loans, each joined over its lines."""
    start = re.search(r"^A\s+—\s+articolo", text, re.M).start()
    text = text[start:].split("UNA  FILZA  DI  FRANCESISMI")[0]
    text = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", text)          # words cut at the end of a line
    cur = None
    for p in re.split(r"\n\s*\n", text):
        p = " ".join(p.split())
        if re.match(r"^\W{0,2}[A-ZÀ-Ý][^\s—]{0,25}(?:\s+\S+){0,4}?\s+—", p):
            if cur:
                yield cur
            cur = p
        elif cur and not re.fullmatch(r"\W*\d*\W*|[A-Z]{1,3}", p):    # page numbers and running heads
            cur += " " + p
    if cur:
        yield cur


def pairs(text):
    for e in entries(text):
        head, _, body = e.partition(" — ")
        head = head.strip(" .*■•")
        stem = plain(re.split(r"[\s(]", head)[0])[:4]
        if len(stem) < 3:
            continue
        has = lambda x: stem in plain(x) or any(plain(w).startswith(stem[:3]) for w in x.split())
        body = re.sub(r"^(?:[a-z]{1,4}\.\s*)+", "", body)            # part of speech
        for P in (P1, P2):
            for m in P.finditer(body):
                c, i = m[1].strip(" ,*•■|"), m[2].strip(" ,*•■|")
                if not has(c) or len(c.split()) < 2:
                    continue
                if not i[:1].islower() or not (c[:1].isupper() or c[:1] in "’'"):
                    continue
                if ITA.search(c) or COMMENT.search(c) or COMMENT.search(i) or "*" in c + i:
                    continue
                c = re.sub(r"(?<=\S )U(?= )", "u", c)                  # the article u read as U
                if ", " in c:                                         # "phrase, Italian (French)"
                    a, b = c.split(", ", 1)
                    if b[:1].islower() and not has(b) and has(a):
                        c, i = a, b
                if re.search(r"[^\w\s’'!?,]|\d", c + i) or re.match(r"(?:specie|per )", i) or re.search(r"dett[oiae]\b", c):
                    continue
                if bad(c, i, head):
                    continue
                yield c, i, head


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    write(D, (("cos", c, "it", i, "", 0, h) for c, i, h in fixed(pairs(text))))
