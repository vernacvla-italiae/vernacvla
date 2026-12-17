"""Teresa Giaimo, Dal dialetto alla lingua. Esercizi di traduzione dai dialetti della Liguria (genovese), part 2 for
the fourth class (Firenze, Bemporad, 1924): school stories in Genoese with the Italian translation in the facing
column, from lij.wikisource ("Ezerçiççi 2 Giaimo 1924"). Each story page lists the page sections that hold its
Genoese text (proofread); the other sections of the same pages hold the Italian column, still raw OCR. The two sides
of a story are aligned sentence by sentence (Gale and Church), and a pair is kept only if the lengths agree and the
two sides share enough word skeletons (first two consonants), since Genoese and Italian are close; the didactic accents inside the Italian
words are removed, the column-break debris of the Italian OCR is cleaned, the title and the tail of a neighbouring
sentence are cut at either end of both sides, and a pair whose two sides still count a different number of sentences is
dropped; the OCR of the Italian keeps some broken words. The book's footnotes (glosses of single words) are dropped. lij, clean=0, group = story.

    python fetch/giaimo.py <data> [--download]
"""
import gzip, html, json, re, sys, time, unicodedata, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://lij.wikisource.org/w/api.php?"
OUT = data_dir() / "ligure" / "giaimo"
RAW = OUT / "raw" / "giaimo.json.gz"
IAOCR = OUT / "raw" / "giaimo_ia_djvu.txt.gz"
BOOK, INDEX = "Ezerçiççi 2 Giaimo 1924", "Giaimo.dal.dialetto alla.lingua.2.1924.pdf"


def api(**q):
    time.sleep(1.1)
    q.update(format="json", formatversion=2)
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                             timeout=120).read())


def fetch_prefix(ns, prefix):
    out, cont = {}, {}
    while True:
        d = api(action="query", generator="allpages", gapnamespace=ns, gapprefix=prefix, gaplimit=50,
                prop="revisions", rvprop="content", rvslots="main", **cont)
        for p in d.get("query", {}).get("pages", []):
            if "revisions" in p:
                out[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
        if "continue" not in d:
            return out
        cont = d["continue"]


def download():
    raw = {"stories": fetch_prefix(0, BOOK + "/"), "pages": fetch_prefix(250, INDEX + "/")}
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(raw, ensure_ascii=False).encode("utf-8")))
    time.sleep(1.1)
    url = "https://archive.org/download/genoveseGiaimo/genoveseGiaimo_djvu.txt"
    IAOCR.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()))


def vocabulary():
    """Words of the Internet Archive OCR of the same book, whose Italian keeps the spaces right."""
    return set(re.findall(r"[^\W\d_]+", gzip.decompress(IAOCR.read_bytes()).decode("utf-8").lower()))


def mend(s, vocab):
    """Rejoin the words that the wikisource OCR splits ("Q uésta", "Cam m ina", "raccom andò")."""
    toks = s.split(" ")
    out = []
    for t in toks:
        if out:
            a, b = out[-1], t
            wa, wb = re.sub(r"^\W+", "", a), re.sub(r"\W+$", "", b)
            j = (wa + wb).lower()
            if wa and wb and re.fullmatch(r"[^\W\d_]+", wa + wb) and j in vocab and \
                    (wa.lower() not in vocab or wb.lower() not in vocab or len(wa) == 1 or len(wb) == 1):
                out[-1] = a + b
                continue
        out.append(t)
    return " ".join(out)


def sections(text):
    text = re.sub(r"(?s)<noinclude>.*?</noinclude>", "", text)
    return {int(n): body for n, body in re.findall(r'(?s)<section begin="?(\d+)"?\s*/>(.*?)<section end', text)}


def plain(s, ocr=False):
    s = re.sub(r"(?s)<ref.*?</ref>|<ref[^>]*/>", "", s)
    s = re.sub(r"(?m)^\s*\(\s*[*'’\d]\s*\).*$", "", s)                 # footnotes of the OCR column
    s = re.sub(r"\(\s*[*'’\d]+\s*\)|\[\d\]", "", s)                     # note calls
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'{2,}|\[\[[^\]]*\]\]", " ", s)
    s = html.unescape(s).replace("’", "'")
    if ocr:
        s = re.sub(r"\u00ad\s*", "", s)                                  # soft hyphens at line ends
        s = re.sub(r"(?<!\w)1 ?'\s?(?=\w)", "l'", s)
        s = re.sub(r"(?<!\w)([dlDL]) '(?=\w)", r"\1'", s)                # "d 'acido"
        s = re.sub(r"(?<!\w)i0(?!\w)", "io", s)
        s = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", s)                  # hyphenated line ends
        s = re.sub(r"\b([mMpPoOaAuUsS]) (a|ai|o|er|ure|ri|re|ima|ente)\b", r"\1\2", s)   # "m ai", "prim a"
        s = re.sub(r"\b([A-Z]) ([a-zàèéìòù]{1,})", r"\1\2", s)
        s = re.sub(r"\s+([,;:.!?])", r"\1", s)
        s = re.sub(r"\bGiaimo,\s*\S+", "", s)                              # running foot of the page
        s = re.sub(r"([a-zàèéìòù])- (?:I )?([a-zàèéìòù])", r"\1\2", s)   # "vo- luto", "gio- I care"
    return " ".join(s.replace("\u00ad", "").split())


def unaccent(s):
    """The book marks the stress and the open or closed vowel inside Italian words (compassióne, piètra, quésto)
    for the pupils; only a final accent is spelled in Italian."""
    return re.sub(r"[àèéìíòóùú](?=[^\W\d_])",
                  lambda m: unicodedata.normalize("NFD", m[0])[0], s)


def trim(s):
    """Drop the pieces of a neighbouring sentence that the alignment leaves at the ends of the Italian side: the
    tail of a word cut at the page end ("gannì. Barava"), a word cut at the end ("« Do-") and page debris."""
    s = re.sub(r"^[a-zà-ù]+[.,;:] (?=[«A-ZÀ-Ú])", "", s)
    s = re.sub(r"\s+(?:«\s*)?[^\W\d_]+-$|\s+[^\W\d_]{1,2}-:$", "", s)
    return s.strip()


def debris(s, lij):
    """The column breaks and misreadings that survive in the Italian OCR: a word cut by "- I", "-." or "-;"
    ("poten- I do", "dispen-. sando"), the stray I of the column rule ("siI decise", "prima I osteria"), and a few
    glued or misread words; "egli" is read "e gli" only where the Genoese has "e u gh'"."""
    s = re.sub(r"([a-zà-ù])-[.;]? (?:I )?([a-zà-ù])", r"\1\2", s)
    s = re.sub(r"(?<=[a-zà-ù])I(?=[\s,.;:!?])", "", s)
    s = re.sub(r"(?<=[a-zà-ù,;:]) I (?=[a-zà-ù])", " ", s)
    for a, b in (("D;o", "Dio"), ("Am ezzanotte", "A mezzanotte"), ("Aquesto", "A questo"), ("deH'", "dell'"),
                 ("eglj", "egli"), ("églj", "egli")):
        s = s.replace(a, b)
    s = re.sub(r"\bea\b", "e a", s)
    if re.search(r"\be u gh'", lij):
        s = re.sub(r"\begli(?= \w+[aiòì]\b)", "e gli", s)
    return s


ENDS = re.compile(r"[.!?…]+[»\"]?(?=\s|$)")


def sentences(s):
    """Number of sentences, a trailing piece without a full stop counted as one; quotes are left out, and a ! or ?
    followed by a lower-case word does not end the sentence."""
    t = re.sub(r"\s+(?=[.!?…,;:])", "", re.sub(r"[«»\"()<>]", " ", s)).strip()
    n = len(re.findall(r"[.!?…][.!?…,;:]*(?=\s+[^a-zà-ù—–-]|$)", t))
    return n + (not re.search(r"[.!?…][.!?…,;:]*$", t))


def cut_tail(s):
    """Drop what follows the last full stop (the start of the next sentence, "... arrivano. Il quale")."""
    m = list(ENDS.finditer(s))
    return s[:m[-1].end()] if m and m[-1].end() < len(s) else s


def plain_title(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if c.isalpha())


def skeleton(s):
    """First two consonants of each word, Genoese spellings mapped to Italian ones (ç, x > c, z > g, sc > s)."""
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))
    s = s.replace("ç", "c").replace("x", "c").replace("z", "g").replace("sc", "s")
    out = set()
    for w in re.findall(r"[^\W\d_]{3,}", s):
        k = re.sub(r"[aeiouhjy]", "", w)[:2]
        if len(k) == 2:
            out.add(k)
    return out


def sim(a, b):
    sa, sb = skeleton(" ".join(a)), skeleton(" ".join(b))
    return len(sa & sb) / max(1, min(len(sa), len(sb)))


def align(a, b):
    """Gale and Church beads, with the length cost plus a penalty for sentences that share few word skeletons."""
    beads = {(1, 1): 0.0, (2, 1): 1.0, (1, 2): 1.0, (1, 0): 4.0, (0, 1): 4.0}
    ra = sum(len(x) for x in b) / max(1, sum(len(x) for x in a))
    n, m, inf = len(a), len(b), float("inf")
    D = [[inf] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            for (di, dj), pen in beads.items():
                if i < di or j < dj or D[i - di][j - dj] == inf:
                    continue
                c = pen
                if di and dj:
                    la, lb = sum(len(x) for x in a[i - di:i]), sum(len(x) for x in b[j - dj:j])
                    c += abs(ra * la - lb) / (ra * la + lb) * 4 + (1 - sim(a[i - di:i], b[j - dj:j])) * 6
                if D[i - di][j - dj] + c < D[i][j]:
                    D[i][j], B[i][j] = D[i - di][j - dj] + c, (di, dj)
    out, i, j = [], n, m
    while i or j:
        di, dj = B[i][j]
        out.append((a[i - di:i], b[j - dj:j]))
        i, j = i - di, j - dj
    return out[::-1]


SENT = re.compile(r"(?<=[.!?:;»])\s+(?=[«\"A-ZÀ-ÚÈÉÌÒÙ(])")

if "--download" in sys.argv:
    download()

raw = json.loads(gzip.decompress(RAW.read_bytes()))
VOCAB = vocabulary()
pages = {int(t.rsplit("/", 1)[1]): sections(x) for t, x in raw["pages"].items()}
rows = []
for title, text in sorted(raw["stories"].items()):
    tags = [tuple(re.search(r"\b%s=\"?(\d+)" % k, tag)[1] if re.search(r"\b%s=\"?(\d+)" % k, tag) else ""
                  for k in ("from", "to", "fromsection", "tosection")) for tag in re.findall(r"<pages[^>]*>", text)]
    lij_parts, it_parts, used = [], [], set()
    for f, t, fs, ts in tags:
        for n in range(int(f), int(t) + 1):
            secs = pages.get(n, {})
            lo = int(fs) if fs and n == int(f) else min(secs, default=0)
            hi = int(ts) if ts and n == int(t) else max(secs, default=0)
            for k in sorted(secs):
                if lo <= k <= hi:
                    lij_parts.append(secs[k])
                    used.add((n, k))
    for n in sorted({n for n, _ in used}):
        for k, body in sorted(pages[n].items()):
            if (n, k) not in used and k > min(kk for nn, kk in used if nn == n):
                it_parts.append(body)                  # the Italian column after this story's Genoese
    lij = [s for p in lij_parts for s in SENT.split(plain(p))]
    it_text = []
    for p in it_parts:
        p = plain(p, ocr=True)
        if it_text and re.search(r"[a-zà-ù]-$", it_text[-1]):
            it_text[-1] = it_text[-1][:-1] + p         # a word cut by the page ("con in-" / "gannì.")
        else:
            it_text.append(p)
    ita = [s for p in it_text for s in SENT.split(mend(mend(p, VOCAB), VOCAB))]
    lij, ita = [s for s in lij if len(s) > 1], [s for s in ita if len(s) > 1]
    if not lij or not ita:
        continue
    story = title.split("/", 1)[1]
    for a, b in align(lij, ita):
        if not a or not b:
            continue
        sa = skeleton(" ".join(a))
        if len(sa) < 2 or sim(a, b) < 0.34:
            continue
        a, b = " ".join(a), re.sub(r"(?<=\w)m (?=(?:and|i\b))", "m", " ".join(b))   # "Dom andam i"
        b = unaccent(trim(debris(mend(b, VOCAB), a)))
        first = re.match(r"[^.!?]*[.!?]\s+", a)
        if first and plain_title(first[0]) == plain_title(story):
            a = a[first.end():]                        # the story's title
        a = re.sub(r"^[a-zà-ù][^.!?«»]*[.!?]\s+(?=[«A-ZÀ-ÚÜ])", "", a)   # the tail of the previous sentence
        b = re.sub(r"^[a-zà-ù][^.!?«»]*[.!?]\s+(?=[«A-ZÀ-ÚÜ])", "", b)
        if b.startswith("«") and re.match(r"[^«]{3,}:\s*«", a):
            a = a[a.index("«"):]                       # "Giuan u s'é missu a criâ: « ..." against "« ..."
        b = re.sub(r"^\(\(\s*|^<\(\s*", "« ", b)                       # "((" and "<(" read for «
        if a.startswith("«") and re.match(r"[^«]{3,}:\s*«", b):
            b = b[b.index("«"):]
        if plain_title(a) == plain_title(story):
            continue                                   # the title alone
        if ENDS.search(a[-3:]) and not ENDS.search(b[-3:]):
            b = cut_tail(b)                            # the Italian runs on into the next sentence
        elif ENDS.search(b[-3:]) and not ENDS.search(a[-3:]):
            a = cut_tail(a)
        elif re.search(r"[;:,]$", b) and re.search(r"[^\W\d_]$", a):
            a = re.sub(r"(?<=[;:,])[^;:,]*$", "", a).strip()     # "... ninte de stranu; allua u"
        elif re.search(r"[;:,]$", a) and re.search(r"[^\W\d_]$", b):
            b = re.sub(r"(?<=[;:,])[^;:,]*$", "", b).strip()
        if sentences(a) != sentences(b):
            continue                                   # a sentence of one side has no counterpart
        if len(re.findall(r"[^\W\d_]+", a)) < 3:
            continue                                   # an interjection ("Gesù, Maria")
        if not 0.6 <= len(b) / len(a) <= 1.6:
            continue
        if re.search(r"[üâêôûÜ]|\bünn|\bu l'|\b(gh'|ghe|cuscì|nu)\b", b):
            continue                                   # a Genoese verse page read as the Italian column
        if re.search(r"[^\w\s.,;:!?«»\"'()\-—…àèéìòùÀÈÉÌÒÙ]", b):
            continue                                   # OCR debris (^, ■, $) on the Italian side
        rows.append(("lij", a, "it", b, "", 0, story))
write(OUT, rows)
