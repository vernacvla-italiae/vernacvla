"""Calabrian clauses of the Fiabe e novelle calabresi of Letterio Di Francia (Torino, Chiantore, 1935, 2nd ed.,
parts I-II and III; Di Francia, 1877-1940), each with the Italian rendering that Di Francia gives in a footnote,
from the OCR of the two scans of the Biblioteca Pubblica di Davoli on the Internet Archive.

    python fetch/difrancia_fiabe.py <data> [--download]

The tales are in the dialects of the province of Reggio (Palmi first); a marker "(n)" in the text sends to the
footnote "(n) rendering" at the foot of the page, which translates the clause that ends at the marker ("e allura
tu nci cerchi ncarchi dunu (3)" ... "(3) allora tu gli chiedi qualche dono"). The start of the clause is not
marked: it is taken at a punctuation mark, a dash or the previous marker, choosing among these the start whose
word count is nearest to that of the rendering and whose letter trigrams agree best with it; a pair is kept only
if the two word counts are within a factor 1.5 (1-word glosses: the word before the marker). Notes that explain
rather than translate (cioè, dal greco, per dire, ...) and notes with bibliographic matter are left out, and so
is what follows a colon, a semicolon or a full stop in a note ("matrigna: dell'uso comune"). clean=0, group = part:page block.
"""
import gzip, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
OUT = data_dir() / "calabrese" / "difrancia-fiabe"
VOLS = {"I-II": ("difranciafiabenovellecalabresiprimasecondaparte",
                 "DiFranciaFiabeNovelleCalabresiPrimaSecondaParte_djvu.txt"),
        "III": ("difranciafiabenovellecalabresiterzaparte", "DiFranciaFiabeNovelleCalabresiTerzaParte_djvu.txt")}

NUM = r"(?:\d{1,2}|[Il]|I\s?I|l\s?l|1\s?l)"
MARK = re.compile(r"\(\s?(" + NUM + r")\s?\)")
NOTE = re.compile(r"^\s*\(\s?(" + NUM + r")\s?\)\s*(.*)$")
FURNITURE = re.compile(r"^\s*(?:\d+\s*-\s*Fiabe e novelle calabresi\.?|FIABE E NOVELLE CALABRESI|LETTERIO DI FRANCIA"
                       r"|PREFAZIONE|[IVXL\d]{1,4}|\W{0,3})\s*$")
EXPLAIN = re.compile(r"(?i)\bcio[eè]\b|\bdal(?:l')? ?(?:greco|latino|arabo|francese|spagnolo)|\bper dire\b|"
                     r"\bsenso\b|\bsignific|\bforma\b|\bvoce\b|\bcfr\b|\bvedi\b|\bv\.|\bpag\.|\bp\.\s?\d|\bdetto\b|"
                     r"\bdicesi\b|\bsi dice\b|\bnell'uso\b|\bdell'uso\b|\blocale\b|\bmoneta\b|\bvale\b|\bsta per\b|"
                     r"\bracconto\b|\bnovell|\bvariante|\bversione\b|\bscherz|\bironic|\bsott\.|\bsottint|"
                     r"\bpronunzia|\bgiacch|\bavvien|\bprovincia|\bpossessiv|\bdesinenz|\bgenere\b|\biperbol|\bevidente|\bpropr|\beufemi|\bplurale\b|\bsingolare\b|\bdialett|\bcalabres|\bPitr|\bImbriani|\bRiv|\bArch|\d|[«»\"\[\]=*]")
WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?", re.U)
CUT = set(".;:!?—«»()")


def num(s):
    s = s.replace(" ", "")
    return {"I": 1, "l": 1, "II": 2, "ll": 2, "1l": 11}.get(s, None) if not s.isdigit() else int(s)


def download():
    raw = OUT / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    for vol, (ident, name) in VOLS.items():
        p = raw / (ident + ".txt.gz")
        if p.exists():
            continue
        req = urllib.request.Request(f"https://archive.org/download/{ident}/{name}", headers=UA)
        p.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=300).read()))
        time.sleep(1.1)


def clean(s):
    s = s.replace("’", "'").replace("‘", "'").replace("¬", "")
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\bnei\b", "nci", s)                  # the OCR reads "nci" (to him/her) as "nei"
    return s.strip()


def blocks(text):
    """Yield (body, notes) per page: body text with markers, notes {n: rendering}."""
    body, notes, last = [], {}, None
    for line in text.split("\n"):
        if FURNITURE.match(line):
            last = None if not line.strip() else last
            continue
        m = NOTE.match(line)
        if m and num(m[1]) is not None:
            n = num(m[1])
            if n == 1 and notes:
                yield " ".join(body), notes
                body, notes = [], {}
            notes[n] = m[2]
            last = n
            continue
        if last is not None:                          # a note wrapped onto the next line
            notes[last] += " " + line
            continue
        if notes:                                     # body of the next page
            yield " ".join(body), notes
            body, notes = [], {}
        body.append(line)
    if notes:
        yield " ".join(body), notes


def trigrams(s):
    s = " " + re.sub(r"[^\w ]", "", s.lower()) + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def sim(a, b):
    ta, tb = trigrams(a), trigrams(b)
    return 2 * len(ta & tb) / (len(ta) + len(tb) or 1)


def rendering(note):
    note = clean(re.sub(r"(\w)[-¬]\s+(\w)", r"\1\2", note))
    note = re.split(r"[:;]|\. ", note)[0].strip(" .,;!?")
    if not note or "(" in note or EXPLAIN.search(note) or re.search(r"[^\w\s',.;!?()-]", note):
        return None
    return note


def pairs(body, notes):
    body = clean(re.sub(r"(\w)[-¬]\s+(\w)", r"\1\2", body))
    toks = re.findall(r"\(\s?" + NUM + r"\s?\)|[^\W\d_]+(?:'[^\W\d_]*)?|'|[^\w\s]", body)
    prev = 0
    for i, t in enumerate(toks):
        m = MARK.fullmatch(t)
        if not m:
            continue
        n, start_min = num(m[1]), prev
        prev = i + 1
        it = rendering(notes.get(n, ""))
        if not it:
            continue
        ni = len(WORD.findall(it))
        parts = it.split(",")
        if len(parts) > 1 and all(len(WORD.findall(p)) <= 2 for p in parts):
            ni = len(WORD.findall(parts[0]))           # synonyms of one word: "battere, picchiare"
        starts = [j + 1 for j in range(start_min, i) if toks[j] in CUT or MARK.fullmatch(toks[j])
                  or (toks[j] == "," and ni > 2)] + [start_min]
        best = None
        for s in set(starts):
            span = [w for w in toks[s:i] if WORD.fullmatch(w) or w in ",'!?"]
            words = [w for w in span if WORD.fullmatch(w)]
            if not words:
                continue
            if ni <= 2:
                words, span = words[-ni:], words[-ni:]
            nd = len(words)
            if not (ni / 1.5 <= nd <= ni * 1.5):
                continue
            text = re.sub(r" ([,!?])", r"\1", " ".join(span)).replace(" ' ", "'").strip(" ,")
            key = (abs(nd - ni) / ni - sim(text, it), )
            if best is None or key < best[0]:
                best = (key, text)
        if best and (ni <= 2 or sim(best[1], it) >= 0.2):
            yield best[1], it


def main():
    if "--download" in sys.argv:
        download()
    rows = []
    for vol, (ident, _) in VOLS.items():
        text = gzip.decompress((OUT / "raw" / (ident + ".txt.gz")).read_bytes()).decode("utf-8", "replace")
        text = re.sub(r"[ \t]+", " ", text)
        for k, (body, notes) in enumerate(blocks(text)):
            for cal, it in pairs(body, notes):
                if cal.lower() == it.lower() or cal.isupper() or re.search(r"(?<=\S )[A-Z]\b|\b\w\b,", cal):
                    continue
                rows.append(("cal", cal[0].upper() + cal[1:], "it", it[0].upper() + it[1:], "", 0, f"{vol}:{k}"))
    write(OUT, rows)


if __name__ == "__main__":
    main()
