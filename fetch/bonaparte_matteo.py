"""Gospel of Matthew in the dialect versions printed for L.-L. Bonaparte (London, 1858-1869), aligned by verse
with the Italian Diodati 1885 and the English KJV (ebible.org, public domain): Bolognese 1862 and Romagnol of Faenza
1866 (eml), Roman 1861 (cit), all three from the OCR of one Internet Archive volume; Milanese and Bergamasque (lmo)
from it.wikisource, Venetian 1859 (vec) from vec.wikisource (transcriptions CC BY-SA). Run with --download first."""
import html, json, re, sys, time, urllib.parse, urllib.request, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

IA = "ilvangelodesanm00unkngoog"
VPL = ("ita1885", "eng-kjv")
WS = {  # variety: (lang, folder, wiki, title prefix of the chapter pages)
    "milanese": ("lmo", "lombardo", "it", "Il Vangelo di S. Matteo volgarizzato in dialetto milanese/Capp "),
    "bergamasco": ("lmo", "lombardo", "it", "Il Vangelo di S. Matteo volgarizzato in dialetto bergamasco/Capo "),
    "veneziano": ("vec", "veneto", "vec", "Il Vangelo di S. Matteo volgarizzato in dialetto veneziano/Capo "),
}
OCR = {"bolognese": ("eml", "emiliano"), "romanesco": ("cit", "comuni"), "romagnolo": ("eml", "emiliano")}
ROMAN = dict(I=1, V=5, X=10, L=50)


def diodati_keys(c, v):
    """The verses of the Diodati and the KJV for a verse of the Bonaparte versions, which follow the Vulgate
    (Matthew 17:14 of the Vulgate is 17:14-15 of the KJV)."""
    if c != 17 or v < 14:
        return [(c, v)]
    return [(17, 14), (17, 15)] if v == 14 else [(17, v + 1)]


def roman(s):
    n = 0
    for a, b in zip(s, s[1:] + " "):
        n += -ROMAN[a] if ROMAN.get(b, 0) > ROMAN[a] else ROMAN[a]
    return n


def get(url, tries=5):
    time.sleep(1)
    req = urllib.request.Request(url, headers={"User-Agent": "vernacvla/0.1 (https://github.com/vernacvla-italiae; research corpus)"})
    try:
        return urllib.request.urlopen(req, timeout=120).read()
    except urllib.error.HTTPError as e:
        if e.code != 429 or not tries:
            raise
        time.sleep(30)
        return get(url, tries - 1)


def api(wiki, **q):
    return json.loads(get(f"https://{wiki}.wikisource.org/w/api.php?" + urllib.parse.urlencode(dict(q, format="json", formatversion=2))))


def download(d):
    for folder in {f for _, f in OCR.values()} | {f for _, f, _, _ in WS.values()}:
        raw = d / folder / "bonaparte-matteo/raw"
        raw.mkdir(parents=True, exist_ok=True)
        for v in VPL:
            if not (raw / f"{v}_vpl.zip").exists():
                (raw / f"{v}_vpl.zip").write_bytes(get(f"https://ebible.org/Scriptures/{v}_vpl.zip"))
    raw = d / "emiliano/bonaparte-matteo/raw"  # the volume holds the Bolognese, Roman and Romagnol versions
    if not (raw / f"{IA}_djvu.txt").exists():
        (raw / f"{IA}_djvu.txt").write_bytes(get(f"https://archive.org/download/{IA}/{IA}_djvu.txt"))
    for name, (_, folder, wiki, prefix) in WS.items():
        raw = d / folder / "bonaparte-matteo/raw" / name
        raw.mkdir(exist_ok=True)
        pages = api(wiki, action="query", list="allpages", apprefix=prefix, aplimit=500)["query"]["allpages"]
        for p in pages:
            c = roman(p["title"][len(prefix):].strip())
            fn = raw / f"{c:02d}.html"
            if not fn.exists():
                fn.write_text(api(wiki, action="parse", page=p["title"], prop="text")["parse"]["text"], encoding="utf-8")
        print(name, len(pages), "chapters", file=sys.stderr)


def bible(raw, v, book):
    """{(chapter, verse): text} of one book; the bracketed supplied words keep their text, an all-caps first word is recased."""
    out = {}
    for line in zipfile.ZipFile(raw / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"(\w{3}) (\d+):(\d+) (.*)", line)
        if m and m[1] == book:
            out[int(m[2]), int(m[3])] = recase(m[4].replace("[", "").replace("]", ""))
    return out


def recase(s):
    return re.sub(r"^(\W*)([^\W\d_]{2,})", lambda m: m[1] + (m[2].capitalize() if m[2].isupper() else m[2]), s.strip())


# --- wikisource: verse numbers are given (as <sup> anchors or at the start of a paragraph) ---

def ws_lines(s):
    s = re.sub(r"<style.*?</style>|<link[^>]*>", "", s, flags=re.S)
    s = s[s.find("prp-pages-output"):]
    s = re.sub(r'<sup[^>]*class="reference".*?</sup>|<ol class="references".*?</ol>', "", s, flags=re.S)
    s = re.sub(r'<sup id="capitolo(?:&#95;|_)\d+(?:&#95;|_)versetto(\d+)".*?</sup>', r"\n\1 ", s, flags=re.S)
    s = re.sub(r'<div class="dropinitial"[^>]*>(.*?)</div>', r"\1", s, flags=re.S)
    s = re.sub(r"<br\s*/?>|</?p>|</?div[^>]*>|</?t[dr][^>]*>|</?table[^>]*>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    s = re.sub(r"\[p\.\s*\d+\s*modifica\]", " ", s)
    return [l.strip() for l in s.split("\n") if l.strip()]


def ws_chapter(fn):
    """{verse: text} of one chapter page."""
    L = ws_lines(open(fn, encoding="utf-8").read())
    i = next(k for k, l in enumerate(L) if re.fullmatch(r"(?i)cap(o|p)?\.?\s+[IVXL]+\.?", l))
    out, v = {1: ""}, 1
    for l in L[i + 1:]:
        m = re.match(r"(\d+)\s+(.*)", l)
        if m and v < int(m[1]) <= v + 3:
            v = int(m[1])
            out[v] = m[2]
        elif m and int(m[1]) <= v:
            print(fn.name, "out of order:", l[:60], file=sys.stderr)
            out[v] += " " + l
        else:
            out[v] += " " + l
    return {k: re.sub(r"\s+", " ", t).strip() for k, t in out.items()}


# --- the OCR volume: verse numbers at line start, chapters found from the running heads ---

HEAD = re.compile(r"^\W*[CGO][AÀa][PFRpf][IL]?\b\.?\s*([IVXLlimnTt]*)[\W\s]*(\d*|Ili|ai)\W*$")


def chapnum(s):
    s = s.replace("m", "III").replace("n", "II").replace("Ili", "III").replace("Vili", "VIII")
    s = re.sub(r"[ilTt]", "I", s)
    s = re.sub(r"L$", "I", s)  # "XL" for "XI", "IIL" for "III"
    try:
        return roman(s) if re.fullmatch(r"X{0,2}(IX|IV|V?I{0,3})", s) and s else None
    except KeyError:
        return None


def ocr_sections(path):
    """The three versions of the volume: lists of lines from the "Cap. I." heading to the end of the version."""
    L = open(path, encoding="utf-8").read().split("\n")
    starts = [k for k, l in enumerate(L) if re.match(r"^\s*VOLGARIZZATO", l)] + [len(L)]
    out = []
    for a, b in zip(starts, starts[1:]):
        i = next(k for k in range(a, b) if re.fullmatch(r"\s*[CG]ap\.?\s*[IL1l]\.?\s*", L[k]))
        out.append(L[i:b])
    return dict(zip(("bolognese", "romanesco", "romagnolo"), out))


def ocr_tokens(lines):
    """('head', chapter or None) for headings and running heads, ('num', n, rest) for a numbered line, ('text', line)."""
    for l in lines:
        s = l.strip()
        if not s:
            continue
        m = HEAD.match(s)
        if m and len(s) < 22:
            yield ("head", chapnum(m[1]))
        elif re.fullmatch(r"\W*(\d+\W*)?S\.\s*MAT\S*\W*(\d+)?\W*|\W*\d*\W*|.{0,4}", s):  # "S. MATTI." heads, page numbers, noise
            yield ("head", None)
        elif re.match(r"(\d)\s(\d)\s+\D", s):  # "1 1 Giosi" for 11
            yield ("num", int(s[0] + s[2]), s[3:].strip())
        elif re.match(r"(\d{1,2})\s+\D", s):
            n, rest = s.split(None, 1)
            yield ("num", int(n), rest)
        else:
            yield ("text", s)


def ocr_verses(lines, counts, name):
    """{(chapter, verse): text}, keeping only the verses whose start and end are both certain.
    A verse is certain when it starts at its number and ends at the next number in the same chapter, or, for the
    last verse, at a heading followed by an all-caps first word (the first verse of the next chapter)."""
    segs = []  # [chapter, verse, lines, certain_end]
    c, v, seen_head, mism = 1, 1, False, []
    cur = [1, 1, [], False]
    for t in ocr_tokens(lines):
        if t[0] == "head":
            seen_head = True
            if t[1] and t[1] not in (c, c + 1):
                mism.append((c, v, t[1]))
            continue
        if t[0] == "num":
            n = t[1]
            if v < n <= v + 3:
                cur[3] = n == v + 1
                segs.append(cur)
                v, cur = n, [c, n, [t[2]], False]
                seen_head = False
                continue
            if n == v and cur[2]:  # the number before was misread (e.g. 6 for 5): drop the verse it opened
                segs.append(cur)
                cur = [c, n, [t[2]], False]
                continue
            if n < v and seen_head and n > 1:  # the start of a chapter fell on a page missing from the scan
                segs.append(cur)
                c, v, cur = c + 1, n, [c + 1, n, [t[2]], False]
                seen_head = False
                continue
        line = t[1] if t[0] == "text" else str(t[1]) + " " + t[2]
        if seen_head and v >= counts.get(c, 99) - 1 and len(re.match(r"\W*(\S*)", line)[1]) > 1 \
                and sum(ch.isupper() for ch in line.split()[0]) >= 2:
            # first verse of the next chapter: the last verse ends here only if it was the expected last verse
            cur[3] = v == counts.get(c)
            segs.append(cur)
            c, v, cur = c + 1, 1, [c + 1, 1, [line], False]
            seen_head = False
            continue
        cur[2].append(line)
    segs.append(cur)
    for x in mism:
        print(name, "running head says chapter", x[2], "at", x[:2], file=sys.stderr)
    out = {}
    for c, v, ls, ok in segs:
        if ok and ls:
            t = ""
            for l in ls:
                t = t[:-1] + l if t.endswith("-") else (t + " " + l).strip()
            t = re.sub(r"-?■-?|[•»«]", " ", t).replace("^", "'")  # OCR of rules and apostrophes
            t = re.sub(r"^\W*", "", t) if v == 1 else t
            out[c, v] = t
    return out


def rows(d):
    sec = None
    for name, (lang, folder) in OCR.items():
        raw = d / folder / "bonaparte-matteo/raw"
        if sec is None:
            sec = ocr_sections(d / "emiliano/bonaparte-matteo/raw" / f"{IA}_djvu.txt")
        it, en = bible(raw, "ita1885", "MAT"), bible(raw, "eng-kjv", "MAT")
        counts = {}
        for c, v in it:
            counts[c] = max(counts.get(c, 0), v)
        counts[17] -= 1  # Vulgate versification
        dia = ocr_verses(sec[name], counts, name)
        yield folder, name, lang, dia, it, en
    for name, (lang, folder, _, _) in WS.items():
        raw = d / folder / "bonaparte-matteo/raw"
        it, en = bible(raw, "ita1885", "MAT"), bible(raw, "eng-kjv", "MAT")
        dia = {}
        for fn in sorted((raw / name).glob("*.html")):
            c = int(fn.stem)
            ch = ws_chapter(fn)
            got = {k for v in ch for k in diodati_keys(c, v)}
            ref = {k for k in it if k[0] == c}
            if not got <= ref:
                print(name, "chapter", c, "skipped: verses", sorted(got - ref), "not in the Diodati", file=sys.stderr)
                continue
            lost = [v for v in range(1, max(ch)) if v not in ch]  # a verse number lost in the transcription:
            for v in lost:                                        # the verse before it holds two verses
                ch.pop(v - 1, None)
            if lost or ref - got:
                print(name, "chapter", c, "numbers lost", lost, "verses not transcribed", sorted(v for _, v in ref - got), file=sys.stderr)
            dia.update({(c, v): t for v, t in ch.items()})
        yield folder, name, lang, dia, it, en


def main():
    d = data_dir()
    if "--download" in sys.argv:
        download(d)
        return
    out = {}
    for folder, name, lang, dia, it, en in rows(d):
        chaps = sorted({c for c, _ in dia})
        print(name, len(dia), "verses in", len(chaps), "chapters; missing chapters:",
              sorted(set(range(1, 29)) - set(chaps)), file=sys.stderr)
        for (c, v), t in sorted(dia.items()):
            g, ks, t = f"{name}-MAT-{c}", diodati_keys(c, v), recase(t)
            if not all(k in it for k in ks):
                continue
            r = len(t) / len(" ".join(it[k] for k in ks))
            if not 0.5 <= r <= 2:  # a verse boundary placed elsewhere (the versions follow the Vulgate) or an OCR slip
                continue
            for pivot, ref in (("it", it), ("en", en)):
                if all(k in ref for k in ks):
                    out.setdefault(folder, []).append((lang, t, pivot, " ".join(ref[k] for k in ks), "", int(name not in OCR), g))  # OCR text: training only
    for folder, rs in out.items():
        print("==", folder, file=sys.stderr)
        write(d / folder / "bonaparte-matteo", rs)


main()
