"""Neapolitan folk songs of V. De Meglio, Eco di Napoli. 100 celebri canzoni popolari napolitane (Milano,
Ricordi, c. 1880), vol. 1, with the Italian translation printed after each song, from the pages transcribed
on nap.wikisource.

    python fetch/eco_di_napoli.py <data> [--download]

--download saves the wikitext of the pages of the volume (Page namespace "Paggena:Eco di napoli - ...")
in raw/pages.json.gz. A song begins on the page of its score ({{Tscore|start=<id>}}) and goes on over
the following pages; the stanzas after the first are printed as poems numbered "2.ª", "3.ª" ..., first in
Neapolitan and then, after the heading "TRADUZIONE ITALIANA" or in italics, in Italian. Stanzas with the
same number are paired, line by line when both have as many lines and as a whole otherwise. The first
stanza, which is only under the notes of the score (syllable by syllable, with the Italian on a second
line), is left out, and so are the songs with an Italian original (Santa Lucia) and Cicerenella, whose translation
is free by the translator's own note. clean=0, group = song.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://nap.wikisource.org/w/api.php"
PREFIX = "Eco di napoli - 100 celebri canzoni popolari napolitane"
FREE = {"cicerenella"}   # the translator says he made up stanzas of his own (footnote of the page)


def api(**p):
    p["format"] = "json"
    for attempt in range(5):
        try:
            req = urllib.request.Request(API, data=urllib.parse.urlencode(p).encode(), headers=UA)
            r = json.load(urllib.request.urlopen(req, timeout=60))
            time.sleep(1)
            return r
        except Exception:
            time.sleep(30 * (attempt + 1))
    sys.exit("nap.wikisource: too many errors, run again later")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    r = api(action="query", list="allpages", apnamespace=250, apprefix=PREFIX, aplimit=500)
    titles = [x["title"] for x in r["query"]["allpages"]]
    pages = {}
    for i in range(0, len(titles), 50):
        r = api(action="query", prop="revisions", rvprop="content", rvslots="main", formatversion=2,
                titles="|".join(titles[i:i + 50]))
        for p in r["query"]["pages"]:
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode()))


def lines(body):
    body = re.sub(r"\{\{[^{}|]*\|([^{}]*)\}\}", r"\1", body)
    body = re.sub(r"<[^>]+>|''+|\((?:bis|ter)\)|\becc\.", " ", body)
    out = []
    for ln in body.split("\n"):
        ln = " ".join(ln.strip().lstrip(":").replace("’", "'").split()).strip(" -")
        if ln and re.search(r"[^\W\d]", ln) and not re.fullmatch(r"\d+\s*\.?\s*[ªa°]\.?", ln):
            out.append(ln)
    return out


STANZA = re.compile(r"TRADUZIONE|(\d+)\s*\.?\s*[ªa°]\.?[^<\d]{0,60}?<poem([^>]*)>(.*?)</poem>"
                    r"|<poem([^>]*)>\s*\{\{Centrato\|(\d+)\s*\.?\s*[ªa°]\.?\}\}(.*?)</poem>", re.S | re.I)


def rows(raw):
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    order = sorted(pages, key=lambda t: (t.rsplit("/", 1)[0], int(t.rsplit("/", 1)[1])))
    songs, song, trad = {}, None, False
    for title in order:
        w = pages[title]
        m = re.search(r"\|start\s*=\s*(\S+)", w)
        if m:
            song, trad = m.group(1), False
        if song is None:
            continue
        w = re.sub(r"\{\{Tscore.*?\n\}\}", "", w, flags=re.S)
        w = re.sub(r"<noinclude>.*?</noinclude>", "", w, flags=re.S)
        for m in STANZA.finditer(w):
            if m.group(0).upper().startswith("TRADUZIONE"):
                trad = True
                continue
            num, attrs, body = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(5), m.group(4), m.group(6))
            ctx = w[max(0, m.start() - 300):m.start()]
            italic = "italic" in attrs or "italic" in ctx.split("|-")[0][-300:] or body.strip().startswith(("<i>", "''"))
            songs.setdefault(song, {}).setdefault(num, {})["it" if trad or italic else "nap"] = lines(body)
    for song, st in songs.items():
        if song in FREE:
            continue
        for num, v in sorted(st.items(), key=lambda kv: int(kv[0])):
            a, b = v.get("nap"), v.get("it")
            if not a or not b:
                continue
            if len(a) == len(b):
                for x, y in zip(a, b):
                    yield "nap", x, "it", y, "", 0, song
            else:
                yield "nap", " ".join(a), "it", " ".join(b), "", 0, song


def main():
    d = data_dir() / "napoletano/eco-di-napoli"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))


if __name__ == "__main__":
    main()
