"""Giovanni Meli, Don Chisciotti e Sanciu Panza (poem in 12 cantos of ottava rima, Sicilian), each octave with the
octave of the Italian verse translation of Giuseppe Gazzino (Poesie di Giovanni Meli, versione dal dialetto siciliano,
Don Chisciotte, Genova, 1858), which renders the poem octave by octave with the same numbering. The Sicilian is the
proofread transcription of it.wikisource (Poesie siciliane, Palermo, 1857, pages 217-297, octaves marked {{o|N|of}});
the Italian is the OCR of the Internet Archive scan (Google Books).

    python fetch/meli_gazzino.py <data> [--download]

In the OCR the octave numbers are often misread or lost, so the verse lines are cut into groups at every short line
(a number, a misread number, a heading) and a group is used only when it holds a whole number of octaves (8 lines
each); its octaves are numbered from the number read at its start or, when that is unreadable, from the end of the
previous group, if that was whole too. Cantos are told apart by the running heads ("CANTO SECONDO"); the octave
before number 1 is the argument (ARGUMENTU), kept as octave 0. A pair is an octave on each side, lines joined by
" / ". The translation is in verse and free within the octave: clean=0; group = canto.octave.
"""
import difflib, gzip, unicodedata, html, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
OUT = data_dir() / "siciliano" / "meli-gazzino"
RAW_SCN = OUT / "raw" / "meli-pages.json.gz"
RAW_IT = OUT / "raw" / "gazzino-djvu.txt.gz"
IA = "https://archive.org/download/bub_gb_gh6ptyhWQjkC/bub_gb_gh6ptyhWQjkC_djvu.txt"
ORD_IT = ["primo", "secondo", "terzo", "quarto", "quinto", "sesto", "settimo", "ottavo", "nono", "decimo",
          "undecimo", "duodecimo"]
ORD_SCN = ["primu", "secunnu", "terzu", "quartu", "quintu", "sestu", "settimu", "ottavu", "nonu", "decimu",
           "undecimu", "duodecimu"]


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def download():
    OUT.joinpath("raw").mkdir(parents=True, exist_ok=True)
    titles = [f"Pagina:Poesie siciliane.pdf/{n}" for n in range(217, 298)]
    pages = {}
    for i in range(0, len(titles), 50):
        q = urllib.parse.urlencode(dict(action="query", prop="revisions", rvprop="content", rvslots="main",
                                        titles="|".join(titles[i:i + 50]), format="json", formatversion=2))
        for p in json.loads(get("https://it.wikisource.org/w/api.php?" + q))["query"]["pages"]:
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
    RAW_SCN.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))
    RAW_IT.write_bytes(gzip.compress(get(IA)))


def plain(s):
    s = re.sub(r"\{\{Nota separata\|[^{}]*\}\}|<ref.*?</ref>", "", s)
    s = re.sub(r"\{\{[^{}|]*\|([^{}|]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'{2,}", "", s)
    return " ".join(html.unescape(s).replace("’", "'").split())


def sicilian():
    """{(canto, octave): [8 lines]}, the argument as octave 0."""
    pages = json.loads(gzip.decompress(RAW_SCN.read_bytes()))
    text = "\n".join(re.sub(r"<noinclude>.*?</noinclude>", "", pages[t], flags=re.S)
                     for t in sorted(pages, key=lambda t: int(t.rsplit("/", 1)[1])))
    text = text.split("LA VISIONI")[0]
    out, canto, num = {}, 0, None
    for line in text.split("\n"):
        m = re.search(r"CANTU ([A-Z]+)", line)
        if m:
            canto, num = ORD_SCN.index(m[1].lower()) + 1, 0
            out[(canto, 0)] = []
            continue
        m = re.match(r"\s*\{\{o\|(\d+)", line)
        if m:
            num = int(m[1])
            out[(canto, num)] = []
            continue
        s = plain(line)
        if canto and num is not None and s and "ARGUMENTU" not in s and not re.search(r"[=|]", s):
            out[(canto, num)].append(s)
    return {k: v for k, v in out.items() if len(v) == 8}


def canto_of(head):
    w = re.sub(r"[^a-z]", "", head.lower().split("canto", 1)[1]) if "canto" in head.lower() else ""
    m = difflib.get_close_matches(w[:9], ORD_IT, n=1, cutoff=0.6)
    return ORD_IT.index(m[0]) + 1 if m else None


def italian():
    lines = gzip.decompress(RAW_IT.read_bytes()).decode("utf-8").split("\n")
    start = next(i for i, l in enumerate(lines) if re.match(r"\s*CANTO PRIMO", l))
    items, canto, skip, note = [], 1, 0, False         # ("V", line) | ("N", number or None) | ("C", canto)
    for l in lines[start:]:
        s = l.strip()
        if not s or re.search(r"Digi\w*zed|Googl", s):
            continue
        if re.search(r"canto", s, re.I) and len(s) < 45 and canto_of(s):
            c = canto_of(s)
            if c == canto + 1:
                canto = c
                items.append(("C", c))
            note, skip = False, 2                       # the page number follows the running head
            continue
        if re.search(r"CHISC|PANZA", s) and len(s) < 50:
            items.append(("N", None))
            continue
        if re.match(r"N\s*O\s*T\s*[EB]\b", s):
            note = True
            continue
        if note:
            continue
        if len(s) <= 4 or re.match(r"\W*[A-Z.\\]{0,3}R?[«CG]?[O0]M[EF]", s) and len(s) < 15:
            if re.fullmatch(r"\d{1,3}\s*\.?", s) and skip:
                skip -= 1
                continue
            if re.search(r"[O0]M[EF]", s):              # ARGOMENTO: the argument is octave 0
                items.append(("N", 0))
                continue
            items.append(("N", int(re.sub(r"\D", "", s)) if re.fullmatch(r"\d{1,3}\s*\.?", s) else None))
            continue
        skip = 0
        if re.match(r"\(\s*[\d*il]\s*\)", s) or len(s) > 70:
            continue
        s = re.sub(r"\(\s*[\d*il]\s*\)|[•■^<>]|\s[-—,.]\s*$", "", s.replace("’", "'").replace("‘", "'"))
        items.append(("V", " ".join(s.split())))
    out, canto, cur, start_num, prev_end = {}, 1, [], 0, None

    def flush():
        nonlocal prev_end
        n0 = start_num if start_num is not None else (prev_end + 1 if prev_end is not None else None)
        if cur and len(cur) % 8 == 0 and n0 is not None:
            for k in range(len(cur) // 8):
                out.setdefault((canto, n0 + k), cur[8 * k:8 * k + 8])
            prev_end = n0 + len(cur) // 8 - 1
        elif cur:
            prev_end = None
    for kind, v in items:
        if kind == "V":
            cur.append(v)
            continue
        flush()
        cur = []
        if kind == "C":
            canto, start_num, prev_end = v, 0, None    # the argument opens the canto
        else:
            start_num = v
    flush()
    return out


def grams(lines):
    """Letter trigrams of a text with accents dropped, every vowel as "a" and doubled letters single, so that
    Sicilian and Italian cognates ("cchiù"/"più" aside) share most of them."""
    s = unicodedata.normalize("NFD", " ".join(lines).lower())
    s = re.sub(r"[^a-z ]", " ", "".join(c for c in s if not unicodedata.combining(c)))
    s = " ".join(re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiou]", "a", s)).split())
    return {s[i:i + 3] for i in range(len(s) - 2)}


def sim(a, b):
    return len(a & b) / max(1, min(len(a), len(b)))


def checked(scn, it):
    """The octaves whose translation is more like them than the 3 octaves before and after on either side: the
    numbering of the OCR can slip by one or more octaves where a number is misread as another."""
    g_s, g_i = {k: grams(v) for k, v in scn.items()}, {k: grams(v) for k, v in it.items()}
    for (c, n) in sorted(scn):
        if (c, n) not in it:
            continue
        s0 = sim(g_s[c, n], g_i[c, n])
        near = [sim(g_s[c, n], g_i[c, m]) for m in range(n - 3, n + 4) if m != n and (c, m) in it]
        near += [sim(g_s[c, m], g_i[c, n]) for m in range(n - 3, n + 4) if m != n and (c, m) in scn]
        if s0 >= 0.5 and s0 > max(near, default=0) + 0.03:
            yield c, n


if "--download" in sys.argv:
    download()
scn, it = sicilian(), italian()
rows = [("scn", " / ".join(scn[k]), "it", " / ".join(it[k]), "", 0, f"{k[0]}.{k[1]}") for k in checked(scn, it)]
print(len(scn), "Sicilian octaves,", len(it), "Italian,", len(rows), "paired", file=sys.stderr)
write(OUT, rows)
