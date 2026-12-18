"""Variety forms and locutions of the Vocabolar dl ladin leterar (VLL, vol. 1: Lessich documenté dant l 1879), ed.
Paul Videsott (Bozen-Bolzano, bu,press, 2020; Scripta Ladina Brixinensia V, open access, CC BY-SA 4.0), from the
transcription of the book on the multilingual Wikisource (Index:Vocabolardlladinleterar.pdf, dictionary pages
36-1129; the text of the born-digital PDF with its bold and italics, put in by BrolloBot).

    python fetch/vll_ladin.py <data> [--download]

Each full entry has a headword in Ladin Dolomitan (the written koine), a line with the form of every valley
("gad. davijin Badia davijin grd. daujin fas. davejin caz. davejin, da vejin bra. da vejin ... amp. daejin LD
davejin"), then its senses: a definition in bold italics followed by the valleys and dictionaries that attest it
("(gad. DLS 2002, grd. L 1933; ...)"), the Italian equivalent after the circled I and the German one after the
circled D, and the quotations after the diamond. Locutions start with a black diamond ("vegnì davejin (grd. DLS
2002, fas. Mz 1976) Ⓘ avvicinarsi Ⓓ sich nähern").

lexicon.tsv: every valley form with the Italian (pivot it) and the German (pivot de) equivalents of each sense
that the valley attests (all senses when a sense names no valley). pairs.tsv: the multiword forms in the same way,
and the locutions, which the book spells in Ladin Dolomitan: a locution is kept only for a single variety code
and when all its words occur in the forms or in the normalised quotations (the bold part) of that variety.
Valleys: gad. mar. Badia (Val Badia and Marebbe) -> lld, grd. -> lld_gherd, fas. caz. bra. moe. -> lld_fassan,
fod. col. amp. -> lld_misc; LD and MdR (Micurá de Rü's spelling) are not kept. clean=0, group = page and
headword. The quotations have no translation and are not used as pairs.
"""
import gzip, json, re, sys, time, unicodedata, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://wikisource.org/w/api.php"
D = data_dir() / "ladino" / "vll-ladin-leterar"
RAW = D / "raw" / "pages.json.gz"
FIRST, LAST = 36, 1129

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    pages = json.loads(gzip.decompress(RAW.read_bytes())) if RAW.exists() else {}
    todo = [p for p in range(FIRST, LAST + 1) if str(p) not in pages]
    for i in range(0, len(todo), 50):
        titles = "|".join(f"Page:Vocabolardlladinleterar.pdf/{p}" for p in todo[i:i + 50])
        q = urllib.parse.urlencode(dict(action="query", prop="revisions", rvprop="content", rvslots="main",
                                        titles=titles, format="json", formatversion=2))
        d = json.loads(urllib.request.urlopen(urllib.request.Request(API + "?" + q, headers=UA), timeout=120).read())
        for pg in d["query"]["pages"]:
            if "revisions" in pg:
                pages[pg["title"].rsplit("/", 1)[1]] = pg["revisions"][0]["slots"]["main"]["content"]
        RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode()))
        time.sleep(1)

pages = json.loads(gzip.decompress(RAW.read_bytes()))

CODE = {"gad": "lld", "mar": "lld", "Badia": "lld", "grd": "lld_gherd", "fas": "lld_fassan", "caz": "lld_fassan",
        "bra": "lld_fassan", "moe": "lld_fassan", "fod": "lld_misc", "col": "lld_misc", "amp": "lld_misc",
        "S. Martin": "lld", "Calfosch": "lld", "LD": None, "MdR": None}
VAR = r"(?:gad|mar|Badia|S\. Martin|Calfosch|grd|fas|caz|bra|moe|fod|col|amp|LD|MdR)"
TAG = re.compile(r"(?:^|[\s,;(])(" + VAR + r")\.?(?=[\s,;)]|$)")

# one text: drop the page furniture, keep <b> and <i>
text = ""
for p in range(FIRST, LAST + 1):
    t = pages.get(str(p), "")
    t = re.sub(r"<noinclude>.*?</noinclude>", "", t, flags=re.S)
    text += f"\n@@PAGE {p}@@\n" + t
text = text.replace("&lt;", "<<").replace("&gt;", ">>").replace("&amp;", "&")
text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)          # words split at a line end ("da-\nvert")
# and at a page end ("col. bon-" / "danza"): join the word, the page mark goes after it
text = re.sub(r"(\w)-[ \t]*\n(@@PAGE \d+@@)\n\s*(\w+)", r"\1\3\n\2\n", text)


def plain(s):
    s = re.sub(r"\{\{lemma\|([^|}]*)\|?[^}]*\}\}", r"\1", s)
    s = re.sub(r"<[^>]*>", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    # a hyphen left by a line break inside a word ("elemo- sina"), not "ante- o post-"
    s = re.sub(r"(?<=[^\W\d_])- (?!(?:e|o|und|oder)\b)(?=[a-zà-ÿ])", "", s)
    return re.sub(r"(?<=[^\W\d_])- (?=[A-ZÄÖÜ])", "-", s)            # "Hunds- Veilchen"


def qual(s):
    """The equivalent without the usage label the book prints after it ("pesante fig.")."""
    s = re.sub(r"(?:\s+(?:fig|scherz|spreg|iron|lett|ant|pop|fam|euf|rar)\.?)+\s*$", "", plain(s).strip(" ;."))
    return s if re.fullmatch(r"[^()<>=↦\[\]{}|]+", s) else ""


entries = re.split(r"(?=<b>\{\{lemma\|)", text)
page, rows, vocab, locs = FIRST, [], {}, []
for e in entries:
    pm = re.findall(r"@@PAGE (\d+)@@", e)
    head = re.match(r"<b>\{\{lemma\|([^|}]*)", e)
    e2 = re.sub(r"@@PAGE \d+@@", " ", e)
    if not head:
        page = int(pm[-1]) if pm else page
        continue
    lemma = head.group(1).strip()
    grp = f"p{page} {lemma}"
    page = int(pm[-1]) if pm else page
    if "↦" in e2.split("<br>")[0]:
        continue                                        # cross-reference
    parts = e2.split("<br>")
    if len(parts) < 3:
        continue
    # the forms line: "gad. davijin Badia davijin grd. daujin fas. davejin caz. davejin, da vejin ..."
    fl = plain(parts[1])
    forms = {}
    for m in re.finditer(r"(?:^|\s)(" + VAR + r")\.?\s+(.*?)(?=\s" + VAR + r"\.?\s|$)", fl):
        code = CODE[m.group(1)]
        if not code:
            continue
        for f in m.group(2).split(","):
            f = re.sub(r"[†*]|\(.*?\)|\[.*?\]", "", f).strip(" .;")
            if f and re.fullmatch(r"[^\W\d_][\w’'\- ]*", f) and len(f.split()) <= 4:
                forms.setdefault(code, []).append(f)
    for code, fs in forms.items():
        for f in fs:
            vocab.setdefault(code, set()).update(w.lower() for w in re.findall(r"\w+", f))
    body = " ".join(parts[2:])
    # normalised quotations: bold part inside italics, followed by source and "(valley)"
    for q, v in re.findall(r"<i><b>\s*[a-z]\)\s*(.*?)</b>.*?\((" + VAR + r")\.?\)", body, flags=re.S):
        c = CODE.get(v)
        if c:
            vocab.setdefault(c, set()).update(w.lower() for w in re.findall(r"\w+", plain(q)))
    # senses and locutions: chunks ending with Ⓘ ... Ⓓ ...
    for m in re.finditer(r"(◆\s*<b>(?P<loc>.*?)</b>\s*)?(?:<i><b>(?P<defn>.*?)</b></i>\s*)?"
                         r"\((?P<tags>[^()]*)\)\s*Ⓘ(?P<it>[^Ⓓⓘ◇◆]*)Ⓓ(?P<de>[^◇◆]*?)(?=◇|◆|<b>\d|$)", body, flags=re.S):
        tags = {CODE[t] for t in TAG.findall(m.group("tags")) if CODE.get(t)}
        it, de = qual(m.group("it")), qual(m.group("de"))
        if m.group("loc"):
            locs.append((re.sub(r"\s+\d+$", "", plain(m.group("loc")).strip(" ,.")), tags, it, de, grp))
            continue
        for code in (tags or set(forms)) & set(forms):
            for f in forms[code]:
                rows.append((code, f, it, de, grp))

def fold(s):
    return unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode()


def refs(f, it, de):
    """The Italian and German equivalents, without the German one when it repeats the Italian (a place name) and
    without an equivalent that is the form itself up to accents ("Cianton de Bértol" / "Cianton de Bertol")."""
    for piv, ref in (("it", it), ("de", "" if de == it else de)):
        if ref and fold(ref) != fold(f):
            yield piv, ref


out = {"lexicon.tsv": [], "pairs.tsv": []}
for code, f, it, de, grp in rows:
    name = "pairs.tsv" if " " in f else "lexicon.tsv"
    for piv, ref in refs(f, it, de):
        if ref:
            out[name].append((code, f, piv, ref, "", 0, grp))
nloc = 0
for loc, tags, it, de, grp in locs:
    if len(tags) != 1 or len(loc.split()) < 2:
        continue
    code = next(iter(tags))
    if not all(w.lower() in vocab.get(code, ()) for w in re.findall(r"\w+", loc)):
        continue
    nloc += 1
    for piv, ref in refs(loc, it, de):
        if ref:
            out["pairs.tsv"].append((code, loc, piv, ref, "", 0, grp + " ◆"))
print("locutions kept", nloc, "of", len(locs), file=sys.stderr)
import os
write(D, out["lexicon.tsv"])
os.replace(D / "pairs.tsv", D / "lexicon.tsv")
write(D, out["pairs.tsv"])
