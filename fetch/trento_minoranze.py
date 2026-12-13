"""Press releases of the Provincia autonoma di Trento in Fascian Ladin, Mòcheno or Cimbrian with their
Italian originals (ufficiostampa.provincia.tn.it, tag Minoranze linguistiche); public body, no license stated.

    python fetch/trento_minoranze.py <data> [--lang lld|mhn|cim] [--download]
"""
import html, os, re, sys, time, urllib.request

# language code -> (tag of the release in the list, folder under <data>)
LANGS = {"lld": ("[Ladino]", "ladino/trento-fassano"), "mhn": ("[Mòcheno]", "mocheno/trento"),
         "cim": ("[Cimbro]", "cimbro/trento")}
CODE = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "lld"
TAG, FOLDER = LANGS[CODE]
args = [a for a in sys.argv[1:] if not a.startswith("--") and a not in LANGS]
D = os.path.join(args[0] if args else "data", *FOLDER.split("/"))
SITE = "https://www.ufficiostampa.provincia.tn.it"
LIST = SITE + "/tags/view/Focus/Minoranze+linguistiche"


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def keep(t, r):
    if not t or not r or t == r:
        return False
    if min(sum(c.isalpha() for c in t), sum(c.isalpha() for c in r)) < 3:
        return False
    return 1 / 3 <= len(t) / len(r) <= 3


def write(rows, path):
    seen, n = set(), 0
    with open(path, "w", encoding="utf-8") as f:
        f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
        for r in rows:
            r = [norm(str(x)) for x in r]
            if keep(r[1], r[3]) and tuple(r[:4]) not in seen:
                seen.add(tuple(r[:4]))
                f.write("\t".join(r) + "\n")
                n += 1
    print(path, n)


def get(url):
    time.sleep(1)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research corpus builder)"})
    return urllib.request.urlopen(req, timeout=60).read().decode("utf-8")


def download():
    """raw/html/NNNN_<code>.html and NNNN_it.html: each release in the language and the Italian original it links to."""
    os.makedirs(os.path.join(D, "raw", "html"), exist_ok=True)
    lad, off = [], 0
    while True:
        page = get(LIST + ("/(offset)/%d" % off if off else ""))
        cards = re.findall(r'<a href="(' + SITE + r'/Comunicati/[^"]+)" title="[^"]*"[^>]*>\s*<h2 class="card-title">.*?<p class="abstract">\s*(\S+)', page, re.S)
        if not cards:
            break
        lad += [u for u, tag in cards if tag == TAG]
        off += 40
    lad = list(dict.fromkeys(lad))
    print(len(lad), TAG, "releases", flush=True)
    for n, url in enumerate(lad):
        fl, fi = (os.path.join(D, "raw", "html", "%04d_%s.html" % (n, x)) for x in (CODE, "it"))
        if os.path.exists(fi):
            continue
        p = get(url)
        open(fl, "w", encoding="utf-8").write("<!-- %s -->\n" % url + p)
        links = [u for u in re.findall(r'href="(' + SITE + r'/Comunicati/[^"#?]+)"', p) if u != url]
        if links:
            open(fi, "w", encoding="utf-8").write("<!-- %s -->\n" % links[0] + get(links[0]))


if "--download" in sys.argv:
    download()
    sys.exit()


def paras(fn):
    """Subtitle, title and the paragraphs of abstract and body of one release."""
    s = open(fn, encoding="utf-8").read()
    clean = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
    sub = re.search(r'<h1[^>]*>\s*<small[^>]*>(.*?)</small>', s, re.S)
    title = re.search(r'<div class="comunicato-title">(.*?)</div>', s, re.S)
    head = [clean(sub[1]) if sub else "", clean(title[1]) if title else ""]
    body = ""
    m = re.search(r'<div class="comunicato-abstract"[^>]*>(.*?)</div>', s, re.S)
    if m:
        body += m[1] + "<br>"
    m = re.search(r'<div class="description">(.*?)<div class="author">', s, re.S)
    if m:
        body += m[1]
    ps = [clean(p) for p in re.split(r"<br\s*/?>|</p>|</li>", body)]
    ps = [re.sub(r"^\[(Ladino|Mòcheno|Cimbro)\]\s*", "", p) for p in ps if len(p) > 1]
    return head, ps


def rows():
    H = os.path.join(D, "raw", "html")
    for fn in sorted(os.listdir(H)):
        stem = fn[:-len("_%s.html" % CODE)]
        if not fn.endswith("_%s.html" % CODE) or not os.path.exists(os.path.join(H, stem + "_it.html")):
            continue
        (lh, lp), (ih, ip) = paras(os.path.join(H, fn)), paras(os.path.join(H, stem + "_it.html"))
        doc = fn[:4]
        for a, b in zip(lh, ih):
            yield [CODE, a, "it", b, "", "0", doc]
        if len(lp) == len(ip):  # paragraph-level pairing only when the two releases have the same layout
            for a, b in zip(lp, ip):
                yield [CODE, a, "it", b, "", "0", doc]


write(rows(), os.path.join(D, "pairs.tsv"))
