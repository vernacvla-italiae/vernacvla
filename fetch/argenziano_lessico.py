"""Entries of Salvatore Argenziano, Lessico e Letteratura del Dialetto Napoletano (letters A to S, the
volumes the author put on the Internet Archive in 2020-2025, user "argesarge"), each Neapolitan headword with
its first Italian equivalent ("cunzulà", "Consolare"; "cuppino", "Mestolo"), plus the Neapolitan locutions
glossed inside the entries ("Chianu chiano: Piano piano"; "Masto 'i cucchiara: maestro muratore"), from the
OCR of the PDFs. The literary quotations of the entries (lines opening with "*Author.") have no translation
and are left out.

    python fetch/argenziano_lessico.py <data> [--download]

An entry is a paragraph "headword: part of speech. Neapolitan variants. Italian, synonyms. etim. ...": the part
of speech labels are dropped, the text is cut at "etim." and at the first quotation, only the first sense of
numbered entries is read, and the Italian is the first sentence whose words (3 letters or more, accents
ignored) all occur 3 times or more in the Italian side of the other sources, cut at the first comma (the
sentences before it are the author's Neapolitan variants: "carràfa: s. f. Garraffa. Garraffina. Caraffa,
brocca"). Comments ("Traslato per", "Vedi", "Diminutivo di") and definitions of more than 6 words are left
out, and so are headwords with digits or capitals (misread). A glossed locution "Neapolitan: italian." inside
an entry is kept when its Italian side passes the same test and its Neapolitan side does not (a word not in
the Italian lexicon). Modern work (Argenziano, living author), publicly consultable; research use only, not
redistributed. clean=0, group = letter volume.
--download fetches the OCR text of the volumes into raw/ (gzipped, one request a second).
"""
import collections, gzip, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "argenziano-lessico")
RAW = os.path.join(D, "raw")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VOLUMES = {  # letter: (Internet Archive item, OCR file); the volumes T-Z are not on the Archive
    "A": ("lessico-e-letteratura-del-dialetto-napol_202011", "Lessico_e_Letteratura_del_Dialetto_Napol_djvu.txt"),
    "B": ("b-lln-2018-web", "B-LLN-2018-WEB_djvu.txt"),
    "C": ("c-lln-2018", "C-LLN-2018 _djvu.txt"),
    "D": ("lettera-d.-lessico", "Lettera -D.Lessico_djvu.txt"),
    "E": ("e-lessico-2018", "E-Lessico-2018_djvu.txt"),
    "F": ("f-lessico-e-letteratura", "F- Lessico e Letteratura_djvu.txt"),
    "G": ("g-lessico-e-letteratura-2018", "G-Lessico e Letteratura-2018_djvu.txt"),
    "IJ": ("i-j-2018.-lessico", "-I-J-2018.Lessico_djvu.txt"),
    "L": ("l-lessico-2018", "-L-Lessico-2018_djvu.txt"),
    "M": ("m.-2015", "M.2015_djvu.txt"),
    "N": ("n-lessico-e-letteratura-napoletana", "-N-Lessico e Letteratura Napoletana_djvu.txt"),
    "O": ("o-lessico-e-letteratura-del-dialetto-napoletano", "-O-Lessico e Letteratura del Dialetto Napoletano_djvu.txt"),
    "P": ("p-lessico-e-letteratura-del-dialetto-napoletano_20250312", "-P- Lessico e Letteratura del Dialetto Napoletano_djvu.txt"),
    "Q": ("q-lessico-e-letteratura-del-dialetto-napoletano", "-Q- Lessico e Letteratura del Dialetto Napoletano_djvu.txt"),
    "R": ("r-lessico-e-letteratura-del-dialetto-napoletano_202503", "-R- Lessico e Letteratura del Dialetto Napoletano_djvu.txt"),
    "S1": ("s-01-lessico-e-letteratura-del-dialetto-napoletano", "-S-01- Lessico e Letteratura del Dialetto Napoletano_djvu.txt"),
    "S2": ("s.-02-lessico-e-letteratura-del-dialetto-napoletano", "-S.02- Lessico e Letteratura del Dialetto Napoletano_djvu.txt"),
    "S3": ("s.-03-lessico-e-letteratura-del-dialetto-napoletano", "-S.03- Lessico e Letteratura del Dialetto Napoletano_djvu.txt"),
    "S4": ("s.-04-lessico-e-letteratura-del-dialetto-napoletano", "-S.04 Lessico e Letteratura del Dialetto Napoletano_djvu.txt"),
}

if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    for letter, (item, name) in VOLUMES.items():
        path = os.path.join(RAW, letter + ".txt.gz")
        if not os.path.exists(path):
            url = f"https://archive.org/download/{item}/{urllib.parse.quote(name)}"
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
            gzip.open(path, "wb").write(data)
            time.sleep(1)

def strip(w):
    return w.lower().translate(str.maketrans("àáèéìíòóùú", "aaeeiioouu"))


ITLEX = collections.Counter()
for w, c in italian_lexicon(os.path.dirname(os.path.dirname(D)), exclude=[D]).items():
    ITLEX[w.translate(str.maketrans("àáèéìíòóùú", "aaeeiioouu"))] += c


NAPLEX = collections.Counter()  # Neapolitan side of the other nap sources, to catch misread headwords
for f in __import__("glob").glob(os.path.join(os.path.dirname(os.path.dirname(D)), "*", "*", "pairs.tsv")):
    if os.path.abspath(os.path.dirname(f)) != os.path.abspath(D):
        for line in open(f, encoding="utf-8", errors="replace"):
            p = line.split("\t")
            if len(p) >= 4 and p[0] == "nap":
                NAPLEX.update(strip(w) for w in WORD.findall(p[1]))


def italian(s):
    ws = [strip(w) for w in WORD.findall(s) if len(w) >= 3]
    return bool(ws) and all(ITLEX[w] >= 3 for w in ws) and not re.fullmatch(r"(?i)avv|agg|intr|pron|prep|cong", s)


def neapolitan(s, freq):
    """Every word of 3 letters or more read twice in the volume or once in the other nap sources."""
    return all(freq[strip(w)] >= 2 or NAPLEX[strip(w)] >= 1 for w in WORD.findall(s) if len(w) >= 3)


HEAD = re.compile(r"^([a-zà-ÿ'’][a-zà-ÿ'’ ]{0,30}?)\s?:\s+(.+)$", re.S)
RUNNING = re.compile(r"^-?[A-Z]{1,2}-?\s*Lessico e Letteratura.*$|^Lessico e Letteratura.*$|^\d+$", re.M)
# part of speech and subject labels, with the OCR's "5." for "s." ("s. f", "v. intr.", "gastr.", "s. m. - agg.")
POS = re.compile(r"^(?:\s*(?:[-–]\s*)?(?:[s5v]\.\s?[mf]\.?|[s5]\.\s?f|v\.\s?(?:tr|intr|rifl|ass)\.?|agg\.?|avv\.?|"
                 r"pron\.?|prep\.?|cong\.?|inter\.?|escl\.?|part\.?|loc\.?|gastr\.|naut\.|itt\.|bot\.|zool\.|"
                 r"ornit\.|entom\.|med\.|mar\.|e\s+dii|sost\.?|pl\.|plur\.|sing\.|num\.|art\.|m\.|f\.)\s*)+")
COMMENT = re.compile(r"^(?:Traslato|Trasl|Vedi|V\.|Diminutivo|Accrescitivo|Dispregiativo|Usato|Usata|Detto|Dicesi|Si\s|"
                     r"Così|Cosi|Anche|Ipercorrettismo|Variante|Femminile|Maschile|Plurale|Voce|Termine|Lo stesso|"
                     r"Come|Nel|Nella|In\s|Da\s|Dal|Dalla|Etim|Specie|Sorta|Tipo|Modo|Esclamazione|Intercalare)\b")
PHRASE = re.compile(r"(?:^|[.;]\s+)([A-ZÀ-Ý'’][^.:;*\"“”()]{2,60}?)\s?:\s+([a-zà-ÿ][^.:;*\"“”()]{2,80}?)(?=[.;]|$)")


def first_italian(body):
    for sent in re.split(r"\.\s+", body):
        sent = sent.strip(" .,;-–")
        if not sent:
            continue
        if COMMENT.match(sent):
            return None  # the comment comes after the equivalents: nothing more to read
        first = re.sub(r"^[fm]\.?\s+", "", sent.split(",")[0].strip(" .;"))
        if not first[:1].isupper():   # the equivalents are capitalized; a lowercase start is a label or a misreading
            continue
        if re.search(r"[\d:]", first) or not re.fullmatch(r"[A-ZÀ-Ýa-zà-ÿ'’ ]+", first):
            continue
        if italian(first) and len(first.split()) <= 6:
            return first
    return None


rows = []
for letter in VOLUMES:
    text = gzip.open(os.path.join(RAW, letter + ".txt.gz"), "rt", encoding="utf-8", errors="replace").read()
    text = RUNNING.sub("", text)
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    freq = collections.Counter(strip(w) for w in WORD.findall(text))
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        m = HEAD.match(para)
        if not m:
            continue
        head, body = m.group(1).strip(), m.group(2)
        body = re.split(r"\betim\b\.?|\*|\^", body)[0]
        body = POS.sub("", body).strip()
        body = re.split(r"\s2\s?\.\s?-?\s", body)[0]          # only the first sense
        body = re.sub(r"^1\s?\.\s?-?\s*", "", body)
        if (len(head) >= 2 and len(head.split()) <= 3 and not re.search(r"\d", head)
                and not head.startswith(("’", "'"))):
            it = first_italian(body)
            if it and it.lower() != head.lower() and neapolitan(head, freq):
                rows.append(("nap", head, "it", it, "", 0, letter))
        for nap, it in PHRASE.findall(body):
            nap, it = nap.strip(), it.strip()
            if (italian(it) and not italian(nap) and len(it.split()) <= 8 and not COMMENT.match(nap)
                    and neapolitan(nap, freq)):
                rows.append(("nap", nap, "it", it, "", 0, letter))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
