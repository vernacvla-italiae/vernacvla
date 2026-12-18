"""Gospel of Matthew in Corsican printed for L.-L. Bonaparte ("Lu Santu Vanghielu di Ghiesù Cristu secondu
Matteiu", London, Strangeways and Walden, 1861, northern Corsican), in the transcription the British and
Foreign Bible Society published on bible.com (version 3454, CORS1861, digitised in 2022), aligned by verse with
the Italian Diodati 1885 and the English KJV (ebible.org, public domain) -> corso/bonaparte-matteo.

    python fetch/bonaparte_matteo_cos.py <data> [--download]

--download fetches the 28 chapter pages (one a second) and keeps only their verses, as raw/MAT.<c>.json, and the
ebible.org verse-per-line zips (read from emiliano/bonaparte-matteo/raw when they are there); chapters already
in raw/ are skipped, so an interrupted download resumes. The verse numbers are those of the edition, which
follows the Vulgate (Matthew 17:14 of the Vulgate is 17:14-15 of the KJV), mapped as in bonaparte_matteo.py.
The text is public domain; clean=0 (the Diodati is not the text the translators used), group = mat-<c>-<v>.
"""
import html, json, re, sys, time, zipfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "corso" / "bonaparte-matteo"
RAW = D / "raw"
VPL = {"it": "ita1885", "en": "eng-kjv"}
URL = "https://www.bible.com/bible/3454/MAT.{}.CORS1861"


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def verses(page, c):
    """{verse: text} of one chapter page: each content span goes to the verse span opened last; notes and
    headings are left out."""
    page = re.sub(r'<span class="[^"]*_note[^"]*">.*?</span></span>', " ", page, flags=re.S)
    out, v = {}, None
    for m in re.finditer(r'data-usfm="MAT\.%d\.(\d+)"|<span class="[^"]*_content">(.*?)</span>' % c, page, re.S):
        if m[1]:
            v = int(m[1])
        elif v is not None:
            out[v] = out.get(v, "") + " " + html.unescape(re.sub(r"<[^>]+>", "", m[2]))
    return {k: " ".join(t.split()) for k, t in out.items() if t.strip()}


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for c in range(1, 29):
        fn = RAW / f"MAT.{c}.json"
        if not fn.exists():
            fn.write_text(json.dumps(verses(get(URL.format(c)).decode("utf-8"), c), ensure_ascii=False), encoding="utf-8")
            print("chapter", c, file=sys.stderr)
    for v in VPL.values():
        if not (RAW / f"{v}_vpl.zip").exists() and not (D.parents[1] / f"emiliano/bonaparte-matteo/raw/{v}_vpl.zip").exists():
            (RAW / f"{v}_vpl.zip").write_bytes(get(f"https://ebible.org/Scriptures/{v}_vpl.zip"))


def bible(v):
    path = RAW / f"{v}_vpl.zip"
    if not path.exists():
        path = D.parents[1] / f"emiliano/bonaparte-matteo/raw/{v}_vpl.zip"
    out = {}
    for line in zipfile.ZipFile(path).read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"MAT (\d+):(\d+) (.*)", line)
        if m:
            s = m[3].replace("[", "").replace("]", "").strip()
            out[int(m[1]), int(m[2])] = re.sub(r"^(\W*)([^\W\d_]{2,})", lambda k: k[1] + (k[2].capitalize() if k[2].isupper() else k[2]), s)
    return out


def keys(c, v):
    if c != 17 or v < 14:
        return [(c, v)]
    return [(17, 14), (17, 15)] if v == 14 else [(17, v + 1)]


def rows():
    refs = {p: bible(v) for p, v in VPL.items()}
    for c in range(1, 29):
        for v, text in sorted(json.loads((RAW / f"MAT.{c}.json").read_text(encoding="utf-8")).items(), key=lambda x: int(x[0])):
            text = text.replace("’", "'")
            for p, ref in refs.items():
                ks = keys(c, int(v))
                if all(k in ref for k in ks):
                    yield "cos", text, p, " ".join(ref[k] for k in ks), "", 0, f"mat-{c}-{v}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
