"""Phrases of the Piccolo dizionario del dialetto moderno della città di Verona of G. L. Patuzzi and G. and A.
Bolognini (Verona, Franchini, 1900), from the OCR of two scans of the book on the Internet Archive.

    python fetch/patuzzi_veronese.py <data> [--download]

An entry is "Headword, part of speech. Italian. Veronese phrase, Italian phrase. Veronese phrase, Italian phrase."
("Àio, s. m. Aglio. Tresa d'aio, Resta d'agli. Spigo d'a., Spicchio d'aglio."), where the headword inside a phrase
is abbreviated to its initial ("d'a." for "d'aio"); the abbreviation is written out with the headword. A phrase is
the text up to a full stop followed by a capital; its Veronese side is the part before the first comma (two words or
more) and its Italian side the first later part that opens with a capital, so that a lowercase explanation between
them ("Saór d'aio, specie di salsa, Agliata") is skipped. Remarks in brackets are dropped; phrases with "come in
it." (same as in Italian), cross references, grammar labels or examples are left out. The OCR has errors, so a pair
is kept only when both scans give it in the same letters and each Italian word of 3 letters or more is read in the
Italian side of the other sources of data/ (one unknown word allowed in a side of 4 words or more). The pairs are
marked as not clean; group is the headword. A hand pass (HAND) drops or corrects the pairs still cut or misread.
"""
import collections, gzip, json, os, re, sys, time, unicodedata, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402
from _periodvocab import italian_lexicon  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
D = os.path.join(DATA, "veneto", "patuzzi-veronese")
IDS = ["DizionarioVerona", "piccolodizionar00bologoog"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


if "--download" in sys.argv:
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    for i in IDS:
        out = os.path.join(D, "raw", i + "_djvu.txt.gz")
        if os.path.exists(out):
            continue
        files = json.loads(get(f"https://archive.org/metadata/{i}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        with open(out, "wb") as f:
            f.write(gzip.compress(get(f"https://archive.org/download/{i}/{name}")))

WORD = re.compile(r"[^\W\d_]+")
L = r"A-Za-zÀ-ÿ'"
POS = (r"(?:[s8]\s*[.,]\s*(?:m|f|in|com)\b\s*[.,]?|[vV]\s*[.,]\s*(?:tr|intr|rifl|n)\b\s*[.,]?|agg\s*[.,]|a[vw]{1,2}\s*[.,]|"
       r"inter\s*[.,]|rifl\s*[.,]|dim\s*[.,]|accr\s*[.,]|pegg\s*[.,]|pron\s*[.,]|prep\s*[.,]|cong\s*[.,]|"
       r"part\s*[.,]|m\s*\.\s*avv\s*[.,]|loc\s*[.,])")
HEAD = re.compile(rf"^([A-Za-zÀ-ÿ][{L}]+(?:\s+e\s+[{L}]+)?)\s*(?:\([^)]*\)\s*)?,\s*{POS}")
BAD = re.compile(r"\b(?:come in it|it\.|V\.|Es\b|es\.|cfr|dial\.|lat\.|fr\.|ted\.|pl\.|sing\.|nom\.|fig\.|scherz\.|"
                 r"dim\.|accr\.|agg\.|avv\.|camp\.|ant\.|cioè|anche|detto|dicesi|si dice|vale|usato)", re.I)
ENDIT = re.compile(r"\s(?:il|lo|la|le|gli|i|di|da|in|a|e|o|ad|per|con|su|un|una|del|della|che|non)$", re.I)


def base(ch):
    return unicodedata.normalize("NFD", ch)[0].lower()


def read(i):
    text = gzip.open(os.path.join(D, "raw", i + "_djvu.txt.gz"), "rt", encoding="utf-8", errors="replace").read()
    text = text.replace("’", "'").replace("‘", "'").replace("´", "'").replace("{", "(").replace("}", ")")
    return re.sub(r"(\w)\s*[-¬]\s*\n\s*(\w)", r"\1\2", text)


def entries(text):
    cur = None
    for l in text.splitlines():
        l = " ".join(l.split())
        if not l or re.fullmatch(r"\W*\d*\W*|[A-ZÀ-Ý]{1,3}|\W*[A-Za-z]{1,3}\W*", l):
            continue                                  # page numbers, running heads ("AL", "CE")
        if HEAD.match(l):
            if cur:
                yield cur
            cur = l
        elif cur is not None:
            cur += " " + l
    if cur:
        yield cur


def pairs(text):
    for e in entries(text):
        m = HEAD.match(e)
        head = m.group(1).split()[0]
        hw = head.lower()
        body = e[m.end():]
        body = re.sub(r"\([^()]*\)", " ", body)
        if "(" in body or ")" in body:
            body = re.sub(r"[()]", " ", body)

        def expand(mm):
            if base(mm.group(1)) != base(hw[0]):
                return mm.group(0)
            w = hw if mm.group(1).islower() else hw[0].upper() + hw[1:]
            return w + mm.group(2)
        body = re.sub(r"(?<![\w'])([A-Za-zÀ-ÿ])\s*[.,](\s*,|\s*\.|\s+(?=[a-zà-ÿ'])|(?=\s*$))", expand, body)
        gloss = re.split(r"[.!?]\s*(?=[A-ZÀ-Ý])", body + " ", maxsplit=1)
        if len(gloss) < 2:
            continue
        body = gloss[1]                               # the Italian gloss of the headword is not a phrase
        for chunk in re.split(r"[.;:!?]\s*(?=[A-ZÀ-Ý])", body + " "):
            chunk = " ".join(chunk.split()).strip(" .;:")
            if BAD.search(chunk) or "..." in chunk:
                continue
            parts = [p.strip() for p in chunk.split(",")]
            if len(parts) < 2:
                continue
            ven = parts[0]
            ita = next((p for p in parts[1:] if p[:1].isupper()), None)
            if not ita or not ven[:1].isupper():
                continue
            if any(p[:1].isupper() for p in parts[1:parts.index(ita)]):
                continue
            if len(ita.split()) == 1 and len(ven.split()) >= 2 and parts.index(ita) < len(parts) - 1:
                continue                              # one word cut from a longer rendering ("Arar drito, Arare, Rigare diritto")
            yield head, ven, ita


def key(v, x):
    return re.sub(r"[^a-zà-ÿ ]", "", v.lower()), re.sub(r"[^a-zà-ÿ ]", "", x.lower())


def good(ven, ita, lex):
    nv, ni = len(WORD.findall(ven)), len(WORD.findall(ita))
    if not (2 <= nv <= 14 and 1 <= ni <= 16) or (ni == 1 and len(ita) < 4):
        return False
    both = ven + " " + ita
    if any(re.search(r"[^\w\s'!?]|\d|_|[a-zà-ý][A-ZÀ-Ý]|\s[A-ZÀ-Ý]", side) for side in (ven, ita)):
        return False
    if re.search(r"(?<![\w'])(?![aeioeàèéìòóùAEIO])[^\W\d_](?![\w'])", both):
        return False                                   # stray single letters
    if ENDIT.search(ita) or re.search(r"\s(?:de|del|da|a|e|o|el|la|i|le|in|co|par)$", ven, re.I):
        return False
    if re.match(r"(?:El|Tn|Ij|Te)\s", ita) or re.search(r"'[^\W\d_]?$|'\s", ven):
        return False
    if any(len(w) <= 3 and lex[w.lower()] < 50 for w in WORD.findall(ita)):
        return False                                   # short OCR pieces ("str")
    ws = [w.lower() for w in WORD.findall(ita) if len(w) >= 2]
    unk = sum(lex[w] < 3 for w in ws)
    return unk <= (1 if len(ws) >= 4 else 0)


def venetian_lexicon():
    """Word counts of the Venetian side of the other vec sources of data/."""
    import glob
    c = collections.Counter()
    for f in glob.glob(os.path.join(DATA, "*", "*", "pairs.tsv")):
        if os.path.abspath(os.path.dirname(f)) == os.path.abspath(D):
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            for line in h:
                p = line.split("\t")
                if len(p) >= 4 and p[0] == "vec":
                    c.update(w.lower() for w in WORD.findall(p[1]))
    return c


def italian_side(ven, lex, vlex, nit, nven):
    """True when no word of ven is relatively more frequent in the Venetian sides of data/ than in the Italian ones,
    i.e. ven is an Italian synonym given after the first rendering ("Ingombro di stomaco, Indigestione"), or when a
    short word of ven (3 letters or fewer) is in no Venetian side (an OCR piece, "Ij", "dr")."""
    ws = [w.lower() for w in WORD.findall(ven)]
    if any(len(w) <= 3 and not vlex[w] for w in ws):
        return True
    return not any(vlex[w] / nven > 2 * lex[w] / nit for w in ws)


VENFN = {"de", "el", "ghe", "par", "no", "te", "mi", "ti", "lu", "à", "l", "i", "se", "me"}


def plain_italian(ven, lex):
    """True when every word of ven is common in the Italian sides of data/ (20 times or more) and none is a Venetian
    function word: the phrase reads as Italian ("Essere da raccattare col cucchiaio", "Far prendere")."""
    ws = [w.lower() for w in WORD.findall(ven)]
    return all(lex[w] >= 20 and w not in VENFN for w in ws)


# Hand pass over the kept pairs (the Veronese side as produced -> None to drop it, or (Veronese, Italian, headword)
# with None for what stays): Italian sides cut from a longer rendering, Veronese sides cut before the headword, OCR
# misreadings checked on both scans, and the headword when the entry line was not recognised and the phrase went to
# the previous entry.
HAND = {
    "La prima aqua de agosto rinfresca 'l bosco": None,      # Italian cut ("La prim' acqua d' agosto, pover'uomo...")
    "Larghe la baia a qualchedùn": None,                     # OCR on both sides ("Fare il baione a quale")
    "Baie della tómbola": None,                              # Italian "della" in the Veronese side
    "Star a la batuda": None,                                # "Essere abili, costanti in qualche affare", cut
    "La ramina": None,                                       # "La ramina, La minestra, La scaldina la fuma"
    "Una dona che se méte": ("Una dona che porta le braghe", None, "braga"),
    "Da paiàr": ("Can da paiàr", "Cane da pagliaio", "can"),
    "Sugo dei busoloti": ("Zugo dei busoloti", None, "busolòto"),
    "A sii ciari de luna": ("A sti ciari de luna", None, "ciaro"),
    "Un fraco de legnade": (None, "Un fiacco di legnate", "legnada"),
    "La m'à sor": ("La m'à sorì", None, "sorìr"),
    "Tèrsela de bòn in man": ("Tòrsela de bòn in man", None, None),
    "Avergliene de nòve": ("Avérghene de nòve", None, "nòvo"),
    "Alsar la vose": (None, None, "alsàr"), "Alsar la gresta": (None, None, "alsàr"),
    "Andar de mal": (None, None, "andàr"), "Giusto apunto": (None, None, "apunto"),
    "Tòco d'aseno": (None, None, "aseno"), "Ava mata": (None, None, "ava"), "Pan bastón": (None, None, "bastón"),
    "Bel belo": (None, None, "bèlo"), "Magnarghe i bigoli su la testa a uno": (None, None, "bìgolo"),
    "Ciaparghe dentro a una cosa": (None, None, "ciapàr"), "A ci ciapa": (None, None, "ciapàr"),
    "Ciaparse déntro": (None, None, "ciapàr"), "Gratarghe a uno la pansa come a le gigale": (None, None, "cigala"),
    "Brasa coèrta": (None, None, "coèrsàr"), "Savér far i conti": (None, None, "conto"),
    "Una péna che dà": (None, None, "dar"), "Lu 'l giga": (None, None, "ghe"), "Se i te domanda": (None, None, "ghe"),
    "Èsar ingropà": (None, None, "ingropàr"), "No la me intra": (None, None, "intràr"),
    "Petàrghe una còsa": (None, None, "petàr"), "Da qua un pòco": (None, None, "qua"),
    "Te rangio mi!": (None, None, "rangiàr"), "De scapón": (None, None, "scapón"), "Te si bèlo": (None, None, "slusàr"),
    "Roba che taca": (None, None, "tacàr"), "Tirarse par i cavéi": (None, None, "tiràr"),
    "Avérghele tute": (None, None, "tuto"), "Se ocór": (None, None, "ocórar"), "Da de là": (None, None, "là"),
}

TRUNC = {"fare", "guardare", "essere", "avere", "dare", "andare", "stare", "mettere", "tenere", "prendere", "il", "un"}


def main():
    lex = italian_lexicon(DATA, exclude=[D])
    vlex = venetian_lexicon()
    nit, nven = sum(lex.values()), sum(vlex.values())
    texts = [read(i) for i in IDS]
    votes, first = collections.Counter(), {}
    for n, t in enumerate(texts):
        seen = set()
        for h, v, x in pairs(t):
            k = key(v, x)
            if k in seen:
                continue
            seen.add(k)
            votes[k] += 1
            first.setdefault(k, (h, v, x))
    rows = []
    for k, (h, v, x) in first.items():
        if (votes[k] < 2 or not good(v, x, lex) or x.lower() in TRUNC or italian_side(v, lex, vlex, nit, nven)
                or plain_italian(v, lex)):
            continue
        v, x = v[0].upper() + v[1:], x[0].upper() + x[1:]
        if v in HAND:
            if HAND[v] is None:
                continue
            v, x, h = (new or old for new, old in zip(HAND[v], (v, x, h)))
        rows.append(("vec", v, "it", x, "", 0, f"patuzzi-1900 {h.lower()}"))
    write(D, rows)


if __name__ == "__main__":
    main()
