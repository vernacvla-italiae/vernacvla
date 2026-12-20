"""Pasquale Schiappa, Dizionario dialettale mondragonese (2026; CC BY-NC-ND 4.0 on the Internet Archive):
the dialect of Mondragone (Caserta, Campania), from the OCR of the PDF. Each entry is "headword (part of
speech) Gloss. [Etymology.] Es: dialect = Italian; dialect = Italian.".

    python fetch/schiappa_mondragone.py <data> [--download]

Two kinds of pairs: (i) `es`, every "dialect = Italian" of the entries (after "Es:", "Loc:" and the like,
or inside the gloss), cut at the semicolons and periods, outside the etymologies in brackets; the Italian
side is cut at the explanation that follows a dash; pairs with digits, or whose Italian has more than 3
times the words of the dialect plus 3, are left out; the stress marks that the author writes inside
Italian words ("Inciampàre") are removed; (ii) `voce`, the headword with the first item of its
gloss (cut at the first comma or period, at most 4 words). Entries are found by "headword (part of speech)";
the OCR joins the lines, broken words ("de- gli") are mended. clean=0, group = kind and initial.
--download fetches the OCR text (one request) into raw/ (gzipped).
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = ("https://archive.org/download/dizionario-dialettale-mondragonese/"
       "Pasquale_Schiappa_Dizionario_dialettale_mondragonese_2026_djvu.txt")
W = r"[a-zàáèéìíòóùú’'‘-]+"
ENTRY = re.compile(r"(?:(?<=[.\]\)»”\"] )|^)(" + W + r"(?: " + W + r"){0,2}) \(((?:s\.|v\.|agg|avv|dim|accr|loc|"
                   r"inter|escl|pron|prep|cong|n\. ?comp|p\. ?p|part|pl\.|sup|vezz|1gg|7\.|art|num|onom|esp)"
                   r"[^)]{0,30})\)\s+")
EXPL = re.compile(r"^(?:si dice|dicesi|detto|espressione|modo di dire|riferito|usato|usata|cioè|indica)", re.I)


def text_of(raw):
    t = gzip.decompress(raw.read_bytes()).decode("utf-8", "replace")
    t = t[t.rfind("TAVOLA DELLE ABBREVIAZIONI"):]
    lines = []
    for l in t.split("\n"):
        l = l.strip()
        if not l or re.match(r"^(?:LETTERA [A-Z]|[A-Z ]+- \d+ -|=.*=|[A-Z][a-zàèéìòù’']+)$", l) or (
                l.startswith("=") and len(re.findall(r"[a-z]", l)) <= 3):
            continue  # page headers, decorations and the captions of the drawings
        lines.append(l)
    t = " ".join(lines)
    t = re.sub(r"(\w)- (\w)", r"\1\2", t)
    return " ".join(t.split())


def unstress(it):
    """The Italian without the stress marks the author puts inside words ("Inciampàre", "Àsma"): only a
    final accent is Italian spelling. The vowels the OCR doubles ("Rinfrescaare", "Chiacchieroone") are
    made single."""
    def w(m):
        x = m.group(0)
        x = x[:-1].translate(str.maketrans("àáèéìíòóùúÀÈÉÌÒÓÙ", "aaeeiioouuAEEIOOU")) + x[-1]
        return x if re.match(r"(?i)[cz]oo", x) else re.sub(r"([ao])\1", r"\1", x)
    return re.sub(r"\w+", w, undouble(it))


def undouble(s):
    """A vowel the OCR doubles with two different stress marks ("mbréèllo", "palòomme") made single."""
    return re.sub(r"(?i)([aàá][aàá]|[eèé][eèé]|[iìí][iìí]|[oòó][oòó]|[uùú][uùú])",
                  lambda m: m.group(0) if m.group(0)[0] == m.group(0)[1] else
                  next((c for c in m.group(0) if c not in "aeiouAEIOU"), m.group(0)[0]), s)


# words that the OCR puts before a headword: the tail of the etymology of the entry before ("dal lat.
# tardo pati", "humidus ùummolo") or a caption
LEAD = {"di", "da", "dal", "per", "tardo", "compositum", "longobardo", "mensis", "mensa", "nervus", "radius",
        "terrae", "humidus", "anas-", "corno", "braga", "s", "iungo", "abbottapezziénti"}


def headword(head):
    """The headword without the words the OCR puts before it, None when two headwords are run together
    ("arrecentà aratuòzzo")."""
    ws = head.split()
    while len(ws) > 1 and ws[0].lower() in LEAD:
        ws = ws[1:]
    if len(ws) == 2 and ws[0].endswith("à") and not re.match(r"[‘’']", ws[1]):
        return None
    if len(ws) == 2 and fold(ws[1]).startswith(fold(ws[0])):  # a caption or a stem before the headword
        ws = ws[1:]
    return " ".join(ws)


def fold(w):
    return w.lower().translate(str.maketrans("àáèéìíòóùú", "aaeeiioouu"))


def first_gloss(body):
    g = re.split(r"[\[.;,:(]| Es\b", body)[0].strip()
    if 0 < len(g.split()) <= 4 and re.fullmatch(r"[A-ZÀ-Ùa-zàèéìòóùú’' ]+", g) and g[0].isupper():
        return g
    return None


def examples(body):
    body = re.sub(r"\[[^\]]*\]", " ", body)
    for part in re.split(r";|(?<=[a-zàèéìòù])\.\s", body):
        if part.count(" = ") != 1:
            continue
        d, it = part.split(" = ")
        d = re.sub(r"^.*?\b(?:Es|Loc|Prov|Fras|Mod|Modo di dire|Detto)\s*\.?\s*:\s*", "", d)
        d = d.strip(" .,:;\"“”‘’'")
        it = re.split(r"\s[-–]\s|\s\(", it)[0].strip(" .,:;\"“”‘’'")
        it = re.sub(r"\)$", "", it) if it.count(")") > it.count("(") else it
        if (not d or not it or re.search(r"\d|[“”]|\b(?:sincope|af[eè]resi|dimin|plur|der)\b", d + it) or it.split()[-1] == d.split()[-1] or EXPL.match(it)
                or len(it.split()) > 3 * len(d.split()) + 3 or len(d.split()) > 25):
            continue
        yield d, it


if __name__ == "__main__":
    data = data_dir()
    out = data / "napoletano" / "schiappa-mondragone"
    raw = out / "raw" / "djvu.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read()))
    t = text_of(raw)
    ms = list(ENTRY.finditer(t))
    rows = []
    for m, n in zip(ms, ms[1:] + [None]):
        head = headword(m.group(1).strip("-’'‘ "))
        body = t[m.end():n.start() if n else len(t)]
        ini = (head or m.group(1).strip("-’'‘ "))[:1].upper()
        g = first_gloss(body)
        if head and g and fold(g) != fold(head) and g.lower() != "modo di dire":
            rows.append(("nap", undouble(head), "it", unstress(g), "", 0, "voce-" + ini))
        for d, it in examples(body):
            if fold(d) != fold(it):
                rows.append(("nap", undouble(d), "it", unstress(it), "", 0, "es-" + ini))
    print(len(ms), "entries", file=sys.stderr)
    write(out, rows)
