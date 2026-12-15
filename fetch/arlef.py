"""Press releases, news and pages of ARLeF, the Agjenzie regjonâl pe lenghe furlane (arlef.it, WordPress
with WPML), in Friulian with their Italian versions; owner ARLeF, no license stated.

    python fetch/arlef.py <data> [--download]

The press releases (comunicati-stampa sitemap) are one-page PDFs served at the post URL, the Friulian one at
/comunicats-stampe/<slug>/ and the Italian one at /it/comunicati-stampa/<slug>/ with the same slug; their text
is taken with pdftotext. News, pages, projects and initiatives are HTML pages whose Italian version is the
hreflang="it" link; the title and the entry-content block are kept. Only the extracted text is stored, gzipped
(raw/<kind>/<md5 of the URL>_{fur,it}.txt.gz, first line the URL), so the download resumes where it stopped. The two
versions are aligned paragraph by paragraph and then sentence by sentence with the length-based aligner;
beads with different numbers, a lowercase start (a sentence cut by a page break), uneven lengths or,
for longer segments, almost no shared word stems are dropped. The Italian is a close translation but not
always sentence for sentence, so the pairs are not clean;
group = kind/key of the document.
"""
import gzip, hashlib, html, os, re, subprocess, sys, tempfile, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import align_text  # noqa: E402
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "friulano", "arlef")
R = os.path.join(D, "raw")
SITE = "https://arlef.it"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
HTML_KINDS = ("post", "page", "progetti", "iniziative")
JUNK = re.compile(r"@|https?:|www\.|\btel\b|\bfax\b|Discjame|Scarica|Download|\bPDF\b", re.I)


def plausible(a, b):
    """Same numbers on both sides, and for longer segments some shared 4-letter word stems (cognates,
    names): drops the beads the aligner forms across passages that one version omits."""
    if sorted(re.findall(r"\d+", a)) != sorted(re.findall(r"\d+", b)):
        return False
    if a[:1].islower() or b[:1].islower() or not 0.6 <= len(a) / len(b) <= 1.6:
        return False  # pieces of a sentence cut by a page or column break, or uneven beads
    pa, pb = ({w[:4] for w in re.findall(r"\w+", s.lower()) if len(w) >= 3} for s in (a, b))
    return min(len(pa), len(pb)) < 5 or len(pa & pb) / len(pa | pb) >= 0.08


def get(url):
    time.sleep(1)
    r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60)
    return r.read(), r.headers.get_content_type()


def locs(kind):
    xml = get("%s/%s-sitemap.xml" % (SITE, kind))[0].decode("utf-8")
    return re.findall(r"<loc>([^<]+)</loc>", xml)


def pdf_text(data):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(data)
        f.flush()
        return subprocess.run(["pdftotext", "-enc", "UTF-8", f.name, "-"], capture_output=True,
                              text=True).stdout


def clean(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def html_text(page):
    """Title and paragraphs of the entry-content block, one per paragraph separated by blank lines."""
    t = re.search(r'<h1 class="entry-title">(.*?)</h1>', page, re.S)
    m = re.search(r'entry-content">(.*?)<div class="d-flex flex-column justify-content-md-start', page, re.S)
    if not m:
        return ""
    body = re.sub(r"<(script|style|figure|table)\b.*?</\1>", "", m[1], flags=re.S)
    ps = [clean(p) for p in re.split(r"</?(?:p|h[1-6]|li|div|br)\b[^>]*>", body)]
    return "\n\n".join(([clean(t[1])] if t else []) + [p for p in ps if p])


def text_of(url):
    data, ctype = get(url)
    if ctype == "application/pdf" or data[:5] == b"%PDF-":
        return pdf_text(data)
    return html_text(data.decode("utf-8", "replace"))


def save(path, url, text):
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(url + "\n" + text)


def download():
    jobs = []
    urls = locs("comunicati-stampa")
    it = {u.rstrip("/").rsplit("/", 1)[1]: u for u in urls if "/it/" in u}
    for u in urls:
        if "/it/" in u or "/en/" in u or u.rstrip("/").endswith("comunicats-stampe"):
            continue
        slug = u.rstrip("/").rsplit("/", 1)[1]
        if slug in it:
            jobs.append(("comunicati", u, it[slug]))
    for kind in HTML_KINDS:
        jobs += [(kind, u, None) for u in locs(kind) if "/it/" not in u and "/en/" not in u]
    print(len(jobs), "Friulian documents", flush=True)
    for n, (kind, uf, ui) in enumerate(jobs):
        os.makedirs(os.path.join(R, kind), exist_ok=True)
        key = hashlib.md5(uf.encode()).hexdigest()[:10]
        ff, fi = (os.path.join(R, kind, "%s_%s.txt.gz" % (key, x)) for x in ("fur", "it"))
        if os.path.exists(fi) or os.path.exists(ff + ".none"):
            continue
        try:
            if ui is None:
                data, _ = get(uf)
                page = data.decode("utf-8", "replace")
                m = re.search(r'hreflang="it" href="([^"]+)"', page)
                if not m or m[1].rstrip("/") == uf.rstrip("/"):
                    open(ff + ".none", "w").close()
                    continue
                ui, tf = m[1], html_text(page)
            else:
                tf = text_of(uf)
            ti = text_of(ui)
        except Exception as e:  # noqa: BLE001
            print(uf, e, flush=True)
            continue
        save(ff, uf, tf)
        save(fi, ui, ti)
        if n % 50 == 0:
            print(n, flush=True)


def paras(text):
    """Paragraphs of a stored text: blank-line separated blocks, lines joined, hyphenation undone."""
    text = text.split("\n", 1)[1] if "\n" in text else ""
    text = text.replace("\f", "\n\n").replace("’", "'").replace("­", "")
    out = []
    for block in re.split(r"\n\s*\n", text):
        block = re.sub(r"(\w)-\n(\w)", r"\1\2", block.strip())
        p = " ".join(block.split())
        if sum(c.isalpha() for c in p) > 2 and not re.fullmatch(r"[\d\W]+", p):
            out.append(p)
    return out


def rows():
    if not os.path.isdir(R):
        return
    for kind in sorted(os.listdir(R)):
        for fn in sorted(os.listdir(os.path.join(R, kind))):
            if not fn.endswith("_fur.txt.gz"):
                continue
            fi = os.path.join(R, kind, fn.replace("_fur", "_it"))
            if not os.path.exists(fi):
                continue
            pf = paras(gzip.open(os.path.join(R, kind, fn), "rt", encoding="utf-8").read())
            pi = paras(gzip.open(fi, "rt", encoding="utf-8").read())
            if not pf or not pi or pf == pi:
                continue
            for a, b in align_text(pf, pi):
                if not JUNK.search(a + " " + b) and plausible(a, b):
                    yield ["fur", a, "it", b, "", 0, "%s/%s" % (kind, fn[:10])]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
