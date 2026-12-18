"""Pages of the Friulian section of the site of the Consiglio regionale del Friuli Venezia Giulia (the council, its
seat, its organs, European affairs, the council for the citizen), each aligned with the Italian page at the same path
of the multilingual section; public body, no license stated, research use only.

    python fetch/consei_regjonal_fur.py <data> [--download]

--download fetches the Friulian and the Italian page of every path in PATHS (one request a second) into
raw/<path>.<lang>.html.gz. The text of the content area is split into paragraphs (p, li, headings, table cells) and
aligned paragraphs first, then sentences, with the length-based aligner of _align.py; a bead is kept only if the two
sides carry the same numbers and share some word stems, has sides of similar length (ratio 0.6 to 1.67) and is not
the same text up to case. clean=0, group = path.
"""
import gzip, html, re, sys, time, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://www.consiglio.regione.fvg.it/cms/multisito/%s/%s/"
PATHS = ("consiglio", "sede", "organi", "affari-europei", "cittadino")
D = data_dir() / "friulano" / "consei-regjonal"
RAW = D / "raw"


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for p in PATHS:
        for lang in ("fur", "it"):
            f = RAW / ("%s.%s.html.gz" % (p, lang))
            if not f.exists():
                time.sleep(1)
                f.write_bytes(gzip.compress(urllib.request.urlopen(
                    urllib.request.Request(SITE % (lang, p), headers=UA), timeout=60).read()))


def paras(f):
    s = gzip.decompress(f.read_bytes()).decode("utf-8", "replace")
    m = re.search(r'class="area-content "[^>]*>', s)
    s = s[m.end():] if m else s
    s = re.split(r'(?s)<footer|class="content-nav"', s)[0]
    s = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", s)
    ps = re.split(r"(?i)</p>|</li>|</h\d>|</td>|</th>|<br\s*/?>|</div>", s)
    ps = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p))).strip() for p in ps]
    return [p for p in ps if sum(c.isalpha() for c in p) >= 3]


def stems(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return {w[:4] for w in re.findall(r"[a-z]{4,}", "".join(c for c in s if not unicodedata.combining(c)))}


def rows():
    for p in PATHS:
        a, b = paras(RAW / ("%s.fur.html.gz" % p)), paras(RAW / ("%s.it.html.gz" % p))
        for x, y in align_text(a, b, max_cost=6.0):
            if sorted(re.findall(r"\d+", x)) != sorted(re.findall(r"\d+", y)) or x.lower() == y.lower():
                continue
            sa, sb = stems(x), stems(y)
            if 0.6 <= len(x) / len(y) <= 1.67 and len(sa & sb) >= 0.2 * min(len(sa), len(sb)):
                yield "fur", x, "it", y, "", 0, p


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    else:
        write(D, rows())
