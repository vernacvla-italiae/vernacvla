"""Dialect poems, songs and sayings of the Alto Molise, Alto Sangro and Alto Vastese with the Italian translation
printed under them, from the old altosannio.it ("Altosannio Magazine" of the association ALMOSAVA, Agnone),
read on the Wayback Machine: the site was rebuilt in 2025 and the culture archive is gone.

    python fetch/altosannio_wayback.py <data> [--download]

--download asks the Wayback CDX for the captures of the category pages "Poesie", "Canzoni e filastrocche",
"Modi di dire" and "Prosa e teatro", reads the post links in them, and fetches each post (the capture closest
to 2022, one request every 4.5 seconds), keeping only the headline and the articleBody of the structured data (or the text of the article) in
raw/posts.json.gz; posts already there are not fetched again, so an interrupted download resumes.

A post gives the dialect text and the Italian translation either stanza by stanza (a stanza, then its
translation) or whole (all the dialect stanzas, then all the Italian ones), with author lines, titles, notes
("[1] ...") and prose around them. The text is cut into stanzas (runs of verse lines; prose lines of 16 words
or more, links, "Versi di", "Festival", lines equal to a part of the post title and labels like "(il bambino)"
end a stanza), and a stanza is paired line by line with the next one when both have the same number of lines
and the first reads as dialect and the second as Italian (share of words ending in -o/-i and of Italian
function words at most 0.2 and at least 0.3: the dialects of the area turn most final vowels into -e); failing that, a run of n stanzas is paired with the next n when all
the line counts match. Other posts are left out.
The variety comes from the place named in the post (the author's town or the note): towns of Molise give mol,
towns of Abruzzo abr; posts that name neither are left out. clean=0 (verse translations, sometimes free);
group = post slug.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
CATS = re.compile(r"/(?:category|cat)/(?:cultura-3/)?cultura/(?:poesie|canzoni-e-filastrocche|modi-di-dire|"
                  r"prosa-e-teatro)(?:/page/\d+)?/?$")
WAIT = 4.5
MOL = ("agnon\\w*|capracott\\w*|caccavone|pescopennataro|belmonte del sannio|vastogirardi|carovilli|pietrabbondante|"
       "poggio sannita|san pietro avellana|castel del giudice|sant'angelo del pesco|pescolanciano|isernia|"
       "campobasso|frosolone|castelverrino|chiauci|civitanova del sannio|roccasicura|forlì del sannio|"
       "rionero sannitico|montenero val cocchiara|castel san vincenzo|carpinone|sessano|bagnoli del trigno|"
       "salcito|trivento|duronia|molise|molisan[oaie]|termoli|larino|venafro|guardialfiera|montagano|"
       "castropignano|sant'elena sannita|macchiagodena|cantalupo|pietracupa|torella del sannio|"
       "spinete|vinchiaturo|baranello|casacalenda|ripabottoni|riccia|colletorto|santa croce di magliano")
ABR = ("castiglione messer marino|schiavi d'abruzzo|roccaspinalveti|castelguidone|celenza sul trigno|"
       "torrebruna|carunchio|fraine|vasto|guardiagrele|lanciano|chieti|castel di sangro|roccaraso|ateleta|"
       "gamberale|pizzoferrato|villa santa maria|montazzoli|palena|pescasseroli|scanno|castel di sangro|"
       "san buono|palmoli|tufillo|dogliola|furci|gissi|monteodorisio|casalbordino|atessa|"
       "tornareccio|colledimezzo|borrello|rosello|montebello sul sangro|civitaluparella|"
       "fallo \\(ch\\)|di fallo|pennadomo|torricella peligna|lama dei peligni|sulmona|l'aquila|pescara|teramo|"
       "ortona|francavilla|casoli|gessopalena|abruzz[oeai]|vastes[ei]|alfedena|barrea|"
       "villetta barrea|civitella alfedena|rivisondoli|pescocostanzo|roccacinquemiglia|tagliacozzo|"
       "san salvo|cupello|lentella|fresagrandinaria|guilmi|carpineto sinello|castelfrentano")


def get(url):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            print(url, e, file=sys.stderr)
            time.sleep(WAIT * (k + 2))
    return ""


def text(h):
    h = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", h)
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = re.sub(r"</(?:p|div|tr|td|h\d|li|table)>", "\n\n", h)
    return html.unescape(re.sub(r"<[^>]+>", "", h)).replace("\xa0", " ")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / "posts.json.gz"
    posts = json.load(gzip.open(path, "rt", encoding="utf-8")) if path.exists() else {}
    lpath = raw / "links.json"
    if lpath.exists():
        links = json.load(open(lpath))
    else:
        cdx = []
        for prefix in ("cat", "category"):               # the category pages only
            got = get(f"http://web.archive.org/cdx/search/cdx?url=altosannio.it/{prefix}/*&output=json"
                      "&fl=timestamp,original&collapse=urlkey&filter=statuscode:200")
            cdx += json.loads(got)[1:] if got.strip() else []
            time.sleep(WAIT)
        links = []
        for ts, url in cdx:
            if not CATS.search(url.split("?")[0]):
                continue
            page = get(f"http://web.archive.org/web/{ts}id_/{url}")
            time.sleep(WAIT)
            for m in re.findall(r'<a [^>]*href="(https?://(?:www\.)?altosannio\.it/[^/"?#]+/)"[^>]*>\s*Read More', page):
                m = re.sub(r"^https?://web\.archive\.org/web/\d+(?:id_)?/", "", m)
                if m not in links:
                    links.append(m)
            print(url, len(links), file=sys.stderr)
        json.dump(links, open(lpath, "w"), indent=0)
    for k, url in enumerate(links):
        if url in posts:
            continue
        page = get(f"http://web.archive.org/web/2022id_/{url}")
        time.sleep(WAIT)
        if not page:
            continue
        body = title = ""
        for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
            try:
                d = json.loads(m)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("articleBody"):
                body, title = d["articleBody"], html.unescape(d.get("headline", ""))
        if not body:                                 # no structured data: the text of <div class="entry">
            t = re.search(r'<h1[^>]*>(.*?)</h1>', page, re.S)
            title = text(t.group(1)).strip() if t else ""
            i = page.find('<div class="entry')
            j = page.find("Copyright Altosannio", i)
            body = text(page[i:j]).replace("\n\n\n\n", "\n\n") if i >= 0 else ""
        posts[url] = {"title": title, "text": html.unescape(body.replace("\r", ""))}
        if k % 20 == 0:
            json.dump(posts, gzip.open(path, "wt", encoding="utf-8"), ensure_ascii=False)
            print(k, len(links), file=sys.stderr)
    json.dump(posts, gzip.open(path, "wt", encoding="utf-8"), ensure_ascii=False)


def norm(s):
    return re.sub(r"[^\w]+", " ", s.lower()).strip()


def blocks(lines):
    """Stanzas: runs of lines separated by an empty line in the source text."""
    out, cur = [], []
    for l in lines:
        if l is None:
            if cur:
                out.append(cur)
            cur = []
        else:
            cur.append(l)
    if cur:
        out.append(cur)
    return out


def variety(t):
    t = t.lower().replace("’", "'")
    m = len(re.findall(r"\b(?:%s)\b" % MOL, t))
    a = len(re.findall(r"\b(?:%s)\b" % ABR, t))
    return "mol" if m > a else "abr" if a > m else None


PROSE = re.compile(r"(?i)https?://|www\.|copyright|editing:|altosannio magazine|\b(?:significa|presentat[ao]|festival|versi di|musica di|"
                   r"poesia di|testo di|tratt[ao] da|traduzione|video|canzone dialettale)\b|^\(?di\s+[A-ZÀ-Ý]")


ITA = re.compile(r"\b(?:il|gli|della|delle|dello|degli|del|nel|nella|questo|questa|quello|quella|sono|siamo|ho|hai|"
                 r"non|perché|più|io|lo|un|una|di|da|ti|mi|ci|come|che)\b", re.I)


def italianness(lines):
    """Share of words with an Italian ending (-o, -i, -a after a consonant) and Italian function words;
    the dialects of the area turn most final vowels into -e or drop them."""
    w = re.findall(r"[^\W\d_]+", " ".join(lines).lower())
    if not w:
        return 0.0
    end = sum(len(x) > 2 and x[-1] in "oi" for x in w)
    return (end + len(ITA.findall(" ".join(lines)))) / len(w)


def stems(l):
    return {w[:4] for w in re.findall(r"[^\W\d_]{4,}", l.lower())}


def dialect_then_italian(a, b):
    """a reads as dialect, b as Italian, and b translates a: on average its lines share an eighth of the word
    stems (first 4 letters) of the dialect lines ("cavalle", "cavallo"), which two different texts do not."""
    ia, ib = italianness(a), italianness(b)
    share = sum(len(stems(x) & stems(y)) / max(1, len(stems(x))) for x, y in zip(a, b)) / len(a)
    return ia <= 0.2 and ib >= 0.3 and ib - ia >= 0.15 and share >= 0.12


def pair_blocks(bl):
    """Stanza pairs (dialect, Italian): a stanza followed by its translation, or a run of stanzas followed by
    a run of the same length whose line counts match one by one."""
    used, out = set(), []
    k = 0
    while k < len(bl) - 1:
        a, b = bl[k], bl[k + 1]
        if len(a) == len(b) >= 2 and dialect_then_italian(a, b):
            out.append((a, b))
            used |= {k, k + 1}
            k += 2
            continue
        k += 1
    if out:
        return out
    for n in range(len(bl) // 2, 0, -1):                 # D1..Dn I1..In
        for st in range(0, len(bl) - 2 * n + 1):
            d, t = bl[st:st + n], bl[st + n:st + 2 * n]
            if all(len(x) == len(y) for x, y in zip(d, t)) and sum(map(len, d)) >= 2 and \
                    all(dialect_then_italian(x, y) for x, y in zip(d, t)):
                return list(zip(d, t))
    return []


def rows(raw):
    posts = json.load(gzip.open(raw / "posts.json.gz", "rt", encoding="utf-8"))
    for url, p in sorted(posts.items()):
        raw_lines = [re.sub(r"\s+", " ", l).strip() for l in p["text"].split("\n")]
        notes = [l for l in raw_lines if re.match(r"\[\d+\]", l)]
        lang = variety(" ".join(notes + raw_lines[:6]) + " " + p["title"]) or variety(p["text"])
        if lang is None:
            continue
        segs = [norm(x) for x in re.split(r"[–—:|()\[\]“”\"«»,.]|\s-\s", p["title"])]
        segs = {x for x in segs if x}
        # stanzas: runs of verse lines between blank lines; prose, titles, links and labels end a stanza
        bl, cur = [], []
        for l in raw_lines:
            if re.match(r"\[\d+\]", l) or l.startswith("Copyright Altosannio"):
                break
            l = re.sub(r"\s*\[\d+\]|\s{2,}Ritornello$|\s+Ritornello$", "", l).strip(" -–—")
            verse = l and not PROSE.search(l) and len(l.split()) < 16 and norm(l) not in segs and \
                not re.fullmatch(r"\(.*\)|canto n?\.? ?\d+|\.+|[\d\W]*", l, re.I)
            if verse:
                cur.append(l)
            elif cur:
                bl.append(cur)
                cur = []
        if cur:
            bl.append(cur)
        slug = urllib.parse.unquote(url.rstrip("/").split("/")[-1])
        for a, b in pair_blocks(bl):
            for x, y in zip(a, b):
                yield lang, x, "it", y, "", 0, slug


if __name__ == "__main__":
    d = data_dir() / "molisano" / "altosannio-wayback"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))
