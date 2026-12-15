"""Pages of the site of the Istitut Cultural Ladin "majon di fascegn" (istladin.net) in Fascian Ladin (/ld/)
with their Italian versions (/it/, same path); owner Istitut Cultural Ladin, no license stated.

    python fetch/istladin.py <data> [--download]

The site has no sitemap, so the /ld/ pages are crawled breadth first from the home page (at most 2000);
each is paired with the Italian page of its
hreflang="it" link, or else with the /it/ page of the same path. Only the content block (div_contenuti, before the
resource carousel and the newsletter box) is kept, as text, gzipped in raw/ (first line the URL), so the
crawl resumes. Paragraphs are paired one to one when both versions have the same number of them, otherwise
by the length-based aligner; noisy (dates, links, free translations): clean=0; group = path of the page.
"""
import gzip, hashlib, html, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import align_text  # noqa: E402
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ladino", "istladin")
R = os.path.join(D, "raw")
SITE = "https://www.istladin.net"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SKIP = re.compile(r"cookies|privacy|whistleblowing|amministrazione|carrello|login|\.(?:pdf|jpe?g|png|zip|mp3|mp4)$", re.I)
JUNK = re.compile(r"@|https?:|www\.|\btel\b|\bfax\b|Va al event|Vai all'evento|newsletter|Privacy", re.I)


def plausible(a, b):
    """Same numbers on both sides, and for longer segments some shared 4-letter word stems (cognates,
    names): drops the beads the aligner forms across passages that one version omits."""
    if sorted(re.findall(r"\d+", a)) != sorted(re.findall(r"\d+", b)):
        return False
    pa, pb = ({w[:4] for w in re.findall(r"\w+", s.lower()) if len(w) >= 3} for s in (a, b))
    return min(len(pa), len(pb)) < 5 or len(pa & pb) / len(pa | pb) >= 0.08


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8", "replace")


def clean(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def content(page):
    m = re.search(r'<div class="div_contenuti(.*?)<section>', page, re.S)
    if not m:
        return []
    body = re.sub(r"<(script|style)\b.*?</\1>", "", m[1], flags=re.S)
    ps = [clean(p) for p in re.split(r"</?(?:p|h[1-6]|li|div|br|td|tr)\b[^>]*>", "<div " + body)]
    return [p for p in ps if sum(c.isalpha() for c in p) > 2]


def links(page):
    for h in re.findall(r'href="((?:\.\./)*/?ld/[^"#?]+)"', page):
        path = "/ld/" + h.split("ld/", 1)[1].strip("/")
        if not SKIP.search(path):
            yield path


def download():
    os.makedirs(R, exist_ok=True)
    seen, queue = {"/ld"}, ["/ld"]
    while queue and len(seen) < 2000:
        path = queue.pop(0)
        key = hashlib.md5(path.encode()).hexdigest()[:10]
        fl, fi = (os.path.join(R, "%s_%s.txt.gz" % (key, x)) for x in ("lld", "it"))
        try:
            page = get(SITE + path)
        except Exception as e:  # noqa: BLE001
            print(path, e, flush=True)
            continue
        for p in links(page):
            if p not in seen:
                seen.add(p)
                queue.append(p)
        if os.path.exists(fi):
            continue
        m = re.search(r'hreflang="it" href="([^"]+)"', page)
        iurl = m[1] if m else SITE + "/it" + path[3:]
        try:
            it = get(iurl)
        except Exception as e:  # noqa: BLE001
            print(path, "it", e, flush=True)
            continue
        for f, url, pg in ((fl, SITE + path, page), (fi, iurl, it)):
            with gzip.open(f, "wt", encoding="utf-8") as out:
                out.write(url + "\n" + "\n".join(content(pg)))
    print(len(seen), "pages seen", flush=True)


ITALIAN = re.compile(r"\b(?:il|della|delle|degli|dello|nella|nelle|alla|alle|dalla|sulla|gli|sono|anni)\b", re.I)


def pages():
    for fn in sorted(os.listdir(R)):
        fi = os.path.join(R, fn.replace("_lld", "_it"))
        if fn.endswith("_lld.txt.gz") and os.path.exists(fi):
            a = gzip.open(os.path.join(R, fn), "rt", encoding="utf-8").read().split("\n")
            b = gzip.open(fi, "rt", encoding="utf-8").read().split("\n")
            yield a[0].split("/ld/", 1)[-1], [x for x in a[1:] if x], [x for x in b[1:] if x]


def rows():
    """The transparency pages are in Italian on the Ladin side too: a Ladin paragraph that occurs on an
    Italian page, or that has Italian function words, is left out."""
    if not os.path.isdir(R):
        return
    italian = {y for _, _, pi in pages() for y in pi}
    for group, pl, pi in pages():
        if not pl or not pi or pl == pi:
            continue
        pairs = zip(pl, pi) if len(pl) == len(pi) else align_text(pl, pi)
        for x, y in pairs:
            if x in italian or ITALIAN.search(x):
                continue
            if not JUNK.search(x + " " + y) and plausible(x, y):
                yield ["lld_fassan", x, "it", y, "", 0, group]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
