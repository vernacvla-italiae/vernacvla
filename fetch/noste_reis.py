"""Piedmontese words, verb forms and phrases glossed in Italian on the site of the Associazione culturale
piemontese Nòste Rèis (Torino): the "Glossario minimo piemontese-italiano" of its online course (about 1,100
entries), the "Vocabolari" lists and grammar examples of the 20 lessons, and the word glosses printed under the
poems of its anthology of Piedmontese literature (from the origins to Nino Costa and Arrigo Frusta).

    python fetch/noste_reis.py <data> [--download]

Every gloss on the site is a line "piemontese = italiano" ("A l'ha savusse fé onor = si è saputa fare onore",
"Ij can = i cani"). A line is taken when it has one "=" and its two sides are short; the grammar formulas
("'d + 'l = dël"), the lines where the Italian is a definition rather than a translation ("Agn = plurale
irregolare di ann") and the notes in parentheses are left out; "lett." and the explanation after "cioè" are cut,
and alternatives written "a / b" keep the first one on the Italian side. The site is in ISO-8859-1.
The same course and glossary are also on pms.wikisource (piemontese/corso-wikisource), with small differences,
so pairs already in another Piedmontese folder are left out and only the rest is written.
clean=0 (word-level and context-bound glosses), group = page.
"""
import gzip, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.nostereis.org/"
D = data_dir() / "piemontese" / "noste-reis"
RAW = D / "raw"
PAGES = ([f"glossario-{c}" for c in "abcdefgijlmnopqrstuvz"] + [f"lezione_{i}" for i in range(20)]
         + ["le_origini", "secolo_xiv", "secolo_xv", "secolo_xvi", "secolo_xvii", "secolo_xviii", "secolo_xix",
            "secolo_xx", "a1_nino_costa", "a2_arrigo_frusta", "note_sul_lessico", "tratti_distintivi_",
            "la_linea_di_wartburg", "la_lingua_piemontese"])

if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    for p in PAGES:
        f = RAW / f"{p}.html.gz"
        if f.exists():
            continue
        try:
            body = urllib.request.urlopen(urllib.request.Request(BASE + p + ".html", headers=UA), timeout=60).read()
        except Exception as e:      # a page the site no longer has
            print(p, e, file=sys.stderr)
            continue
        f.write_bytes(gzip.compress(body))
        time.sleep(1)


def lines(raw):
    t = raw.decode("iso-8859-1")
    t = t.replace("\x92", "'").replace("\x93", '"').replace("\x94", '"').replace("\x96", "-")
    t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", t)
    t = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>|</td>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    t = t.replace("\u2019", "'").replace("\u2018", "'").replace("\u00a0", " ")
    return [re.sub(r"\s+", " ", l).strip() for l in t.split("\n")]


DEF = re.compile(r"^(?:plurale|singolare|femminile|maschile|forma|variante|si usa|si dice|usato|indica|"
                 r"prima persona|seconda persona|terza persona|participio|imperativo|congiuntivo|gerundio|"
                 r"infinito|vedi|v\.|cfr|abbreviazione|contrazione|esclamazione|interiezione|nome di|"
                 r"località|comune|termine|parola)\b", re.I)


def first_alt(s):
    """"a / b": the first alternative; "gli / le hanno fatto": the first word of the slashed pair."""
    if "/" not in s:
        return s
    parts = [x.strip() for x in s.split("/")]
    if len({len(x.split()) for x in parts}) == 1:
        return parts[0]
    return re.sub(r"(\S+)\s*/\s*\S+", r"\1", s)


def clean_it(s):
    s = re.sub(r"\([^)]*\)", "", s)
    s = re.sub(r"^lett\.\s*", "", s.strip()).replace(")", "")
    s = re.split(r"[,;]?\s*\bcioè\b|;|\.\s|\(", s)[0]
    return first_alt(s).strip(" .,:;\"'")


def clean_pms(s):
    s = re.sub(r"\((?:femm|masc|pl|sing|plur)\.?\)", "", s)
    s = re.sub(r"\(mi [^)]*\)", "", s)      # "Adorè (mi i adòro)": the conjugated form of the lesson
    s = re.sub(r"\([^)]*\)", "", s)
    return first_alt(s).strip(" .,:;-\"'")


ITA_W = set("il lo gli della del delle dei di è che non per con nel nella una sono ci ce ne".split())
PMS_W = set("ël 'l ij 'd ëd ant an a-i nen pa mi ti chiel i it as am at l'é l'è dla dij ch'a".split())


def pms_score(s):
    """Piedmontese evidence minus Italian evidence: ë, final consonants other than n/l/r, j, -é, function words."""
    ws = re.findall(r"[^\W\d_][^\s,;.!?]*", s.lower())
    if not ws:
        return 0
    sc = 0
    for w in ws:
        sc += 2 * ("ë" in w) + ("j" in w) + (w in PMS_W) - 2 * (w in ITA_W)
        sc += 1 if re.search(r"[bcdfgkmpqstvxz]$|[éë]$|-lo$|-je$", w) else 0
        sc -= 1 if re.search(r"[^aeiouàèéìòù][aeio]$", w) and "ë" not in w else 0
    return sc / len(ws)


def vocabs():
    """Italian words (Diodati 1885, downloaded by bonaparte_matteo.py, and the Italian side of the glossary) and
    Piedmontese words (the left side of the glossary); each side of a lesson line is scored on the words found
    in one list only."""
    import zipfile
    it, pms = set(), set()
    z = data_dir() / "comuni" / "bonaparte-matteo" / "raw" / "ita1885_vpl.zip"
    if z.exists():
        it |= set(WORDS.findall(zipfile.ZipFile(z).read("ita1885_vpl.txt").decode("utf-8").lower()))
    for p in PAGES:
        f = RAW / f"{p}.html.gz"
        if p.startswith("glossario") and f.exists():
            for l in lines(gzip.decompress(f.read_bytes())):
                if l.count("=") == 1:
                    a, b = l.lower().split("=")
                    pms |= set(WORDS.findall(a))
                    it |= set(WORDS.findall(b))
    return it - pms, pms - it


WORDS = re.compile(r"[^\W\d_]+")


def side_score(s, only_it, only_pms):
    ws = WORDS.findall(s.lower())
    return sum(w in only_pms for w in ws) - sum(w in only_it for w in ws)


def reversed_line(a, b, only_it, only_pms):
    """The grammar tables of the lessons go Italian = Piedmontese ("Sono le due = A l'é doi bòt")."""
    clitic = re.compile(r"\w(?:glie|[mtcsv]e)(?:lo|la|li|le|ne)\b")
    if clitic.search(a.lower()) and not clitic.search(b.lower()):
        return True
    sa, sb = side_score(a, only_it, only_pms), side_score(b, only_it, only_pms)
    if sb > sa:
        return True
    return sb == sa and "ë" in b and "ë" not in a and pms_score(b) > pms_score(a)


def pairs():
    only_it, only_pms = vocabs()
    for p in PAGES:
        f = RAW / f"{p}.html.gz"
        if not f.exists():
            continue
        for l in lines(gzip.decompress(f.read_bytes())):
            if l.count("=") != 1 or "+" in l or len(l) > 140:
                continue
            a, b = (x.strip() for x in l.split("="))
            if not a or not b or l.startswith(("-", "(", "[")) or a.endswith(("(", "[")) or "si dice" in l \
                    or "..." in l or "…" in l or a.lower().startswith("ma anche") \
                    or "p.p" in l:
                continue
            if DEF.search(b) or len(a.split()) > 12 or len(b.split()) > 14:
                continue
            if not p.startswith("glossario") and reversed_line(clean_pms(a), clean_it(b), only_it, only_pms):
                a, b = b, a
            a, b = clean_pms(a), clean_it(b)
            if not a or not b or not re.search(r"[^\W\d_]", b) or '"' in b or re.search(r"\betc\b", a + " " + b):
                continue                             # a remark on the sense ('qui "primula"') or a pattern
            if a[0].isupper() and b[0].islower():    # glossary headwords are capitalised, their Italian is not
                a = a[0].lower() + a[1:]
            yield "pms", a, "it", b, "", 0, p


def known():
    """Pairs already in another Piedmontese folder: the course and the glossary are also on pms.wikisource
    (piemontese/corso-wikisource), so only what that copy does not have is kept here."""
    seen = set()
    for f in list(D.parent.parent.glob("*/*/pairs.tsv")) + list(D.parent.parent.glob("*/*/dict-only.tsv")):
        if f.parent == D:
            continue
        for l in open(f, encoding="utf-8"):
            c = l.split("\t")
            if len(c) > 3 and c[0] == "pms":
                seen.add((c[1].lower(), c[3].lower()))
    return seen


if __name__ == "__main__":
    D.mkdir(parents=True, exist_ok=True)
    old = known()
    write(D, (r for r in pairs() if (r[1].lower(), r[3].lower()) not in old))
