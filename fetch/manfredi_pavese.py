"""Words and phrases of the Dizionario pavese-italiano coll'aggiunta delle frasi più comuni of Pietro Manfredi
(Pavia, 1874), from the OCR of the University of Michigan copy (Google scan) on the Internet Archive.

    python fetch/manfredi_pavese.py <data> [--download]

An entry is "Headword — Italian, Italian. V. cross-reference", and its phrases follow after "=" ("= Andà in
bourdel — Pagar lo scotto"); a line opening with a dash is a sub-entry whose dash stands for the headword ("— forta
— Acido nitrico" under "Acqua"). Each "Pavese — Italian" segment gives a pair: the headword with its first Italian
equivalent, a phrase with its whole Italian rendering up to the first full stop, semicolon or cross-reference.
The Italian side is kept only if every word is in the word list of napolux/paroleitaliane (so OCR-damaged Italian
goes), the Pavese side only if it is made of letters and apostrophes and has at least one word that is not an
Italian form (so that an Italian synonym read as a Pavese phrase goes). Headwords whose initial is not the one of the
alphabetical run around them (the OCR reads R as B, H or A: "Hipassà", "Begoulass") are left out. OCR errors on the Pavese side remain:
clean=0, group = headword.
"""
import gzip, os, re, sys, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "lombardo", "manfredi-pavese")
RAW = os.path.join(D, "raw")
ID = "dizionariopaves01manfgoog"
WORDS = "https://raw.githubusercontent.com/napolux/paroleitaliane/master/paroleitaliane/660000_parole_italiane.txt"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    for url, name in ((f"https://archive.org/download/{ID}/{ID}_djvu.txt", ID + "_djvu.txt.gz"),
                      (WORDS, "parole_italiane.txt.gz")):
        with gzip.open(os.path.join(RAW, name), "wb") as f:
            f.write(urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read())


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


ITA = {fold(w.strip()) for w in gzip.open(os.path.join(RAW, "parole_italiane.txt.gz"), "rt", encoding="utf-8")}
ITA |= set("il lo la i gli le un uno una di a da in con su per tra fra del dello della dei degli delle al allo alla "
           "ai agli alle dal dalla dai dagli dalle nel nello nella nei negli nelle col coi sul sulla sui e o od ed "
           "che chi non si ci vi ne mi ti".split())
WORD = re.compile(r"[^\W\d_]+", re.U)
FURN = re.compile(r"^(?:[A-Z]{1,3}|\W*\d+\W*|Google|Digiti.ed by.*|\W{1,3}|.)$")
ENTRY = re.compile(r"^([A-ZÀ-Ý][^\s—=]*(?:[ ,]+[^\s—=]+){0,5}?)\s*[—~]{1,2}\s")


def entries():
    L = [" ".join(l.split()) for l in gzip.open(os.path.join(RAW, ID + "_djvu.txt.gz"), "rt", encoding="utf-8")]
    s = next(i for i, l in enumerate(L) if l.startswith("Abachìn")) - 15
    e = next(i for i in range(len(L) - 1, s, -1) if L[i].startswith("FINE"))
    cur = None
    for l in L[s:e]:
        if not l or FURN.match(l):
            continue
        if ENTRY.match(l) and (cur is None or re.search(r"[.)!?a-zàèìòù]\s*$", cur[-1])):
            if cur:
                yield cur
            cur = [l]
        elif cur and re.match(r"[—~] ", l):
            cur.append("\n" + l)
        elif cur:
            cur.append(l)
    if cur:
        yield cur


def italian(s, first):
    s = re.split(r"\.\s|;|:|\(|\?|\bV\.|\bp\.\s?e|\bfig\b|\bcioè\b|\bdicesi\b|\bse\b|\bquando\b|\bma\b", s)[0]
    if first:
        s = s.split(",")[0]
    s = re.sub(r",\s*(?:e|o|ed|od)?$", "", s.strip(" .!")).strip(" .,!")
    if re.match(r"(?i)(?:nel|nella|nei|nelle|per|detto|dicesi|quello|quella|specie|sorta|modo)\b", s):
        return None                                                          # an explanation, not a rendering
    words = WORD.findall(s)
    if not words or len(words) > 14 or re.search(r"[^\w\s',!]", s):
        return None
    if not all(fold(w) in ITA for w in words) or re.search(r"(?<!\S)[^\Waeioèé](?!\S)", s):
        return None
    return s


def pavese(s):
    s = s.strip(" .,!")
    if not s or re.search(r"[^\w\s',!]|\d|\w[A-ZÀ-Ý]|iii|ìi|iì|\bvale\b", s) or len(WORD.findall(s)) > 12:
        return None
    if not any(fold(w) not in ITA for w in WORD.findall(s) if len(w) >= 3):
        return None
    return s


def rows():
    ents = list(entries())
    first = [fold(ENTRY.match(en[0]).group(1))[:1] for en in ents]
    for n, en in enumerate(ents):
        window = first[max(0, n - 15):n + 16]
        in_order = first[n] == max(set(window), key=window.count)   # the OCR misreads initials: Hipassà for Ripassà
        text = " ".join(en)
        text = re.sub(r"(\w)- (?=[a-zàèìòù])", r"\1", text)                  # words cut at the end of a line
        text = re.sub(r"\s(?::?=[:=]?|c?=s|=r|=\?|:=:)\s", " = ", text).replace(" ~ ", " — ").replace("’", "'")
        head = ENTRY.match(text).group(1).strip(" ,")
        first_word = head.split()[0].split(",")[0]
        lines = text.split("\n")
        segs = [(True, s) for s in lines[0].split(" = ")]
        for l in lines[1:]:
            sub = l.strip()[2:].split(" = ")
            segs.append((False, first_word + " " + sub[0] if sub[0][:1].islower() and in_order else ""))
            segs += [(False, s) for s in sub[1:]]
        for k, (main, seg) in enumerate(segs):
            parts = [p.strip() for p in re.split(r"\s[—–]\s?|\s-\s", seg)]
            if len(parts) < 2:
                continue
            is_head = main and k == 0
            if is_head and not (in_order and re.match(r"\w[a-zàèéìòóù']", head)):
                continue
            if not is_head and parts[0][:1].islower():
                continue                                                      # elliptical: "= da truppa — ..."
            pav = pavese(head.split(",")[0] if is_head else parts[0])
            it = italian(parts[1], is_head)
            if pav and it and fold(pav) != fold(it):
                yield "lmo", pav, "it", it[0].upper() + it[1:], "", 0, first_word.lower()


if __name__ == "__main__":
    print(write(D, rows()), "->", os.path.join(D, "pairs.tsv"))
