"""Proverbs of Campania, Abruzzo, Molise and Basilicata on PensieriParole (user-submitted, mostly 2006-2010),
each written in the dialect with the Italian translation on the next line.

    python fetch/pensieriparole_sud.py <data> [--download]

A proverb is a <blockquote> with the dialect text, a <br> and the Italian ("L'amór' é 'na bbèlla cóse, ma la
fam' é 'na bbrutta bbèstie.<br>L'amore è una bella cosa, ma la fame è una brutta bestia."). Only blockquotes
of exactly two lines are used, or of one line where the Italian follows in parentheses or after " - "; others
(no translation, explanations, poems) are left out, and so are pairs whose two sides are the same text or whose
second side does not read as Italian (no Italian function word and the same endings as the first) or explains
the sense instead of translating (see tidy, which also strips glosses and "cioè ..." from the Italian); the
explanations, other meanings and truncations that echo enough words of the proverb to pass tidy were found by eye
and are listed in DROP. The variety
is that of the page: abruzzo abr, molise mol, basilicata luc, campania, napoli, sorrento, castellammare and
cilento nap (as ../../napoletano/piantieri-cilento). clean=0 (some translations are free); group =
page:<proverb id>.
--download fetches every page of each topic (one request a second) and keeps only the blockquotes in
raw/pages.json.gz (with the page count of each topic); pages already there are not fetched again.
"""
import difflib, gzip, html, json, re, sys, time, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://www.pensieriparole.it/proverbi/"
TOPICS = {"abruzzo": "abr", "molise": "mol", "basilicata-(lucania)": "luc", "campania": "nap", "napoli": "nap",
          "sorrento": "nap", "castellammare-di-stabia": "nap", "cilento": "nap"}
ITA = re.compile(r"\b(?:il|lo|gli|la|le|un|una|uno|di|del|della|dei|che|non|chi|per|con|è|sono|ha|hanno|si|ti|mi|"
                 r"quando|come|ma|se|più|tutto|tutti|fa|va|sempre|niente|nulla|cosa)\b", re.I)

# Read by eye (all 713 pairs left by the filters, 2026-12-20): the Italian explains the sense, says something else, or
# drops part of the proverb, while echoing enough of its words to pass tidy.
DROP = set("""
napoli:29355 napoli:43649 campania:67008 napoli:28574 campania:401641 cilento:53956 napoli:44290 napoli:44291
napoli:28633 napoli:43542 abruzzo:44156 cilento:54491 cilento:54455 cilento:53990 cilento:61919 napoli:28628 napoli:28575
napoli:55498 campania:81924 napoli:43652 napoli:43675 cilento:61369 napoli:27830 napoli:43631 cilento:53760 napoli:43516
cilento:53866 napoli:55497 napoli:43617 basilicata-(lucania):63981 cilento:53890 cilento:53974 napoli:43512 napoli:114848
napoli:28481 napoli:28634 napoli:50346 napoli:55496 cilento:53527 napoli:55505 napoli:28504 campania:66881 napoli:27831
napoli:116496 napoli:43593 napoli:50338 napoli:43645 cilento:53486 cilento:53842 napoli:43601 napoli:43646 cilento:53767
napoli:43600 basilicata-(lucania):63977 napoli:43511 molise:45351 napoli:44280 basilicata-(lucania):45583 napoli:43515
cilento:53808 napoli:43563 napoli:44278 abruzzo:43871 napoli:43591 napoli:50317 campania:54669 napoli:43628 napoli:43635
napoli:43554 napoli:43596 cilento:53972 campania:54676 abruzzo:88391 cilento:53887 napoli:43695 cilento:53864 cilento:53773
cilento:54448 napoli:50330 napoli:43589 basilicata-(lucania):63991 campania:67007 napoli:28586 napoli:43644 napoli:43580
napoli:114814 napoli:43461 basilicata-(lucania):45566 cilento:53393 napoli:28589 cilento:53886 cilento:53366 campania:66879
napoli:28636 cilento:53788 napoli:29874 abruzzo:29303 napoli:43597 basilicata-(lucania):45573 napoli:43465 cilento:54442
napoli:114813 cilento:54490 cilento:53867 napoli:43510
""".split())


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        b = r.read()
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp1252", "replace")


def proverbs(page):
    return re.findall(r'href="/bookmark\?id=(\d+)".*?<blockquote>(.*?)</blockquote>', page, re.S)


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / "pages.json.gz"
    pages = json.load(gzip.open(path, "rt", encoding="utf-8")) if path.exists() else {}
    for topic in TOPICS:
        first = SITE + topic + "/"
        if "n:" + topic not in pages:
            p = get(first)
            time.sleep(1)
            pages[first] = proverbs(p)
            pages["n:" + topic] = max([int(x) for x in re.findall(r'href="/proverbi/%s/pag(\d+)"' % re.escape(topic), p)] + [1])
        for k in range(2, pages["n:" + topic] + 1):
            url = f"{SITE}{topic}/pag{k}"
            if url not in pages:
                try:
                    pages[url] = proverbs(get(url))
                except Exception as e:                   # a few pages answer 500: left for the next run
                    print(url, e, file=sys.stderr)
                time.sleep(1)
        json.dump(pages, gzip.open(path, "wt", encoding="utf-8"), ensure_ascii=False)
        print(topic, pages["n:" + topic], file=sys.stderr)


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip(" -–—\"«»“”")


def split(q):
    lines = [clean(x) for x in re.split(r"<br\s*/?>", q)]
    lines = [x for x in lines if x]
    if len(lines) == 2:
        return lines
    if len(lines) == 1:
        m = re.match(r"(.+?[.!?,]?)\s*\(([^()]{8,})\)\.?$", lines[0]) or re.match(r"(.+?)\s+[-–—]\s+(.{8,})$", lines[0])
        if m:
            return [m.group(1).strip(), m.group(2).strip()]
    return None


def italian(a, b):
    """b reads as the Italian of a: some Italian function word, and not the same text."""
    wa, wb = re.findall(r"\w+", a.lower()), re.findall(r"\w+", b.lower())
    if not wb or wa == wb:
        return False
    return len(ITA.findall(b)) >= 1 or len(wb) <= 3


def words(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))
    return [w for w in re.findall(r"[a-z]+", s) if len(w) >= 3]


def tidy(a, b):
    """The Italian b of the proverb a without what is not in a, or None when b explains rather than translates.
    Glosses in brackets are dropped when a has none, and so is everything from "cioè" on and, when a is one
    sentence, every sentence of b after the first. b explains when fewer than 15% of the words of a (3 letters
    or more, accents dropped) are like a word of b (difflib ratio 0.6 or more), or fewer than 30% with b more
    than 1.5 times as many words as a."""
    if "(" not in a:
        b = re.sub(r"\s*\([^()]*\)", "", b)
    b = re.split(r"\s*[,;:]?\s*\bcioè\b", b, flags=re.I)[0]
    if not re.search(r"[.!?]\s+\S", a):
        b = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ý])", b)[0]
    b = b.strip(" ,;:-")
    wa, wb = words(a), words(b)
    if not wb:
        return None
    if wa:
        f = sum(max(difflib.SequenceMatcher(None, x, y).ratio() for y in wb) >= 0.6 for x in wa) / len(wa)
        if f < 0.15 or (f < 0.3 and len(b.split()) > 1.5 * len(a.split())):
            return None
    return b


def rows(raw):
    pages = json.load(gzip.open(raw / "pages.json.gz", "rt", encoding="utf-8"))
    for url, qs in sorted(pages.items()):
        if url.startswith("n:"):
            continue
        topic = url[len(SITE):].split("/")[0]
        for pid, q in qs:
            p = split(q)
            if not p or not italian(*p):
                continue
            a, b = p
            if re.search(r"(?i)\b(?:significa|vuol dire|si dice|detto|proverbio)\b", b) or len(b) > 3 * len(a):
                continue
            b = tidy(a, b)
            if b and f"{topic}:{pid}" not in DROP:
                b = b.replace("il; ", "il ")                  # a typo of the site (cilento:54467)
                yield TOPICS[topic], a, "it", b, "", 0, f"{topic}:{pid}"


if __name__ == "__main__":
    d = data_dir() / "comuni" / "pensieriparole-nap-abr-mol-luc"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))
