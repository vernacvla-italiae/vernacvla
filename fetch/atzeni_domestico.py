"""Emilio Atzeni, Vocabolàrio domèstico sardo-italiano: La casa, le masserìzie ecc. (Cagliari, 1912), a dictionary
of the house and its furniture in the Campidanese of Cagliari, written "per i giovani" to give them the Italian of
the words they use at home, with many example phrases followed by their Italian ("Duas bellas aneglias de lattoni
= Due belle campanelle d'ottone"; "Su cumò bàllada; poni un'accozzu a su pei de inaia = Il cassettone traballa;
metti una biettolina alla zampa di là"), from the OCR of the Internet Archive scan.

    python fetch/atzeni_domestico.py <data> [--download]

Only the Sardinian-Italian part is used (the Prontuario italiano-sardo at the end gives single words). The text
is joined into one line (hyphenated words rejoined, page numbers and catchwords dropped) and cut at the
separators "=", "—" and " - ", which the book uses between a Sardinian phrase and its Italian and which the OCR
often confuses with each other. A pair is the last sentence before a separator and the first sentence after it,
kept when both have at least 2 words and little OCR noise, the first reads as Sardinian and the second as Italian (counted on
endings and function words: -u, -us, -as, -is, su, sa, is, de ... against -o, -e, il, la, di, che ...), so that
headwords with their grammar tags and the Italian definitions are left out. OCR errors are left in: clean=0;
group = the headword of the entry.
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://archive.org/download/AtzeniVocabolarioDomesticoSardo/AtzeniVocabolarioDomesticoSardo_djvu.txt"
WORD = re.compile(r"[^\W\d_]+")
SRD_W = {"su", "sa", "is", "s", "de", "cun", "po", "unu", "est", "funt", "ddu", "dda", "ddi", "nci", "ndi", "chi",
         "custu", "custa", "cussu", "cussa", "meda", "prus", "no", "candu", "aundi", "innoi", "ita", "tottu", "e'",
         "dd", "'e", "ge", "bellu", "bella"}
ITA_W = {"il", "lo", "la", "le", "gli", "i", "di", "del", "della", "dello", "dei", "degli", "delle", "al", "alla",
         "allo", "ai", "alle", "che", "con", "per", "è", "un", "uno", "nel", "nella", "sul", "sulla", "dal", "dalla"}
GRAM = re.compile(r"\b(?:s\.\s*(?:[mf]|in|ni)\.|tr\.|intr\.|agg\.|dim\.|acc\.|pl\.|V\.)", re.I)
HEAD = re.compile(r"(?:^|[.)]\s)([A-ZÀ-Ú][^\s.=—]*(?:\s[^\s.=—]+){0,4})[.,]\s+s\.\s*(?:[mf]|in|ni|/)\.?\s")


def side(s):
    """(sardinian score, italian score) of a phrase."""
    sr = it = 0
    for w in WORD.findall(s.lower()):
        if w in SRD_W or (len(w) > 2 and (w.endswith("u") or re.search(r"[aiu]s$", w))):
            sr += 1
        elif w in ITA_W or (len(w) > 2 and w[-1] in "oe" and w not in {"de", "che"}):
            it += 1
    return sr, it


def junk(s):
    """OCR noise: too many characters that are not letters, spaces or the usual punctuation."""
    return sum(not (c.isalpha() or c in " ,'’") for c in s) > max(2, len(s) // 15)


def join(text):
    lines = []
    for l in text.split("\n"):
        l = " ".join(l.split())
        if not l or re.fullmatch(r"[\dIVXLlivx|!.,'’\s]{1,6}", l) or re.fullmatch(r"[A-ZÀ-Ú][\w’']*,", l):
            continue                                       # page numbers, letters, catchwords at page foot
        lines.append(l)
    s = ""
    for l in lines:
        if re.search(r"\w[¬-]$", s):
            s = s[:-1] + l
        else:
            s = (s + " " + l) if s else l
    return s


def first_sentence(r):
    r = re.split(r"(?<=[a-zà-ù’'])\.\s|;\s|:\s", r.strip())[0]
    return r.strip(" .,;:")


def last_sentence(l):
    l = re.split(r"(?<=[a-zà-ù’'\)])\.\s|;\s|:\s", l.strip())[-1]
    return l.strip(" .,;:")


def pairs(text):
    start = text.find("\nA \n")                            # the Sardinian-Italian part, up to the Prontuario
    end = text.find("PRONTUARIO")
    body = join(text[start:end])
    heads = [(m.start(1), m.group(1)) for m in HEAD.finditer(body)]
    seps = list(re.finditer(r"\s*(?:=|—|\s-\s|~)\s*", body))
    bounds = [0] + [x for m in seps for x in (m.start(), m.end())] + [len(body)]
    parts = [(body[bounds[i]:bounds[i + 1]], bounds[i]) for i in range(0, len(bounds), 2)]
    out = []
    for (a, _), (b, pos) in zip(parts, parts[1:]):
        sa, it = last_sentence(a), first_sentence(b)
        sa = re.sub(r"\s*\([^()]{0,60}\)", "", sa).strip(" ,")
        it = re.sub(r"\s*\([^()]{0,60}\)", "", it).strip(" ,")
        if GRAM.search(sa) or GRAM.search(it) or len(sa.split()) < 2 or len(it.split()) < 2:
            continue
        it = re.split(r",?\s+(?:cioè|e più comunemente|o, ma meno italiano)\b", it)[0]
        if not sa[:1].isupper() or not it[:1].isupper() or re.search(r"\bs-\s*[mf]-", sa) or junk(sa) or junk(it):
            continue
        s1, i1 = side(sa)
        s2, i2 = side(it)
        if s1 > i1 and i2 > s2:
            g = ""
            for p, h in heads:
                if p > pos:
                    break
                g = h
            out.append((sa, it, g if re.fullmatch(r"[\w’' ,]+", g) else ""))
    return out


if __name__ == "__main__":
    out = data_dir() / "sardo" / "atzeni-domestico"
    raw = out / "raw" / "AtzeniVocabolarioDomesticoSardo_djvu.txt.gz"
    if "--download" in sys.argv and not raw.exists():
        raw.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(4):                           # archive.org answers 500 now and then
            try:
                data = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=60).read()
                break
            except OSError:
                time.sleep(10)
        raw.write_bytes(gzip.compress(data))
    text = gzip.decompress(raw.read_bytes()).decode("utf-8")
    write(out, [("srd", a, "it", b, "", 0, g) for a, b, g in pairs(text)])
