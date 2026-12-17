"""Phrases of Il dialetto trentino confrontato col toscano of Lamberto Cesarini Sforza (Trento, 1895;
the author died in 1931), from the OCR of the scan on the Internet Archive.

    python fetch/cesarini_sforza.py <data> [--download]

The second part of the book ("Voci, frasi, modi proverbiali, proverbi trentini e toscani") is a list
of entries, each a Trentino word or phrase, a comma and its Tuscan equivalent with a capital
("Far e desfàr l'è tut en laoràr, Fare e disfare è tutto un lavorare."), then remarks. An entry
starts on a line that begins with a capital after a line ending a sentence; the Trentino side is the
text before the first comma (further lowercase variants are dropped), the Tuscan side the first
following comma-separated piece that starts with a capital, cut at the first semicolon or full stop.
Entries whose Tuscan is "Id." (the same word), or holds an initial standing for a repeated word
("Fori di s."), or that are single words are not kept. The OCR has errors (accents, misread
letters): a phrase is kept only if at most a third of its words occur in the other Venetian sources
of data/veneto and its Tuscan does not end on an article or a preposition (a word lost by the OCR).
No pair is clean; group is the first letter of the section and the part (I modern
Tuscan, II old Tuscan).
"""
import csv, gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "CesariniSforzaDialettoTrentino"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "veneto" / "cesarini-sforza"
RAW = D / "raw" / (ID + ".txt.gz")

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    time.sleep(1)
    RAW.write_bytes(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))

text = gzip.decompress(RAW.read_bytes()).decode("utf-8")
text = text[text.index("VOCI, FRASI, MODI PROVERBIALI"):text.index("(Traduzione del seguente brano")]

JUNK = re.compile(r"^(?:.*DIALETTO\s+TRENTINO.*|\d+|[A-Z]|[IVX]+\.?|li\.|Digitized.*|.{0,2})$")
CAP = re.compile(r"^[«\"]?[A-ZÀ-Ý]")
INIT = re.compile(r"(?<![\w'’])[A-Za-z]\.(?!\w)")
WORD = re.compile(r"[^\W\d_]+")
BAD = re.compile(r"\b(?:Id|ld|Vedi|V|vale|antiq|us|tr|trent|tose|Tose|fior|sen|aret|p\.\s*e)\b\.?")

entries, part, letter, cur = [], "I", "A", ""
for line in text.splitlines():
    s = line.strip()
    if re.match(r"^Confronto col [Tt]oscano antico", s):
        part = "II"
    if re.fullmatch(r"[A-Z]", s):
        letter = s
    if JUNK.match(s):
        continue
    if cur and CAP.match(s) and re.search(r"[.!?»]\s*\|?$", cur):
        entries.append((part, letter, cur))
        cur = ""
    if cur.endswith(("¬", "-")) and not cur.endswith(" -"):
        cur = cur[:-1] + s
    else:
        cur = (cur + " " + s).strip()
if cur:
    entries.append((part, letter, cur))


def pair(e):
    e = e.replace("’", "'").replace("|", ",")
    e = re.sub(r"\s+,", ",", e)
    pieces = [p.strip() for p in e.split(", ")]
    if len(pieces) < 2:
        return None
    tri = pieces[0].strip(" .«»\"")
    ita = next((p for p in pieces[1:] if CAP.match(p)), None)
    m = re.match(r"(.+?)\.\s+([A-ZÀ-Ý].*)$", tri)           # "Ormai l'è fata. Oramai è fatta, ..."
    if m:
        tri, ita = m.group(1), m.group(2)
    tri = re.split(r"\s+o\s+[A-ZÀ-Ý]", tri)[0]                 # "Pedàgn o Pigàgn": first form
    if not ita:
        return None
    ita = re.split(r";|\.(?:\s|$)|:", ita)[0].strip(" .«»\"")
    if len(WORD.findall(tri)) < 2 or len(WORD.findall(ita)) < 1:
        return None
    if INIT.search(tri) or INIT.search(ita) or BAD.search(ita) or BAD.search(tri):
        return None
    if re.search(r"[\d()\[\]{}<>^*~_=]", tri + ita) or tri.lower() == ita.lower():
        return None
    if any(len(w) == 1 and w.lower() not in "aeioèéàòó" for w in WORD.findall(tri + " " + ita)):
        return None                                           # a split word or a lost initial
    if re.search(r"[/»«;:.]", tri + ita) or re.search(r"\w[A-ZÀ-Ý]|\s[A-ZÀ-Ý]", tri):
        return None                                           # OCR debris: inner capitals, stray stops
    if re.search(r"[/»«]", tri + ita):
        return None
    if len(WORD.findall(ita)) > 3 * len(WORD.findall(tri)) + 2:   # an explanation, not an equivalent
        return None
    return tri, ita


# Words of the Venetian and Trentino sides (and their Italian) of the other sources in data/veneto, to tell a
# phrase from OCR debris: a phrase with more than a third of its words unknown there is left out.
csv.field_size_limit(1 << 30)
KNOWN = set()
for f in sorted(D.parent.glob("*/*.tsv")):
    if f.parent != D:
        for r in csv.reader(open(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(r) > 3:
                KNOWN.update(WORD.findall((r[1] + " " + r[3]).lower()))
END = re.compile(r"\b(?:il|lo|la|i|gli|le|un|una|di|de|a|in|con|da|per|e|o|nè|né|ne|del|al|buon)$", re.I)


def plausible(tri, ita):
    words = WORD.findall(tri.lower())
    return 3 * sum(w not in KNOWN for w in words) <= len(words) and not END.search(ita)


rows = []
for part, letter, e in entries:
    p = pair(e)
    if p and plausible(*p):
        rows.append(("vec", p[0], "it", p[1], "", 0, f"{part}-{letter}"))
counts = write(D, rows)
print(len(entries), "entries,", sum(counts.values()), "pairs", file=sys.stderr)
