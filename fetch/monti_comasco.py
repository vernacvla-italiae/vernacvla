"""Headwords and phrases of the Vocabolario dei dialetti della città e diocesi di Como of Pietro Monti (Milano,
1845, with the Appendice / Saggio di vocabolario della Gallia Cisalpina e celtico of 1856, public domain), from the
OCR of the Google scan on the Internet Archive.

    python fetch/monti_comasco.py <data> [--download]

An entry is "Headword. [place labels.] Italian gloss[, synonyms]. etymology, documents ..." ("Abót. V. T.
Abbastanza.", "Albergadóo. Albergatore."), and some entries quote a phrase "nella frase: Lombard, Italian"
("nella frase: Acca fam, non ho fame"). The place labels (Val. T. Valtellina, Pose. Poschiavo, Can. T. canton
Ticino, Bo. Bormio, ...) are dropped; entries marked as old words (V. A.) or quoted from medieval documents,
cross references ("V. Barsela") and the etymological lines of the Celtic glossary are left out. The Italian side
is the first gloss, kept only if every Italian word of three letters or more occurs on the Italian side of the
northern dictionaries already in data/ (read at run time); headwords printed in small capitals, which the OCR
mangles ("AcQDiROEU"), are kept only when the whole word is in one case. Glosses ending in a preposition or an article (cut by
the OCR), place names (no. pr.) and Lombard words with "ii" or with an ending rare in the other Lombard folders
("broecd", "taif") are dropped. A headword is kept only if it is like its
gloss (character similarity 0.5 or more) or another Lombard dictionary in data/ glosses the same word with a word of
the gloss, since the OCR often breaks short headwords and pairs them with the wrong gloss; the final accent that the
OCR drops from infinitives is restored ("salda" / "saldare" -> "saldà"), and both sides are lowercase. The OCR has
errors, so the pairs are not clean (clean=0), lang lmo (Como, Lario, Valtellina, Ticino valleys), group = the OCR
line of the entry.
"""
import collections, difflib, glob, gzip, os, pathlib, re, sys, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "vocabolariodeid00montgoog"
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.U)
# place and source labels between the headword and the gloss (with the OCR's Y for V and Gan for Can)
PLACE = set("Val Yal Vai T V Y Pose Poso Bo Bu Can Gan Bel Tr P Tal M Tir Ag Alb Rab Man Lev Rog Br Ber Bl Liv "
            "Anz Mal Isl Cr Crem Mil Piem Bres Si St Co Ar Med Nov Dti His Ped Cal Mont Gr".split())
FOREIGN = set("Cai Irl La Lat Gal Ted Sp Fr Tose Tosc In Ingl Corn Coro Ar Eb San Teu Prov Gr Ven Pad Parm Mod "
              "Boi Mant Pav Reg It Ital Vo Df Gl Voc".split())
HEAD = re.compile(r"^([A-ZÀ-Ý][A-Za-zÀ-ÿ'’]{0,24}(?:,\s[A-ZÀ-Ýa-zà-ÿ][A-Za-zÀ-ÿ'’]{0,24})?)\.\s+(.+)")
LAB = re.compile(r"^([A-Z][a-z]{0,4})\.\s?")
SHORT = set("a e o i è è il lo la le gli di da in su un ne ci si mi ti va fa al ai col coi del dal nel per no".split())
STOP = set("dial voc cioè id gloss nota es lat cosi così ved vedi sec an anno".split())
HW_OK = re.compile(r"[a-zàáèéìíòóùúüöç'’]+")


def lines(raw):
    src = gzip.open(raw, "rt", encoding="utf-8").read().split("\n")
    # the dictionary and its supplement, then the appendix of 1856 (the Italian index and the Celtic
    # glossary in between are left out)
    start = next(i for i, l in enumerate(src) if l.startswith("Abarsàch."))
    end = next(i for i, l in enumerate(src) if i > start and l.strip() == "SAGGIO")
    app = next(i for i, l in enumerate(src) if l.startswith("A.  A  (preposizione"))
    return [(i + 1, " ".join(l.split())) for i, l in enumerate(src) if start <= i < end or i >= app]


def entries(ls):
    """(line number, headword, rest of the entry) for every line that opens an entry."""
    out, cur, prev = [], None, "."
    for no, l in ls:
        m = HEAD.match(l)
        if m and re.search(r"[.)!?:»]\W*$|^\W*$", prev):
            if cur:
                out.append(cur)
            cur = [no, m.group(1), m.group(2)]
        elif cur and l:
            cur[2] = re.sub(r"(\w)[-¬]$", r"\1", cur[2]) + ("" if cur[2].endswith(("-", "¬")) else " ") + l
        if l:
            prev = l
    if cur:
        out.append(cur)
    return out


def bare(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))


def similar(a, b):
    return difflib.SequenceMatcher(None, bare(a), bare(b)).ratio()


def accent(hw, it):
    """The OCR drops the final accent of the infinitives: "salda" / "saldare" is "saldà"."""
    if hw.endswith("a") and it.endswith("are") or hw.endswith("i") and it.endswith("ire"):
        return hw[:-1] + {"a": "à", "i": "ì"}[hw[-1]]
    return hw


def headword(h):
    h = h.split(",")[0].replace("’", "'")
    first, rest = h[0], h[1:]
    if rest and not (rest == rest.lower() or rest == rest.upper()):
        return None                                   # small capitals mangled by the OCR
    h = (first + rest.lower()).lower()
    return h if HW_OK.fullmatch(h) and len(h) >= 3 and re.search("[aeiouàáèéìíòóùúüö]", h) else None


def main():
    data = data_dir()
    d = data / "lombardo" / "monti-comasco"
    raw = d / "raw" / f"{ID}_djvu.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=300).read()))

    known_it, tri = collections.Counter(), collections.Counter()
    seen_it = collections.defaultdict(set)           # Italian word -> Lombard words glossed with it
    ends = collections.Counter()                     # word endings (last two letters) on the Lombard side
    for f in glob.glob(str(data / "*" / "*" / "pairs.tsv")):
        folder = pathlib.Path(f).parent
        if folder == d or folder.parent.name not in ("lombardo", "emiliano", "veneto", "piemontese", "ligure"):
            continue
        for line in open(f, encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 4 and p[2] == "it":
                known_it.update(w.lower() for w in WORD.findall(p[3]))
                if len(p[1].split()) <= 2 and folder.parent.name == "lombardo":
                    for w in WORD.findall(p[3].lower()):
                        if len(w) >= 4:
                            seen_it[w].update(bare(x) for x in p[1].split())
            if len(p) >= 4 and folder.parent.name == "lombardo" and "pacimt" not in folder.name:
                for w in WORD.findall(p[1].lower().replace("’", "'")):
                    w = "^" + w + "$"
                    tri.update(w[i:i + 3] for i in range(len(w) - 2))
                    ends[w[-3:]] += 1

    def lombard(s):
        """Every letter trigram of every word (with the word boundaries) is seen at least 3 times on the
        Lombard side of the other Lombard folders, and the word ending at least 20 times, with no "ii":
        this drops most words the OCR has broken ("Mts", "broecd", "taif", "campanìnii")."""
        for w in WORD.findall(s.lower()):
            if re.search(r"[iìí][iìí]", w):
                return False
            w = "^" + w + "$"
            if any(tri[w[i:i + 3]] < 3 for i in range(len(w) - 2)) or ends[w[-3:]] < 20:
                return False
        return True

    def italian(s):
        s = re.sub(r"\([^)]*\)", " ", s).replace("’", "'")
        s = " ".join(s.split()).strip(" .,;:")
        ws = WORD.findall(s)
        if not ws or re.search(r"[^\w\s',!?]|\d", s):
            return None
        if any(len(w) >= 3 and known_it[w.lower()] < 5 for w in ws) or any(w[:1].isupper() for w in ws[1:]):
            return None
        if any(len(w) < 3 and w.lower() not in SHORT for w in ws):
            return None
        return s

    def attested(hw, it):
        """Another Lombard dictionary glosses the same word (accents aside) with a word of it."""
        return any(bare(hw) in seen_it.get(w, ()) for w in WORD.findall(it.lower()))

    rows = []
    for no, head, rest in entries(lines(raw)):
        hw = headword(head)
        if not hw or hw in STOP or hw.capitalize() in PLACE | FOREIGN or not lombard(hw):
            continue
        labels, r = [], rest
        while True:
            m = LAB.match(r)
            if not m or m.group(1) not in PLACE | FOREIGN:
                break
            labels.append(m.group(1))
            r = r[m.end():]
        if any(l in FOREIGN for l in labels) or re.search(r"\bV\.\s?A\.|\bY\.\s?A\.|Med\.\s?P\.", rest[:40]):
            continue                                  # old words, medieval quotations, etymologies
        if re.search(r"\bno\.\s?pr\.|\bFiume\b", rest[:80]):
            continue                                  # place names ("Irgàna. Inganna; no. pr. di torrente")
        if labels and labels[-1] == "V" and not re.match(r"[A-Z]\.", r):
            continue                                  # "V. Barsela": a cross reference
        if not r[:1].isupper():
            continue                                  # glosses start with a capital: else a line of prose
        gloss = re.split(r"\.(?:\s|$)|;|:", r)[0]
        gloss = gloss.split(",")[0]
        it = italian(gloss)
        if it and re.search(r"\b(?:da|di|a|in|il|lo|la|le|i|gli|un|una|del|della|per|con|che|e|o)$", it):
            it = None                                 # a gloss cut by the OCR ("chi guarda da")
        if it and re.match(r"(?i)(?:si |voce|fig|detto|dicesi|vale|anche|lo stesso|come )", it):
            it = None                                 # a note, not a gloss
        if it and len(WORD.findall(it)) <= 6 and it.lower() != hw:
            it = it[0].lower() + it[1:]
            hw = accent(hw, it)
            # the OCR breaks headwords and pairs them with the wrong gloss: a headword unlike its gloss is
            # kept only when another dictionary pairs a like word with the same Italian word
            sim = similar(hw, it)
            if sim >= 0.5 or attested(hw, it) and sim >= 0.3:
                rows.append(("lmo", hw, "it", it, "", 0, f"monti-l{no}"))
        # phrases quoted in the entry
        for m in re.finditer(r"nella frase\s?[:;]\s?([^.;:]{3,80}?)\s?[,^]\s?([^.;:]{3,80})", rest):
            lom, ita = m.group(1).strip(" '"), m.group(2)
            ita = re.split(r",\s?(?:cioè|o sia|ossia)\b", ita)[0]
            it2 = italian(ita)
            if not it2 or re.search(r"[^\w\s'!?]|\d|\w[A-Z]", lom) or not WORD.findall(lom) or not lombard(lom):
                continue
            rows.append(("lmo", lom[0].lower() + lom[1:], "it", it2[0].lower() + it2[1:], "", 0, f"monti-l{no}"))
    write(d, rows)


if __name__ == "__main__":
    main()
