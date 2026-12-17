"""Quotations and proverbs of the Dizionario etimologico del dialetto calabrese of Giovan Battista Marzano
(1842-1902; Laureana di Borrello, Il Progresso, 1928), each Calabrian quotation with Marzano's Italian
rendering, from the ABBYY OCR of the scan on the Internet Archive.

    python fetch/marzano.py <data> [--download]

The entries quote Calabrian poets (G. Conia, V. Ammirà, M. Pane, R. Lombardi Satriani, ...) and popular
songs, printed as: the Calabrian lines, a line naming the source ("G. Conia", "(C. pop.)", "V. Gallo — Trad.
c. I"), then the Italian rendering, each block ending at a blank line; proverbs are also given inside the
entry as "Calabrian (prov. pop.), Italian." The dictionary is set in two columns, which the OCR sometimes
interleaves, so a block is kept only when (i) neither side holds the start of an entry ("Brunella, s.f."),
(ii) the two sides have a similar number of lines, and (iii) the Italian side looks more Italian than the
Calabrian one by its word endings (Calabrian has -u and -i where Italian has -o and -e), and (iv) the two
sides start and end with similar letter trigrams (cognates), which drops most pairs where one side lost
lines to the other column. The Italian rendering is prose: its line breaks (those of the column) are
removed, and pairs with page debris on either side are dropped. Other OCR errors stay:
clean=0. The Dante quotations rendered in Calabrian by V. Gallo, where the Italian side is Dante's text,
are kept as well.
"""
import gzip, json, math, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "MarzanoDizionarioEtimologicoCalabrese"
POP = re.compile(r"^\W{0,3}[({\\]?\s*(?:[CcK]\.?|Cauti|Canti|Canto|[Pp]rov\.?)\s*pop\.?\s*[)}]?\W{0,4}$")
AUTH = re.compile(r"^\W{0,2}\(?[A-Z]\.\s?[A-Z][a-zà-ù’'.]+(?:\s[A-Z][a-zà-ù’']+)?\)?\s*(?:[—–-].*)?$")
DANTE = re.compile(r"^\s*Dan\s?t\s?e\b")
ENTRY = re.compile(r"^[A-ZÀ-Ý][\w’'-]*(?:\s[\w’'-]+)?\s*,\s*(?:s\.|v\.|r\.|ag|avv|m\.|f\.|pron|prep|cong)")
INLINE = re.compile(r"(?:^|(?<=[.;:!?]\s))([A-ZÀ-Ý][^.;:()]{8,160}?)\s*\(\s*prov\.?\s*pop\.?\s*\)\s*[,.]?\s*"
                    r"([^.;()]{8,200}?)[.;]")
WORD = re.compile(r"[^\W\d_]{3,}")
U_OK = {"più", "giù", "tu", "fu", "su", "gru"}


def cite(line):
    return bool(POP.match(line) or AUTH.match(line) or DANTE.match(line))


def endings(s):
    """(share of words ending in -o/-e, share ending in -u) of a text."""
    w = [x.lower() for x in WORD.findall(s)]
    if not w:
        return 0.0, 0.0
    return (sum(x[-1] in "oeò" for x in w) / len(w), sum(x[-1] == "u" and x not in U_OK for x in w) / len(w))


def italian_side(cal, ita):
    oe_c, u_c = endings(cal)
    oe_i, u_i = endings(ita)
    return u_c > 0 and u_i < u_c / 2 and oe_i > oe_c


def grams(s):
    s = " " + " ".join(WORD.findall(s.lower())) + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def dice(a, b):
    a, b = grams(a), grams(b)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def matched(cal, ita):
    """The two sides start and end alike (cognates) and have plausible lengths: a side cut short by the
    column interleaving leaves the other starting or ending with words it does not have."""
    return (len(ita) <= 1.45 * len(cal) and dice(cal[:30], ita[:30]) >= 0.1
            and dice(cal[-30:], ita[-30:]) >= 0.1)


JUNK = re.compile(r"[|°\\^]|(?<!\S)(?:[B-DF-HJ-NP-TV-Z]|[A-Z]{2,}|\d+)(?![\w’'])")  # page debris, other column
JUNK_IT = re.compile(r"(?<![\w’'])[b-df-hj-np-tv-z](?![\w’'])")  # a stray letter: Italian has no such word


def mend(s):
    """The misreadings of l' and il that are certain (P, F, V, 1 before a vowel or an apostrophe, 11 for il),
    and words cut at a line end."""
    s = re.sub(r"(?<![\w’'])(?:[PFV1] |1 ?[’'] ?)(?=[aeiouàèéìòùAEIOU])", "l'", s)
    s = re.sub(r"(?<![\w’'])1(?=\s?[’'])", "l", s)
    s = re.sub(r"(?<=[a-zà-ù])- (?=[a-zà-ù])", "", s)  # a word cut at the end of a line
    return re.sub(r"(^|(?<=/ )|(?<=[.!?] ))11(?= [a-z])|(?<![\w’'])11(?= [a-z])",
                  lambda m: "Il" if m[1] is not None else "il", s)


def prose(s):
    """Marzano's rendering is prose: its line breaks are those of the printed column, not verse breaks, and a
    word may be cut across them."""
    s = re.sub(r"(?<=\w)[|-] (?:/ )?(?=\w)", "", s)
    return " ".join(s.replace(" / ", " ").split())


def debris(cal, ita):
    return bool(JUNK.search(cal) or JUNK.search(ita) or JUNK_IT.search(ita))


def clean(lines):
    s = " / ".join(" ".join(l.split()) for l in lines)
    s = s.replace("¬ / ", "").replace("- / ", "")
    return mend(s.strip(" /"))


def paragraphs(lines, k, step):
    """Up to 3 runs of non-blank lines from line k on (step -1 backward, 1 forward), each a list of lines;
    a run stops at a citation line, and so does the search."""
    runs, i, n = [], k, len(lines)
    while len(runs) < 3:
        blank = 0
        while 0 <= i < n and not lines[i].strip() and blank < 3:
            i, blank = i + step, blank + 1
        run = []
        while 0 <= i < n and lines[i].strip() and not cite(lines[i].strip()):
            run.append(lines[i].strip())
            i += step
        if not run:
            break
        runs.append(run[::step])
        if not (0 <= i < n) or (lines[i].strip() and cite(lines[i].strip())) or blank >= 3:
            break
    return runs


def blocks(lines):
    """(Calabrian lines, Italian lines) around each citation line: the runs of lines before and after it
    whose lengths best match (the Italian is usually a little longer), as the OCR breaks blocks with
    blank lines."""
    for k, l in enumerate(lines):
        if not l.strip() or not cite(l.strip()):
            continue
        before, after = paragraphs(lines, k - 1, -1), paragraphs(lines, k + 1, 1)
        best = None
        for a in range(1, len(before) + 1):
            cal = [x for run in before[:a][::-1] for x in run]
            if any(ENTRY.match(x) for x in cal):
                break
            for b in range(1, len(after) + 1):
                ita = [x for run in after[:b] for x in run]
                if any(ENTRY.match(x) for x in ita):
                    break
                r = sum(map(len, ita)) / max(1, sum(map(len, cal)))
                score = abs(math.log(r / 1.2))
                if best is None or score < best[0]:
                    best = (score, r, cal, ita)
        if best and 0.8 <= best[1] <= 1.8:
            yield best[2], best[3], l.strip()


def ok(cal, ita):
    if any(ENTRY.match(x) for x in cal + ita) or len(cal) > 10 or len(ita) > 12:
        return False
    if abs(len(cal) - len(ita)) > max(1, len(cal) // 3):
        return False
    return italian_side(" ".join(cal), " ".join(ita))


if __name__ == "__main__":
    data = data_dir()
    out = data / "calabrese" / "marzano"
    raw = out / "raw" / f"{ID}_djvu.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        req = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()
        files = json.loads(req(f"https://archive.org/metadata/{ID}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        raw.write_bytes(gzip.compress(req(f"https://archive.org/download/{ID}/{name}")))
    lines = gzip.decompress(raw.read_bytes()).decode("utf-8").split("\n")
    rows = []
    for cal, ita, src in blocks(lines):
        if ok(cal, ita) and matched(clean(cal), clean(ita)) and not debris(clean(cal), prose(clean(ita))):
            group = "C. pop." if POP.match(src) else re.sub(r"\s*[—–-].*", "", src).strip("() ")
            rows.append(("cal", clean(cal), "it", prose(clean(ita)), "", 0, "quotation " + group))
    text = " ".join(" ".join(lines).split()).replace("¬ ", "")
    for m in INLINE.finditer(text):
        c, i = mend(m.group(1).strip(" ,")), mend(m.group(2).strip(" ,"))
        if italian_side(c, i) and matched(c, i) and not debris(c, prose(i)):
            rows.append(("cal", c, "it", prose(i), "", 0, "proverb"))
    write(out, rows)
