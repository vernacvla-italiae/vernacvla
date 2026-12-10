"""SardegnaCultura (sardegnacultura.it, Regione Sardegna) articles in Italian and Sardinian; free non-commercial use, research only."""
import gzip, html, json, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text

d = data_dir() / "sardo/sardegnacultura"
PAGES = d / "raw/pages.jsonl.gz"
BASE = "https://www.sardegnacultura.it"


SPEACH = re.compile(r"<(\w+)[^>]*data-speachable[^>]*>.*?</\1>", re.S)


def body(page):
    """Title, subtitle and rich text of an article: the elements marked data-speachable."""
    return "\n".join(m.group(0) for m in SPEACH.finditer(page))


def records():
    """Saved pages; a run stopped in the middle leaves a truncated gzip tail, which is skipped."""
    try:
        for l in gzip.open(PAGES, "rt"):
            yield json.loads(l)
    except (EOFError, json.JSONDecodeError):
        pass


def download():
    slugs = re.findall(r"<loc>%s/articolo/([^<]+)</loc>" % BASE, open(d / "raw/sitemap_articoli.xml").read())
    old = list(records()) if PAGES.exists() else []
    with gzip.open(PAGES, "wt") as f:  # rewrite without the truncated tail of an interrupted run
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in old)
    done = {r["slug"] for r in old}
    with gzip.open(PAGES, "at") as f:
        for slug in slugs:
            if slug in done:
                continue
            rec = {"slug": slug}
            for lang, path in (("sc", "/sc/articulu/"), ("it", "/articolo/")):
                req = urllib.request.Request(BASE + path + slug, headers={"User-Agent": "research-corpus-builder"})
                try:
                    rec[lang] = body(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
                except Exception as e:
                    rec[lang] = ""
                    print(slug, lang, e, file=sys.stderr)
                time.sleep(1)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()


def paragraphs(part):
    out = []
    for m in re.finditer(r"<(h1|p|li|h[2-6])[^>]*>(.*?)</\1>", part, re.S):
        s = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)))).strip()
        if sum(c.isalpha() for c in s) >= 3:
            out.append(s)
    return out


def rows():
    for rec in records():
        sc, it = paragraphs(rec.get("sc", "")), paragraphs(rec.get("it", ""))
        if not sc or not it or sc == it:
            continue
        for t, r in align_text(sc, it):
            yield "srd", t, "it", r, "", 0, rec["slug"]


if "--download" in sys.argv:
    download()
write(d, rows())
