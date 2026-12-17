"""Dar Khlumma Printz, the Cimbrian (Lusérn) translation of Le Petit Prince read aloud in the talking book
of the Mediateca Cimbra (mediateca.istitutocimbro.it, Kulturinstitut Lusérn), aligned with the French
original (Saint-Exupéry, 1943; the epub of archive.org item antoinedesaintexuperylepetitprince1943).
Translation in copyright, owner Kulturinstitut Lusérn; research use only.

    python fetch/khlumma_printz.py <data> [--download]

The text of the talking book is the transcript of the read-along files (one .srt.json per chapter, segments
of a clause or two); the chapter is the number in the file name. Each chapter is aligned with the same
chapter of the French text clause by clause (Gale and Church) and merged back into sentence chunks; a chunk
that starts lowercase on either side, or whose length ratio is outside 0.6-1.7, is dropped as a partial pair.
"""
import gzip, html, json, os, re, sys, time, urllib.request, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import align_chunks  # noqa: E402
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "cimbro", "khlumma_printz")
R = os.path.join(D, "raw")
SITE = "https://mediateca.istitutocimbro.it"
BOOK = SITE + "/dar-khlumma-printz.page"
PAGE = SITE + "/applications/webwork/site_bibliocim/local/portlet/wp_booklet/ajaxBookletDocsLoader.jsp"
EPUB = ("https://archive.org/download/antoinedesaintexuperylepetitprince1943/"
        "Antoine%20de%20Saint%20Exupery%20-%20Le%20Petit%20Prince%20-%201943.epub")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ROMAN = {r: i + 1 for i, r in enumerate("I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX "
                                        "XXI XXII XXIII XXIV XXV XXVI XXVII".split())}


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def download():
    """raw/cim.json.gz: {chapter: [segments]}; raw/fr.json.gz: {chapter: text} from the epub."""
    os.makedirs(R, exist_ok=True)
    book = get(BOOK).decode("utf-8")
    first = {}
    for page, cid, idx in re.findall(r"launcher\(book, pageNumber, (\d+), '(\d+)', (\d+)", book):
        first.setdefault(cid, (page, idx))
    srts = []
    for cid, (page, idx) in first.items():
        q = "?chapterId=%s&textListIndex=%s&pageNumber=%s&installationId=bibliocim&portletId=14" \
            "&excludeAudioFader=yes&__booklet__=143" % (cid, idx, page)
        srts += [u for u in re.findall(r"'(/[^']+\.srt\.json)'", get(PAGE + q).decode("utf-8")) if u not in srts]
    cim = {}
    for u in srts:
        ch = int(re.search(r"\.(\d+)\.srt\.json$", u)[1])
        words = json.loads(get(SITE + u).decode("utf-8-sig"))["words"]
        cim[ch] = [w[0] for w in words]
    json.dump(cim, gzip.open(os.path.join(R, "cim.json.gz"), "wt", encoding="utf-8"), ensure_ascii=False)
    ep = os.path.join(R, "fr.epub")
    open(ep, "wb").write(get(EPUB))
    z = zipfile.ZipFile(ep)
    spine = re.findall(r'<itemref idref="([^"]+)"', z.read("OEBPS/content.opf").decode("utf-8"))
    hrefs = dict(re.findall(r'<item id="([^"]+)" href="([^"]+)"', z.read("OEBPS/content.opf").decode("utf-8")))
    text = ""
    for i in spine:
        s = z.read("OEBPS/" + hrefs[i]).decode("utf-8")
        s = re.sub(r"<(style|head)\b.*?</\1>", "", s, flags=re.S)
        text += re.sub(r"<[^>]+>", "\n", re.sub(r"</p>", "\n\n", s))
    fr, ch = {}, 0
    for line in html.unescape(text).split("\n"):
        line = line.strip()
        m = re.fullmatch(r"(PREMIER CHAPITRE|CHAPITRE ([IVX]+))", line)
        if m:
            ch = 1 if not m[2] else ROMAN[m[2]]
            fr[ch] = ""
        elif ch and line:
            fr[ch] += line + "\n"
    os.remove(ep)
    # this epub has neither the dedication (0) nor chapter XVIII; the epilogue (28 in the talking book) closes XXVII
    i = fr.get(27, "").find("Ça c’est, pour moi, le plus beau")
    if i > 0:
        fr[27], fr[28] = fr[27][:i], fr[27][i:]
    json.dump(fr, gzip.open(os.path.join(R, "fr.json.gz"), "wt", encoding="utf-8"), ensure_ascii=False)
    print(sorted(int(c) for c in cim), sorted(fr))


def rows():
    cim = json.load(gzip.open(os.path.join(R, "cim.json.gz"), "rt", encoding="utf-8"))
    fr = json.load(gzip.open(os.path.join(R, "fr.json.gz"), "rt", encoding="utf-8"))
    for ch in sorted(cim, key=int):
        if ch not in fr:
            continue
        a = " ".join(cim[ch])
        a = re.sub(r"^\s*(Kapitl|Kapìtl|Kapitel)?\s*[\dIVX]+\s*[.:]?\s+", "", a)  # spoken chapter number
        for x, y in align_chunks(a, fr[ch].replace("\n", " ")):
            # a chunk that starts inside a sentence, or whose sides differ much in length, is a partial pair
            if any(re.match(r"[^\w]*[a-zà-ÿ]", z) for z in (x, y)) or not 0.6 <= len(x) / len(y) <= 1.7:
                continue
            yield ["cim", x, "fr", y, "", 0, "ch%02d" % int(ch)]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
