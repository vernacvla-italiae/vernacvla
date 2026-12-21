"""Efisio Marcialis, Vocabolari: the Sardinian-Italian vocabularies of animal names of Efisio Marcialis (Piccolo
vocabolario sardo-italiano dei principali e più comuni animali della Sardegna, 1892 and 1910; Piccolo vocabolario
sardo-italiano e repertorio italiano-sardo, fauna del Golfo di Cagliari, and its enlarged edition with the fauna
of the other seas of Sardinia), from the PDF with text of the edition by Eleonora Frongia (Centro di Studi
Filologici Sardi, Scrittori sardi, Cagliari, CUEC) on filologiasarda.eu.

    python fetch/marcialis_vocabolari.py <data> [--download]

An entry is a line at the left margin "Sardinian name[. Place] – Italian names[ – class]", continued on the lines
indented by two spaces; running heads, page numbers and the editor's footnotes (lines opening with a number) are
dropped, and the footnote calls glued to a word ("Rattapignata233") are removed. Only the three Sardinian-Italian
parts are read (the Italian-Sardinian repertorio repeats them, the lists by town at the end are mostly in Gallurese,
Sassarese, Algherese and Tabarchino). Entries labelled with a place or area outside Sardinian proper (Tempio,
Sassari, Alghero, Carloforte, Calasetta, La Maddalena, Castelsardo, Gallura, "Sett." which in Marcialis covers
the north) are left out, and so are the cross-references (Vedi, V., Idem, Id.). A headword abbreviated to its
initial ("B. fiancarbu" under "Boi") takes the first word of the last full headword with that initial, and the
same is done on the Italian side ("B. balzano" -> "Bue balzano"). The Italian side is cut at the first colon or
explanatory sentence, the class (Ins., Ucc., Pesce, Moll. ...) is dropped, and the first 3 comma-separated
names of at most 4 words are kept, one row each (the first is often the Italianised scientific name, the others
the common Italian and Tuscan ones). clean=0, group = marcialis-<part>-<n>.
--download fetches the PDF and keeps its text gzipped in raw/.
"""
import gzip, os, re, subprocess, sys, tempfile, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

URL = "http://www.filologiasarda.eu/pubblicazioni/pdf/Vocabolari/03_vocabolari.pdf"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "sardo" / "marcialis-vocabolari"
RAW = D / "raw" / "03_vocabolari.txt.gz"

if "--download" in sys.argv:
    os.makedirs(RAW.parent, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "p.pdf")
        open(pdf, "wb").write(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
        txt = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        f.write(txt)

lines = gzip.open(RAW, "rt", encoding="utf-8").read().replace("\f", "\n").split("\n")

# the Sardinian-Italian parts: from the first letter heading "A" after each title to the end of the list
TITLES = [i for i, ln in enumerate(lines) if ln.strip() == "PICCOLO VOCABOLARIO SARDO-ITALIANO"
          or ln.strip() == "PICCOLO VOCABOLARIO"]
PARTS = []
for k, t in enumerate(TITLES):
    start = next(i for i in range(t, len(lines)) if lines[i].strip() == "A")
    end = TITLES[k + 1] if k + 1 < len(TITLES) else len(lines)
    # a second "A" heading inside the part opens the Italian-Sardinian repertorio; the town lists open on "FAUNA"
    for i in range(start + 1, end):
        st = lines[i].strip()
        if st == "A" or st in ("Abbreviazioni", "FAUNA"):
            end = i
            break
    PARTS.append((start, end))

OUT_PLACES = re.compile(r"\b(Temp|Tempio|Sass|Sassari|Algh|Alghero|Carlof|Carloforte|Calasetta|Maddalena|"
                        r"Castelsardo|Gallura|Gallur|Calangianus|Aggius|Luras|Sorso|Palau|Sett|Teresa|"
                        r"Portotorres|Terranova)\b")
CLASSES = re.compile(r"^(Ins|Ucc|Moll|Mamm|Pesce|Pesci|Verme|Verm|Arac|Miriap|Rett|Anfib|Crost|Crostac|Crostaceo|"
                     r"Celent|Echin|Porif|Tunic|Mollusco|Insetto|Uccello|Rettile|Anfibio|Mammifero)\b")


def entries(a, b):
    cur = None
    for ln in lines[a:b]:
        st = ln.strip()
        if not st:
            continue
        if re.search(r"EFISIO MARCIALIS|^Piccolo vocabolario|^Prefazione", st) or re.fullmatch(r"\d{1,3}", st) \
                or re.fullmatch(r"[A-Z]", st):
            continue
        if re.match(r"^\d{1,3} \S", ln):  # editor's footnote
            if cur:
                yield cur
            cur = None
            continue
        if not ln.startswith(" ") and " – " in ln:
            if cur:
                yield cur
            cur = st
        elif ln.startswith(" ") and not ln.startswith("    ") and cur:
            cur = (cur[:-1] if cur.endswith("-") else cur + " ") + st
        else:
            if cur:
                yield cur
            cur = None
    if cur:
        yield cur


def clean(s):
    s = re.sub(r"(?<=[a-zà-ü»’'.,;:)])\d{1,3}\b", "", s)
    return re.sub(r"\s+", " ", s.replace("’", "'")).strip(" ,;.")


def italian(rest):
    rest = re.split(r"[:;]| \(| [Pp]arti\b", rest)[0]
    names = []
    for part in rest.split(" – "):
        part = part.strip()
        # an explanatory sentence after a full stop
        part = re.split(r"\.\s+(?=[A-ZÀ-Ü])", part)[0].strip(" .")
        if not part or CLASSES.match(part) or re.match(r"^(Vedi|V\.|Idem|Id\.?$|Simile|Specie)", part):
            continue
        for n in part.split(","):
            n = re.sub(r" (a|in|nel|nella) [A-Z]\w+$", "", n.strip(" .;"))
            if names and n[:1].islower():  # a continuation of the previous name ("rossa, aranciata")
                continue
            if re.match(r"^(o|e|ossia|cioè)\b", n):
                continue
            if n and not re.search(r"\d", n) and len(n.split()) <= 4 and not CLASSES.match(n):
                names.append(n)
    return names


rows = []
for p, (a, b) in enumerate(PARTS, 1):
    last_srd, last_ita = {}, {}
    for n, e in enumerate(entries(a, b)):
        e = clean(e)
        head, _, rest = e.partition(" – ")
        if re.match(r"^(Vedi|V\.)\s", rest) or rest.strip() in ("Idem", "Id"):
            continue
        head = head.strip()
        abbr = re.match(r"^([A-ZÀ-Ü])\. (.+)$", head)
        if abbr:
            if abbr.group(1) not in last_srd:
                continue
            head = abbr.group(2)
        place = ""
        m = re.match(r"^(.*?)\.\s+(.+)$", head)
        if m:
            head, place = m.group(1).strip(), m.group(2)
        if abbr:
            head = last_srd[abbr.group(1)] + " " + head
        elif head:
            last_srd[head[0]] = head.split()[0]
        if OUT_PLACES.search(place):
            continue
        if " o " in head or not re.search(r"[a-zà-ü]", head) or re.search(r"\d|\.", head):
            continue
        names = italian(rest)
        out = []
        for i, it in enumerate(names):
            m = re.match(r"^([A-ZÀ-Ü])\. (.+)$", it)
            if m:
                if m.group(1) not in last_ita:
                    continue
                it = last_ita[m.group(1)] + " " + m.group(2)
            elif i == 0 and not abbr:
                last_ita[it[0]] = it.split()[0]
            out.append(it)
        # "Palaia, Palaria" are two names, "Palaia, de arena" one ("Palaia de arena")
        heads = []
        for h in re.split(r", | e (?=[A-ZÀ-Ü])", head):
            if heads and h[:1].islower():
                heads[-1] += " " + h
            else:
                heads.append(h)
        for h in heads:
            for it in out[:3]:
                rows.append(("srd", h, "it", it, "", 0, f"marcialis-{p}-{n}"))

write(D, rows)
