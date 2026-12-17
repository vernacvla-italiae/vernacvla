"""Pages and news of the Cademia Siciliana (cademiasiciliana.org), the association that proposes a
standard spelling of Sicilian, written in Sicilian with an Italian version of the same page
(manifesto, spelling proposal, news, team, calls), aligned by paragraph and then by sentence
(Gale-Church on lengths). The English pages of the sitemaps do not link back to their Sicilian
page, so only the Italian is used.

    python fetch/cademia_siciliana.py <data> [--download]

The pages are listed by the post and page sitemaps of the site; each Sicilian page names its
Italian and English versions in its hreflang links. Only the paragraphs, headings and list items
of the "entry-content" block are read; share buttons and lists of related posts are dropped.
Pages of the shop (cart, checkout, account) are skipped. clean=0, group = cademia-<slug>.
"""
import gzip, html, json, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write
from _align import align_text

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "siciliano", "cademia-siciliana")
RAW = os.path.join(D, "raw", "pages.jsonl.gz")
SITE = "https://cademiasiciliana.org"
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
SKIP = re.compile(r"/(checkout|carrellu|my-account|putija|cunferma-di-scrizzioni)/")


def get(url):
    time.sleep(1.1)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")


def paragraphs(page):
    m = re.search(r'<div class="entry-content[^"]*"[^>]*>(.*)', page, re.S)
    if not m:
        return []
    s = m.group(1)
    s = re.split(r'<div class="sharedaddy|<div id="jp-relatedposts|<footer|</article>', s)[0]
    s = re.sub(r"<(script|style|figure)\b.*?</\1>", " ", s, flags=re.S)
    out = []
    for _, body in re.findall(r"<(p|h[1-6]|li|blockquote)\b[^>]*>(.*?)</\1>", s, re.S):
        t = html.unescape(re.sub(r"<[^>]+>", " ", body))
        t = " ".join(t.split())
        if t:
            out.append(t)
    return out


def hreflang(page):
    return {l: html.unescape(u) for l, u in re.findall(r'hreflang="([a-z-]+)" href="([^"]+)"', page)}


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    urls = []
    for s in ("post", "page"):
        urls += re.findall(r"<loc>([^<]+)</loc>", get(f"{SITE}/{s}-sitemap.xml"))
    with gzip.open(RAW, "wt", encoding="utf-8") as out:
        for u in urls:
            u = html.unescape(u)
            if SKIP.search(u):
                continue
            try:
                page = get(u)
            except Exception as e:                            # a page that is gone
                print("skip", u, e, file=sys.stderr)
                continue
            out.write(json.dumps({"url": u, "lang": hreflang(page), "par": paragraphs(page)},
                                 ensure_ascii=False) + "\n")


def tidy(t):
    """Remove the spaces left by the stripped tags before punctuation and after brackets."""
    return re.sub(r"([(«“])\s+", r"\1", re.sub(r"\s+([,.;:!?)»”])", r"\1", t))


def rows():
    pages = [json.loads(l) for l in gzip.open(RAW, "rt", encoding="utf-8")]
    by_url = {p["url"]: p for p in pages}
    for p in pages:
        links = p["lang"]
        if links.get("scn") != p["url"] or not p["par"]:
            continue                                          # not the Sicilian version of a page
        slug = p["url"].rstrip("/").split("/")[-1] or "home"
        for lang, pivot in (("it", "ita"), ("en", "eng")):
            other = by_url.get(links.get(lang))
            if not other or not other["par"]:
                continue
            for a, b in align_text(p["par"], other["par"]):
                a, b = tidy(a), tidy(b)
                yield "scn", a, pivot, b, "", 0, f"cademia-{slug}"


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    write(D, rows())
