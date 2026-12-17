"""Literary pieces translated into Sicilian in Napizia Magazine (magazine.napizia.com, Project
Napizia), each with the English version and, where the site has it, the Italian, aligned by
paragraph and then by sentence (Gale-Church on lengths).

    python fetch/napizia_magazine.py <data> [--download]

Each piece has a Sicilian page (index.shtml) and pages in other languages (index-en.shtml,
index-it.shtml, and French or Polish ones, which are not used) with the same paragraphs. Only the
paragraphs and headings of the text are read; the table of languages and the share links are
dropped, and so are the credits at the foot of the page. The verse pieces (Mulinazzu, whose
English does not keep the lines, and the Song of Songs of Scalia, already in siciliano/scalia-
cantica) are left out. The robots.txt of the site asks for 10 seconds between requests. clean=0, group =
napizia-<piece>.
"""
import gzip, html, json, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write
from _align import align_text

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "siciliano", "napizia-magazine")
RAW = os.path.join(D, "raw", "pages.jsonl.gz")
SITE = "https://magazine.napizia.com"
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
LANGS = {"": "scn", "-en": "eng", "-it": "ita"}
# verse pieces, whose translation does not keep the lines (and the Song of Songs of Scalia, which
# is siciliano/scalia-cantica)
SKIP = {"mulinazzu", "cantica"}
FOOTER = re.compile(r"Copyright|licenza|license|BiblePics", re.I)


def get(url):
    time.sleep(10)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")


def paragraphs(page):
    s = re.sub(r"<(script|style|table)\b.*?</\1>", " ", page, flags=re.S)
    s = re.sub(r"<!--.*?-->", " ", s, flags=re.S)
    out = []
    for _, body in re.findall(r"<(p|h1|h2)\b[^>]*>(.*?)</\1>", s, re.S):
        t = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())
        t = re.sub(r"\s+([,.;:!?])", r"\1", t)
        if t:
            out.append(t)
    return out


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    pieces = sorted(set(re.findall(r'href="(/vols/\d+/[^/"]+)/index', get(f"{SITE}/vols/index.shtml"))))
    with gzip.open(RAW, "wt", encoding="utf-8") as out:
        for piece in pieces:
            for suf, lang in LANGS.items():
                try:
                    page = get(f"{SITE}{piece}/index{suf}.shtml")
                except Exception:
                    continue                                  # no version in this language
                out.write(json.dumps({"piece": piece, "lang": lang, "par": paragraphs(page)},
                                     ensure_ascii=False) + "\n")


def rows():
    by = {}
    for l in gzip.open(RAW, "rt", encoding="utf-8"):
        r = json.loads(l)
        by.setdefault(r["piece"], {})[r["lang"]] = r["par"]
    for piece, v in sorted(by.items()):
        if "scn" not in v:
            continue
        name = piece.rstrip("/").split("/")[-1]
        if name in SKIP:
            continue
        for pivot in ("ita", "eng"):
            if v.get(pivot):
                for a, b in align_text(v["scn"], v[pivot]):
                    if FOOTER.search(a) or FOOTER.search(b):
                        continue
                    yield "scn", a, pivot, b, "", 0, f"napizia-{name}"


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    write(D, rows())
