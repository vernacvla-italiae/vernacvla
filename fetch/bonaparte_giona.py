"""The prophecy of Jonah in the Sardinian versions printed for L.-L. Bonaparte (London, 1861-1863), from the
proofread transcription on the multilingual Wikisource (wikisource.org), aligned by verse with the Italian Diodati
1885 and the English KJV (ebible.org, public domain): Logudorese by Giovanni Spano (1861) and Cagliaritano
(Campidanese) by Federigo Abis (1861), both srd. The Tempiese (Gallurese) version of Porqueddu (1862) and the
Sassarese one of Spano (1863) are on the same wiki but have no code yet, so they are not written.

    python fetch/bonaparte_giona.py [<data>] [--download]

The versions follow the Vulgate, as the Diodati does; the Vulgate 2:1 is 1:17 of the KJV (2:2-11 are 2:1-10)."""
import json, re, sys, time, urllib.parse, urllib.request, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
VERSIONS = {"logudorese": "La profezia di Giona (Spano, 1861).djvu", "cagliaritano": "La profezia di Giona (Abis, 1861).djvu"}
VPL = ("ita1885", "eng-kjv")
NAMES = {"GIONAS", "JONAS"}
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "sardo/bonaparte-giona"
RAW = OUT / "raw"


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, index in VERSIONS.items():
        fn = RAW / f"{name}.json"
        if fn.exists():
            continue
        pages = {}
        for n in range(1, 17):
            title = f"Page:{index}/{n}"
            try:
                pages[n] = get("https://wikisource.org/w/index.php?" + urllib.parse.urlencode(
                    {"title": title, "action": "raw"})).decode("utf-8")
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
        fn.write_text(json.dumps(pages, ensure_ascii=False, indent=0), encoding="utf-8")
        print(name, len(pages), "pages", file=sys.stderr)
    for v in VPL:  # only Jonah is kept, the zips are not stored
        fn = RAW / f"{v}-jonah.txt"
        if not fn.exists():
            z = zipfile.ZipFile(__import__("io").BytesIO(get(f"https://ebible.org/Scriptures/{v}_vpl.zip")))
            lines = [l for l in z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines() if l.startswith("JON ")]
            fn.write_text("\n".join(lines) + "\n", encoding="utf-8")


def bible(v):
    out = {}
    for line in open(RAW / f"{v}-jonah.txt", encoding="utf-8"):
        m = re.match(r"JON (\d+):(\d+) (.*)", line)
        if m:
            out[int(m[1]), int(m[2])] = recase(re.sub(r"[\[\]¶]", "", m[3]))
    return out


def recase(s):
    """An all-caps first word (the small capitals after the initial) is recased: "ET facta" -> "Et facta"."""
    s = re.sub(r"^(\w) ([A-ZÀ-Ü]{2,})\b", lambda m: m[1] + " " + (m[2].capitalize() if m[2] in NAMES else m[2].lower()),
               s.strip())  # "E SU fueddu", "E GIONAS"
    return re.sub(r"^(\W*)([^\W\d_]{2,})", lambda m: m[1] + (m[2].capitalize() if m[2].isupper() else m[2]), s.strip())


def verses(name):
    """{(chapter, verse): text} in the Vulgate numbering."""
    pages = json.loads((RAW / f"{name}.json").read_text(encoding="utf-8"))
    text = "\n".join(re.sub(r"<noinclude>.*?</noinclude>", "", pages[k], flags=re.S) for k in sorted(pages, key=int)
                     if 'level="0"' not in pages[k])  # level 0: title page and printer's colophon
    text = re.sub(r"</?big>", "", text)
    text = re.sub(r"\{\{[Hh]yphenate\|[^|}]*\|([^|}]*)\}\}", r"\1", text)  # {{Hyphenate|Bes-|Bessei}} {{hyphenate|sei|}}
    text = re.sub(r"'''|''|<br\s*/?>|</?div[^>]*>|</?big>|<ref.*?</ref>|<references\s*/>|<section[^>]*/>", "\n", text, flags=re.S)
    text = re.sub(r"\[\[Category:[^\]]*\]\]", "", text)
    text = re.sub(r"\n(\w)\n\s*([A-ZÀ-Ü]+)\b", lambda m: "\n" + m[1] + (" " if len(m[2]) > 1 else "") + m[2], text)
    out, c, v = {}, 0, 0
    for line in text.split("\n"):
        line = line.strip()
        if not line or line.startswith("SA PROF"):
            continue
        m = re.fullmatch(r"CAP\.\s*([IV]+)\.?", line)
        if m:
            c, v = ROMAN[m[1]], 1
            out[c, v] = ""
            continue
        if not c:
            continue
        m = re.match(r"(\d+)\s+(.*)", line)
        if m and int(m[1]) == v + 1:
            v = int(m[1])
            out[c, v] = m[2]
        else:
            out[c, v] += " " + line
    return {k: recase(re.sub(r"\s+", " ", t)) for k, t in out.items() if t.strip()}


def ref_key(pivot, c, v):
    if pivot == "en" and c == 2:
        return (1, 17) if v == 1 else (2, v - 1)
    return (c, v)


def rows():
    refs = {p: bible(v) for p, v in zip(("it", "en"), VPL)}
    for name in VERSIONS:
        vs = verses(name)
        print(name, len(vs), "verses", file=sys.stderr)
        for (c, v), t in sorted(vs.items()):
            for pivot, ref in refs.items():
                r = ref.get(ref_key(pivot, c, v))
                if r:
                    yield "srd", t, pivot, r, "", 0, f"giona-{name}-{c}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
