"""Trèffan di Zimbarzung I (Bidese and Nicolussi Golo, Kulturinstitut Lusérn), the online exercise book of
Cimbrian of Lusérn for Italian speakers (treffan.istitutocimbro.it); owner Kulturinstitut Lusérn, no license
stated, research use only.

    python fetch/treffan.py <data> [--download]

In the exercises every Cimbrian item of a table cell carries its solution in a hidden span; where the
exercise asks to learn or translate (the span is Italian) the cell and the span are a pair. Fill-in-the-gap
solutions (Cimbrian words) are told apart by counts of Italian and Cimbrian function words.
"""
import gzip, html, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "cimbro", "treffan")
R = os.path.join(D, "raw")
SITE = "https://treffan.istitutocimbro.it"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

IT = set("il lo la le gli i un una uno di del della dei delle che è e per non con sono nel nella alla al si ha "
         "io tu lui lei noi voi loro mio mia tuo tua suo sua come sta stai ho hai sei siamo siete".split())
CIM = set("dar di un iz boda hatt soin pitt ’z ke nèt azpe baz håm khint zo asó i du er biar iar se pin pist "
          "sait moi doi soi geat gian hån hast".split())


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")


def download():
    os.makedirs(R, exist_ok=True)
    todo, seen = ["/lezione-%d.page" % n for n in range(1, 14)], set()
    while todo:
        p = todo.pop(0)
        if p in seen:
            continue
        seen.add(p)
        s = get(SITE + p)
        m = re.search(r'<div id="content".*', s, re.S)
        name = p.strip("/").replace("/", "_")[:-5]
        gzip.open(os.path.join(R, name + ".html.gz"), "wt", encoding="utf-8").write("<!-- %s -->\n" % (SITE + p) + (m[0] if m else s))
        todo += [u for u in re.findall(r'href="(/lezione-\d+/[^"]+\.page)"', s) if u not in seen]
    print(len(seen), "pages")


def clean(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def score(t, words):
    return sum(w in words for w in re.findall(r"[’']?\w+", t.lower()))


def vowels(t):
    """Share of words ending in a vowel: high in Italian, low in Cimbrian."""
    w = re.findall(r"\w+", t.lower())
    return sum(x[-1] in "aeiouàèéìòù" for x in w) / len(w) if w else 0


def rows():
    for fn in sorted(os.listdir(R)):
        s = gzip.open(os.path.join(R, fn), "rt", encoding="utf-8").read()
        for td in re.findall(r"<td\b[^>]*>(.*?)</td>", s, re.S):
            spans = re.findall(r'<span id="qt_[^"]*" style="display: none;">(.*?)</span>', td, re.S)
            if len(spans) != 1:
                continue
            a = clean(re.sub(r"<input[^>]*>|<span id=\"qt_.*?</span>", " ", td, flags=re.S))
            b = clean(spans[0])
            if re.search(r"[åäöü]|kh|tz|sch|’z", b) or re.search(r"→ *[?!.]|\s[.,!?]|/", a) or len(a) < 2 \
                    or (len(b.split()) == 1 and a.endswith(".")):
                continue  # Cimbrian solution, a gap (" ."), or a rewrite exercise (sentence → question)
            a, b = re.sub(r"\s*[→-]\s*$", "", a), b.split("|")[0]
            si, sc = score(b, IT), score(b, CIM)
            if si > sc or (si == sc and vowels(b) >= 0.6 and vowels(b) > vowels(a)):
                yield ["cim", a, "it", b, "", 0, fn.split("_")[0].split(".")[0]]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
