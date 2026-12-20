"""Poesia e dialetti, the blog of Francesco Granatiero (fgranatiero.wordpress.com): proverbs, the fable of the
North Wind and the Sun and the parable of the Prodigal Son in the dialects of Apulia, the Salento and Calabria, each
with its Italian -> comuni/granatiero-sud.

    python fetch/granatiero_blog.py [<data>] [--download]

The posts are read from the public WordPress.com API (5 pages of 100 posts; the posts of the three
categories below are kept gzipped in raw/posts.json.gz);
only the posts filed under "dialetti pugliesi", "dialetti salentini" or "Dialetti calabresi" are used. The variety
comes from the province in the title (LE, BR: sal; CS, CZ, KR, VV, RC or the Calabrian category: cal; Altamura:
alt; the rest of Apulia: apu). Three kinds of text give pairs:
(i) proverbs (posts filed under "Proverbi", or with a PROVERBI heading, read from that heading): a dialect line
followed by its Italian, either on the next line or after "|"; the explanation that follows the literal
translation (a further sentence, or a bracket) is dropped, and the pair is kept only when the Italian has clearly
more words of the Italian vocabulary (the words of the Diodati Bible, kept in raw/italian_words.txt.gz) than the
dialect line, has a similar length and, when the two are on separate lines, shares enough consonant skeletons or
letter trigrams with it.
(ii) the fable of the North Wind and the Sun (category "Il vento e il sole"), many versions transcribed by
Granatiero from the recordings of the LFSAG of Turin: each version is aligned by sentences, as in
lfsag_tramontana.py (whose raw page must be downloaded first), with the Italian the speakers translated, or with
the Italian version printed in the post when there is one (those of Neviano and San Marco in Lamis are free
retellings and give nothing); versions almost equal to
a written version of the LFSAG archive, or of a place that the archive gives in writing, are left out, since
comuni/lfsag-tramontana-sud has them in the archive's own transcription.
(iii) the parable of the Prodigal Son with verse numbers (Luke 15:11-32), mostly from Michele Melillo's recordings
(La parabola del figliuol prodigo nei dialetti italiani. I dialetti di Puglia, 1970), aligned by verse with the
Diodati 1885 (ebible.org ita1885), and passages of Luke with "[chapter:verse]" marks whose Italian the post gives
with the same marks.
The proverbs keep Granatiero's spelling (DAM); the parables and the fables are free in places: clean=0, group =
post title. Licence: no licence stated on the blog; research use only, not redistributed.
"""
import gzip, html, io, json, re, sys, time, pathlib, urllib.request, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import gale_church, sentences
from baleani_miracoli import cognates
import lfsag_tramontana as lfsag

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://public-api.wordpress.com/rest/v1.1/sites/fgranatiero.wordpress.com/posts/"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "granatiero-sud"
RAW = D / "raw"
CATS = {"dialetti pugliesi": "apu", "dialetti salentini": "sal", "Dialetti calabresi": "cal"}
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    if not (RAW / "posts.json.gz").exists():
        posts = []
        for page in range(1, 20):
            d = json.loads(get(f"{API}?number=100&page={page}&fields=ID,title,URL,categories,date,content"))
            posts += d["posts"]
            if len(posts) >= d["found"] or not d["posts"]:
                break
        posts = [p for p in posts if set(p["categories"]) & set(CATS)]
        (RAW / "posts.json.gz").write_bytes(gzip.compress(json.dumps(posts, ensure_ascii=False).encode()))
    if not (RAW / "luke15.json").exists():
        z = zipfile.ZipFile(io.BytesIO(get("https://ebible.org/Scriptures/ita1885_vpl.zip")))
        lines = z.read("ita1885_vpl.txt").decode("utf-8-sig").splitlines()
        luke = {int(m[1]): m[2].replace("[", "").replace("]", "") for m in
                (re.match(r"LUK 15:(\d+) (.*)", l) for l in lines) if m and int(m[1]) >= 11}
        (RAW / "luke15.json").write_text(json.dumps(luke, ensure_ascii=False))
        words = sorted({w.lower() for l in lines for w in WORD.findall(l.split(" ", 2)[-1])})
        (RAW / "italian_words.txt.gz").write_bytes(gzip.compress("\n".join(words).encode()))


def text(content):
    """The post as lines: a line per paragraph or <br>, the inline tags removed."""
    c = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</li>|</div>|</blockquote>|</figcaption>", "\n", content)
    c = html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ")
    return [" ".join(l.split()) for l in c.split("\n") if l.strip()]


def lang_of(post):
    t = html.unescape(post["title"])
    if re.search(r"\b(?:LE|BR)\b|Salent|Lecce|Brindisi", t) or "dialetti salentini" in post["categories"]:
        return "sal"
    if re.search(r"\b(?:CS|CZ|KR|VV|RC)\b|Calabria", t) or "Dialetti calabresi" in post["categories"]:
        return "cal"
    if "Altamura" in t:
        return "alt"
    return "apu"


class Italian:
    def __init__(self):
        self.words = set(gzip.decompress((RAW / "italian_words.txt.gz").read_bytes()).decode().split("\n"))

    def score(self, s):
        ws = [w.lower() for w in WORD.findall(s)]
        return sum(w in self.words for w in ws) / len(ws) if ws else 0.0


def first_sentences(it, dia):
    """The literal translation: as many sentences of the Italian line as the dialect line has, no brackets."""
    it = re.sub(r"\s*\([^)]*\)", "", it).strip()
    it = re.sub(r"([.!?])\.+", r"\1", it)
    n = max(1, len(re.findall(r"[.!?](?:\s|$)", dia)))
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ú«“\"])", it)
    return " ".join(parts[:n]).strip()


def overlap(a, b):
    """Share of the letter trigrams of the shorter text found in the other."""
    x, y = trigrams(a), trigrams(b)
    return len(x & y) / max(1, min(len(x), len(y)))


def proverbs(post, lines, ita):
    lang, group = lang_of(post), html.unescape(post["title"])
    head = next((k for k, l in enumerate(lines) if re.match(r"(?:VENTI )?PROVERBI\b", l)), None)
    i = head + 1 if head is not None else 0
    while i < len(lines):
        l = lines[i]
        if "|" in l:
            d, it = (x.strip() for x in l.split("|", 1))
            nxt, bar = 1, True
        elif i + 1 < len(lines):
            d, it, nxt, bar = l, lines[i + 1], 2, False
        else:
            break
        lit = first_sentences(it, d) if d and it else ""
        if d and lit and len(d) < 250 and ita.score(d) < 0.7 and ita.score(lit) >= 0.6 \
                and ita.score(lit) - ita.score(d) >= 0.2 and not re.match(r"\d", d) \
                and (bar or cognates(d, lit) >= 0.25 or overlap(d, lit) >= 0.2) and 0.4 <= len(lit) / len(d) <= 2.5:
            it = lit
            yield lang, re.sub(r"\s*\(\d+\)", "", d), "it", it, "", 0, group
            i += nxt
        else:
            i += 1


def fable_versions(lines):
    """[(title, text)] of the versions of a fable post: headed "I.", "II.", "1.", "2." or one version."""
    body = []
    for l in lines:
        if re.match(r"_{3,}|Fonte|Trascritt|Il dialetto è trascritto|La favola di Esopo", l):
            break
        if re.search(r"[ˈəɛɔʃʤʧ]", l):        # the IPA transcription that some posts add
            continue
        body.append(l)
    out, cur = [], None
    for l in body:
        h = re.match(r"(?:[IVX]+|\d)\.\s+(.*)", l)
        if h and len(l) < 80:
            cur = [h[1], []]
            out.append(cur)
        elif cur is not None:
            cur[1].append(l)
    if not out:
        start = next((k for k, l in enumerate(body) if re.search(r"[.!?]", l) and len(l) > 60), None)
        if start is None:
            return []
        out = [[body[start - 1] if start else "", body[start:]]]
    return [(t, " ".join(ls)) for t, ls in out]


def trigrams(s):
    s = re.sub(r"\W+", " ", s.lower())
    return {s[k:k + 3] for k in range(len(s) - 2)}


def fables(post, lines, ita, bases, known):
    lang, group = lang_of(post), html.unescape(post["title"])
    if any(re.search(r"\b" + re.escape(place) + r"\b", group) for place in known[1]):
        return            # the same recordings, in the archive's own transcription
    known = known[0]
    vs = fable_versions(lines)
    # the Italian version printed in the post: the paragraphs that read as Italian
    it_par = [l for l in lines if len(l) > 80 and ita.score(l) >= 0.85]
    for title, t in vs:
        dia = " ".join(l for l in sentences(t) if ita.score(l) < 0.8)
        dia = re.sub(r"\s*\(\d+\)", "", dia)
        if len(dia) < 200:
            continue
        tg = trigrams(dia)
        if any(len(tg & k) / max(1, len(tg | k)) > 0.5 for k in known):
            continue
        ds = sentences(dia)
        if it_par:
            cands = [sentences(" ".join(it_par))]
        elif lfsag.SALENTINE_STIMULUS.search(dia):
            continue
        else:
            cands = bases
        best = None
        for it in cands:
            al = gale_church(ds, it)
            cost = sum(c for _, _, c in al) / len(al)
            cog = sum(cognates(" ".join(a), " ".join(b)) for a, b, _ in al if a and b) / len(al)
            if best is None or -cog < best[0]:
                best = (-cog, cost, al)
        if best[1] > 1.5:
            continue          # a free retelling (Bari, Roseto Capo Spulico, Mottola)
        for a, b, cost in best[2]:
            d, i = " ".join(a), " ".join(b)
            if a and b and cost <= 3.5 and cognates(d, i) >= 0.25:
                yield lang, d, "it", i, "", 0, group + (f" ({title})" if title else "")


def parables(post, lines, ita, luke):
    lang, group = lang_of(post), html.unescape(post["title"])
    verses = {}
    for l in lines:
        m = re.match(r"(\d{1,2})\.?\s+(\D.*)", l)
        if m and 11 <= int(m[1]) <= 32 and ita.score(m[2]) < 0.8:
            verses[int(m[1])] = re.sub(r"\s*\(\d+\)", "", m[2])
    if len(verses) >= 10:
        for v, d in sorted(verses.items()):
            yield lang, d, "it", luke[str(v)], "", 0, f"{group} (Lc 15:{v})"
    # "[1:26] ..." passages with the Italian given with the same marks
    marked = re.findall(r"\[(\d+:\d+)\]\s*([^\[]+)", " ".join(lines))
    dia, it = {}, {}
    for ref, s in marked:
        s = re.sub(r"\s*\(\d+\)\s*$", "", s.strip())
        (it if ita.score(s) >= 0.85 else dia).setdefault(ref, s)
    for ref in dia:
        if ref in it:
            yield lang, dia[ref], "it", it[ref], "", 0, f"{group} (Lc {ref})"


def rows():
    posts = json.loads(gzip.decompress((RAW / "posts.json.gz").read_bytes()))
    ita = Italian()
    luke = json.loads((RAW / "luke15.json").read_text())
    tab = lfsag.table()
    bases = lfsag.italian_texts(tab)
    known = ([trigrams(lfsag.body(t, x)) for _, reg, _, t, x in tab if x and reg in lfsag.REGION],
             {re.sub(r"\s*\(.*", "", p) for _, reg, p, t, x in tab if x and reg in lfsag.REGION})
    for post in posts:
        cats = set(post["categories"])
        if not cats & set(CATS):
            continue
        lines = text(post["content"])
        if "Il vento e il sole" in cats:
            yield from fables(post, lines, ita, bases, known)
        elif "Proverbi" in cats or any(re.match(r"(?:VENTI )?PROVERBI\b", l) for l in lines):
            yield from proverbs(post, lines, ita)
        else:
            yield from parables(post, lines, ita, luke)


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(write(D, rows()))
