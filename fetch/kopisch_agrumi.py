"""The Neapolitan poems of A. Kopisch, Agrumi. Volksthümliche Poesieen aus allen Mundarten Italiens und seiner
Inseln (Berlin, Crantz, 1838), aligned with Kopisch's German version printed on the facing page.

    python fetch/kopisch_agrumi.py <data> [--download]

The book prints the dialect poem on the even page and its German rendering, line for line and with the same
stanzas, on the odd page that follows. The dialect pages are transcribed on nap.wikisource (the Neapolitan) and
it.wikisource (the other dialects), the German ones on de.wikisource; only the pages whose two sides are both
transcribed are used, which today means a few Neapolitan songs (Canzonetta da cantina, Serenata da Pulcinella,
Lo guarracino). A pair is two consecutive lines of a stanza (the German rhymes move words inside the couplet),
and a stanza is used only when both sides have the same number of lines. German pivot (de); public domain
(Kopisch died in 1853), transcriptions CC BY-SA 4.0. clean=0, group = page of the dialect.
--download fetches the wikitext of the pages into raw/pages.json.gz.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
FILE = "Agrumi - August Kopisch - 1838.pdf"
SITES = (("nap.wikisource.org", 250, "nap"), ("de.wikisource.org", 102, "de"))


def download(raw):
    pages = {}
    for site, ns, key in SITES:
        cont = {}
        while True:
            q = dict(action="query", generator="allpages", gapnamespace=ns, gapprefix=FILE + "/", gaplimit=50,
                     prop="revisions", rvprop="content", rvslots="main", format="json", formatversion=2, **cont)
            req = urllib.request.Request(f"https://{site}/w/api.php?" + urllib.parse.urlencode(q), headers=UA)
            d = json.load(urllib.request.urlopen(req, timeout=60))
            for p in d.get("query", {}).get("pages", []):
                n = int(p["title"].rsplit("/", 1)[1])
                pages[f"{key}/{n}"] = p["revisions"][0]["slots"]["main"]["content"]
            time.sleep(1)
            if "continue" not in d:
                break
            cont = d["continue"]
    raw.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(raw, "wt", encoding="utf-8") as f:
        json.dump(pages, f, ensure_ascii=False)


def stanzas(text):
    """The stanzas (lists of lines) inside the <poem> of a page."""
    body = re.sub(r"(?s)<noinclude>.*?</noinclude>", "", text)
    out = []
    for poem in re.findall(r"(?s)<poem[^>]*>(.*?)</poem>", body):
        poem = re.sub(r"<big>'*([^<']*)'*</big>", r"\1", poem)
        poem = re.sub(r"'''?|<[^>]+>|\{\{[^{}]*\}\}", "", poem)
        for st in re.split(r"\n\s*\n", poem.strip()):
            lines = [l.lstrip(":").strip() for l in st.split("\n") if l.strip(" :")]
            if lines:
                out.append(lines)
    return out


def couplets(lines):
    return [" ".join(lines[i:i + 2]) for i in range(0, len(lines), 2)]


if __name__ == "__main__":
    data = data_dir()
    out = data / "napoletano" / "kopisch-agrumi"
    raw = out / "raw" / "pages.json.gz"
    if "--download" in sys.argv:
        download(raw)
    pages = json.load(gzip.open(raw, "rt", encoding="utf-8"))
    rows = []
    for key in sorted(pages, key=lambda k: (k.split("/")[0], int(k.split("/")[1]))):
        site, n = key.split("/")
        de = pages.get(f"de/{int(n) + 1}")
        if site != "nap" or int(n) % 2 or not de:
            continue
        a, b = stanzas(pages[key]), stanzas(de)
        if len(a) != len(b):
            continue
        for sa, sb in zip(a, b):
            if len(sa) != len(sb):
                continue
            for x, y in zip(couplets(sa), couplets(sb)):
                rows.append(("nap", x, "de", y, "", 0, f"p{n}"))
    write(out, rows)
