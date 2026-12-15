"""Phrases of the Dizionario-vocabolario del dialetto triestino e della lingua italiana of Ernesto
Kosovitz (Trieste, Amati, 1890, public domain), from the transcription on it.wikisource (CC BY-SA),
of which only the proofread pages are read.

    python fetch/kosovitz.py <data> [--download]

The transcription is about a quarter done and few of its pages are proofread (quality 3 or 4): the
front matter, with the conjugation of the auxiliary verbs in two columns ("Che mi gavessi vu, o
vudo" | "che io avessi avuto"), and some pages of entries. In an entry a Triestine phrase is in
italics and its Italian rendering follows the comma ("''l'abito no fa 'l monaco'', loc. prov. il
fatto de' cavalli non istà nella groppiera, — l'abito non fa il monaco"); of the renderings
separated by a dash the one closest to the Triestine is kept. The italics also mark Italian
sub-entries ("''abitatore delle Alpi'', alpigiano"), which are left out when they read as Italian
(double consonants, Italian articles) or repeat a previous phrase ("— ''di borgo''"). Examples
in quotes "''Triestine.'' — Italian." are kept too. --download asks the API for the quality of every
page and fetches the wikitext of the proofread ones (one request a second) into raw/pages.
"""
import difflib, json, os, re, sys, time, urllib.parse, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "veneto", "kosovitz")
P = os.path.join(D, "raw", "pages")
TITLE = "Dizionario triestino (1890).djvu"
API = "https://it.wikisource.org/w/api.php?"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()


if "--download" in sys.argv:
    os.makedirs(P, exist_ok=True)
    quality, cont = {}, {}
    while True:
        q = {"action": "query", "generator": "allpages", "gapnamespace": 108, "gapprefix": TITLE + "/",
             "gaplimit": 500, "prop": "proofread", "format": "json", **cont}
        d = json.loads(get(API + urllib.parse.urlencode(q)))
        for p in d["query"]["pages"].values():
            quality[int(p["title"].rsplit("/", 1)[1])] = int(p.get("proofread", {}).get("quality", 0))
        if "continue" not in d:
            break
        cont = d["continue"]
        time.sleep(1)
    for i in sorted(k for k, v in quality.items() if v >= 3):
        f = os.path.join(P, f"{i:04d}.txt")
        if os.path.exists(f):
            continue
        t = urllib.parse.quote(f"Pagina:{TITLE}/{i}".replace(" ", "_"))
        open(f, "wb").write(get(f"https://it.wikisource.org/w/index.php?title={t}&action=raw"))
        time.sleep(1)

WORD = re.compile(r"[^\W\d_]+", re.U)
ABBR = re.compile(r"^(?:[a-z]{1,4}\.\s*)+$")
ITA = re.compile(r"([b-df-hj-np-tv-z])\1(?<!ss)|\b(?:il|di|della|delle|degli|dello|gli|agli|dai|nel|nella|sono|"
                 r"una|sè)\b|\b(?:dell|dall|all)['’]", re.I)


def plain(s):
    s = re.sub(r"\{\{Pt\|[^|{}]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{dtAbbr\|([^{}|]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{nowrap\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}|]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]*>|'''", "", s)
    return " ".join(s.split()).strip(" .,:;")


def triestine(t):
    return not ITA.search(t) and not ABBR.match(t) and len(WORD.findall(t)) >= 2


def best(tri, rest):
    """Of the renderings separated by a dash, the one most like the Triestine phrase."""
    if re.match(r"\s*o\b", rest):
        return None                                   # "''no saver'', o ''no valer''": an alternative
    rest = re.sub(r"^\s*(?:(?:loc|prov|m|avv|met|fig|scherz|iron|fam|volg|agg|sm|sf|va|vn|vnp|t)\.\s*)+", "", rest)
    rest = re.split(r";|''|„|\(|\.\s+(?=[A-ZÀ-Ú,])|\.\s*$", rest)[0]
    alts = [a.strip(" ,.:—-") for a in rest.split(" — ") if a.strip(" ,.:—-")]
    alts = [a for a in alts if ", o " not in a and not re.search(r"\b(?:v|vedi|lo stesso che)\b", a)]
    if not alts:
        return None
    return max(alts, key=lambda a: difflib.SequenceMatcher(None, tri.lower(), a.lower()).ratio())


rows, seen = [], set()


def add(tri, it, page):
    tri, it = tri.strip(" ,.;:—-'„“\""), it.strip(" ,.;:—-'„“\"")
    nt, ni = len(WORD.findall(tri)), len(WORD.findall(it))
    if not (2 <= nt <= 40 and 1 <= ni <= 40) or tri.lower() == it.lower() or (tri, it) in seen:
        return
    if re.search(r"[{}\[\]|=<>]|\d", tri + it):
        return
    seen.add((tri, it))
    rows.append(["vec", tri[0].upper() + tri[1:], "it", it[0].upper() + it[1:], "", "0", str(page)])


for name in sorted(os.listdir(P)):
    page = int(name[:4])
    text = open(os.path.join(P, name), encoding="utf-8").read()
    text = re.sub(r"<noinclude>.*?</noinclude>|<includeonly>.*?</includeonly>", "", text, flags=re.S)
    if "{|" not in text and "{{lemma" not in text:
        continue                                      # title, preface, colophon
    if "{|" in text:                        # the conjugation tables
        for row in re.split(r"\n\|-|\n\{\||\n\|\}", text):
            cells = [plain(c) for c in re.split(r"\|\||\n\|", row.replace("<nowiki>|</nowiki>", "||"))]
            cells = [re.sub(r"^align=\"?\w+\"?\s*\|?", "", c).strip() for c in cells if c]
            for a, b in zip(cells, cells[1:]):
                if "''" not in a or "''" in b:
                    continue                          # the Triestine is in italics, the Italian not
                a, b = a.replace("''", "").strip(" ,"), b.strip(" ,")
                forms = [f.strip(" ,") for f in re.split(r",\s*o\b", a)]
                # "gavessi vu, o vudo": the first form, or the second when the first is elided
                # ("Ti ti, o ti te ga")
                a = forms[1] if len(forms) > 1 and len(forms[1].split()) > len(forms[0].split()) else forms[0]
                if re.match(r"(?:che|mi|ti|lu|noialtri|voialtri|lori|aver|gaver|esser|avendo|gavendo|essendo)\b", a, re.I) \
                        and re.match(r"(?:che|io|tu|egli|noi|voi|eglino|avere|essere|aver|avendo|essendo)\b", b, re.I):
                    add(a, b, page)
        continue
    text = plain(re.sub(r"''", "\x01", text)).replace("\x01", "''")
    # examples in quotes: „''Triestine.'' — Italian.“
    for m in re.finditer(r"„?\s*''([^']{8,}?)''\s*—\s*([^„“'—]{5,}?)[“\"]", text):
        tri, it = m.group(1).strip(" „"), m.group(2)
        if triestine(tri) and ITA.search(it) or (triestine(tri) and len(WORD.findall(it)) >= 3):
            add(tri, it, page)
    # phrases: ''Triestine'', Italian
    for m in re.finditer(r"(—\s*)?''([^']+?)''\s*,\s*(?=([^']*))", text):
        if m.group(1) or not triestine(m.group(2)) or m.group(2).endswith(".") \
                or re.search(r"\bo\s*$", text[max(0, m.start() - 4):m.start()]):  # second of two
            continue
        it = best(m.group(2), m.group(3))
        if it:
            add(m.group(2), it, page)

with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
