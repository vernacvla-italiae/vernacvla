"""Phrases, idioms and proverbs of the Parliamo brontese vocabulary (Antico vocabolario popolare
brontese, from an idea of Nicola Lupo, edited by Nino Liuzzo, Associazione Bronte Insieme, 2006-2026),
Sicilian of Bronte (Catania), from the HTML pages of www.bronteinsieme.it/7tr/.

    python fetch/bronte_insieme.py <data> [--download]

The letter pages (vocabolario_01a ... vocabolario_06a) set the Brontese examples in italics, each
followed either by its Italian in parentheses ("<i>Accammora luvànu manu</i> (a quest'ora hanno
smesso di lavorare)") or by "=" and the Italian ("<i>“Cu travàgghja sempri n'avi abbentu”</i> = chi
lavora sempre non ha riposo"). An italic run counts only if it starts a phrase, i.e. it follows the
start of the paragraph, a "|" or another punctuation mark, or a word such as "si dice", "frase",
"es.", so that the italic tail of a longer Brontese phrase ("Mintìrisi <i>o friscu</i>") is not
taken; parentheses holding initials of informants, variants ("o ...") and cross references are left
out. Kept are only the pairs whose Brontese has no stray "(", ")", "=", "|" or quote left by the
parser and whose Italian is not cut with "..." alone, each Brontese text once, and a rendering rather
than an explanation: an example is dropped if the Italian starts with "come dire", "si dice", "il
tipo" or "se vuoi", holds a digit or a cross reference ("v.", "vedi"), or has more than twice the words and no word stem in common. The aphorism pages
(vocabolario_99*) give each saying in bold and a comment after it; aphorisms() reads the first
sentence of the comment, but most of these explain the saying rather than translate it, so they are
not written. The Italian is often an idiomatic equivalent or a short gloss, so clean=0; group =
vocabolario-<page>. Research use only.
"""
import gzip, html, os, re, sys, time, unicodedata, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.bronteinsieme.it/7tr/"
PAGES = ["vocabolario_01a", "vocabolario_01b", "vocabolario_02", "vocabolario_02a", "vocabolario_02b",
         "vocabolario_03", "vocabolario_031", "vocabolario_03a", "vocabolario_03b", "vocabolario_03c",
         "vocabolario_04", "vocabolario_04a", "vocabolario_04b", "vocabolario_05", "vocabolario_051",
         "vocabolario_05a", "vocabolario_05b", "vocabolario_06", "vocabolario_061", "vocabolario_062",
         "vocabolario_06a", "vocabolario_99", "vocabolario_99a", "vocabolario_99b", "vocabolario_99c",
         "vocabolario_99d", "vocabolario_99e"]

# what may stand right before an italic phrase that starts a Brontese example
LEAD = re.compile(r"(?:\b(?:dice|dicono|diceva|dicevano|frase|frasi|es|esempio|detto|detti|recita|"
                  r"modo di dire|espressione|anche|come|cioè|ovvero|oppure|ad esempio|vedi|v)\.?"
                  r"|[|:;.!?=(«“\"])\s*$", re.I)
INFORMANT = re.compile(r"\(\s*(?:[A-Z][a-z]?\.\s?){1,3}[A-Z]?[a-z]*\.?\s*\)|\(\s*(?:LC|nl|NdR|FC)\s*\)")
BAD_IT = re.compile(r"^(?:o |o anche|anche |e |ma |si dice|detto|riferit|v\.|vedi|dal |dall|dalla |"
                    r"lat\.|gr\.|ar\.|sp\.|fr\.|=|\?|"
                    r"pl\.|sing\.|femm\.|masc\.|agg\.|avv\.)", re.I)
META = re.compile(r"^(?:si dice|detto|modo di|il modo|un modo|era un|è un|sulla|così|come |vale|"
                  r"riferit|proverbio|aforisma|l'aforisma|l’aforisma|la raccomandazione|motto|"
                  r"indica|significa|un'altra|un’altra|una variante|variante|frase|espressione|"
                  r"si usa|usato|usata|anche|in |nei |nel |quando|per dire|per indicare|credo|saggi|ottim|"
                  r"consiglio|monito|invito)", re.I)
QUOTES = "«»“”\"„"
GLOSS = re.compile(r"^(?:come dire|si dice|il tipo|se vuoi)\b|\d|\bv\.\s|\bvedi\b", re.I)


def stems(s):
    """First 4 letters of the words of 4 letters or more, accents and a doubled initial consonant
    removed ("nnenti" -> "nent"), j read as i: enough to see that a rendering shares a word."""
    s = unicodedata.normalize("NFD", s.lower().replace("j", "i"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    words = re.findall(r"[a-z]{4,}", s)
    return {(w[1:] if w[0] == w[1] and w[0] not in "aeiou" else w)[:4] for w in words}


def keep(d, i):
    """Not a parser leftover, and a translation rather than an explanation of the phrase."""
    if re.search(r"[()=|\"“”]", d) or GLOSS.search(i):
        return False
    if re.search(r"…|\.\.\.", i) and not re.search(r"…|\.\.\.", d):
        return False                                # "Capaci chi mancu s'indi ddunà!" / "è probabile che…"
    return bool(stems(d) & stems(i)) or len(i.split()) <= 2 * len(d.split())


def download(raw):
    os.makedirs(raw, exist_ok=True)
    for p in PAGES:
        f = os.path.join(raw, p + ".htm.gz")
        if os.path.exists(f):
            continue
        body = urllib.request.urlopen(urllib.request.Request(BASE + p + ".htm", headers=UA)).read()
        with gzip.open(f, "wb") as g:
            g.write(body)
        time.sleep(1.1)


def page(raw, p):
    t = gzip.open(os.path.join(raw, p + ".htm.gz")).read().decode("cp1252", errors="replace")
    return re.sub(r"(?s)<(script|style).*?</\1>", "", t)


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xad", "").replace("\xa0", " ")
    return " ".join(s.split())


def strip(s):
    s = INFORMANT.sub(" ", s)
    s = " ".join(s.split()).strip(" ,;:|-–" + QUOTES)
    return s.strip(" ,;:|-–" + QUOTES)


def examples(t):
    """(Brontese, Italian) from the italics of a letter page."""
    for p in re.split(r"(?i)<p\b[^>]*>", t):
        p = re.sub(r"(?i)<i\b[^>]*>", "\x01", p)
        p = re.sub(r"(?i)</i>", "\x02", p)
        p = clean(p.replace("\x01", " \x01").replace("\x02", "\x02 "))
        p = re.sub(r"\x02(\s*)\x01", r"\1", p)  # one italic phrase split over two runs
        for m in re.finditer(r"\x01([^\x01\x02]+)\x02\s*(?:\(([^()]+)\)|=\s*([^|\x01(]+))", p):
            pre = re.sub("[\x01\x02]", "", p[:m.start()])
            if pre.strip() and not LEAD.search(pre):
                continue
            d, i = m.group(1), m.group(2) or m.group(3)
            if ";" in d or d.lstrip()[:1] in ",|" or "|" in i:
                continue
            i = re.sub(r"^lett\.\s*", "", i.strip(), flags=re.I)
            if m.group(3):  # "= Italian": up to the end of the sentence
                i = re.match(r"(.*?(?:[.!?](?=\s|$)|$))", i).group(1)
            d, i = strip(d), strip(i)
            if BAD_IT.match(i) or len(d.split()) < 2 or len(i.split()) > 30:
                continue
            yield d, i


def aphorisms(t):
    """(Brontese saying, first sentence of the comment) from an aphorism page."""
    for p in re.split(r"(?i)<p\b[^>]*>", t):
        m = re.match(r"(?is)\s*<b>(.*?)</b>(.*)", p)
        if not m or "<br" not in (m.group(1) + m.group(2)[:20]).lower():
            continue
        d = strip(clean(m.group(1)))
        c = INFORMANT.sub(" ", clean(re.split(r"(?i)</td>", m.group(2))[0]))
        c = re.sub(r"^lett\.\s*", "", c.strip(), flags=re.I)
        c = re.split(r"\s[|–—]\s|\s-\s", c)[0]
        s = re.match(r"(.+?[.!?])(?=\s|$)", c)
        i = strip(s.group(1) if s else c)
        nd, ni = len(d.split()), len(i.split())
        if META.match(i) or nd < 2 or not 0.5 <= ni / nd <= 2.2:
            continue
        yield d, i


def rows(raw):
    seen = set()
    for d, i, g in pairs(raw):
        if g.startswith("vocabolario") and keep(d, i) and d not in seen:
            seen.add(d)
            yield "scn", d, "it", i, "", 0, g


def pairs(raw):
    for p in PAGES:
        t = page(raw, p)
        tag = p.split("_")[1]
        if tag.startswith("99"):
            for d, i in aphorisms(t):
                yield d, i, "aforismi-" + tag
        else:
            for d, i in examples(t):
                yield d, i, "vocabolario-" + tag


if __name__ == "__main__":
    data = data_dir()
    out = data / "siciliano" / "bronte-insieme"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    n = write(out, rows(raw))
    print(sum(n.values()), "pairs ->", out / "pairs.tsv")
