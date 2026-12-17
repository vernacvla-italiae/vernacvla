"""Phrases of the Vocabolario romagnolo-italiano of Libero Ercolani (Ravenna, Monte di Ravenna, 1960-63; Romagnol of
the countryside of Ravenna), from the OCR of the Toronto scan on the Internet Archive.

    python fetch/ercolani.py [<data>] [--download]

An entry opens with the headword and its part of speech ("Sòra, avv. o pr. Sopra.") and gives its phrases after a
bar, one to a line, each Romagnol phrase followed by its Italian rendering after a comma or a full stop ("| Avnì'
sòra a l'acva, Venire a galla.", "| Tu' un lavòr a sòma. Prendere un lavoro a cottimo."); the OCR reads the bar as
"I", "j", "i", "{", "!" or "[". The Italian goes up to the first full stop, semicolon, colon or bracket, or to a
comma followed by a capital (a second synonym); labels such as "(F.)" are dropped, and "dia", the usual misreading
of "dla", is corrected. Ercolani marks the voiced and voiceless s and z with diacritics that the OCR reads as "§",
"?" and "^": they are written as plain s and z. Headwords, explanations ("Modo volgare per dire ...", "Vedi ..."),
Romagnol sides that look Italian (no word unknown to the Italian side of the other sources of data/, or a word in
-o) and pairs with misread words (a Romagnol word of 3 letters or more read only once in the book, or more than one
Italian word read fewer than 3 times in the book and in the Italian side of the other sources, none in a rendering
of 1 to 3 words) are left out. A second rendering run on without punctuation ("Tramonto Ponente") and the fragments
of the next entry are cut off the Italian, and pairs whose Italian holds Romagnol forms (unknown accented words: the
other half of a proverb) are left out. The OCR has errors, so the pairs are not clean; group is the headword.
"""
import collections, gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon

ID = "vocabolarioromag00ercouoft"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "ercolani-romagnolo"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))

WORD = re.compile(r"[^\W\d_]+")
POS = r"(?:sm|sf|s|agg|avv|tr|intr|int|rfl|pr|prep|cong|inter|interj|pron|art|num|loc|part|m|f)\.?"
HEAD = re.compile(r"^([A-ZÀ-Ý][^\s,.]{0,24}(?:\s[^\s,.]{1,12})?)\s*[,.]\s*" + POS + r"(?:[\s,.]|$)")
MARK = re.compile(r"^[I|j{!i\[l1]\s+(?=['’A-ZÀ-Ý])")
STOP = re.compile(r"^(?:P[Il1]\.|F\.|Prt\.|\(|[A-Z]{3,5}$|\d+$)")
NOT_IT = re.compile(r"(?:V|Vedi|Vale|Modo|Si dice|Dicesi|Detto|Lo stesso|Cioè|Sorta|Specie|Per dire|Alla lettera|"
                    r"Più|Anche|Usato|Termine|Voce|Così|Lat|It|Prov)\b")
ACC = re.compile(r"[àèéìòóùÀÈÉÌÒÓÙ]")
FUNC = set("di da a in con su per tra fra o od e ed il lo la i gli le l un uno una del dello della dei degli delle "
           "al allo alla ai agli alle dal dalla dai nel nella nei sul sulla come che non san santo santa".split())


def tidy(a, b, lexicon):
    """The first rendering of the Italian side b, or None: b is cut where a capital opens a second rendering after a
    word that is not an article or a preposition (unless the Romagnol side a has proper nouns, capitals inside), and
    trailing fragments of the next entry (short or accented words unknown to the Italian lexicon) are dropped."""
    if not re.search(r"[\s'’][A-ZÀ-Ý]", a):
        m = re.search(r"\b([^\W\d_]+)\s+['’]?\s*[A-ZÀ-Ý]", b)
        while m and m[1].lower() in FUNC:
            m = re.compile(r"\b([^\W\d_]+)\s+['’]?\s*[A-ZÀ-Ý]").search(b, m.end() - 1)
        if m:
            b = b[:m.start(1) + len(m[1])]
    ws, cut = b.split(), False

    def junk(t):
        ws = WORD.findall(t)
        return all(lexicon[w.lower()] < 3 and (len(w) <= 4 or ACC.search(w[:-1])) for w in ws)
    while len(ws) > 1 and junk(ws[-1]):
        ws.pop()
        cut = True
    if cut and "".join(WORD.findall(ws[-1])).lower() in FUNC - {"che", "non", "un", "uno", "una", "su"}:
        return None
    wb = WORD.findall(" ".join(ws))
    if any(ACC.search(w[:-1]) and lexicon[w.lower()] < 3 for w in wb):
        return None                                   # a Romagnol form: the half of a proverb or the next entry
    if len(wb) >= 2 and not any(lexicon[w.lower()] >= 3 for w in wb if len(w) >= 3):
        return None
    return " ".join(ws).strip(" ,'")


def fix(s):
    """Plain s and z for the letters with diacritics; words cut at the end of a line joined."""
    s = re.sub(r"(\w)-\s+(\w)", r"\1\2", s)
    s = s.replace("§", "s").replace("|", " ")
    s = re.sub(r"(?<=\w)[?^](?=\w|\b)", "z", s)
    s = re.sub(r"(?<=\s)[?^](?=\w)", "z", s)
    s = s.replace("’", "'")
    return " ".join(s.split())


def segments(text):
    """(headword, phrase segment): the lines after a bar, up to the next bar, headword or inflection line."""
    head, cur = None, None
    for l in text.splitlines()[650:]:
        l = " ".join(l.split())
        if not l:
            continue
        m = HEAD.match(l)
        if m or STOP.match(l):
            if cur:
                yield head, cur
            cur = None
            if m:
                head = fix(m[1])
            continue
        if MARK.match(l):
            if cur:
                yield head, cur
            cur = MARK.sub("", l)
        elif cur is not None:
            cur += "\n" + l
    if cur:
        yield head, cur


def split(seg):
    """(Romagnol, Italian) of a segment, or None."""
    seg = fix(seg)
    for part in re.split(r"\s\[\s|\s[|]\s", seg):
        m = re.match(r"^(.+?)[,.]\s+(?:\((?:F|Fig|Prov|Scherz|Iron)\.?\)\s*)?(?=[A-ZÀ-Ý«])(.+)$", part)
        if not m:
            continue
        a, b = m[1], m[2]
        a = re.sub(r"\s*\((?:Vedi|V\.)[^)]*\)", "", a).strip(" ,;:")
        b = re.split(r"[.;:(\[]|,\s+(?=[A-ZÀ-Ý])|\s[Ijil1!{]\s(?=['A-ZÀ-Ý])", b)[0].strip(" ,«»")
        yield re.sub(r"\bdia\b", "dla", a), b


def pairs(text, lexicon):
    freq = collections.Counter(w.lower() for w in WORD.findall(fix(text)))
    for head, seg in segments(text):
        for a, b in split(seg):
            if NOT_IT.match(b) or not a[:1].isupper() and a[:1] not in "'" or re.search(r"\bsignifica\b", a):
                continue
            b = tidy(a, b, lexicon)
            if not b:
                continue
            wa, wb = WORD.findall(a), WORD.findall(b)
            if not (2 <= len(wa) <= 20 and 1 <= len(wb) <= 20) or len(wb) == 1 and len(b) < 4:
                continue
            if re.search(r"[^\w\s'!?,]|\d|\w[A-Z]", a + " " + b):
                continue
            if any(len(w) >= 4 and w[-1] == "o" for w in (x.lower() for x in wa)):
                continue
            if all(lexicon[w.lower()] >= 3 for w in wa) and not any(ACC.search(w[:-1]) for w in wa):
                continue
            if any(freq[w.lower()] < 2 for w in wa if len(w) >= 3):
                continue
            ws = [w.lower() for w in wb if len(w) >= 3]
            if sum(freq[w] < 3 and lexicon[w] < 3 for w in ws) > (1 if len(ws) >= 4 else 0):
                continue
            yield a, b, head or ""


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    write(D, (("eml", a, "it", b, "", 0, h) for a, b, h in pairs(text, italian_lexicon(DATA, [D]))))
