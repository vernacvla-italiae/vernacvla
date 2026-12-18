"""Alberto Favara, Canti della terra e del mare di Sicilia (Milano, Ricordi; volumes 1-2, 1907 and 1921, and volume 3,
1954, chosen by Ottavio Tiby from Favara's collection): Sicilian folk songs (canzuni, nnínnari, abbanniati, work
songs) collected by Favara in the villages of western Sicily, each printed as a poem in Sicilian followed by a
literal Italian prose translation ("Passu di notti e ti salutu, strata, / Cu 'na vampa a lu cori e vuci ardita." /
"Passo di notte e ti saluto, strada, col cuore in fiamme e la voce ardita."), and then set to music; from the OCR of
the Internet Archive scans.

    python fetch/favara_canti.py [<data>] [--download]

The text lines of the OCR (the music and the syllables under the notes are dropped: lines with many digits, few
letters or words cut by " - " or " . ") are read as runs; a run of Sicilian lines followed by a run of Italian lines
is a song. The Italian is joined and cut into clauses at the punctuation and Favara's glosses in brackets ("(una
fanciulla)") are dropped; when there is a clause for each line or for each couplet and every line or couplet shares
enough letter trigrams with its clause, a pair is a line or a couplet, otherwise the whole song (up to 10 lines,
joined by " / "), kept only if its two sides share enough letter trigrams; the OCR tail of the Italian is cut and 6
songs whose sides do not match line for line are left out. The OCR errors stay and the translation is close but not
word for word: clean=0; group = favara-<volume>-<line of the OCR>.
"""
import gzip, re, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VOLS = {"1-2": "https://archive.org/download/cantidellaterrae00fava/cantidellaterrae00fava_djvu.txt",
        "3": "https://archive.org/download/cf-005443076/CF005443076_Images_djvu.txt"}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "siciliano" / "favara-canti"
RAW = OUT / "raw"


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for vol, url in VOLS.items():
        fn = RAW / f"vol{vol}_djvu.txt.gz"
        if not fn.exists():
            time.sleep(1)
            fn.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                                                timeout=300).read()))


SCN = {"lu", "li", "nun", "chi", "ca", "cu", "pi", "pri", "ci", "nni", "'nta", "’nta", "cchiù", "chiù", "jeu",
       "jéu", "iu", "ju", "tia", "sugnu", "avi", "comu", "quannu", "cori", "dda", "idda", "iddu", "unni", "'u", "’u",
       "ccà", "ddà", "puru", "sempri", "vui", "nui", "stu", "'na", "’na", "'un", "’un", "nè", "su'", "su’"}
IT = {"il", "lo", "gli", "che", "non", "con", "della", "del", "dei", "delle", "per", "sono", "io", "più", "quando",
      "come", "questo", "questa", "dove", "mio", "ed", "nel", "nella", "al", "alla", "poi", "così", "una", "un", "le"}


def lang(line):
    w = re.findall(r"[\w'’]+", line.lower())
    s = sum(x in SCN for x in w) + sum(len(x) > 2 and x.endswith("u") for x in w)
    i = sum(x in IT for x in w) + sum(len(x) > 2 and x.endswith(("o", "e")) for x in w)
    return "scn" if s > i else "it" if i > s else ""


def textline(t):
    """A line of the poem or of the translation, not music, syllables under the notes, headings or captions."""
    if len(t) < 12 or re.search(r"\d", t) or t.isupper():
        return False
    if sum(c.isalpha() for c in t) < 0.75 * len(t.replace(" ", "")):
        return False
    toks = t.split()
    bad = sum(bool(re.search(r"[\]\[|\\{}]", x)) or (len(x) > 1 and x.isupper()) or
              (len(x) == 1 and x.lower() not in "eaoèiu") for x in toks)
    if bad >= 0.3 * len(toks):
        return False  # OCR of the music ("MIS À si La] CES")
    if re.search(r"\s[-._]\s|\w-\s\w|\w\s-\w|\w\.\w", t.rstrip(" -_.")):
        return False  # syllables under the notes ("Sut . ta li to' fi - ne")
    if re.match(r"(Modo|Canto|Ninna|Lavandaie|Processione|Tutti i diritti)\b", t):
        return False
    return True


def songs(lines):
    """[(sicilian lines, italian text, line number)]: a run of Sicilian lines followed by a run of Italian lines,
    the runs allowed to have up to 3 other lines (blanks) between their lines."""
    out, cur, gap = [], [], 0
    for n, raw in enumerate(lines):
        t = raw.strip()
        if not t:
            gap += 1
            continue
        if textline(t) or (cur and cur[-1][2] == "it" and re.match(r"^[a-zà-ù(]", t) and len(t) > 3):
            if gap > 3:
                cur = []
            la = lang(t) if not (cur and cur[-1][2] == "it" and re.match(r"^[a-zà-ù(]", t)) else "it"
            cur.append((n, t, la or (cur[-1][2] if cur else "")))
            gap = 0
        else:
            gap += 4 if len(t) > 3 else 1
            if gap > 3 and cur:
                out += split(cur)
                cur = []
    if cur:
        out += split(cur)
    return out


def split(run):
    res, k = [], 0
    while k < len(run):
        s = []
        while k < len(run) and run[k][2] == "scn":
            s.append(run[k]); k += 1
        i = []
        while k < len(run) and run[k][2] == "it":
            i.append(run[k]); k += 1
        if len(s) >= 2 and i:
            res.append(([x[1] for x in s], join([x[1] for x in i]), s[0][0]))
        if not s and not i:
            k += 1
    return res


def join(lines):
    t = " ".join(lines)
    t = re.sub(r"(\w)\s?[-_]\s+(\w)", r"\1\2", t)  # words broken at the end of a line
    t = re.sub(r"\s*\([^)]*\)", "", t)  # Favara's glosses
    t = re.sub(r"\s*\W{0,2}\s*\d{5,}.*$", "", t)  # plate number of the publisher at the foot of the page
    return re.sub(r"\s+([,.;:!?])", r"\1", re.sub(r"\s+", " ", t)).strip()


def tri(s):
    s = re.sub(r"\s+", " ", re.sub(r"[^a-zàèéìòù ]", "", s.lower()))
    return {s[i:i + 3] for i in range(len(s) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b) or 1)


# songs whose Italian does not follow the Sicilian line for line (extra or repeated lines on one side, checked by eye)
MISMATCHED = ("Trapani pigghia", "Ca di livanti", "Di li biddizzi", "Lu sabbatu la notti", "’Nta’stu curtigghiu",
              "Luntanu l’aiu")


def tail(t):
    """The Italian without the OCR tail: an upper-case heading after " | " and short tokens after the last sentence ("... signoria.
    j", "... calamita. o I. te\"")."""
    head, bar, rest = t.rpartition(" | ")
    if bar and not re.search(r"[a-zà-ù]{3}", rest):
        t = head  # a heading of the next song ("| A LA SALITANA")
    t = t.replace(" | ", " ").strip()
    while True:
        m = re.match(r"(.*[.!?»;:,])\s+(.+)$", t)
        if not m or not all(sum(c.isalpha() for c in x) <= 2 for x in m.group(2).split()):
            return t
        t = m.group(1)


def good(a, b, d):
    return dice(a, b) >= d and 0.6 <= len(b) / len(a) <= 1.8


def rows():
    for vol in VOLS:
        lines = gzip.decompress((RAW / f"vol{vol}_djvu.txt.gz").read_bytes()).decode("utf-8").splitlines()
        for scn, it, n in songs(lines):
            segs = [c.strip() for c in re.split(r"(?<=[.;:!?»])\s+", it) if c.strip()]
            scn = [re.sub(r"\s+", " ", l).strip() for l in scn]
            pieces = []
            if len(segs) == len(scn):
                pieces = [([a], b) for a, b in zip(scn, segs)]  # a clause for each line
            elif 2 * len(segs) == len(scn):
                pieces = [(scn[2 * k:2 * k + 2], b) for k, b in enumerate(segs)]  # a clause for each couplet
            if not pieces or not all(good(" / ".join(a), b, 0.25) for a, b in pieces):
                pieces = [(scn, it)] if len(scn) <= 10 else []  # the whole song, when the clauses do not match
            for xa, b in pieces:
                a, b = " / ".join(xa), tail(b)
                if a.startswith(MISMATCHED):
                    continue
                if good(a, b, 0.3 if len(xa) > 2 else 0.25):
                    yield "scn", a, "it", b, "", 0, f"favara-{vol}-{n}"


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(OUT, rows())
