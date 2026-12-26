"""The rest of the site of the Chambra d'Òc (chambradoc.it): the pages that the crawl of fetch/chambradoc.py had
queued but not fetched when it stopped (279 pages read, about 3,300 queued), above all the back issues of the
bilingual monthly Nòvas d'Occitània (2010-2026, each article in Italian and in the Occitan or Francoprovençal of its
writer), the "100 Paraulas dal Tresòr", the poems and tales of the Portal d'Occitània (Bellone, Anghilante, Colturi,
Gelminatti and others), the Decameron and Inferno in Occitan and the Francoprovençal pages.

    python fetch/chambradoc_archivio.py <data> [--download [--max-pages N]]

--download reads (without changing it) the crawl of comuni/chambradoc/raw/pages.jsonl.gz, takes the pages it
linked and did not fetch, literature and Nòvas first and event notices last, and fetches them one per 4.5 s into
raw/pages.jsonl.gz of this folder, following their links; a later run resumes from what both files hold. Pages,
section reading, alignment and filters are those of fetch/chambradoc.py (imported), except that an article
with the Occitan section before the Italian one is also read. The texts of the "Tresòr de lenga" corpus (the
journals Valados Usitanos and Lou Soulestrelh, 1970s-1980s) have no language sections: for them the metadata header
and the body are saved, and the pages whose file type is "testo Oc/ita" are read line by line (corpus_pairs).
A pair already in comuni/chambradoc or francoprovenzale/chambradoc is left out. Output: comuni/chambradoc-archivio (oci_alp) and
francoprovenzale/chambradoc-archivio (frp); clean=0, group = page path.
"""
import gzip, json, re, ssl, sys, time, urllib.error, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import chambradoc as cd
from _tsvout import write

D = cd.D
OUT = {"oci_alp": D / "comuni" / "chambradoc-archivio", "frp": D / "francoprovenzale" / "chambradoc-archivio"}
PAGES = OUT["oci_alp"] / "raw" / "pages.jsonl.gz"
FIRST = re.compile(r"(?i)^/[^/]*(novas|literatura|poesi|racconti|decameron|inferno|paraula|tresor|proverbi|"
                   r"valadosusitanos|soulestrelh|bellone|anghilante|colturi|gelminatti|francoprov|quei|"
                   r"fiab|leggend|contes|chant|storie|testimonianze)")
META = re.compile(r'<header class="[^"]*tiny-mce-contenuto">(.*?)</header>', re.S)
BODY = re.compile(r'<section id="docDetails"[^>]*>\s*<span class="tiny-mce-contenuto">(.*?)</span>\s*</section>', re.S)
LAST = re.compile(r"(?i)^/(manifestacions|eventi|edizione-|premio|channel|modulo|amministrazione)")


def mine():
    try:
        for l in gzip.open(PAGES, "rt"):
            yield json.loads(l)
    except (EOFError, json.JSONDecodeError, OSError):
        pass


def download(max_pages):
    ctx = ssl.create_default_context()
    der = urllib.request.urlopen(urllib.request.Request(cd.INTERMEDIATE, headers=cd.UA), timeout=60).read()
    ctx.load_verify_locations(cadata=ssl.DER_cert_to_PEM_cert(der))
    base = list(cd.records())
    own = list(mine()) if PAGES.exists() else []
    PAGES.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(PAGES, "wt") as f:     # rewrite without the truncated tail of an interrupted run
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in own)
    # pages read before the corpus texts were kept (no language sections, no "body") are fetched again
    stale = {r["path"] for r in base + own if not r["sections"] and "body" not in r and r["path"].count("/") > 1}
    stale -= {r["path"] for r in own if "body" in r}
    done = {r["path"] for r in base + own} - stale
    links = list(stale) + [l for r in base + own for l in r["links"] if l not in done]
    links = list(dict.fromkeys(links))
    queue = [l for l in links if FIRST.search(l)] + [l for l in links if not FIRST.search(l) and not LAST.search(l)] \
        + [l for l in links if LAST.search(l) and not FIRST.search(l)]
    n = 0
    with gzip.open(PAGES, "at") as f:
        while queue and n < max_pages:
            path = queue.pop(0)
            if path in done:
                continue
            done.add(path)
            page = None
            for wait in (10, 30, 90):      # the server answers 503 or times out when busy
                try:
                    req = urllib.request.Request(cd.BASE + urllib.parse.quote(path), headers=cd.UA)
                    page = urllib.request.urlopen(req, timeout=60, context=ctx).read().decode("utf-8", "replace")
                    break
                except urllib.error.HTTPError as e:
                    print(path, e, file=sys.stderr)
                    if e.code == 404:
                        break
                except Exception as e:
                    print(path, e, file=sys.stderr)
                time.sleep(wait)
            if page is None:
                continue
            new = list(dict.fromkeys(l for l in cd.LINK.findall(page) if not l.startswith(("/applications", "/commons"))))
            rec = {"path": path, "links": new, "sections": cd.SECTION.findall(page)}
            if not rec["sections"]:            # a text of the corpus: metadata header and body
                meta, body = META.search(page), BODY.search(page)
                rec["meta"] = cd.text(meta.group(1)) if meta else ""
                rec["body"] = body.group(1) if body else ""
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            fresh = [l for l in new if l not in done]
            queue = [l for l in fresh if FIRST.search(l)] + queue + [l for l in fresh if not FIRST.search(l)]
            n += 1
            time.sleep(4.5)
    print(f"{n} pages fetched, {len(queue)} left in the queue", file=sys.stderr)


def known():
    """Pairs already in the folders of fetch/chambradoc.py."""
    out = set()
    for p in (D / "comuni" / "chambradoc" / "pairs.tsv", D / "francoprovenzale" / "chambradoc" / "pairs.tsv"):
        if p.exists():
            for l in open(p, encoding="utf-8"):
                c = l.rstrip("\n").split("\t")
                out.add((" ".join(c[1].split()), " ".join(c[3].split())))
    return out


def italian_vocabulary(min_count=50):
    """Words seen at least min_count times on the Italian side of the pairs of all folders."""
    c = {}
    for f in D.glob("*/*/pairs.tsv"):
        for l in open(f, encoding="utf-8"):
            p = l.split("\t")
            if len(p) > 3 and p[2] == "it":
                for w in WORD.findall(p[3].lower()):
                    c[w] = c.get(w, 0) + 1
    return {w for w, n in c.items() if n >= min_count}


WORD = re.compile(r"[^\W\d_]+")
GLOSS = re.compile(r"^([^:]{1,40}?)\s*:\s*([^:]{1,120})$")


EN = re.compile(r"\b(the|and|of|with|for|is|was|his|her|which|from|to)\b", re.I)
IT = re.compile(r"\b(il|della|che|di|per|una|con|del|nel|sono|è|gli|le)\b", re.I)


def unusable(t, ref):
    """A pair whose translation is English (the Premio Ostana pages also have English versions) or that repeats
    the same text on both sides."""
    return len(EN.findall(ref)) > len(IT.findall(ref)) or t.lower() == ref.lower()


def is_italian(line, ita):
    """True when nearly all the words of 3 letters or more of the line are common Italian words, False when
    fewer than half are (Occitan), None in between or for a line without such words."""
    w = [x for x in WORD.findall(line.lower()) if len(x) >= 3]
    if not w:
        return None
    share = sum(x in ita for x in w) / len(w)
    return True if share >= 0.85 else False if share < 0.5 else None


def corpus_pairs(body, ita):
    """Occitan lines followed by their Italian translation, as in the pages of the corpus whose file type is
    "testo Oc/ita" (or "oc/ita", "ita/oc"); a page whose lines are mostly "word: gloss" is read as
    a glossary (the glossaries of Valados Usitanos, "abéye: api")
    (proverbs, songs, short texts printed line by line): consecutive Occitan lines followed by consecutive
    Italian lines make a pair, kept when the two sides share enough word stems; the explanations in brackets
    that follow some translations ("Chi presta perde la cresta (ci rimette)") are dropped."""
    lines = [l.strip() for l in cd.text(body).split("\n") if l.strip()]
    gloss = [GLOSS.match(l) for l in lines]
    if lines and sum(m is not None for m in gloss) >= 0.6 * len(lines):      # a glossary, "abéye: api"
        for m in gloss:
            if m and is_italian(m.group(1), ita) is not True and is_italian(m.group(2), ita) is not False:
                yield " ".join(re.sub(r"\([^()]*\)", " ", m.group(1)).split()), " ".join(re.sub(r"\([^()]*\)", " ", m.group(2)).split())
        return
    runs = []                                    # [is_italian, [lines]]
    for l in lines:
        k = is_italian(l, ita)
        if k is None:
            runs.append([None, []])
            continue
        if runs and runs[-1][0] == k:
            runs[-1][1].append(l)
        else:
            runs.append([k, [l]])
    for (ka, a), (kb, b) in zip(runs, runs[1:]):
        if ka is False and kb is True and len(a) <= 6 and len(b) <= 6:
            oc, it = " ".join(a), " ".join(b)
            if cd.foreign(oc):
                continue
            it = " ".join(re.sub(r"\([^()]*\)", " ", it).split())   # explanations and dates in brackets
            it = re.sub(r"\s+[A-Z]{3,}:.*$", "", it)                    # a heading glued to the last line
            if not 0.5 <= len(oc.split()) / max(1, len(it.split())) <= 2:
                continue                                                 # a translation cut short
            if cd.overlap(oc, it) >= 0.15 or len(cd.stems(oc)) < 4 and cd.overlap(oc, it) > 0:
                yield oc, it


if __name__ == "__main__":
    if "--download" in sys.argv:
        i = sys.argv.index("--max-pages") if "--max-pages" in sys.argv else None
        download(int(sys.argv[i + 1]) if i else 10 ** 6)
    old, rows, seen = known(), {k: [] for k in OUT}, set()
    ita = None
    latest = {}
    for r in mine():
        latest[r["path"]] = r                    # a page fetched again replaces the first record
    for r in latest.values():
        tip = re.search(r"Tipologia file:\s*testo\s*(\S+)", r.get("meta", ""))
        if "body" in r and tip and re.search(r"(?i)oc", tip.group(1)) and re.search(r"(?i)ita", tip.group(1)):
            ita = ita or italian_vocabulary()
            for t, ref in corpus_pairs(r["body"], ita):
                if (t, ref) not in seen and len(t) <= 600 and len(ref) <= 600 and not unusable(t, ref):
                    seen.add((t, ref))
                    rows["oci_alp"].append(("oci_alp", t, "it", ref, "", 0, r["path"].rsplit(".page", 1)[0].strip("/")))
    for r in latest.values():
        secs = r["sections"]
        langs = [l for l, _ in secs]
        if len(secs) == 2 and langs[1] == "IT" and langs[0] in cd.LANGS:   # some articles put the Occitan first
            secs, langs = secs[::-1], langs[::-1]
        if len(secs) != 2 or langs[0] != "IT" or langs[1] not in cd.LANGS:
            continue
        it, other = cd.text(secs[0][1]), cd.text(secs[1][1])
        if it.endswith("...") or other.endswith("...") or (it, other) in seen:
            continue
        seen.add((it, other))
        lang = cd.LANGS[langs[1]]
        for t, ref in cd.pairs(it, other):
            if len(t) > 600 or len(ref) > 600 or cd.foreign(t) or not cd.related(t, ref) or unusable(t, ref):
                continue
            if (" ".join(t.split()), " ".join(ref.split())) in old:
                continue
            rows[lang].append((lang, t, "it", ref, "", 0, r["path"].rsplit(".page", 1)[0].strip("/")))
    for lang, out in OUT.items():
        out.mkdir(parents=True, exist_ok=True)
        write(out, rows[lang])
