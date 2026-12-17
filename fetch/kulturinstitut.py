"""Pages and news of the site of the Kulturinstitut Lusérn (istitutocimbro.it, WordPress with WPML) in
Cimbrian of Lusérn (/cm/) with their Italian versions; owner Kulturinstitut Lusérn, no license stated.

    python fetch/kulturinstitut.py <data> [--download]

Every /cm/ URL of the sitemaps is paired with the Italian page its hreflang="it-it" link points to; only the
content block (title and .content-text) is kept, gzipped. Tables with a Cimbrian and an Italian column (the
proverbs) give one pair per row; the poems page holds the Cimbrian and the Italian text one after the other
and is paired line by line; the other pages are paired by paragraphs when both versions have the same
number of them, and left out otherwise (the length-based aligner paired unrelated lines), as is the list of
credits (/libadar/); a paragraph in capitals, one with Italian function words, or one whose numbers differ
from the Italian (prices, dates of another year) is dropped.
"""
import gzip, html, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "cimbro", "kulturinstitut")
R = os.path.join(D, "raw")
SITE = "https://www.istitutocimbro.it"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


ITALIAN = re.compile(r"\b(?:il|della|del|dei|per|di|che)\b", re.I)  # a "Cimbrian" side left in Italian
JUNK = re.compile(r"@|Datum|\bVon:|evento|\bore \d|\btel\.|Download|\bnews\b|NAÜGE|Mehr Infos|approfondisci", re.I)


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")


def content(page):
    """Title and content block of a page, the rest (menus, news strip, footer) dropped."""
    m = re.search(r'<div class="row row_intro">(.*?)<!-- row_gallery -->', page, re.S)
    return m[1] if m else ""


def download():
    os.makedirs(R, exist_ok=True)
    urls = []
    for sm in ("page", "post"):
        urls += [u for u in re.findall(r"<loc>([^<]+)</loc>", get(SITE + "/%s-sitemap.xml" % sm)) if "/cm/" in u]
    print(len(urls), "Cimbrian pages", flush=True)
    for n, url in enumerate(urls):
        fc, fi = (os.path.join(R, "%04d_%s.html.gz" % (n, x)) for x in ("cim", "it"))
        if os.path.exists(fc):
            continue
        try:
            p = get(url)
        except Exception as e:  # noqa: BLE001
            print(url, e)
            continue
        it = re.search(r'hreflang="it-it" href="([^"]+)"', p)
        gzip.open(fc, "wt", encoding="utf-8").write("<!-- %s -->\n" % url + content(p))
        if it and it[1] != url:
            gzip.open(fi, "wt", encoding="utf-8").write("<!-- %s -->\n" % it[1] + content(get(it[1])))


def clean(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def paras(block):
    """Title, then the paragraphs of the content block (tables removed)."""
    block = re.sub(r"<table.*?</table>", "", block, flags=re.S)
    block = re.sub(r"<(script|style|audio)\b.*?</\1>", "", block, flags=re.S)
    ps = [clean(p) for p in re.split(r"</?(?:p|h[1-6]|li|div|br)\b[^>]*>", block)]
    return [p for p in ps if sum(c.isalpha() for c in p) > 2 and not p.startswith("http")]


def tables(block):
    for row in re.findall(r"<tr\b.*?</tr>", block, re.S):
        a = re.search(r'<td class="column-1">(.*?)</td>', row, re.S)
        b = re.search(r'<td class="column-2">(.*?)</td>', row, re.S)
        if a and b:
            yield clean(a[1]), clean(b[1])


def poems(block):
    """Poems page: two columns, the poem in Cimbrian and in Italian, paired line by line."""
    cols = re.findall(r'<div class="col-md-6"[^>]*>(.*?)</div>', block, re.S)
    for a, b in zip(cols[::2], cols[1::2]):
        la, lb = ([x for x in (clean(y) for y in re.split(r"<br\s*/?>", c)) if x] for c in (a, b))
        if len(la) == len(lb):
            yield from zip(la, lb)


def rows():
    for fn in sorted(os.listdir(R)):
        if not fn.endswith("_cim.html.gz"):
            continue
        doc = fn[:4]
        c = gzip.open(os.path.join(R, fn), "rt", encoding="utf-8").read()
        for a, b in tables(c):
            yield ["cim", a, "it", b, "", 0, doc]
        if "zimbar-gedichte" in c.split("\n", 1)[0]:
            for a, b in poems(c):
                yield ["cim", a, "it", b, "", 0, doc]
            continue
        fi = os.path.join(R, doc + "_it.html.gz")
        if not os.path.exists(fi):
            continue
        pc, pi = paras(c), paras(gzip.open(fi, "rt", encoding="utf-8").read())
        if not pc or not pi:
            continue
        if len(pc) != len(pi) or "/libadar/" in c.split("\n", 1)[0]:
            continue                                  # the length aligner pairs unrelated lines; credits
        for a, b in zip(pc, pi):
            if not JUNK.search(a + " " + b) and not ITALIAN.search(a) and not a.isupper() \
                    and sorted(re.findall(r"\d+", a)) == sorted(re.findall(r"\d+", b)):
                yield ["cim", a, "it", b, "", 0, doc]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
