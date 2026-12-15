"""Bible books in modern Genoese translated by Rico Carlini (Gospel of John 1-3, Qoelet), from lij.wikisource
(reproduced there with the translator's permission), aligned by verse with the Italian Riveduta 1927 and the
English KJV (ebible.org, public domain). The Song of Songs of the same translator has no verse numbers and is
left out. Run with --download first."""
import html, json, re, sys, time, urllib.parse, urllib.request, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = {"JOH": "L'Evangêio segóndo Gioâne", "ECC": "Qòelèt"}
VPL = ("ita1927", "eng-kjv")


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for v in VPL:
        if not (raw / f"{v}_vpl.zip").exists():
            (raw / f"{v}_vpl.zip").write_bytes(get(f"https://ebible.org/Scriptures/{v}_vpl.zip"))
    for b, t in PAGES.items():
        q = dict(action="parse", page=t, prop="wikitext", format="json", formatversion=2)
        w = json.loads(get("https://lij.wikisource.org/w/api.php?" + urllib.parse.urlencode(q)))["parse"]["wikitext"]
        (raw / f"{b}.wiki").write_text(w, encoding="utf-8")


def bible(raw, v, books):
    out = {}
    for line in zipfile.ZipFile(raw / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"(\w{3}) (\d+):(\d+) (.*)", line)
        if m and m[1] in books:
            out[m[1], int(m[2]), int(m[3])] = m[4].replace("[", "").replace("]", "").strip()
    return out


def verses(w):
    """{(chapter, verse): text}: a line '''N''' opens chapter N, a verse number stands at the start of a line or
    inside it; a verse 1 after verse 5 or more opens the next chapter when its heading is missing (Qoelet 9)."""
    w = w[w.find("}}", w.find("{{header")) + 2:]
    w = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", w, flags=re.S)
    w = re.sub(r"\[\[Categor[^\]]*\]\]|</?poem>|</?div[^>]*>|<br\s*/?>", "\n", w)
    w = re.sub(r"(?m)^'''(\d+)'''\s*$", r"\n@CHAP \1\n", w)
    w = re.sub(r"'''[^'\n]*'''\s*(–\s*)?", " ", w)  # section headings
    w = re.sub(r"(?m)^[:\s]+", "", w)
    w = re.sub(r"(\w)- \n?(\w)", r"\1\2", w)
    text = html.unescape(re.sub(r"\s+", " ", w))
    out, c, v, pos = {}, 0, 0, 0
    for m in re.finditer(r"@CHAP (\d+)|(?<![\w,])(\d{1,2})\s+(?=[^\W\d])", text):
        if m[1]:
            if c:
                out[c, v] = out.get((c, v), "") + text[pos:m.start()]
            c, v, pos = int(m[1]), 0, m.end()
            continue
        n = int(m[2])
        if v < n <= v + 3 or (n == 1 and v >= 5):
            if c and v:
                out[c, v] = text[pos:m.start()]
            if n == 1 and v >= 5:
                c += 1
            v, pos = n, m.end()
    out[c, v] = text[pos:]
    out = {k: t.strip() for k, t in out.items() if k[1]}
    for c, v in [k for k in out if (k[0], k[1] + 2) in out and (k[0], k[1] + 1) not in out]:
        out.pop((c, v), None)  # a lost verse number: the verse before it holds two verses
    return out


def main():
    d = DATA / "ligure/carlini-bibbia"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
        return
    it, en = bible(raw, "ita1927", PAGES), bible(raw, "eng-kjv", PAGES)
    rows = []
    for b in PAGES:
        vs = verses((raw / f"{b}.wiki").read_text(encoding="utf-8"))
        print(b, len(vs), "verses", sorted({c for c, _ in vs}), file=sys.stderr)
        for (c, v), t in sorted(vs.items()):
            k = (b, c, v)
            if k not in it or not 0.5 <= len(t) / len(it[k]) <= 2:
                continue
            rows += [("lij", t, "it", it[k], "", 0, f"{b}-{c}"), ("lij", t, "en", en[k], "", 0, f"{b}-{c}")]
    write(d, rows)


main()
