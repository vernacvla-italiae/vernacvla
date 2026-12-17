"""Tales in the Salentine dialect of Maglie (Lecce) from P. Pellizzari, "Fiabe e canzoni popolari del
contado di Maglie in Terra d'Otranto" (Maglie, 1881), each followed in the book by the editor's Italian
translation, which keeps close to the dialect word by word; OCR of the Internet Archive scan.

    python fetch/pellizzari_maglie.py <data> [--download]

The 9 tales with a "Traduzione" are taken (La musca, Nanni Orcu, Musceddi, Pecuredda, Purgineddhu,
Scazzamurreddhu, Persi, Scola de la Salamanca, Massara; the songs and riddles have only word glosses
and are left out). Footnotes (blocks that open with "(1)", "(*)" or "12.") and page numbers are
dropped, and each tale is aligned with its translation by clauses with the length-based aligner,
merged until both sides end a sentence; since the translation follows the dialect word by word,
pairs where few dialect words find a word with the same first 3 letters on the Italian side are
taken as misaligned and dropped, as are pairs where one side is over 1.6 times as long as the other.
Purgineddhu and Scazzamurreddhu are read but not kept (see SKIP).
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_chunks

d = data_dir() / "salentino/pellizzari-maglie"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "fiabe-e-canzoni-popolari-del-contado-di"
RAW = d / "raw" / "Fiabe_e_canzoni_popolari_del_contado_di_djvu.txt.gz"

# (first line of the dialect tale, first line after its translation): its "Traduzione" lies between
TALES = [
    ("NOVELLUCCIA CHE LE MAMME", "LU CUNTU DE LU NANNI ORCU -"),
    ("LU CUNTU DE LU NANNI ORCU", "NOVELLA"),
    ("CUNTU DE LI MUSCEDDI", "LU CUNTU DE LA PECUREDDA, (1)"),
    ("LU CUNTU DE LA PECUREDDA, (1)", "LU CUNTU PURGINEDDHU"),
    ("LU CUNTU PURGINEDDHU", "Traduzione dell"),
    ("CUNTU DE LU SCAZZAMBURREDDH", "CANZUNE DE MAJE"),
    ("LU CUNTU DE LI PERSI", "LA MMACULATA"),
    ("LA SCOLA DELLA SALAMANCA", "CUNTU DE LA MASSARA"),
    ("CUNTU DE LA MASSARA", "DDIVINEDDHI"),
]
NOTE = re.compile(r"^\s*(?:\(\s?[\d*]+\s?\)|\d{1,2}\s?[.)]\s|\*\s)")
PAGE = re.compile(r"^\s*[-—_=.\s]*\d{1,3}\s*[-—_=.\s]*$|^\s*\S{0,5}\s*$|Digitized by")
HEAD = re.compile(r"^[A-ZÀ-Ú'’ ,.()0-9#-]{6,}$|^\s*(?:I\s)?Traduzione\b")
TALE_END = re.compile(r"^\s*Ndivineddhu")                     # the riddle after Purgineddhu


def body(lines):
    """Text of a run of lines without footnote blocks, page numbers and headings."""
    out, note = [], False
    for l in lines:
        if PAGE.search(l):
            note = False
            continue
        if NOTE.match(l):
            note = True
        if note or HEAD.match(l.strip()):
            continue
        out.append(l.strip())
    s = "\n".join(out)
    s = re.sub(r"(\w)[-—¬]\s*\n\s*(\w)", r"\1\2", s)          # words cut at the end of a line
    s = re.sub(r"\(\s?(?:\d+|\*+|\w)\s?\)|\(\"\)", "", s)        # footnote calls
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def tales(text):
    lines = text.splitlines()
    pos = 0
    for start, end in TALES:
        i = next(k for k in range(pos, len(lines)) if lines[k].strip().startswith(start)
                 and (start != "LU CUNTU DE LU NANNI ORCU" or not lines[k].strip().endswith("-")))
        t = next(k for k in range(i, len(lines)) if re.match(r"^\s*(?:I\s)?Traduzione\s*(?:\(\*\))?\s*'?\s*I?\s*$",
                                                                lines[k]))
        e = next(k for k in range(t, len(lines)) if lines[k].strip().startswith(end))
        de = next((k for k in range(i + 1, t) if TALE_END.match(lines[k])), t)   # riddles, extra stories
        yield start.split(",")[0].replace("SCAZZAMBURREDDH", "SCAZZAMURREDDHU").title(), body(lines[i + 1:de]), body(lines[t + 1:e])
        pos = e


IT = set("il lo la gli le che di del della e non per una un con disse era mio sua suo allora quando poi "
         "perchè si ne al alla nel nella sono questo quella andò fece prese dove essi".split())
SA = set("lu li nu na de cu ca ci ddhu iddhu idda disse era meu soa sou quannu poi se ne a lla ntra sta "
         "stu ede foe sciu fice pijau ddai".split())


def cognates(dia, ita):
    """Share of the dialect words (3+ letters) that open like a word of the translation: the translation
    is word by word, so a misaligned pair scores low."""
    a = [w for w in re.findall(r"[^\W\d_]+", dia.lower()) if len(w) >= 3]
    b = {w[:3] for w in re.findall(r"[^\W\d_]+", ita.lower()) if len(w) >= 3}
    return sum(w[:3] in b for w in a) / len(a) if a else 0


def good(dia, ita):
    if not 1 / 1.6 <= len(dia) / len(ita) <= 1.6:          # one side holds an extra sentence
        return False
    c = cognates(dia, ita)
    if c < 0.2 or c < 0.34 and len(dia.split()) <= 4:
        return False
    if re.search(r"[{}<>\[\]\\|*■♦•#@%$]|\d", dia + ita):
        return False
    w = lambda s, v: sum(x in v for x in re.findall(r"[^\W\d_]+", s.lower()))  # noqa: E731
    return w(ita, IT) >= w(ita, SA) and w(dia, SA) >= w(dia, IT)


# tales whose translation does not follow the dialect clause by clause (Purgineddhu is a retelling,
# Scazzamurreddhu's ends in a Latin footnote): the aligner shifts them, so they are left out
SKIP = {"Lu Cuntu Purgineddhu", "Cuntu De Lu Scazzamurreddhu"}


def rows(raw):
    for name, dia, ita in tales(raw):
        if name in SKIP:
            continue
        for a, b in align_chunks(dia, ita):
            a, b = a.strip(" —-«»"), b.strip(" —-«»")
            if good(a, b):
                yield "sal", a, "it", b, "", 0, f"Pellizzari 1881, {name}"


if "--download" in sys.argv or not RAW.exists():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{IA}/{RAW.name[:-3]}", headers=UA)
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(req).read()))
write(d, rows(gzip.open(RAW, "rt", encoding="utf-8").read()))
