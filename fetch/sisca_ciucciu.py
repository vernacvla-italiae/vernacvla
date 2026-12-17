"""Lu ciucciu, poem in the Calabrian of the Cosenza area by Francesco Sisca, with the Italian version, line by
line, of his son Riccardo Cordiferro (Alessandro Sisca) (New York, Tipografia Sisca & Sons, 1913), from the OCR
of the University of Toronto scan on the Internet Archive.

    python fetch/sisca_ciucciu.py <data> [--download]

The poem (7 cantos in ottava rima) and its Italian version are printed one after the other: the verse lines
of each are taken between the title and "FINE", dropping page numbers, canto headings, footnote marks and
the OCR's decorative noise. The two lists of lines are aligned by dynamic programming on a similarity of
letter trigrams (the version follows the poem line by line and shares many words with it), allowing an
omitted or split line on either side; runs of one-to-one links are then cut into couplets, and a couplet is
kept only if both its links are similar enough. The usual misreadings of the Calabrian (Uà for llà, echi for cchi,
In and hi for lu, min for nun, ii or i! for a final u, ...) are corrected towards the words of the other Calabrian
sources, and a couplet with more than 1 word in 5 outside that vocabulary (plus the poem's own words that come back
at least 3 times) is dropped. Misread words found by hand are mended on both sides (WORDFIX, IT_FIX: "curau" ->
"cumu", "nuilu" -> "nullu", "Ina" -> "Era"), and couplets with other debris (debris(): a full stop or hyphen inside
a word, a stray capital, an unknown word of 1 or 2 letters or with a doubled vowel, a split elision, a bracket) or
with a rare Italian word are dropped. In the couplets kept (tidy()) the accents written with an apostrophe become
accents ("e'" -> "è", "piu'" -> "più", "cca'" -> "ccà"), a few more misread words are mended by hand (HAND) and
the punctuation is set against its word. The OCR still has errors, so the pairs are marked as not clean.
"""
import gzip, json, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _periodvocab import italian_lexicon

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "luciucciupoemain00sisc"
MIN_SIM = 0.12  # trigram Dice of a line link, below which the couplet is dropped


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def verses(lines):
    out = []
    for l in lines:
        l = " ".join(l.split())
        if not l or re.fullmatch(r"[—–\-\s\d.]*", l) or re.fullmatch(r"[IVXLl1]+\.", l):
            continue
        if re.fullmatch(r"(CANTO|FINE).*", l) or sum(c.islower() for c in l) < 0.5 * sum(c.isalpha() for c in l):
            continue  # headings and decorative noise ("E5E5H5...") are mostly capitals
        l = re.sub(r"\s*\(\s*[\dl;'>]{1,3}\s*\)\s*", " ", l).strip()  # footnote marks "(12)"
        if sum(c.isalpha() for c in l) >= 12:
            out.append(l)
    return out


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z ]", "", "".join(c for c in s if not unicodedata.combining(c)))


def grams(s):
    s = " " + norm(s) + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def sim(a, b):
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def align(a, b):
    """Monotone alignment of lines a and b; returns [(i, j)] of the one-to-one links."""
    ga, gb = [grams(x) for x in a], [grams(x) for x in b]
    n, m, skip = len(a), len(b), -0.05
    D = [[float("-inf")] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0.0
    for i in range(n + 1):
        for j in range(max(0, i * m // n - 120), min(m, i * m // n + 120) + 1):  # band around the diagonal
            if i == j == 0:
                continue
            cands = []
            if i and j:
                cands.append((D[i - 1][j - 1] + sim(ga[i - 1], gb[j - 1]), (1, 1)))
            if i:
                cands.append((D[i - 1][j] + skip, (1, 0)))
            if j:
                cands.append((D[i][j - 1] + skip, (0, 1)))
            D[i][j], B[i][j] = max(cands)
    links, i, j = [], n, m
    while i or j:
        di, dj = B[i][j]
        if (di, dj) == (1, 1):
            links.append((i - 1, j - 1))
        i, j = i - di, j - dj
    return links[::-1]


OCR_JUNK = re.compile(r"[0-9^|<>■\\\[\]{}]|[a-z][A-Z]|[;:)(][a-z]")  # misread letters


def mend(t):
    """The two misreadings that are certain: 1' for l', and 0 / 1 for O / I at the start of a line."""
    t = re.sub(r"(?<![\w'])1(?=\s?['’])", "l", t)
    return re.sub(r"(^|/ |— )([01])(?= [A-Za-zÀ-ù])", lambda m: m[1] + "OI"[int(m[2])], t)

WORD = re.compile(r"[^\W\d_]+")
CLITIC = {"ne", "n", "nde", "le", "li", "lu", "la", "si", "ci", "vo", "fa", "nn"}
# the OCR's usual confusions of single letters in this print: ii, n, i! for u, e for c, h for l, In and hi
# for lu, rn for m; a misread word is replaced by the first candidate that is a known Calabrian word
SUBS = [(r"nnn$", "nnu"), (r"^F(?=pe)", "P"), (r"^X", "N"), (r"^G", "C"), (r"il[iu]$", "iu"), (r"li$", "u"),
        (r"mi$", "ni"), (r"mi$", "nu"), (r"([^aeiouàèìòùn])n$", r"\1u"), (r"nn$", "nu"), (r"ii", "u"),
        (r"^e", "c"), (r"e", "c"), (r"c", "e"), (r"h", "l"), (r"li", "h"), (r"cb", "ch"), (r"rn", "m"), (r"n", "u"),
        (r"u", "n"), (r"I", "l"), (r"!", "")]


def vocabulary(data):
    """Lower-case words of the other Calabrian sources (both sides: the Italian side brings the words the
    Calabrian of this poem shares with Italian)."""
    voc = set()
    for f in (data / "calabrese").glob("*/pairs.tsv"):
        if f.parent.name == "sisca-ciucciu":
            continue
        for l in f.read_text(encoding="utf-8").split("\n")[1:]:
            c = l.split("\t")
            if len(c) >= 4:
                voc.update(w.lower() for w in WORD.findall((c[1] if c[0] != "grk" else "") + " " + c[3]))
    return voc


def fix_word(w, voc, own):
    """voc: the words of the other sources; own: how often each word comes back in the poem."""
    if w.lower() in voc:
        return w
    if len(w) >= 4 and re.search(r"(ii|i!)$", w):  # always a misread u ("munnii", "diventati!")
        return w[:-2] + "u"
    n = own.get(w.lower(), 0)
    for pat, rep in SUBS:
        for m in re.finditer(pat, w):
            c = w[:m.start()] + m.expand(rep) + w[m.end():]
            if c.lower() in voc or own.get(c.lower(), 0) > max(n, 2):
                return c
    return w


def correct(c, t, voc, own):
    """Letter-level correction of the Calabrian line c, with t its Italian line."""
    c = re.sub(r"^[(']+\s?!?(?=hi\b)|\(\s?!(?=hi\b)", "", c)
    c = re.sub(r"^hi\b", "Chi", c)
    c = re.sub(r"\bUà\b", "llà", c)
    c = re.sub(r"\b[ce]?ec?hi(?=ù)|\b[ce]?echi(?=o?\b)", "cchi", c)
    c = re.sub(r"ehi", "chi", c)
    c = re.sub(r"\bciuc(?:c?il[iu]|eiu|cin|ciii)\b", "ciucciu", c)
    c = re.sub(r"\b(?:In|hi)\b", "lu", c)
    c = re.sub(r"(?<=\w )Iu\b", "lu", c)
    c = re.sub(r"\bmin\b", "nun", c)
    c = re.sub(r"\bime\b", "nue", c)
    c = re.sub(r"\bMin\b", "Nun", c)
    if re.search(r"\bun[o']?\b", t) and not re.search(r"\bn[ua]\b", c):
        c = re.sub(r"\bmi (?=(\w{3,}))", lambda m: m[0] if m[1] in CLITIC else "nu ", c, count=1)
    if re.search(r"\bnon\b", t, re.I) and not re.search(r"\b[nN]u?n\b", c):
        c = re.sub(r"\bmi (?=(?:me|te|se|ce|ne|lu|la|li|le|nde)\b)", "nun ", c, count=1)
    c = re.sub(r"[^\W\d_]+!?(?=[\s,;.:]|$)", lambda m: fix_word(m[0], voc, own), c)
    return re.sub(r"(?<=\w)!(?=[,;])", "", c)


# misread Calabrian words the letter rules above do not reach, checked against the Italian of the couplet
WORDFIX = {"curau": "cumu", "Curau": "Cumu", "Cimiu": "Cumu", "ia": "la", "Sii": "Sti", "toossico": "tossicu",
           "poita": "porta", "vitine": "vinne", "nuilu": "nullu", "euru": "curu", "punì": "pure", "Punì": "Pure",
           "Pcnzannu": "Penzannu", "pcnzannu": "penzannu", "chimi": "chinu", "aniatu": "amatu", "Cebi": "Cchi",
           "esilili": "esiliu", "scurii": "scuru", "tardili": "tardu", "scassatili": "scassatu", "niienzu": "mienzu",
           "Nim": "Nun", "rliciennu": "diciennu", "pourcu": "puorcu", "Qnann": "Quann", "ciucoiu": "ciucciu",
           "mimmi": "munnu", "Nini": "Nun", "nini": "nun", "nin": "nun", "lia": "ha", "Duye": "Duve", "ino": "mo",
           "oumu": "cumu", "ragiunel": "ragiune", "statm": "statu", "stientn": "stientu", "carricatn": "carricatu",
           "ncappatn": "ncappatu", "moriennn": "moriennu", "eapurale": "capurale", "accoglictte": "accogliette",
           "elicette": "dicette", "inalu": "malu", "rimedili": "rimediu", "ufficili": "ufficiu", "Raglili": "Ragliu",
           "scauzi": "scanzi", "Ja": "la",
           "strami": "strani", "pam": "puru", "pilorci": "porci", "mutui": "mutu",
           "ciarlatami": "ciarlatanu", "portarli": "portaru", "girarmu": "giranmu"}
# and of the Italian version
IT_FIX = {"Ina": "Era", "ina": "ma", "queir": "quell", "Itene": "bene", "Noli": "Non", "Pei": "Poi",
          "inondo": "mondo"}


def wordfix(c, fix=WORDFIX):
    if fix is IT_FIX:
        c = re.sub(r"\bconi' ", "com'", re.sub(r"\bqueir\s", "quell'", c)).replace("niente fina", "mente fina")
        return re.sub(r"[^\W\d_]+", lambda m: IT_FIX.get(m[0], m[0]), c)
    c = re.sub(r"\.-curu\b", "scuru", c).replace("cchin'", "cchiù")
    c = re.sub(r"\beco(?= chill)", "ccu", c)
    c = re.sub(r"\bn umani\b", "numani", re.sub(r"\bu rise\b", "nu se", c))
    return re.sub(r"[^\W\d_]+", lambda m: WORDFIX.get(m[0], m[0]), c)


def debris(c, known, first_ok=False):
    """OCR debris left in a line: a word with a full stop or a hyphen between letters ("me-vinne", ".-curu",
    "Strauiat.u"), a lone capital other than "E", "O", "A" ("ti T ha", "mannatu I", "L chi"; at the start of a line
    too unless first_ok, for the Italian "I"), an apostrophe before a vowel ("chi 'ave", "ce 'è"),
    a word of 1 or 2 letters or with a doubled vowel that known (a set of lower-case words) has not ("tp", "up",
    "niienzu"), ";;", a bracket, a bullet or a guillemet ("( 'api" for "Capi", "«le" for "de") and an elision split
    from its word ("L 'nutra")."""
    if re.search(r"\w[.\-]+\w|(?:^|\s)[.\-]+\w|;;|\b\w '\w|\w '[aeiouàèéìòù]|[()•«»]|-'", c):
        return True
    for line in c.split(" / "):
        ws = WORD.findall(line)
        if any(re.fullmatch(r"[A-ZÀ-Ý]", w) and w not in "EOA" and (k or not first_ok or w != "I")
               for k, w in enumerate(ws)):
            return True
        if any((len(w) <= 2 or re.search(r"([aeiou])\1", w.lower())) and w.lower() not in known for w in ws):
            return True
    return False


# the Italian words of 1 or 2 letters (any other is a misreading: "ri ii smania", "a riti")
IT_SHORT = set("a e i o è ad ed di da in su al ai il lo la le gli un ne ci si mi ti vi ma se no sì né tu io ei "
               "me te sé or ha ho fa va sa sta do re po' de' ch' l' d' s' c' m' t' v' n'".replace("'", "").split())


# the print writes the accents with an apostrophe ("e'", "piu'", "citta'", "farà'"): the words of either side
# that end so are written with their accent; po', vo', de' and the other truncations stay
ACC = {"e": "è", "E": "È", "piu": "più", "pili": "più", "puo": "può", "Puo": "Può", "perche": "perché",
       "Perche": "Perché", "che": "ché", "cosi": "così", "la": "là", "qua": "qua", "Qua": "Qua", "si": "sì",
       "ne": "né", "va": "va", "fa": "fa", "sa": "sa", "Pero": "Però", "cchiu": "cchiù", "cca": "ccà",
       "Cca": "Ccà"}
# misread words found by hand in the couplets that are kept, side by side with their Italian
HAND = [("eh' era", "ch'era"), ("ce' è", "c'è"), ("nati' '", "nati"), ("e echio", "e cchiù"),
        ("mali echio", "mali cchiù"), ("n'novo", "n'uovo"), ("de maini", "de mani"), ("l' nutre", "l'autre"),
        ("crede Manco", "crede bianco"), ("tremi'/", "tremi?"), ("paura'.'", "paura?"), ("lente/'", "lente"),
        ("clu l'ha", "chi l'ha"), ("I lento altri", "Cento altri"), ("'lutti", "Tutti"),
        ("lupo, lo non", "lupo, io non"), ("sta. finta", "sta finta"), ("che lai", "che fai"),
        ("nel l'ondo", "nel fondo"), ("ha l'atto la", "ha fatto la"), ("/ lene", "/ Jene"), ("Manna,,", "Manna,"),
        ("l' amine", "l'amure"), ("Ci— viltate", "Civiltate"), ("Ci- viltà", "Civiltà"), ("un' ora", "un'ora")]
DROP = {647, 785, 1337}  # "chille e' bau pilli", "vue e' hai", "lu vii e": no reading fits the Italian


def tidy(s):
    """Accents for the apostrophes, the hand fixes, and the punctuation set against its word (" !", " ;",
    "dissi :", ". . .", "..,")."""
    for a, b in HAND:
        s = s.replace(a, b)
    s = re.sub(r"\b([lLnN]') (?=[aeiouAEIOU])", r"\1", s)  # "l' affanni", "n' uomu"
    s = re.sub(r"(?<=[àèéìòùÈ])'+(?!\w)", "", s)
    s = re.sub(r"(?<!\w)([^\W\d_]+)'(?![\w'])",
               lambda m: ACC.get(m[1], m[1][:-1] + "àèìòù"["aeiou".index(m[1][-1])]
                                 if len(m[1]) >= 4 and m[1][-1] in "aeiou" else m[0]), s)
    s = re.sub(r"\.(?:\s*\.)*\s+\.(?:\s*\.)*|\.\.,", "...", s)
    return " ".join(re.sub(r"(?<!/)\s+(?=[!?;:,.])", "", s).split())


def misread(c, voc):
    words = WORD.findall(c)
    return sum(w.lower() not in voc for w in words) > len(words) / 5


if __name__ == "__main__":
    data = data_dir()
    out = data / "calabrese" / "sisca-ciucciu"
    raw = out / "raw" / f"{ID}_djvu.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        raw.write_bytes(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))
    text = gzip.decompress(raw.read_bytes()).decode("utf-8").split("\n")
    start_d = next(i for i, l in enumerate(text) if l.strip().startswith("LU  CIUCCIU"))
    end_d = next(i for i, l in enumerate(text) if l.strip().startswith("FINE   DEL"))
    start_i = next(i for i, l in enumerate(text) if "RICCARDO  CORDIFERRO)" in l)
    end_i = next(i for i, l in enumerate(text) if i > start_i and l.strip() == "FINE")
    cal, ita = verses(text[start_d + 1:end_d]), verses(text[start_i + 1:end_i])
    links = align(cal, ita)
    voc, own = vocabulary(data), {}
    for l in cal:
        for w in WORD.findall(l):
            own[w.lower()] = own.get(w.lower(), 0) + 1
    couplets, run = [], []
    for k, (i, j) in enumerate(links):
        if run and (i, j) != (run[-1][0] + 1, run[-1][1] + 1):
            run = []
        run.append((i, j))
        if len(run) == 2:
            c, t = mend(" / ".join(cal[x] for x, _ in run)), mend(" / ".join(ita[y] for _, y in run))
            if min(sim(grams(cal[x]), grams(ita[y])) for x, y in run) >= MIN_SIM and not OCR_JUNK.search(c + "\n" + t):
                couplets.append((wordfix(" / ".join(correct(mend(cal[x]), mend(ita[y]), voc, own) for x, y in run)),
                                 wordfix(t, IT_FIX), run[0][0] + 1))
            run = []
    # the words of the poem itself that come back at least 3 times are taken as Calabrian, then a couplet with
    # more than 1 word in 5 outside the vocabulary is dropped as misread
    freq = {}
    for c, _, _ in couplets:
        for w in WORD.findall(c):
            freq[w.lower()] = freq.get(w.lower(), 0) + 1
    voc |= {w for w, n in freq.items() if n >= 3}
    # double quotes are dropped (a plain csv reader would split the row on them); a couplet with OCR debris is
    # dropped, on the Italian side also when a word of 3 letters or more is read fewer than 3 times in the Italian
    # side of the other sources ("eumolo", "dimazzate")
    lex = italian_lexicon(data, [out])
    known_it = {w for w, n in lex.items() if n >= 3 and len(w) > 2} | IT_SHORT
    def bad_it(t):
        return debris(t, known_it, True) or re.search(r"\behi\b", t) or \
            any(lex[w.lower()] < 3 for w in WORD.findall(t) if len(w) >= 3)
    def unquote(x):
        return " ".join(re.sub(r"\(\s*\"\s*\)|\"|''", " ", x).split())
    couplets = [(unquote(c), unquote(t), v) for c, t, v in couplets]
    rows = [("cal", tidy(c), "it", tidy(t), "", 0, f"verse {v}") for c, t, v in couplets
            if not misread(c, voc) and not debris(c, voc) and not bad_it(t) and v not in DROP]
    print(len(cal), "dialect lines,", len(ita), "Italian lines,", len(links), "links", file=sys.stderr)
    write(out, rows)
