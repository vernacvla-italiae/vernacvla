"""Proverbs and Greek tales with an Italian translation from "La Calabria, rivista di letteratura popolare"
(Monteleone, 1888-1902, directed by Luigi Bruzzano), OCR of the two Google scans on the Internet Archive,
public domain.

    python fetch/la_calabria.py <data> [--download]

(i) The proverb series printed as "proverb / literal Italian translation", one under the other: those of
the Monteleonese (Vibo Valentia) collected by C. M. Presterà (1888-89, 8 instalments) and of Nicotera
(D. Corso), Calabrian (cal), and the Greek proverbs of Roghudi collected by P. Candela (grk), which give a
Greek-letter transcription between the two that is dropped. The Italian of the Calabrian series is
literal, so a proverb and its translation share many letter trigrams while a translation and the
explanation printed after it, or the next proverb, do not: lines are paired on that similarity and on
their endings (Calabrian -u, -i; Italian -o, -e). The series whose Italian explains the meaning
(S. Sperato, Barilla) and that of Serrastretta, whose dialect has Italian-like endings, are left out.
(ii) The Greek tales of the mandamento of Bova (Roccaforte, Roghudi, Condofuri), printed as TESTO in Latin
letters, a Greek-letter transcription (dropped) and VERSIONE: dialogue turns aligned on their length,
then sentences. Footnotes are dropped; the Albanian, Occitan (Guardia Piemontese) and Zante texts, told
apart from the Greek of Calabria by function words, are left out.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences, LOOSE

d = data_dir() / "calabrese/la-calabria"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VOLS = ["lacalabriarivis00unkngoog", "lacalabriarivis00bruzgoog"]
# (volume, heading of the series, lang, group); every match of the heading opens an instalment
SECTIONS = [
    (0, r"^\s*(?:IN|m|U) uso NEL MONTELEONESE", "cal", "Monteleone (Presterà)"),
    (1, r"^\s*PROVERBI\s+DI\s+NI[CG]OTERA", "cal", "Nicotera (Corso)"),
    (1, r"^\s*Proverbi(?:i)?\s+(?:e\s+\S+\s+)?greci\s+di\s+Roghudi", "grk", "Roghudi (Candela)"),
]

if "--download" in sys.argv:
    (d / "raw").mkdir(parents=True, exist_ok=True)
    for ia in VOLS:
        url = f"https://archive.org/download/{ia}/{ia}_djvu.txt"
        data = urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()
        (d / "raw" / f"{ia}_djvu.txt.gz").write_bytes(gzip.compress(data))

WORD = re.compile(r"[^\W\d_]+")
CAL = set("u i nu na du cu ndi nci nc ncé mi ti si ccà ddà dà à ô â eu iddu idda iddi chi pi comu unu "
          "jeu nommu mancu sugnu esti avi voli fari lu li 'u 'a cchiù chidju chighiu mu 'nta nta d'u "
          "di'u ca cà".split())
ITA = set("il lo gli del della dei degli delle al allo alla ai agli alle dal dalla nel nella col con per "
          "che da un uno una come questo quello sono ha ci ne più ed chi".split())
GR = set("to ce en na ton tin pu den ta tus ine ene sa mia ja mu su o i tis tu pai ti para pie ghi "
         "cagghio stin sto".split())
IT_G = set("il lo gli la le che di del della dei e non per una un con chi è ha al alla nel si da come "
           "più mia mio suo sua i".split())


def kind_cal(line):
    c = i = 0
    for w in WORD.findall(line.lower()):
        if w in ITA:
            i += 1
        elif w in CAL or (len(w) > 1 and w.endswith("u")):
            c += 1
        elif len(w) > 2 and w[-1] in "oe" and w not in ("non", "e"):
            i += 1
    return "D" if c > i else "I" if i > c else "N"


def greek_letters(line):
    toks = line.split()
    if re.search(r"[Ͱ-Ͽ]", line):
        return True
    odd = sum(bool(re.search(r"[a-zà-ú][A-Z]|[{}<>\[\]\\|()]|[A-Za-z]\d|\d[A-Za-z]", t))
              or t.lower().strip(".,;:'") in ("va", "xai", "xat", "tou", "tov", "ttjv", "xtj", "xò", "xà", "tò")
              for t in toks)
    return bool(toks) and odd / len(toks) >= 0.3


def kind_grk(line):
    if greek_letters(line):
        return "G"
    w = WORD.findall(line.lower())
    g, i = sum(x in GR for x in w), sum(x in IT_G for x in w)
    return "D" if g > i else "I" if i > g else "N"


HEAD = re.compile(r"^[A-ZÀ-Ý'’\s,.\-]{10,}$")


def section_lines(text, pattern):
    """Lines of each instalment of a series: from the heading to the next capitalised title."""
    lines = text.split("\n")
    out = []
    for k, l in enumerate(lines):
        if not re.search(pattern, l, re.I):
            continue
        body = []
        for m in lines[k + 1:]:
            s = " ".join(m.split())
            if HEAD.match(s) and len(s.split()) >= 2 and not re.search(r"RACCOLTI|PRESTER|MONTELEON", s):
                break
            if "SOMMARIO" in s or "Digitized by" in s:
                continue
            body.append(s)
            if len(body) > 4000:
                break
        out.append(body)
    return out


def fix(s):
    s = re.sub(r"\(\d\)|\{\d\}|\(\s?\d\s?\)", "", s)             # footnote calls
    s = re.sub(r"\([^)]*\)|\(\s?(?:cioè|Cioè)[^)]*$", "", s)        # remarks in brackets
    s = re.sub(r"^/\s", "I ", s.strip())
    s = s.replace("^", "").replace("//", "Il").replace("’", "'")
    s = re.sub(r"^[^\wÀ-ú'«]+", "", s)
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip(" ,;:-—")


def pairs(body, lang):
    kind = kind_grk if lang == "grk" else kind_cal
    labelled = []
    for l in body:
        if not l or len(l) < 4 or not re.search(r"[a-zà-ú]{2}", l) or re.match(r"^LA CALABRIA", l):
            continue
        if re.match(r"^\(\s?(?:Co[nu]t|Cant|Continua)", l, re.I) or re.match(r"^\(?\d\)\s+\S", l):
            labelled.append(("X", l))                         # notes close the current item
            continue
        l = re.sub(r"^\d+\s?[\*°®º\.,)\]]+\s*", "", l)          # item numbers (Serrastretta)
        labelled.append((kind(l), l))
    # merge a line without a clear label into the block above it
    blocks = []
    for k, l in labelled:
        if k == "N" and blocks and blocks[-1][0] in "DI":
            blocks[-1][1].append(l)
        elif blocks and blocks[-1][0] == k:
            blocks[-1][1].append(l)
        else:
            blocks.append((k, [l]))
    out = []
    for n in range(len(blocks) - 1):
        k, dl = blocks[n]
        k2, il = blocks[n + 1]
        if k == "D" and k2 == "G" and n + 2 < len(blocks):     # Roghudi: skip the Greek-letter line
            k2, il = blocks[n + 2]
        if k != "D" or k2 != "I":
            continue
        dia = " ".join(dl)
        if len(dl) > 4:                                       # a long block is not a proverb
            continue
        nw = len(dia.split())
        ita = ""
        for l in il:
            ita = (ita + " " + l).strip()
            if re.search(r"[.!?]\W*$", l) and len(ita.split()) >= 0.6 * nw:
                break
        ita = re.sub(r"(\w)- (\w)", r"\1\2", ita)
        dia = re.sub(r"(\w)- (\w)", r"\1\2", dia)
        dia, ita = fix(dia), fix(ita)
        if not (0.6 <= len(ita.split()) / max(nw, 1) <= 1.7):
            continue
        if re.search(r"[{}<>\[\]\\|*■♦•€£$%]", dia + ita):
            continue
        out.append((dia, ita))
    return out


def trigrams(s):
    s = " " + " ".join(WORD.findall(s.lower())) + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def sim(a, b):
    ta, tb = trigrams(a), trigrams(b)
    return 2 * len(ta & tb) / max(len(ta) + len(tb), 1)


def calscore(s):
    c = i = 0
    for w in WORD.findall(s.lower()):
        if w in ITA:
            i += 1
        elif w in CAL or (len(w) > 1 and w.endswith("u")):
            c += 1
        elif len(w) > 2 and w[-1] in "oe" and w not in ("non", "e"):
            i += 1
    return (c - i) / max(c + i, 1)


def units(body):
    """Lines of the series, a line cut inside a word or a sentence joined to the next one when that
    starts in lowercase; notes and footnotes are dropped."""
    out, note = [], False
    for l in body:
        if not l:
            note = False
            continue
        if len(l) < 4 or not re.search(r"[a-zà-ú]{2}", l) or re.match(r"^(?:LA CALABRIA|Google)", l):
            continue
        if re.match(r"^\(?\d\)\s+\S", l):                    # footnote: drop up to the next blank line
            note = True
        if note:
            continue
        l = re.sub(r"^\d+\s?[\*°®º\.,)\]]+\s*", "", l)          # item numbers (Serrastretta)
        if out and (out[-1].endswith("-") or (re.match(r"^[a-zà-ú]", l)
                                              and not re.search(r"[.!?:;)]$", out[-1]))):
            out[-1] = re.sub(r"-$", "", out[-1]) + ("" if out[-1].endswith("-") else " ") + l
        else:
            out.append(l)
    return out


def pairs_cal(body):
    """The Italian is a literal rendering, so a proverb and its translation share many letter trigrams
    while a translation and the explanation after it, or a translation and the next proverb, do not;
    at each line the best of the 1-1, 2-2, 1-2 and 2-1 groupings is kept if it is similar enough and
    its first part is the more dialectal."""
    u = units(body)
    out, k = [], 0
    while k < len(u) - 1:
        best = None
        for na, nb in ((1, 1), (2, 2), (1, 2), (2, 1)):
            if k + na + nb > len(u):
                continue
            a, b = " ".join(u[k:k + na]), " ".join(u[k + na:k + na + nb])
            s = sim(a, b)
            ca, cb = [calscore(x) for x in u[k:k + na]], [calscore(x) for x in u[k + na:k + na + nb]]
            if (s >= 0.3 and min(ca) >= 0 and max(ca) > 0 and max(cb) <= 0.2
                    and calscore(a) > calscore(b) + 0.3
                    and 0.6 <= len(b.split()) / max(len(a.split()), 1) <= 1.7
                    and (best is None or s > best[0] + 0.05)):
                best = (s, na, nb, a, b)
        if not best:
            k += 1
            continue
        _, na, nb, a, b = best
        a, b = fix(a), fix(b)
        if not re.search(r"[{}<>\[\]\\|*■♦•€£$%]", a + b):
            out.append((a, b))
        k += na + nb
    return out


def regions(text):
    """The text in runs separated by two or more blank lines, footnotes (a run opened by "(1)") dropped."""
    out = []
    for r in re.split(r"\n[ \t]*\n[ \t]*\n", text):
        if re.match(r"\s*\(\s?\d\s?\)", r):
            continue
        out.append(r)
    return "\n\n".join(out)


def tales(text):
    """(title, dialect lines, italian lines) of the texts printed as TESTO followed by VERSIONE."""
    L = [" ".join(l.split()) for l in regions(text).split("\n")]
    marks = [i for i, l in enumerate(L) if l == "TESTO" or re.fullmatch(r"(?:VERSIONE|TRADUZIONE)( \S+)?", l)]
    out = []
    for a, b in zip(marks, marks[1:]):
        if L[a] != "TESTO" or L[b] == "TESTO" or "POETICA" in L[b]:
            continue
        title = next((L[j] for j in range(a - 1, max(0, a - 30), -1)
                      if HEAD.match(L[j]) and len(L[j].split()) >= 2), "")
        dia = []
        for l in L[a + 1:b]:
            if l.startswith("RIDUZIONE") or greek_letters(l):
                break
            dia.append(l)
        ita = []
        for l in L[b + 1:]:
            if (l == "TESTO" or l.startswith("RIDUZIONE") or "SOMMARIO" in l or re.match(r"^\(\s?Contin", l)
                    or (HEAD.match(l) and len(l.split()) >= 2)):
                break
            ita.append(l)
        out.append((title, dia, ita))
    return out


def textjoin(lines):
    lines = [l for l in lines if l and not re.fullmatch(r"[\d\W]{1,4}|LA CALABRIA.*|Digitized by.*|Google", l)]
    s = "\n".join(lines)
    s = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", s)
    return re.sub(r"\s+", " ", s).strip()


def turns(s):
    return [t.strip() for t in re.split(r"(?=(?<!\S)—\s?(?=\S))", s) if len(t.strip(" —-")) > 1]


def gscore(s):
    w = WORD.findall(s.lower())
    return sum(x in GR for x in w), sum(x in IT_G for x in w)


def align_tale(ta, tb):
    """Dialogue turns aligned on their length, then sentences inside a turn when both sides have as many."""
    ratio = lambda x, y: len(x) / max(len(y), 1)
    for ga, gb, cost in gale_church(turns(ta), turns(tb), LOOSE):
        if not ga or not gb or cost > 8:
            continue
        x, y = " ".join(ga), " ".join(gb)
        sa, sb = sentences(x), sentences(y)
        if len(sa) == len(sb) and len(sa) > 1 and all(0.5 <= ratio(u, v) <= 2 for u, v in zip(sa, sb)):
            yield from zip(sa, sb)
        elif 0.6 <= ratio(x, y) <= 1.6 and len(x) <= 400:
            yield x, y


rows = []
for vol, pattern, lang, group in SECTIONS:
    text = gzip.decompress((d / "raw" / f"{VOLS[vol]}_djvu.txt.gz").read_bytes()).decode("utf-8", "replace")
    for body in section_lines(text, pattern):
        for dia, ita in (pairs(body, lang) if lang == "grk" else pairs_cal(body)):
            rows.append((lang, dia, "it", ita, "", 0, group))

# Greek tales of the mandamento of Bova (Roccaforte, Roghudi, Condofuri, Bova): TESTO and VERSIONE
for ia in VOLS:
    text = gzip.decompress((d / "raw" / f"{ia}_djvu.txt.gz").read_bytes()).decode("utf-8", "replace")
    for title, dl, il in tales(text):
        ta, tb = textjoin(dl), textjoin(il)
        g, i = gscore(ta)
        if not ta or not tb or g < 3 * max(i, 1) or "ZANTE" in title.upper():
            continue                                          # Albanian, Occitan, Greek of Zante
        group = "racconto greco" + (f" ({title.title()})" if title else "")
        for x, y in align_tale(ta, tb):
            x, y = fix(x), fix(y)
            gx, ix = gscore(x)
            gy, iy = gscore(y)
            if gx >= ix and iy > gy and max(len(x), len(y)) <= 350 and not re.search(r"[{}<>\[\]\\|*■♦•€£$%]", x + y):
                rows.append(("grk", x, "it", y, "", 0, group))

write(d, rows)
