"""Phrases of the Dizionario tascabile delle voci e frasi particolari del dialetto veneziano of Pietro
Contarini (Venezia, Cecchini, 1850) and of its revised edition, the Vocabolario portatile del
dialetto veneziano (Venezia, 1888), from the OCR of three scans on the Internet Archive (two of the
1888 edition).

    python fetch/contarini.py <data> [--download]

An entry is "Headword, Italian." or "Headword. Italian.", followed by its phrases after dashes, each written "Venetian phrase, Italian phrase" or "Venetian phrase. Italian phrase", the
Italian opening with a capital ("— star in balanza. Star sospeso, in bilico."); entries whose
headword is itself a phrase ("Baiar su la corda. Esser periclitante") are pairs too. The dash
stands for the headword when the phrase lacks it ("— del vovo, Tuorlo" under "Bala"); it is not
put back, and such a phrase is dropped when it opens with a preposition or an article, since it is
only a fragment. The Italian is cut at the first semicolon or period (what follows is an explanation), remarks in parentheses and cross
references ("V. Esser") are dropped, and phrases of one word are not kept. The OCR has errors: a
pair is kept only if each of its words is also read in one of the other scans (the two editions
share most phrases). Since the scans share many misreadings, a word of 3 letters or more must also be
read in the other sources: the Venetian 3 times in the text of the other Venetian sources, the Italian 3 times in the Italian side of the other sources (one unknown word allowed in an Italian
side of 4 words or more). Explanations ("Dicesi", "Usasi") and Italian sides ending in a headword spilled
from the next entry ("Non guadagnar niente Quatro") are dropped, and so are the Italian sides opening
with "Detto". Under a common verb (Dar, Far, Andar ...) the dash is put back as the verb ("— drio a
uno" under Dar is "Dar drio a uno"). Recurring misreadings are corrected ("ie" > "le", "iu" > "in",
"solo-" > "soto-", "euro" > "curo", Venetian "et", "ei" > "el"). When no word of the phrase starts like its headword, the phrase was attached to the
wrong entry or the headword was misread ("Ochleto"): since the dictionary is alphabetical, the group
becomes the word of the phrase that shares the first 2 letters of the headword ("Andar per ochio" under
Ochio), and the pair is dropped when there is none. Misreadings of a single scan found in a review are
corrected (IT_FIXES, VEN_FIXES) and the pairs in DROP left out; a phrase read in more than one scan
gives one row, with the Italian read alike in most scans, else the one whose words are all Italian.
clean=0, group = headword.
"""
import collections, gzip, json, re, sys, time, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _periodvocab import italian_lexicon

IDS = ["dizionariotasca00contgoog", "vocabolarioport01contgoog", "ContariniVocabolarioVeneziano"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "veneto" / "contarini"

if "--download" in sys.argv:
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for i in IDS:
        files = json.loads(get(f"https://archive.org/metadata/{i}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        time.sleep(1)
        (D / "raw" / (i + ".txt.gz")).write_bytes(gzip.compress(get(f"https://archive.org/download/{i}/{name}")))
        time.sleep(1)

WORD = re.compile(r"[^\W\d_]+", re.U)
CAP = "A-ZÀ-Ý"
SPLIT = re.compile(rf"^(.+?)\s*[.,]\s+(?=[{CAP}])(.*)$")
BAD = re.compile(r"[\d°{}\[\]<>|■=*•♦\\/^~#%&@_«»\"$]|\bV\s*\.|\bcioè\b|\bterm\b")
END = re.compile(r"\s(?:il|lo|la|le|gli|i|di|da|de|in|a|e|o|ad|per|con|su|un|una|del|della|al|alla|che)$")
FRAG = re.compile(r"(?i)(?:de|del|dei|dela|de la|da|dal|a|al|in|co|col|con|per|el|la|i|le|un|una|sul|su)\b")
EXPLAIN = re.compile(r"(?:Detto|Dicesi|Dicasi|Diciamo|Usasi|Si dice|Si usa|Dicono|Cioè|Era|Termine|Vale|V|VI|Ve)\b")
OCR = re.compile(r"\b(?:alia|uuo|cbe|ehe|dd|Ut|flol|ibi|Ibi|ba|rii|ean|tina|luti|ut|ii)\b|'\s*I\b")  # misreadings left by all scans
SPILL = re.compile(rf"(?:[!?]|[^\W\d_,]|^\w+)\s+[{CAP}][a-zà-ý']+$")   # "... Quatro": the next headword
VERBS = {"dar", "far", "andar", "star", "aver", "esser", "tor", "meter", "tirar", "trar", "saver", "vegnir",
         "tegnir", "butar", "portar", "cavar", "levar", "mandar", "dir", "parlar", "zogar", "magnar"}
FIXES = [(re.compile(r"\bie\b"), "le"), (re.compile(r"\biu\b"), "in"), (re.compile(r"\b([Ss])olo-"), r"\1oto-"),
         (re.compile(r"(?<=\w )In arnese\b"), "in arnese"), (re.compile(r"\beuro\b"), "curo"),
         (re.compile(r"^Par (?=un|uno|una|la|il|le)\b"), "Far ")]
# misreadings of single scans, found in a review: Italian side, then Venetian side
IT_FIXES = [(re.compile(a), b) for a, b in [
    (r"\bsou\b", "son"), (r"^Oli\b", "Gli"), (r"\bAlia\b", "Alla"), (r"^Har\b", "Dar"), (r"\bdur\b", "dar"),
    (r"\bpor\b", "per"), (r"^Ah un\b", "Alcun"), (r"\bcon viene\b", "conviene"), (r"\bvestilo\b", "vestito"),
    (r"\bficche ole\b", "fiche o le"), (r"^Cose fatto\b", "Cosa fatta"), (r"^Pare il\b", "Fare il"),
    (r"\bal bore\b", "al bere"), (r"\belle costole\b", "alle costole"), (r"\bsi vi de\b", "si vide"),
    (r"\bsi fa mole\b", "si fa male"), (r"^Ce del\b", "C'è del"), (r"\bmal ochio\b", "mal occhio"), (r"\bbuono cattivo\b", "buono o cattivo")]]
VEN_FIXES = [(re.compile(a), b) for a, b in [
    (r"^Noi val\b", "No 'l val"), (r"\bsolo gamba\b", "soto gamba"), (r"^Sa un fià", "Za un fià"),
    (r"^Lesta du\b", "Testa da"), (r"^Star sa quela\b", "Star su quela"), (r"\bco tu testa\b", "co la testa"),
    (r"^Dame al\b", "Darse al"), (r"^Darla\b", "Dar la"), (r"\b([Ee])ia\b", r"\1la"), (r"\beie\b", "ele"), (r"^Vantar tresso$", "Vardar tresso"),
    (r"\ba lo nose\b", "a le nose"), (r"\bla eoa\b", "la coa"), (r"\s+ecc$", ""), (r"\s+,", ","),
    (r"^Tior\b", "Tor"), (r"\bun genio\b", "un gemo"), (r"\bI'\s*(?=ochio|orza)", "l' "), (r"^Andar de mai$", "Andar de mal"),
    (r"^Deo, del$", "Deo, dei"), (r"\bdrio a tino\b", "drio a uno"), (r"^Chi fata de\b", "Chi fala de"), (r"^Bona cativa\b", "Bona o cativa"),
    (r"^Ghe voi\b", "Ghe vol"), (r"\bno vai un\b", "no val un")]]
# pairs whose Italian does not translate the phrase (it goes on with the gloss of the headword) or
# whose Venetian is misread beyond repair
DROP = {"Andar per tresso", "Far fé cegie", "Bastonar come un tapeo", "Solo rossa", "Tagio de scapin", "Venti de mar",
        "Una strazza", "Trar el toco", "Pala'pagai", "Intriga come i pulesi in le la stopa",
        "Mi i gropi vien al petene", "Tirar tira paga e va con Dio"}
STRAY = re.compile(r"(?<!\S)(?![aeiouàèéìòóù]\b)[^\W\d_](?!\S)|[a-zà-ý][A-ZÀ-Ý]")


def read(i):
    t = gzip.open(D / "raw" / (i + ".txt.gz"), "rt", encoding="utf-8", errors="replace").read()
    t = t.replace("’", "'").replace("¬", "-").replace("--", "—")
    return re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)


def entries(text):
    """Entries rebuilt from the lines: one starts at a line opening with a capital or a dash after a
    line that closed the previous entry with a period (blank lines fall anywhere in the OCR)."""
    buf = ""
    for line in text.split("\n"):
        line = " ".join(line.split())
        if not line:
            continue
        if buf.endswith(".") and re.match(rf"[{CAP}—–]|-\s", line):
            yield buf
            buf = line
        else:
            buf = (buf + " " + line).strip()
    yield buf


def pairs(text):
    head = ""
    for entry in entries(text):
        items = re.split(r"(?:^|\s)[—–]\s*|^-\s+", entry)
        first, rest = items[0], items[1:]
        if first:
            m = re.match(rf"^([{CAP}][a-zà-ý']+)\s*[.,:]", first)
            if not m:
                continue
            head = m.group(1)
            yield head, first, False
        for it in rest:
            yield head, it, True


def split(head, item, dash):
    item = re.sub(r"\([^()]*\)", " ", item)
    m = SPLIT.match(" ".join(item.split()))
    if not m or "(" in item or ")" in item:
        return None
    ven, it = m.group(1).strip(" ,.;:"), re.split(r"[;.:]", m.group(2))[0].strip(" ,")
    ven = re.sub(r"^[^\W\d_]+\s*:\s*", "", ven)          # "Sgnesola: sta sgnesola"
    if ";" in ven or ":" in ven or not ven:
        return None
    if BAD.search(ven + " " + it) or STRAY.search(ven + " " + it) or END.search(it):
        return None
    if len(WORD.findall(ven)) < 2 or not 1 <= len(WORD.findall(it)) <= 25 or len(WORD.findall(ven)) > 20:
        return None
    if re.search(r"[!?].", ven) or re.fullmatch(r"[^\W\d_]{1,3}'\s*[^\W\d_]+", ven) or it.lower() in ("far", "fare", "dar", "dare", "esser", "essere"):
        return None
    if dash and FRAG.match(ven) and head.lower()[:-1] not in ven.lower():
        return None
    first = WORD.findall(ven.lower())[0]
    if dash and head.lower() in VERBS and not first.startswith(head.lower()) \
            and not re.search(r"(?:ar|er|ir)(?:se)?$", first):
        ven = head + " " + ven[0].lower() + ven[1:]                    # "— drio a tino" under Dar
    if ven.lower() == it.lower() or not re.search(r"\w{3}", it) or re.match(r"[-—–]", ven):
        return None
    if EXPLAIN.match(it) or SPILL.search(it) or OCR.search(ven + " " + it) or not ven[0].isalpha():
        return None
    if re.search(r"\w\.\w|[!?]\s*\w|\becc?$|,-|^Ah\b|\bu\b", ven + " " + it):               # "per.ochio", "comi? si"
        return None
    for bad, good in FIXES:
        ven, it = bad.sub(good, ven), bad.sub(good, it)
    ven = re.sub(r"\b([Ee])[it]\b", r"\1l", ven)                       # "Et cao", "Ei pagiazzo": "el"
    ven = ven[0].upper() + ven[1:]
    for bad, good in IT_FIXES:
        it = bad.sub(good, it)
    for bad, good in VEN_FIXES:
        ven = bad.sub(good, ven)
    return (ven, it) if ven not in DROP else None


def group(head, ven):
    """The headword, or the word of the phrase sharing its first 2 letters when no word of the phrase
    starts like it (phrase attached to the wrong entry, or headword misread); None if there is none."""
    h = head.lower()
    words = WORD.findall(ven.lower())
    if any(w.startswith(h[:max(3, len(h) - 2)]) for w in words):
        return head
    near = [w for w in words if len(w) >= 3 and w[:2] == h[:2]]
    return near[0].capitalize() if near else None


def venetian_lexicon():
    """Words of the Venetian side of the other Venetian sources."""
    c = collections.Counter()
    for f in (D.parent).glob("*/pairs.tsv"):
        if f.parent.resolve() != D.resolve():
            with open(f, encoding="utf-8", errors="replace") as h:
                for line in h:
                    p = line.split("\t")
                    if len(p) > 2 and p[0].startswith("vec"):
                        c.update(w.lower() for w in WORD.findall(p[1]))
    return c


def known(ven, it):
    vw = [w for w in WORD.findall(ven.lower()) if len(w) >= 2]
    iw = [w for w in WORD.findall(it.lower()) if len(w) >= 2]
    unk = sum(IT[w] < 3 for w in iw)
    return all(VEC[w] >= 3 for w in vw) and unk <= (1 if len(iw) >= 4 else 0)


texts = [read(i) for i in IDS]
words = [set(WORD.findall(t.lower())) for t in texts]
VEC, IT = venetian_lexicon(), italian_lexicon(D.parent.parent, exclude=[D])
def fold(s):
    s = unicodedata.normalize("NFD", " ".join(WORD.findall(s.lower())))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def italian_score(it):
    ws = WORD.findall(it.lower())
    return sum(IT[w] >= 3 for w in ws) / len(ws), len(ws)


readings = collections.defaultdict(list)          # a phrase read in several scans: [(Venetian, Italian, group)]
for k, text in enumerate(texts):
    other = set().union(*(w for j, w in enumerate(words) if j != k))
    for head, item, dash in pairs(text):
        p = split(head, item, dash)
        if p and all(w in other for w in WORD.findall((p[0] + " " + p[1]).lower())) and known(*p):
            g = group(head, p[0])
            if g:
                readings[fold(p[0])].append((p[0], p[1], g))
rows = []
for rs in readings.values():
    # one row per phrase: the Italian read alike in most scans, else the one whose words are all Italian
    n = collections.Counter(fold(it) for _, it, _ in rs)
    ven, it, g = max(rs, key=lambda r: (n[fold(r[1])], italian_score(r[1])))
    rows.append(("vec", ven, "it", it, "", 0, collections.Counter(r[2] for r in rs).most_common(1)[0][0]))
write(D, rows)
