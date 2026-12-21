"""Logudorese love songs (mutos, mutettos) of Vittorio Cian and Pietro Nurra, Canti popolari sardi raccolti ed
illustrati (Palermo, Clausen, 1893-1896; Curiosità popolari tradizionali of G. Pitrè, vol. XI and XV), from the
OCR of the Internet Archive scans. The songs are printed without a full translation; the notes under each one
give the Italian of single lines ("V. 4 Volando come l'uccello" under "Bolende chej s'ae") or of single words
("V. 6 Tullu, tulle"), and these are the pairs.

    python fetch/cian_nurra_canti.py <data> [--download]

The text is cut into numbered songs ("73. Dae sos paris de Cae"); the short lines after the number are the
verses, and the notes start at the first line opening with "V." or "Cfr." or longer than 48 characters. A gloss
"V. n[-m] text" is a word gloss when it reads "word, meaning" and the word matches a word of the song (letters
skeleton, ratio >= 0.75, and the head is not OCR garble): the pair is the word and its first meaning; a word
gloss that fails these checks is dropped. Otherwise it is a line gloss: parentheses, "cioè ..." tails and
everything after the first sentence are cut, and the pair (lines n..m, gloss) is kept only if the gloss is
similar enough to those lines (mean best ratio of the skeletons of the Italian content words >= 0.6, or >= 0.5
when no other span of up to 3 lines of the song does better), since the line numbers of the notes are not
always right. OCR errors are left in on both sides (clean=0); group = cian-nurra-<part>-<song number>.
"""
import gzip, re, sys, time, pathlib, unicodedata, urllib.request
from difflib import SequenceMatcher
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VOLS = {"1": "curiositpopola11pitruoft", "2": "curiositpopola15pitruoft"}
ITEM = re.compile(r"^(\d{1,4})[.,]\s+(\S.*)$")
NOTE = re.compile(r"^(?:[Vv]\s*[.,]\s*[0-9Il]|Var\.|Cfr\.|Cf\.|\()")
GLOSS = re.compile(r"(?:^|—|\.\s)\s*[Vv]\s*[.,]\s*([0-9Il]{1,2})(?:\s*[-—]\s*([0-9Il]{1,2}))?\s+(.*?)"
                   r"(?=\s—|\s[Vv]\s*[.,]\s*[0-9Il]{1,2}\s|\sCfr\.|\sVar\.|$)")
WORD = re.compile(r"[^\W\d_]+")
DEBUG = "--debug" in sys.argv
STOP = set("il lo la i gli le un uno una di a da in con su per tra fra e o che non mi ti si ci vi ne è del della "
           "dei delle al alla ai alle nel nella nei col sul ma se come più qui ha ho sono era io tu lui lei noi "
           "voi".split())


def lines(text):
    for l in text.split("\n"):
        l = " ".join(l.split())
        if not l or not re.search(r"[A-Za-zÀ-ÿ]", l) or re.fullmatch(r"[-—–\s\d]+", l):
            continue
        if sum(c.isalpha() for c in l) < 3 and not ITEM.match(l):
            continue
        yield l


def songs(text):
    cur = None
    for l in lines(text):
        m = ITEM.match(l)
        if m:
            if cur:
                yield cur
            cur = [int(m.group(1)), [m.group(2)], []]
        elif cur is not None:
            if cur[2] or NOTE.match(l) or len(l) > 48:
                cur[2].append(l)
            else:
                cur[1].append(l)
    if cur:
        yield cur


def num(s):
    return int(s.replace("I", "1").replace("l", "1"))


def glosses(notes):
    t = re.sub(r"(\w)- (\w)", r"\1\2", " ".join(notes))
    t = re.sub(r"\(\s*[A-Z][^()]{0,30}\)\s*\.?", " ", t)        # the place of the song, "( Ozieri )."
    for m in GLOSS.finditer(t):
        yield num(m.group(1)), num(m.group(2) or m.group(1)), m.group(3).strip()


def skel(w):
    w = unicodedata.normalize("NFD", w.lower())
    w = "".join(c for c in w if c.isalpha() and ord(c) < 128)
    for a, b in (("ch", "k"), ("gh", "g"), ("lth", "rt"), ("ldh", "rd"), ("c", "k"), ("q", "k"), ("v", "b"),
                 ("p", "b"), ("t", "d"), ("z", "s"), ("x", "s"), ("j", "i"), ("y", "i"), ("h", "")):
        w = w.replace(a, b)
    w = re.sub(r"(.)\1+", r"\1", w)
    return re.sub(r"[aeious]+$", "", w) or w


def ratio(a, b):
    return SequenceMatcher(None, a, b).ratio()


def score(ita, srd):
    iw = [skel(w) for w in WORD.findall(ita) if w.lower() not in STOP and len(w) > 2]
    sw = [skel(w) for w in WORD.findall(srd) if len(w) > 2]
    if not iw or not sw:
        return 0
    return sum(max(ratio(a, b) for b in sw) for a in iw) / len(iw)


def clean_verse(s):
    s = re.sub(r"^[—–-]\s*", "", s)
    s = re.sub(r"[\^\\{}<>|•■»«\"]|\s[)(j]\s*$", "", s)
    return " ".join(s.split()).strip(" ,;.:-)(")


def clean_gloss(g):
    g = re.sub(r"\s\d{1,4}[.,]\s.*", "", g)                      # the next song run into the note
    g = re.sub(r"^Letter(?:alm)?\w*\s*[.:]+\s*", "", g)
    g = re.split(r"(?<=[a-zà-ù]{2})\.\s|\s[.;]\s|,?\s*\(?cioè\b|\s—", g)[0]
    g = re.sub(r"^11\b", "Il", re.sub(r"^1\b", "I", g))
    g = re.sub(r"\([^()]*\)", "", g)
    g = re.sub(r"[\^\\{}\[\]<>|•■»«()]", "", g)
    return " ".join(g.split()).strip(" ,;.:-)(")


def sane(w):
    """A word or two as a word of Sardinian looks, not OCR garble ("IlfiiUada", "Liiìieta")."""
    return all(re.fullmatch(r"[A-ZÀ-Ù]?[a-zà-ù]+'?|[a-z]'", t) and "ii" not in t.lower() for t in w.split())


def word_pair(g, vs):
    """(word, meaning) for a gloss "word, meaning" whose word is in the song, None if it is not one."""
    m = re.match(r"^(\S{1,25}(?:\s\S{1,15}){0,2})\s*[,=:.]\s*(?:qui\s+)?(.+)$", g)
    if not m:
        return None
    head, rest = m.group(1).strip(" '"), m.group(2)
    if re.search(r"\s(?:è|sono|era|fu)\s", rest) or not re.search(r"\w", head):
        return False                                             # a sentence of comment, not a meaning
    cand = [w for v in vs for w in WORD.findall(v) if len(w) > 2]
    if not cand:
        return False
    best = max(cand, key=lambda w: ratio(skel(head), skel(w)))
    r = ratio(skel(head), skel(best))
    if not (sane(head) and r >= 0.75):
        return False
    word = head
    gl = re.split(r"[;.(]", rest)[0]
    gl = re.split(r",\s*(?:villaggio|paese|città|regione|nella|nelle|nel|presso|specie di)\b", gl)[0]
    gl = re.sub(r"[\^\\{}\[\]<>|•■»«]", "", gl)
    gl = " ".join(gl.split()).strip(" ,:")
    if len(gl) < 4 or len(gl) > 60 or not re.fullmatch(r"[\w' ,àèéìòù-]+", gl):
        return False
    return word, gl


def pairs(text):
    for n, verse, notes in songs(text):
        vs = [clean_verse(v) for v in verse]
        for a, b, g in glosses(notes):
            if not 0 < a <= b <= len(vs) or b - a > 2:
                continue
            if a == b:
                w = word_pair(g, vs)
                if w:
                    yield w[0], w[1], n
                    continue
                if w is False:
                    continue
            g2 = clean_gloss(g)
            if not g2 or len(g2) > 140:
                continue
            spans = [(i, j) for i in range(len(vs)) for j in range(i, min(i + 3, len(vs)))]
            sc = {sp: score(g2, " ".join(vs[sp[0]:sp[1] + 1])) for sp in spans}
            s0 = sc[(a - 1, b - 1)]
            first = WORD.findall(g2)[:1]
            if re.search(r"\s(?:è|significa|chiamasi|vale)\s", g2) and first and max(
                    ratio(skel(first[0]), skel(w)) for v in vs for w in WORD.findall(v) or [""]) >= 0.8:
                continue                                         # "S' Alighera ... è Alghero": a comment
            if s0 >= 0.6 or (s0 >= 0.5 and max(sc.values()) <= s0 + 0.05):
                if DEBUG:
                    print(round(s0, 2), " / ".join(vs[a - 1:b]), "|", g2, file=sys.stderr)
                yield " / ".join(vs[a - 1:b]), g2, n


if __name__ == "__main__":
    out = data_dir() / "sardo" / "cian-nurra-canti"
    rows = []
    for part, ident in VOLS.items():
        raw = out / "raw" / f"{ident}_djvu.txt.gz"
        if "--download" in sys.argv and not raw.exists():
            raw.parent.mkdir(parents=True, exist_ok=True)
            url = f"https://archive.org/download/{ident}/{ident}_djvu.txt"
            raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                                                 timeout=60).read()))
            time.sleep(1)
        text = gzip.decompress(raw.read_bytes()).decode("utf-8")
        rows += [("srd", a, "it", b, "", 0, f"cian-nurra-{part}-{n}") for a, b, n in pairs(text)]
    write(out, rows)
