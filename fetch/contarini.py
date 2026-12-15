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
share most phrases). clean=0, group = headword.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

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
BAD = re.compile(r"[\d{}\[\]<>|■=*•♦\\/^~#%&@_«»\"$]|\bV\s*\.|\bcioè\b|\bterm\b")
END = re.compile(r"\s(?:il|lo|la|le|gli|i|di|da|de|in|a|e|o|ad|per|con|su|un|una|del|della|al|alla|che)$")
FRAG = re.compile(r"(?i)(?:de|del|dei|dela|de la|da|dal|a|al|in|co|col|con|per|el|la|i|le|un|una|sul|su)\b")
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
    if ven.lower() == it.lower() or not re.search(r"\w{3}", it) or re.match(r"[-—–]", ven):
        return None
    return ven[0].upper() + ven[1:], it


texts = [read(i) for i in IDS]
words = [set(WORD.findall(t.lower())) for t in texts]
rows = []
for k, text in enumerate(texts):
    other = set().union(*(w for j, w in enumerate(words) if j != k))
    for head, item, dash in pairs(text):
        p = split(head, item, dash)
        if p and all(w in other for w in WORD.findall((p[0] + " " + p[1]).lower())):
            rows.append(("vec", p[0], "it", p[1], "", 0, head))
write(D, rows)
