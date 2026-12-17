"""Italo-Greek proverbs of G. Rohlfs, "Italogriechische Sprichwörter in linguistischer Konfrontation mit
neugriechischen Dialekten" (München, BAdW, Sitzungsberichte 1971,4), distributed by the BAdW as PDF under
CC BY, from the text layer of the PDF.

    python fetch/rohlfs_sprichwoerter.py <data> [--download]

Rohlfs took 500 proverbs current in southern Italy and had them translated, as literally as possible,
in the Greek of Bova (Rochudi, Chorio di Rochudi, Gallicianò) and in the Griko of the Salento
(Calimera, Sternatia, Martano, Zollino, Corigliano), and then in Demotic and four Greek dialects.
Each proverb is a centred Italian heading ("2. A cavallo donato non si guarda in bocca") followed by
numbered lines: line 2 is the Bova version, line 3 the Salentine one (both grk); the other lines
(Demotic, Crete, Mani, Cyprus, Tsakonian) are left out. The text layer mixes Greek and Latin letters:
Greek look-alikes inside Rohlfs' Latin transcription are mapped back to Latin, a capital S (his δ)
becomes δ and "&" or "-9-" become θ; lines that keep other Greek letters, digits or OCR debris are
dropped, and so are those with "cl" (the OCR of d), "ii" (of û), ï or two accents in a word ("ossoííe", but
"trâttespè-tes" before an enclitic); the umlauts are the OCR of Rohlfs'
circumflex (känni, kânni). On the Italian side, words split by the OCR are rejoined and c read as e when that
gives a word of the other sources ("cuorc"). Footnote numbers glued to words and the references "(b)",
"v. TNC 375" are removed.
"""
import gzip, os, re, subprocess, sys, tempfile, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write  # noqa: E402
from _periodvocab import italian_lexicon  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "003031254"
d = data_dir() / "griko/rohlfs-sprichwoerter"
RAW = d / "raw" / f"{ID}.txt.gz"

HEAD = re.compile(r"^\s{4,}\.?\s*(\d{1,3})\s?\.?\s+([A-ZÈÀ].*)$")
ITEM = re.compile(r"^\s*([1-7])\s?\.\s(.*)$")
FOOT = re.compile(r"^\s*\d{1,3}a?\s+\S")               # footnote "  26 Aus σκιάδιον."
PAGE = re.compile(r"^\s*(\d+\s+Texte|Texte\s+\d+|\d+\*|ι?\d*\s*Texte)\s*$")
LOOK = str.maketrans({"ά": "á", "έ": "é", "ί": "í", "ό": "ó", "ύ": "ú", "ϊ": "i", "ΐ": "í", "ΰ": "ü",
                      "ε": "e", "ο": "o", "ι": "i", "ν": "v", "η": "n", "Γ": "r", "τ": "t", "κ": "k",
                      "α": "a", "μ": "m", "ρ": "p", "ϑ": "θ", "Ι": "l"})
NAMES = {"Andria", "Andréa", "Marina", "Kristo", "Kristù", "Roma", "Pâska", "Annuntsiata", "Annuntsiäta",
         "Annuntsiâta", "Martinu", "Martino", "Lluppiu", "Petro", "Maria", "Mattèo", "Vüa", "Vûa", "Derento"}
CAP = {"S": "δ", "E": "χ", "R": "χ", "H": "χ", "O": "θ"}   # OCR of Rohlfs' δ, χ, θ at word start
GREEK_OK = set("δθχγ")
FIX = {"corne": "come", "terne": "teme", "undo": "nudo", "sate": "sale", "delia": "della", "alia": "alla",
       "ctel": "del", "raondo": "mondo", "Tinverno": "l’inverno", "stram atura": "stramatura", "c e": "c’è",
       "Prim a": "Prima"}                                # OCR misreadings of the Italian
UML = str.maketrans("äöüë", "âôûê")                      # the OCR of Rohlfs' circumflex (kânni, känni)
ACC = "áéíóúàèìòùâêîôû"
LEX = None                                               # Italian word counts of the other sources in data/


def known(w):
    return LEX[w.lower()] >= 3


def mend(s):
    """Rejoins words the OCR split ("stram atura", "Un a gocciola") and reads c for e in unknown words ("cuorc")."""
    ws = s.split(" ")
    out = []
    for w in ws:
        if out and re.fullmatch(r"[^\W\d_]+", out[-1]) and re.fullmatch(r"[^\W\d_]+", w) and known(out[-1] + w) and (
                not known(out[-1]) or not known(w) or (len(out) == 1 and out[-1] in ("Un", "No") and len(w) == 1)):
            out[-1] += w
            continue
        m = re.fullmatch(r"([^\W\d_]+)(\W*)", w)
        if m and not known(m[1]):
            alt = [v for i, c in enumerate(m[1]) if c == "c" and known(v := m[1][:i] + "e" + m[1][i + 1:])]
            w = alt[0] + m[2] if alt else w
        out.append(w)
    return " ".join(out)


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "s.pdf")
        req = urllib.request.Request(f"https://publikationen.badw.de/de/{ID}/{ID}.pdf", headers=UA)
        with urllib.request.urlopen(req) as r, open(pdf, "wb") as f:
            f.write(r.read())
        txt = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, check=True).stdout
    with gzip.open(RAW, "wb") as f:
        f.write(txt)


def italian(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = re.split(r"\s\S?\.\s(?=\S*[\u0370-\u03ff])", s)[0]   # line 1 (Demotic) run into the heading
    s = re.sub(r"^([B-DF-HJ-NP-Z]) ([a-z’'])", r"\1\2", s)   # "L a volpe", "D i sabato", "V ale"
    s = re.sub(r"^A l\b", "Al", s)
    s = s.translate(str.maketrans("öôâ", "òòà"))
    s = re.sub(r"[éè](?=\w)", "e", s)                       # accents the OCR put inside words
    s = re.sub(r"^II\b", "Il", s)
    s = re.sub(r"^U na\b", "Una", s)
    s = re.sub(r"\bAile\b", "Alle", s)
    s = re.sub(r"\bm (?=[a-z])", "m", s)                   # "m angia"
    s = re.sub(r"\b1[ε’*'] ?(?=\w)", lambda m: "le " if m.group(0)[1] == "ε" else "l’", s)
    s = s.replace("Γ ", "l’").replace("Γ", "l’").replace("ü", "ù").replace(" ’", "’").replace("’ ", "’")
    s = re.sub(r"(?<=[a-z])8|8(?=[a-z])", "e", s).replace("ε", "e")
    s = re.sub(r"\behe\b", "che", s)
    s = re.sub(r"\b(%s)\b" % "|".join(FIX), lambda m: FIX[m.group(1)], s)
    s = mend(s)
    s = re.sub(r"\.?\s*\d+a?$", "", s)                    # footnote number at the end
    s = re.sub(r"(?<=[^\W\d])\d+a?\b", "", s)            # footnote numbers glued to words
    s = s.strip(" .;:")
    if re.search(r"[\d\u0370-\u03ff^|■•£]|[a-z][A-Z]", s):
        return None
    return s


def dialect(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s*[;,]?\s*v\.\s.*$", "", s)             # "; v. TNC 375", "v. Morosi 79"
    s = re.sub(r"\s*\([a-e](?:,\s?[a-e])*\)\s*\.?\s*$", "", s)   # place letter "(b)"
    s = re.sub(r"(?<=[^\W\d])\d+a?\b", "", s)            # footnote numbers glued to words
    s = re.sub(r"\s*\(\s?[a-e]\.?\s?\)", "", s)
    s = re.sub(r"-?&-?|-9-", "θ", s).translate(LOOK).translate(UML).replace("x", "χ")
    s = re.sub(r"\b[A-Z]\w*", lambda m: m.group(0) if m.group(0) in NAMES
               else CAP.get(m.group(0)[0], "#") + m.group(0)[1:], s)
    s = s.strip(" .;:")
    if re.search(r"\d|[\^|■•\]\[{}*'/%]|\s[a-zA-Z]\s[a-zA-Z]\s[a-zA-Z]\s|cl|ii", s):   # "cl" for d, "ii" for û
        return None
    if any("Ͱ" <= c <= "Ͽ" and c not in GREEK_OK for c in s):
        return None
    if "#" in s or re.search(r"\w[A-Z]", s):              # other capitals: OCR debris
        return None
    s = re.sub(r"\béχí\b", "éχi", s)
    if re.search(r"[ïî<>]| \w$|\w\)|\)\w", s):
        return None
    if any(sum(c in ACC for c in w) > 1 for w in re.findall(r"\w+\b(?!-)", s)):
        return None                                      # two accents in a word ("ossoííe"): OCR debris
    return s


def proverbs(text):
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if HEAD.match(l) and HEAD.match(l).group(1) == "1"
                 and "Abito" in l)
    end = next(i for i in range(start, len(lines)) if "IN D IC E S" in lines[i] or "INDICES" in lines[i])
    cur, it, items, last, expect, broken = None, [], {}, None, 1, set()
    for l in lines[start:end]:
        if not l.strip() or PAGE.match(l):
            last = None if not l.strip() else last
            continue
        h = HEAD.match(l)
        if h and expect <= int(h.group(1)) <= expect + 2:   # next proverb heading (1-2 may be lost)
            if cur and cur not in broken:
                yield cur, " ".join(it), items
            cur, it, items, last = int(h.group(1)), [h.group(2)], {}, "it"
            expect = cur + 1
            continue
        m = ITEM.match(l)
        if m and cur:
            last = int(m.group(1))
            if last in items or any(k > last for k in items):   # numbering restarts: a heading was lost
                broken.add(cur)
            items[last] = m.group(2)
            continue
        if FOOT.match(l) and not l.startswith("    "):
            last = None
            continue
        if last == "it" and not items:
            it.append(l)
        elif isinstance(last, int) and l.startswith(" ") and l.strip()[:1].islower():
            items[last] += " " + l
        else:
            last = None
    if cur and cur not in broken:
        yield cur, " ".join(it), items


def rows():
    global LEX
    LEX = italian_lexicon(d.parent.parent, [d])
    text = gzip.open(RAW, "rt", encoding="utf-8").read()
    for n, it, items in proverbs(text):
        ref = italian(it)
        if not ref:
            continue
        for k, place in ((2, "Bova"), (3, "Salento")):
            if k in items and (t := dialect(items[k])):
                yield "grk", t, "it", ref, "", 0, f"Rohlfs 1971 n. {n} ({place})"


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(d, rows())
