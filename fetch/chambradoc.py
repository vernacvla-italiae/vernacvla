"""Italian - Alpine Occitan (and Italian - Francoprovençal) texts of the site of the Chambra d'Òc
(chambradoc.it, Roccabruna, Cuneo): the bilingual monthly Nòvas d'Occitània (news of the Occitan
valleys of Piedmont, each article in Italian and in the Occitan of its writer), the literature of
the Portal d'Occitània (poems of Bellone, Mastrocola, Fantino Griet, Bruna Rosso and others,
Decameron tales, Inferno cantos, prose) and the pages of Lou Tsamin Francoprovensal.

    python fetch/chambradoc.py <data> [--download [--max-pages N]]

--download crawls the site breadth-first from the section pages, one page per 4.5 s (the server
answers 503 when pressed), and appends to raw/pages.jsonl.gz each page's links and its language
sections (the "lang_IT", "lang_OC", "lang_FRP" blocks of an article page); a later run resumes
from what is saved. The server sends an incomplete certificate chain, so its intermediate (Sectigo
DV R36) is fetched from the URL that the certificate itself names and added to the trusted roots.

Only article pages with exactly one Italian and one other section are used (list pages repeat the
first lines of many articles). A poem (short lines) is aligned by line when both sides have the
same number of lines and most chunks share some word stems, and cut into chunks of at most 4 lines
ending at a stanza or sentence end; other texts are aligned by paragraph and then by sentence
(Gale and Church, fetch/_align.py). The Occitan is in the writer's own spelling (classical, Escolo
dóu Po, or local; a few articles are in Gascon or Provençal); a pair whose second side reads as
Italian or French is dropped, and so is a pair of 6 words or more whose sides share less than a
fifth of their word stems (first three letters), which is a misalignment. clean=0, group = path.
"""
import gzip, html, json, re, ssl, sys, time, unicodedata, pathlib
import urllib.error, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.chambradoc.it"
SEEDS = ["/tresorDeLenga-CorpusTestuale.page", "/trezorDeLaLeingaCorpusTestuale.page",
         "/100ParaulasDalTresor.page", "/francoprouvensal-on-line.page", "/literaturaOccitana.page",
         "/louTsaminFrancoprovensal.page", "/portalFrancoprovensal.page",
         "/premioOstana-ScrittureInLinguaMadre.page", "/Insegnamento-on-line-Occitano.page",
         "/occitaniaGranda.page", "/novasDOccitania.page"]   # texts first, then the news
INTERMEDIATE = "http://crt.sectigo.com/SectigoPublicServerAuthenticationCADVR36.crt"
D = data_dir()
OUT = {"oci_alp": D / "comuni" / "chambradoc", "frp": D / "francoprovenzale" / "chambradoc"}
PAGES = OUT["oci_alp"] / "raw" / "pages.jsonl.gz"
LANGS = {"OC": "oci_alp", "FRP": "frp", "FP": "frp"}

SECTION = re.compile(r'class="lang lang_(\w+)".*?<span class="tiny-mce-contenuto">(.*?)</span>\s*</section>', re.S)
LINK = re.compile(r'href="(/[^"?#:]+\.page)"')


def records():
    """Saved pages; a run stopped in the middle leaves a truncated gzip tail, which is skipped."""
    try:
        for l in gzip.open(PAGES, "rt"):
            yield json.loads(l)
    except (EOFError, json.JSONDecodeError, OSError):
        pass


def download(max_pages):
    ctx = ssl.create_default_context()
    der = urllib.request.urlopen(urllib.request.Request(INTERMEDIATE, headers=UA), timeout=60).read()
    ctx.load_verify_locations(cadata=ssl.DER_cert_to_PEM_cert(der))
    old = list(records()) if PAGES.exists() else []
    PAGES.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(PAGES, "wt") as f:     # rewrite without the truncated tail of an interrupted run
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in old)
    done = {r["path"] for r in old}
    queue = list(SEEDS) + [l for r in old for l in r["links"]]
    queue = [p for p in dict.fromkeys(queue) if p not in done]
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
                    req = urllib.request.Request(BASE + urllib.parse.quote(path), headers=UA)
                    page = urllib.request.urlopen(req, timeout=60, context=ctx).read().decode("utf-8", "replace")
                    break
                except urllib.error.HTTPError as e:
                    print(path, e, file=sys.stderr)
                    if e.code == 404:
                        break
                except Exception as e:
                    print(path, e, file=sys.stderr)
                time.sleep(wait)
            if page is None:               # not saved: a later run tries it again
                continue
            links = list(dict.fromkeys(l for l in LINK.findall(page) if not l.startswith(("/applications", "/commons"))))
            rec = {"path": path, "links": links, "sections": SECTION.findall(page)}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            queue += [l for l in links if l not in done]
            n += 1
            time.sleep(4.5)
    print(f"{n} pages fetched, {len(queue)} left in the queue", file=sys.stderr)


def text(fragment):
    s = re.sub(r"<br\s*/?>", "\n", fragment)
    s = re.sub(r"</p>|</div>|</h\d>|</li>", "\n\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    return "\n".join(" ".join(l.split()) for l in s.split("\n")).strip()


IT_ONLY = set("il della delle dei degli gli sono nel nella nelle alla alle anche questo questa perché più "
              "essere stato stata viene molto tutti hanno".split())
FR_ONLY = set("les des est du avec pour nous vous dans sont ont été cette aux leur".split())


def foreign(s):
    w = re.findall(r"[^\W\d_]+", s.lower())
    for words in (IT_ONLY, FR_ONLY):
        k = sum(x in words for x in w)
        if k >= 2 and k / len(w) > 0.06:
            return True
    return False


def stems(s):
    w = re.findall(r"[^\W\d_]+|\d+", s.lower())
    w = ["".join(c for c in unicodedata.normalize("NFD", x) if not unicodedata.combining(c)) for x in w]
    return [x[:3] for x in w if len(x) >= 3 or x.isdigit()]


def overlap(a, b):
    """Share of the stems (first 3 letters) of a found in b and the other way round (the smaller):
    a misaligned pair of a Romance language and Italian shares few of them."""
    sa, sb = stems(a), stems(b)
    if not sa or not sb:
        return 0.0
    return min(sum(x in set(sb) for x in sa) / len(sa), sum(x in set(sa) for x in sb) / len(sb))


def related(a, b):
    return len(stems(a)) < 6 or len(stems(b)) < 6 or overlap(a, b) >= 0.2


def lines_match(chunked):
    """A line alignment is kept if most of its chunks share some stems: a poem aligned with an
    offset (a missing or extra line) fails."""
    return bool(chunked) and sum(overlap(a, b) >= 0.15 for a, b in chunked) >= 0.6 * len(chunked)


def chunks(lines_a, lines_b):
    """Line-aligned poem cut into chunks of at most 4 lines ending at a stanza or sentence end."""
    xa, xb = [], []
    for a, b in zip(lines_a, lines_b):
        if not a and not b:
            if xa:
                yield " ".join(xa), " ".join(xb)
            xa, xb = [], []
            continue
        if bool(a) != bool(b):
            return
        xa.append(a); xb.append(b)
        if len(xa) == 4 or re.search(r"[.!?;:]$", a) and re.search(r"[.!?;:]$", b):
            yield " ".join(xa), " ".join(xb)
            xa, xb = [], []
    if xa:
        yield " ".join(xa), " ".join(xb)


def pairs(it, other):
    la, lb = it.split("\n"), other.split("\n")
    full_a, full_b = [l for l in la if l], [l for l in lb if l]
    poem = full_a and sum(map(len, full_a)) / len(full_a) < 60 and len(full_a) >= 4
    if poem and len(full_a) == len(full_b):
        if [bool(l) for l in la] != [bool(l) for l in lb]:   # same lines, different stanza breaks
            la, lb = full_a, full_b
        got = list(chunks(la, lb))
        if lines_match(got):
            yield from ((b, a) for a, b in got)
        return
    pa = [p.replace("\n", " ") for p in re.split(r"\n\s*\n", it) if p.strip()]
    pb = [p.replace("\n", " ") for p in re.split(r"\n\s*\n", other) if p.strip()]
    if poem or not pa or not pb:
        return                                              # a poem whose lines do not match
    yield from ((b, a) for a, b in align_text(pa, pb))


if __name__ == "__main__":
    if "--download" in sys.argv:
        i = sys.argv.index("--max-pages") if "--max-pages" in sys.argv else None
        download(int(sys.argv[i + 1]) if i else 10 ** 6)
    rows = {k: [] for k in OUT}
    seen = set()
    for r in records():
        secs = r["sections"]
        langs = [l for l, _ in secs]
        if len(secs) != 2 or langs[0] != "IT" or langs[1] not in LANGS:
            continue
        it, other = text(secs[0][1]), text(secs[1][1])
        if it.endswith("...") or other.endswith("...") or (it, other) in seen:
            continue
        seen.add((it, other))
        lang = LANGS[langs[1]]
        for t, ref in pairs(it, other):
            if len(t) > 600 or len(ref) > 600 or foreign(t) or not related(t, ref):
                continue
            rows[lang].append((lang, t, "it", ref, "", 0, r["path"].rsplit(".page", 1)[0].strip("/")))
    for lang, out in OUT.items():
        out.mkdir(parents=True, exist_ok=True)
        write(out, rows[lang])
