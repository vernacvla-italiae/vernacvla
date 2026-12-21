"""Entries of Salvatore Argenziano and Gianna De Filippis, A Lenga Turrese, the dictionary of the dialect of Torre del
Greco (Naples) that the authors put on the Internet Archive (letters A-C 2007, D-G 2015, edizioni Vesuvioweb; the
later letters are not there), each headword with its first Italian equivalent ("abbafà", "Ansimare"; "abbuzzatura",
"L'operazione di sbozzatura del corallo" is a definition and is left out) and the locutions glossed inside the
entries ("Acalà i vvele: darsi una calmata"), from the OCR of the PDFs. Same authors and same layout as the
Lessico e Letteratura del Dialetto Napoletano (fetch/argenziano_lessico.py), whose rules are applied here; the
literary quotations (lines opening with "*Author.") have no translation and are left out.

    python fetch/argenziano_turrese.py <data> [--download]

An entry starts on a line "headword: part of speech. Variants. Italian, synonyms. etim. ...": the part of speech
labels are dropped, the text is cut at "etim." and at the first quotation, only the first sense of numbered entries
is read, and the Italian is the first capitalized sentence whose words (3 letters or more, accents ignored) all
occur 3 times or more in the Italian side of the other sources, cut at the first comma; comments ("Vedi",
"Traslato", ...) and definitions of more than 6 words are left out, and so are headwords with digits and headwords of more than one word that read as Italian; the OCR reads the
accent of some final vowels as an apostrophe ("cafóne'"), which is dropped from headwords of 5 letters or more, and
splits some headwords ("figl id"), which are left out. A glossed
locution "Dialect: italian." is kept when its Italian side passes the same test and its dialect side does not, and
every dialect word of 3 letters or more is read twice in the volume or once in the Neapolitan side of the other
sources (the OCR misreads the italics). The book marks unstressed and mute vowels with a glyph that the OCR reads
as a grave accent, often followed by an apostrophe ("cientè'pèllè", "bucchinòttò"): in the headwords an è or ò
before an apostrophe inside a word is plain, a stray apostrophe after a vowel is dropped, and in a word with two
accents the final è/ò/é/ó is plain and only the stress is kept (the first à, ì, ù, é, ó, or else the last è/ò),
so "cientepèlle", "bucchinòtto"; a lone final è/ò of a longer word is plain unless the other Neapolitan sources
write the word with it more often ("chiummo", but "addò", "cafè"); headwords with impossible clusters ("abbzsugnusò") are left out, and a verb
headword whose final accent was lost gets it back from its Italian infinitive ("abbuffa", "Gonfiare": "abbuffà").
clean=0, group = letter.
--download fetches the OCR text of the volumes into raw/ (gzipped, one request a second).
"""
import collections, glob, gzip, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
D = os.path.join(DATA, "napoletano", "argenziano-turrese")
RAW = os.path.join(D, "raw")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VOLUMES = {  # letter: (Internet Archive item, OCR file)
    "A": ("DizionarioDellaLengaTurrese-Lettera-a-", "Dizionario2007-A-_djvu.txt"),
    "B": ("DizionarioDellaLengaTurrese-Lettera-b-", "Dizionario2007-B-_djvu.txt"),
    "C": ("DizionarioDellaLengaTurrese-Lettera-c-", "Dizionario2007.C_djvu.txt"),
    "D": ("LetteraD.2015", "Lettera -D.2015_djvu.txt"),
    "E": ("E2015", "E-2015_djvu.txt"),
    "F": ("F.Nuova2015", "F.Nuova2015_djvu.txt"),
    "G": ("G2015LengaTurrese", "G-2015- Lenga Turrese_djvu.txt"),
}

if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    for letter, (item, name) in VOLUMES.items():
        path = os.path.join(RAW, letter + ".txt.gz")
        if not os.path.exists(path):
            url = f"https://archive.org/download/{item}/{urllib.parse.quote(name)}"
            gzip.open(path, "wb").write(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read())
            time.sleep(1)


def strip(w):
    return w.lower().translate(str.maketrans("àáèéìíòóùú", "aaeeiioouu"))


ITLEX = collections.Counter()
for w, c in italian_lexicon(DATA, exclude=[D]).items():
    ITLEX[strip(w)] += c
NAPLEX = collections.Counter()  # dialect side of the other nap sources, to catch misread words
NAPRAW = collections.Counter()  # the same with accents, to tell a real final stress ("addò", "cafè") from the glyph
for f in glob.glob(os.path.join(DATA, "*", "*", "pairs.tsv")):
    if os.path.abspath(os.path.dirname(f)) != os.path.abspath(D):
        for line in open(f, encoding="utf-8", errors="replace"):
            p = line.split("\t")
            if len(p) >= 4 and p[0] == "nap":
                NAPLEX.update(strip(w) for w in WORD.findall(p[1]))
                NAPRAW.update(w.lower() for w in WORD.findall(p[1]))


def italian(s):
    ws = [strip(w) for w in WORD.findall(s) if len(w) >= 3]
    return bool(ws) and all(ITLEX[w] >= 3 for w in ws) and not re.fullmatch(r"(?i)avv|agg|intr|pron|prep|cong", s)


def dialect(s, freq):
    return all(freq[strip(w)] >= 2 or NAPLEX[strip(w)] >= 1 for w in WORD.findall(s) if len(w) >= 3)


HEAD = re.compile(r"^([a-zà-ÿ'’][a-zà-ÿ'’ ]{0,30}?)\s?:\s+(\S.*)$")
RUNNING = re.compile(r"^.*(?:per www\.vesuvioweb\.com|A Lenga Turrese\. Lettera|Lenga Turrese -).*$|^\s*\d+\s*$", re.M)
POS = re.compile(r"^(?:\s*(?:[-–]\s*)?(?:[s5v]\.\s?[mf]\.?|[s5]\.\s?f|v\.\s?(?:tr|intr|rifl|ass)\.?|agg\.?|avv\.?|"
                 r"pron\.?|prep\.?|cong\.?|int\.?|inter\.?|escl\.?|part\.?|loc\.?|gastr\.|naut\.|itt\.|bot\.|zool\.|"
                 r"ornit\.|entom\.|med\.|mar\.|cor\.|sost\.?|pl\.|plur\.|sing\.|num\.|art\.|m\.|f\.)\s*)+")
COMMENT = re.compile(r"^(?:Traslato|Trasl|Vedi|V\.|Diminutivo|Accrescitivo|Dispregiativo|Usato|Usata|Detto|Dicesi|Si\s|"
                     r"Così|Cosi|Anche|Ipercorrettismo|Variante|Femminile|Maschile|Plurale|Voce|Termine|Lo stesso|"
                     r"Come|Nel|Nella|In\s|Da\s|Dal|Dalla|Etim|Specie|Sorta|Tipo|Modo|Esclamazione|Intercalare|"
                     r"Imperativo|Raddoppiamento|Con\s|Per\s|Forma|Espressione|Derivat)\b")
PHRASE = re.compile(r"(?:^|[.;]\s+)([A-ZÀ-Ý'’][^.:;*\"“”()]{2,60}?)\s?:\s+([a-zà-ÿ][^.:;*\"“”()]{2,80}?)(?=[.;]|$)")


def first_italian(body):
    for sent in re.split(r"\.\s+", body):
        sent = sent.strip(" .,;-–")
        if not sent:
            continue
        if COMMENT.match(sent):
            return None
        first = re.sub(r"^[fm]\.?\s+", "", sent.split(",")[0].strip(" .;"))
        if not first[:1].isupper() or re.search(r"[\d:]", first) or not re.fullmatch(r"[A-ZÀ-Ýa-zà-ÿ'’ ]+", first):
            continue
        if italian(first) and len(first.split()) <= 6:
            return first
    return None


PLAIN = str.maketrans("èòéó", "eoeo")
BADCLUSTER = re.compile(r"bz|zs|\b[^\Waeiouàèéìòóù]{2}['’]")
NOUN_ARE = {"affare", "altare", "mare", "collare", "focolare", "pare"}


def accents(w):
    """One word with the mute-vowel glyphs (read as grave accents) made plain and only the stress kept."""
    w = re.sub(r"([èò])['’](?=\w)", lambda m: m.group(1).translate(PLAIN), w)   # è' = mute vowel
    w = re.sub(r"(?<=[aeiouàèéìòóù])['’](?=[^\W\d_])", "", w)                  # a stray apostrophe inside
    acc = [i for i, c in enumerate(w) if c in "àèéìòóù"]
    if len(acc) == 1 and w[-1] in "èò" and len(re.findall(r"[aeiouàèéìòóù]+", w)) > 1:
        plain = w[:-1] + w[-1].translate(PLAIN)                          # "chiummò", but "addò"
        return w if NAPRAW[w.lower()] > NAPRAW[plain.lower()] else plain
    if len(acc) < 2:
        return w
    if w[-1] in "èòéó":
        acc.remove(len(w) - 1)
        w = w[:-1] + w[-1].translate(PLAIN)
    strong = [i for i in acc if w[i] not in "èò"]
    keep = strong[0] if strong else acc[-1]
    return "".join(c.translate(PLAIN) if i in acc and i != keep else c for i, c in enumerate(w))


def headword(head, it):
    head = re.sub(r"[^\W\d_]\S*", lambda m: accents(m.group(0)), head)
    if re.fullmatch(r"[a-z]+", head) and it.lower() not in NOUN_ARE:     # "abbuffa", "Gonfiare"
        if head.endswith("a") and re.search(r"ar(?:e|si)$", it):
            head = head[:-1] + "à"
        elif head.endswith("i") and re.search(r"ir(?:e|si)$", it):
            head = head[:-1] + "ì"
    return head


def entries(text):
    head, body = None, []
    for line in text.splitlines():
        line = " ".join(line.split())
        m = HEAD.match(line)
        if m and not line.startswith("*"):
            if head:
                yield head, " ".join(body)
            head, body = m.group(1).strip(), [m.group(2)]
        elif head is not None:
            body.append(line)
    if head:
        yield head, " ".join(body)


if __name__ == "__main__":
    rows = []
    for letter in VOLUMES:
        text = gzip.open(os.path.join(RAW, letter + ".txt.gz"), "rt", encoding="utf-8", errors="replace").read()
        text = RUNNING.sub("", text)
        text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
        freq = collections.Counter(strip(w) for w in WORD.findall(text))
        for head, body in entries(text):
            body = re.split(r"\betim\b\.?|\*|\^", body)[0]
            body = POS.sub("", body).strip()
            body = re.split(r"\s2\s?\.\s?-?\s", body)[0]
            body = re.sub(r"^1\s?\.\s?-?\s*", "", body)
            if len(head) > 4:
                head = re.sub(r"(?<=\w)['’]$", "", head)                    # OCR: "chinò'", "cafóne'" (a final accent)
            if re.search(r"\w{3,} [a-z]{1,2}$", head) or BADCLUSTER.search(head):  # OCR: "figl id", "abbzsugnusò"
                continue
            if (len(head) >= 2 and len(head.split()) <= 3 and not head.startswith(("’", "'"))
                    and not (len(head.split()) > 1 and italian(head))):
                it = first_italian(body)
                if it and strip(it) != strip(head) and dialect(head, freq):
                    rows.append(("nap", headword(head, it), "it", it, "", 0, letter))
            for nap, it in PHRASE.findall(body):
                nap, it = nap.strip(), it.strip()
                if (italian(it) and not italian(nap) and len(it.split()) <= 8 and not COMMENT.match(nap)
                        and dialect(nap, freq)):
                    rows.append(("nap", re.sub(r"[^\W\d_]\S*", lambda m: accents(m.group(0)), nap), "it", it, "", 0, letter))
    os.makedirs(D, exist_ok=True)
    counts = write(D, rows)
    print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
