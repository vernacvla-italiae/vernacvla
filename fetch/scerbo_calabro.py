"""Francesco Scerbo, Sul dialetto calabro: studii (Firenze, Le Monnier, 1886): the headwords of the
dictionary (part II) with their first Italian gloss ("Abbiverare, irrigare; dar bere alle bestie",
"Ficàra, fico"), and the idioms of the appendix "Saggio di frasi" with the Italian in brackets ("girare
a unu lu mundu (venirgli il capogiro)"), from the OCR of the scan on the Internet Archive. The dialect
is the Calabrian of the Catanzaro area (Scerbo was from Marcellinara).

    python fetch/scerbo_calabro.py <data> [--download]

The OCR of the headwords, printed in bold, is poor (Ahhentnre for Abbentare, Uossn for Uossu), so a pair
is kept only when every letter 4-gram of the headword occurs in the Calabrian side of the other
Calabrian sources in data/calabrese, and every 4-gram of the gloss in their Italian side; a final "n"
after three letters is read as "u" (the OCR confuses them, Calabrian words do not end in -n), and headwords
still ending in a consonant or in -ili (the OCR of -ilu, -itu) are dropped. Glosses that
are grammatical notes or explanations are dropped, and so are idioms whose bracket explains rather than
translates ("espressione di...", "si dice..."). The parable of the prodigal son in the appendix has no
Italian text and is left out. clean=0, group = "scerbo-diz" or "scerbo-frasi".
"""
import glob, gzip, os, re, sys, time, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "ScerboDialettoCalabro"
WORD = re.compile(r"[^\W\d_]+")
NOTE = re.compile(r"^(?:v|cf|lat|gr|sic|nap|fr|sp|pl|plur|dim|accr|pegg|vedi|voce|forma|particella|usat|detto|"
                  r"si dice|parola|termine|imperativo|participio|infinito|lo stesso|specie|sorta|nome|agg|avv|prep|cong|sost|rifl|intr|tr)\b|-$")
EXPL = re.compile(r"\b(?:espressione|esclamazione|imprecazione|maniera|si dice|detto|cioè|in frasi|in segno|"
                  r"toscano|seguendo|col verbo)\b|[=:;]")


def strip(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def grams(text):
    out = set()
    for w in WORD.findall(strip(text)):
        w = "^" + w + "$"
        out.update(w[i:i + 4] for i in range(len(w) - 3))
    return out


def lexicon(data):
    cal, ita = set(), set()
    for f in glob.glob(os.path.join(data, "calabrese", "*", "pairs.tsv")):
        if f"{os.sep}scerbo-calabro{os.sep}" in f:
            continue
        for l in open(f, encoding="utf-8"):
            p = l.rstrip("\n").split("\t")
            if len(p) > 3 and p[0] == "cal":
                cal |= grams(p[1])
                if p[2] == "it":
                    ita |= grams(p[3])
    return cal, ita


def lines(text, a, b):
    out = []
    for l in text.split("\n")[a:b]:
        l = " ".join(l.split())
        if l and not re.fullmatch(r"[-—–\s\d]*\d[-—–\s\d]*|\W{0,3}\w?\W{0,3}", l):
            out.append(l)
    return out


def dictionary(text):
    ls = text.split("\n")
    a = next(i for i, l in enumerate(ls) if l.strip() == "DIZIONARIO")
    b = next(i for i, l in enumerate(ls) if i > a and l.strip() in ("INDICE", "Rettificazioni"))
    ents, cur = [], None
    for l in lines(text, a + 1, b):
        m = re.match(r"^[A-Z][a-zàèéìòóùjJ']+(?: [a-zàèéìòóù']+){0,2}(?: \([^)]*\))?, ", l)
        if m and (cur is None or re.search(r"[.)]\s*$", cur)):
            if cur:
                ents.append(cur)
            cur = l
        elif cur:
            cur += " " + l
    if cur:
        ents.append(cur)
    for e in ents:
        e = re.sub(r"(\w)[¬-] (\w)", r"\1\2", e)
        m = re.match(r"^([A-Z][^,(]*?)(?: \([^)]*\))?, ([^.;:(]*)", e)
        if m:
            hw = re.sub(r"(?<=\w{3})n\b", "u", m.group(1).strip())
            yield hw[0].lower() + hw[1:], m.group(2).split(",")[0].strip()


def phrases(text):
    ls = text.split("\n")
    a = next(i for i, l in enumerate(ls) if "Saggio di frasi" in l and i > len(ls) // 4)
    b = next(i for i, l in enumerate(ls) if i > a and ("Parabola" in l or "Paratela" in l))
    t = re.sub(r"(\w)[¬-] (\w)", r"\1\2", " ".join(lines(text, a + 1, b)))
    t = t.split("pensi.", 1)[-1]
    for seg in re.split(r"\s[—-]+\s|—", t):
        m = re.fullmatch(r"\s*([^()]+?)\s*\(([^()]+)\)\s*[!?.]?\s*", seg)
        if m and not EXPL.search(m.group(2)) and not re.search(r"[=:;«/]|^Dio ne", m.group(1)):
            yield m.group(1).strip(" ,"), m.group(2).strip(" ,")


def pairs(text, cal, ita):
    def good(s, model):
        g = grams(s)
        return g and g <= model
    for hw, gl in dictionary(text):
        gl = gl.replace("’", "'")
        if (2 < len(gl) and len(gl.split()) <= 5 and not NOTE.search(gl) and gl[0].islower()
                and re.fullmatch(r"[^\W\d_]+(?:['\s][^\W\d_]+)*", gl) and len(gl.split()[-1]) > 2
                and not re.search(r"ili$|[^aeiouàèéìòóù']$", hw) and good(hw, cal) and good(gl, ita)):
            yield "scerbo-diz", hw, gl
    for d, it in phrases(text):
        if good(d, cal) and good(it, ita):
            yield "scerbo-frasi", d.replace("’", "'"), it.replace("’", "'")


if __name__ == "__main__":
    data = data_dir()
    out = data / "calabrese" / "scerbo-calabro"
    raw = out / "raw" / f"{IA}_djvu.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://archive.org/download/{IA}/{IA}_djvu.txt"
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))
        time.sleep(1)
    text = gzip.decompress(raw.read_bytes()).decode("utf-8")
    cal, ita = lexicon(str(data))
    write(out, [("cal", d, "it", it, "", 0, g) for g, d, it in pairs(text, cal, ita)])
