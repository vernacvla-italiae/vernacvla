"""The pages of Kosovitz, Dizionario-vocabolario del dialetto triestino (1890), that are transcribed
on it.wikisource but not yet proofread (quality 1 and 2: OCR formatted by a bot, with the
{{lemma}} templates and the italics of the Triestine phrases), i.e., the ones that
fetch/kosovitz.py leaves out.

    python fetch/kosovitz_bozze.py <data> [--download]

Two kinds of pairs (group = kind:page): (i) phrases, read as in fetch/kosovitz.py (a Triestine phrase
in italics with its Italian rendering after the comma, "''lavorar e farse magnar el guadagno'',
fare la panata al diavolo", and examples in quotes „''Triestine.'' — Italian.“), less the renderings the
unrevised OCR spoils (see loose()); (ii) headwords with
their first Italian equivalent ("Guanter, sm. guantaio"), kept only when the equivalent is one or
two words and the entry is not a cross-reference. A rendering with a broken word ("un- carbonaio") or a
word that no other dictionary in data/ has on its Italian side ("oppignoramelo", "spendazon") is dropped (for the
headwords, only when that word also looks un-Italian); "cui" in the phrases is the OCR's "cul". --download asks the API for the quality of every
page and fetches the wikitext of the pages of quality 1 and 2 (one request a second) into
raw/pages/NNNN.txt.gz; it skips the pages already there, so it can be run again.
"""
import collections, difflib, glob, gzip, json, os, re, sys, time, urllib.parse, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "veneto", "kosovitz-bozze")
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
    for i in sorted(k for k, v in quality.items() if v in (1, 2)):
        f = os.path.join(P, f"{i:04d}.txt.gz")
        if os.path.exists(f):
            continue
        t = urllib.parse.quote(f"Pagina:{TITLE}/{i}".replace(" ", "_"))
        data = get(f"https://it.wikisource.org/w/index.php?title={t}&action=raw")
        with gzip.open(f, "wb") as g:
            g.write(data)
        time.sleep(1)

WORD = re.compile(r"[^\W\d_]+", re.U)
ABBR = re.compile(r"^(?:[a-z]{1,4}\.\s*)+$")
ITA = re.compile(r"([b-df-hj-np-tv-z])\1(?<!ss)|\b(?:il|di|della|delle|degli|dello|gli|agli|dai|nel|nella|sono|"
                 r"una|sè)\b|\b(?:dell|dall|all)['’]", re.I)
POS = r"(?:loc|prov|m|avv|met|fig|scherz|iron|fam|volg|agg|sm|sf|smp|sfp|smpl|sfpl|va|vn|vnp|vr|t|inter|cong|prep|pron|" \
      r"part|pp|ppr|esclam|interiez|dim|accr|pegg|vezz|art|num|sost|plur|p|antiq|ant|disus|tecn|mar|bot|zool)\."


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
    rest = re.sub(r"^\s*(?:" + POS + r"\s*)+", "", rest)
    rest = re.split(r";|''|„|\(|\.\s+(?=[A-ZÀ-Ú,])|\.\s*$", rest)[0]
    alts = [a.strip(" ,.:—-") for a in rest.split(" — ") if a.strip(" ,.:—-")]
    alts = [a for a in alts if ", o " not in a and not re.search(r"\b(?:v|vedi|lo stesso che)\b", a)]
    if not alts:
        return None
    return max(alts, key=lambda a: difflib.SequenceMatcher(None, tri.lower(), a.lower()).ratio())


# the Italian words of the other dictionaries in data/ (read at run time) and their letter trigrams: a rendering
# with a word none of them has is mostly OCR ("qiiattrini") or Triestine ("spendazon", "usurpazion")
KNOWN = collections.Counter()
for f in glob.glob(os.path.join(os.path.dirname(os.path.dirname(D)), "*", "*", "pairs.tsv")):
    if os.path.dirname(f) != D:
        for line in open(f, encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 4 and p[2] == "it":
                KNOWN.update(w.lower() for w in WORD.findall(p[3]))
TRI = collections.Counter()
for w, c in KNOWN.items():
    if c >= 2:
        w = "^" + w + "$"
        TRI.update(w[i:i + 3] for i in range(len(w) - 2))


def unknown(w, strict):
    """An Italian word of 3 letters or more that no other dictionary has; for the headwords (strict=False) only
    if it also ends in a consonant or has a letter trigram rare in Italian ("srft", "diritor", "stagner")."""
    w = w.lower()
    if len(w) < 3 or KNOWN[w]:
        return False
    x = "^" + w + "$"
    return strict or not re.search("[aeiouàèéìíòóùú]$", w) or any(TRI[x[i:i + 3]] < 3 for i in range(len(x) - 2))


rows, seen = [], set()
DIAL = re.compile(r"(?i)\b(?:de|co|ghe|xe|ga|el|dei|sto|sta|fora|go|mi|ti)\b")
SHORT = re.compile(r"\b(?:re|tè|me|te|se|su|tu|qua|là|lì|fa|va|ha|ho|no|sì)$")


def loose(tri, it):
    """The phrase renderings of the unrevised OCR that are not a translation of the phrase: OCR junk
    and run-on text (« » : ; dashes, stray apostrophes, a period or a capital inside, ",,"), a
    rendering cut after a word of 1-2 letters, a following gloss ("Che più spesso usasi ..."),
    Triestine on the Italian side, or one word for a phrase of 3 or more words."""
    return bool(re.search(r"[«»:;—]|-:|,,|(?:^|\s)’|’\.|\.|\s[A-ZÀ-Ú]", it)
                or re.search(r"(?:^|\s)\S{1,2}$", it) and not SHORT.search(it)
                or re.match(r"(?i)(?:che più|che si|dicesi|e|o|ed)\b", it)
                or len(WORD.findall(it)) == 1 and len(WORD.findall(tri)) >= 3
                or DIAL.search(it))


def add(tri, it, group, words=False):
    if not words:
        if re.match(r"\s*o\s", tri):
            return                                    # "''x'', o ''y''": the second form of two
        it = strip_abbr(it.strip(" ,.;:"))
        if it.lower().strip(" .,") in ABBRS:
            return
        if re.search(r"\bprov\b", it):
            return                                    # the phrase ran into the next one
    tri, it = tri.strip(" ,.;:—-'„“”\""), it.strip(" ,.;:—-'„“”\"")
    nt, ni = len(WORD.findall(tri)), len(WORD.findall(it))
    lo = 1 if words else 2
    if not (lo <= nt <= 40 and 1 <= ni <= 40) or tri.lower() == it.lower() or (tri.lower(), it.lower()) in seen:
        return
    if re.search(r"[{}\[\]|=<>„“”\"]|\d", tri + it) or re.search(r"\b(?:p\. e|ecc|cioè|aggiungasi|aggiungi|vedi|"
                                                               r"detto|dicesi|dicono|significa)\b", it, re.I) \
            or re.match(r"(?i)come\b", it) or re.search(r"\s(?:de|del|dei|a|al|in|el|la|le|i|un|qualche|che|co|per)$", tri):
        return
    if not words and loose(tri, it):
        return
    if not words:
        tri = re.sub(r"\bcui\b", "cul", tri)          # the OCR reads "cul" as "cui"
        if re.search(r"\bcul\b", tri):
            it = re.sub(r"\bil cui\b", "il cul", it)
        if re.search(r"che equivale|\?\s*\w", tri):
            return                                    # two phrases run together
    if re.search(r"-\s|\s-", it) or re.match(r"(?i)nel senso|avversativ|copulativ|disgiuntiv|congiunz|preposiz", it) \
            or any(unknown(w, not words) for w in WORD.findall(it)):
        return                                        # a broken word, a note, a word no dictionary has
    if (tri.lower(), it.lower()) in seen:
        return
    seen.add((tri.lower(), it.lower()))
    if not words:
        tri, it = tri[0].upper() + tri[1:], it[0].upper() + it[1:]
    rows.append(["vec", tri, "it", it, "", "0", group])


ABBRS = set("sm sf smf smp sfp smpl sfpl va vn vr vnp vrp agg avv inter interiez cong prep pron part pp ppr m f n t "
             "loc prov fig met fam scherz iron volg sin dim accr pegg vezz art num sost plur p ant antiq esclam bot zool mar tecn milit mus eccl agr chim med geom gram arch leg giur comm teatr relig stor poet lett mil anat fis econ bot hot sto chir esm vri vet boi zool ornit ittiol entom miner tipogr archit".split())


def strip_abbr(b):
    """Drops the grammatical abbreviations at the start, with or without their period (OCR)."""
    while True:
        m = re.match(r"\s*([a-z]{1,8})\s*[.,]?\s*", b)
        if not m or m.group(1) not in ABBRS or not re.match(r"[a-z]{1,8}\s*[.,]|[a-z]{1,8}\s", b.lstrip()):
            return b.lstrip()
        b = b[m.end():]


HEAD = re.compile(r"\{\{lemma\|([^{}|]+)\}\}")
for name in sorted(os.listdir(P)):
    page = int(name[:4])
    text = gzip.open(os.path.join(P, name), "rt", encoding="utf-8").read()
    text = re.sub(r"<noinclude>.*?</noinclude>|<includeonly>.*?</includeonly>", "", text, flags=re.S)
    if "{{lemma" not in text:
        continue                                      # front and back matter
    # (ii) headword and its first Italian equivalent
    parts = HEAD.split(text)
    for head, body in zip(parts[1::2], parts[2::2]):
        head = plain(head).replace("''", "").strip()
        b = plain(re.sub(r"''", "\x01", body)).lstrip(" ,")
        b = strip_abbr(b)
        if not re.fullmatch(r"[A-Za-zÀ-ÿ’']+", head) or re.match(r"(?:v|vedi|V)\.?\s|lo stesso|\x01|e\s", b):
            continue
        first = re.split(r"[;,:.(\x01—]", b)[0].strip()
        if first and re.fullmatch(r"[a-zà-ÿ]{3,}(?: [a-zà-ÿ]{2,})?", first) and first.split()[0] not in ABBRS \
                and not re.search(r"\b(?:di|da|del|il|lo|la|che|per|chi)$", first):
            add(head.lower(), first, f"lemma:{page}", words=True)
    # (i) phrases, as in fetch/kosovitz.py
    text = plain(re.sub(r"''", "\x01", text)).replace("\x01", "''")
    for m in re.finditer(r"„?\s*''([^']{8,}?)''\s*—\s*([^„“'—]{5,}?)[“\"]", text):
        tri, it = m.group(1).strip(" „"), m.group(2)
        if triestine(tri) and ITA.search(it) or (triestine(tri) and len(WORD.findall(it)) >= 3):
            add(tri, it, f"frase:{page}")
    for m in re.finditer(r"(—\s*)?''([^']+?)''\s*,\s*(?=([^']*))", text):
        if m.group(1) or not triestine(m.group(2)) or m.group(2).endswith(".") \
                or re.search(r"\bo\s*$", text[max(0, m.start() - 4):m.start()]):  # second of two
            continue
        it = best(m.group(2), m.group(3))
        if it:
            add(m.group(2), it, f"frase:{page}")

with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
