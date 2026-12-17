"""Poems of Jean-Pierre Lucciardi, Canti Còrsi (Castelnaudary, Société d'Édition Occitane, 1920; Lucciardi died in
1928), Corsican with the French prose translation of the author on the facing page.

    python fetch/lucciardi_canti.py [<data>] [--download]

The Corsican comes from the proofread transcription on wikisource.org (pages "Page:Lucciardi - Canti Corsi,
1920.djvu/<n>", CC BY-SA 4.0), the French from the OCR of the same scan on the Internet Archive (item CantiCorsi,
whose leaf n-1 is the page n of the Wikisource file): every even page holds Corsican stanzas (or prose
paragraphs) and the odd page after it their translation, one French paragraph to a stanza. A page pair gives one
pair per stanza when the French page has as many paragraphs as the Corsican page has stanzas (running heads and
page numbers, footnotes left out, a paragraph opening in lower case joined to the one before), and nothing
otherwise. The French OCR has a few misread letters: clean=0, group = page.
--download fetches the Wikisource pages (through the API, 50 to a request) and the djvu.xml of the scan.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "CantiCorsi"
WS = "Page:Lucciardi - Canti Corsi, 1920.djvu/{}"
NPAGES = 244


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    (raw / f"{IA}_djvu.xml.gz").write_bytes(gzip.compress(get(f"https://archive.org/download/{IA}/{IA}_djvu.xml")))
    pages = {}
    for s in range(1, NPAGES + 1, 50):
        titles = "|".join(WS.format(n) for n in range(s, min(s + 50, NPAGES + 1)))
        q = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                    "titles": titles, "format": "json", "formatversion": "2"})
        for p in json.loads(get("https://wikisource.org/w/api.php?" + q))["query"]["pages"]:
            if "revisions" in p:
                pages[int(p["title"].rsplit("/", 1)[1])] = p["revisions"][0]["slots"]["main"]["content"]
        time.sleep(1)
    (raw / "wikisource_pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode()))


def wikitext_units(t):
    """Stanzas or prose paragraphs of a transcribed page, without headers, titles and templates."""
    t = re.sub(r"(?s)<noinclude>.*?</noinclude>", "", t)
    t = re.sub(r'(?s)<div class="(?:num|mtit|tit)[^"]*">.*?</div>', "", t)
    t = re.sub(r"\{\{dropinitial\|([^|}]*)[^}]*\}\}", r"\1", t)
    t = re.sub(r"\{\{(?:sc|smallcaps|uc|lc|larger|smaller|small|big)\|([^{}]*)\}\}", r"\1", t)
    t = re.sub(r"\{\{(?:rule|nop|gap|dhr|-)[^{}]*\}\}|\{\{[^{}]*\}\}", "", t)
    t = re.sub(r"<ref[^>]*>.*?</ref>|<[^>]+>", "", t)
    t = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"''+", "", t).replace("’", "'")
    units = [" ".join(u.split()) for u in re.split(r"\n\s*\n", t)]
    return [u for u in units if sum(c.isalpha() for c in u) >= 10]


FR_FIX = ((r"\bcceur", "cœur"), (r"\bsceur", "sœur"), (r"\bceuvre", "œuvre"), (r"\bceil\b", "œil"), (r"\brn", "m"))


def ia_paragraphs(xml):
    """Paragraphs of every leaf of the djvu.xml, words cut at the end of a line joined, running heads dropped."""
    leaves = []
    for o in xml.split("<OBJECT")[1:]:
        paras = []
        for p in re.findall(r"(?s)<PARAGRAPH>(.*?)</PARAGRAPH>", o):
            lines = [" ".join(re.findall(r">([^<]*)</WORD>", l)) for l in re.findall(r"(?s)<LINE>(.*?)</LINE>", p)]
            s = ""
            for l in lines:
                s = s[:-1] + l if re.search(r"\w-$", s) else (s + " " + l).strip()
            s = html.unescape(s).replace("’", "'")
            for a, b in FR_FIX:
                s = re.sub(a, b, s)
            s = " ".join(s.split())
            if not re.search(r"[a-zà-ÿ]", s) or re.match(r"\(?\s*[\dil]\s*\)", s):   # running heads, notes
                continue
            if paras and re.match(r"[a-zà-ÿ]", s):               # a paragraph cut by the OCR
                paras[-1] += " " + s
            elif sum(c.isalpha() for c in s) >= 10:
                paras.append(s)
        leaves.append(paras)
    return leaves


def pairs(ws, leaves):
    for n in range(2, NPAGES, 2):
        cos = wikitext_units(ws.get(str(n), ""))
        if not cos or n >= len(leaves):
            continue
        fr = leaves[n]                                        # page n+1 of the Wikisource file
        if "Iwpage|fr" not in ws.get(str(n + 1), "Iwpage|fr") or len(fr) != len(cos):
            continue
        for a, b in zip(cos, fr):
            yield a, b, f"p{n}"


if __name__ == "__main__":
    data = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
        pathlib.Path(__file__).resolve().parents[2] / "data"
    out = data / "corso" / "lucciardi-canti"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    ws = json.loads(gzip.decompress((raw / "wikisource_pages.json.gz").read_bytes()))
    leaves = ia_paragraphs(gzip.decompress((raw / f"{IA}_djvu.xml.gz").read_bytes()).decode("utf-8", "replace"))
    write(out, (("cos", a, "fr", b, "", 0, g) for a, b, g in pairs(ws, leaves)))
