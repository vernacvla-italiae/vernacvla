"""Friulian Bible 1997 (Bibie in linie, glesiefurlane.org, Istitût Pio Paschini) aligned by verse with Riveduta 1927 (ebible.org ita1927, public domain); research use only, no license stated."""
import html, io, os, re, sys, time, urllib.request, zipfile

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "friulano", "bibie")
SITE = "https://www.glesiefurlane.org"
BOOKS = ("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH TOB JDT EST 1MA 2MA JOB PSA PRO ECC SNG "
         "WIS SIR ISA JER LAM BAR EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM "
         "1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV").split()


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
    """One HTML page per chapter in raw/html/NN_CODE_slug-chapter.html, plus raw/ita1927_vpl.zip."""
    os.makedirs(os.path.join(D, "raw", "html"), exist_ok=True)
    idx = get(SITE + "/bibie/")
    libri = list(dict.fromkeys(re.findall(r'href="' + SITE + r'/libri/([^"/]+)/"', idx)))
    assert len(libri) == len(BOOKS), len(libri)
    for n, (lib, code) in enumerate(zip(libri, BOOKS), 1):
        first = re.search(r'href="' + SITE + r'/bibie/([^"/]+)-1/"', get(SITE + "/libri/" + lib + "/"))
        if not first:
            print("no chapters for", lib)
            continue
        slug = first[1]
        todo, done = {1}, set()
        while todo:  # each chapter page links only a few neighbouring chapters
            c = min(todo)
            todo.discard(c)
            done.add(c)
            fn = os.path.join(D, "raw", "html", "%02d_%s_%s-%d.html" % (n, code, slug, c))
            if os.path.exists(fn):
                page = open(fn, encoding="utf-8").read()
            else:
                page = get(SITE + "/bibie/%s-%d/" % (slug, c))
                open(fn, "w", encoding="utf-8").write(page)
            todo |= {int(x) for x in re.findall(r'/bibie/' + re.escape(slug) + r'-(\d+)/"', page)} - done
        chaps = done
        print(code, slug, len(chaps), flush=True)
    vpl = os.path.join(D, "raw", "ita1927_vpl.zip")
    if not os.path.exists(vpl):
        open(vpl, "wb").write(urllib.request.urlopen("https://ebible.org/Scriptures/ita1927_vpl.zip", timeout=60).read())


if "--download" in sys.argv:
    download()
    sys.exit()


def fur_verses(fn):
    """{verse: text} of one chapter page; titles and notes are left out."""
    s = open(fn, encoding="utf-8").read()
    s = s[s.find('<div class="content">'):]
    s = re.split(r'<div class="note|<footer', s)[0]
    s = re.sub(r"<p class=.Titolo.*?</p>", " ", s, flags=re.S)
    s = re.sub(r'<span class="capitolo">.*?</span>', " ", s, flags=re.S)
    parts = re.split(r'<span class="versetto">\s*([^<]*?)\s*</span>', s)
    out = {}
    for v, txt in zip(parts[1::2], parts[2::2]):
        t = html.unescape(re.sub(r"<[^>]+>", " ", txt))
        out[v.strip()] = (out.get(v.strip(), "") + " " + t).strip()
    return out


def ita_verses():
    z = zipfile.ZipFile(os.path.join(D, "raw", "ita1927_vpl.zip"))
    out = {}
    for line in z.read("ita1927_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"(\w+) (\d+):(\d+) (.*)", line)
        if m:
            out.setdefault((m[1], int(m[2])), {})[m[3]] = m[4]
    return out


def rows():
    ita = ita_verses()
    for fn in sorted(os.listdir(os.path.join(D, "raw", "html"))):
        m = re.fullmatch(r"\d+_(\w+)_.*-(\d+)\.html", fn)
        fur, it = fur_verses(os.path.join(D, "raw", "html", fn)), ita.get((m[1], int(m[2])))
        # exact verse alignment only: chapters with a different versification (or not in the Protestant canon) are skipped
        if it and set(fur) == set(it):
            for v in sorted(fur, key=int):
                yield ["fur", fur[v], "it", it[v], "", "1", m[1]]


write(rows(), os.path.join(D, "pairs.tsv"))
