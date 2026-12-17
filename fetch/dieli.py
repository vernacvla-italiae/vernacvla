"""The Sicilian vocabulary and the sample of Sicilian proverbs of Arthur V. Dieli (www.dieli.net), the
word list on which the Napizia dictionary was built.

    python fetch/dieli.py <data> [--download]

The vocabulary (SicVoAtoC ... SicVoStoZ, Sicilian first) is a table with one row a sense: Sicilian,
{part of speech}, Italian, {pos}, English, {pos}; the Italian cell is sometimes empty. Each row gives a
Sicilian-Italian pair (when the Italian is there) and a Sicilian-English pair; most are single words or
short phrases ("abbasciu di" / "giù da" / "off"). The proverb page (proverbs75.html, a sample of
Dieli's Proverbi siciliani with Gaetano Cipolla and Carlo Puleo) marks the Sicilian lines with
class "sic" and the English with class "eng" ("Lit." lines, literal versions, are kept as well).
clean=0; group = lessico-<page> or proverbi. Research use only.
"""
import gzip, html, os, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "http://www.dieli.net/SicilyPage/"
PAGES = {"SicVoAtoC": "SicilianLanguage/SicVoAtoC.html", "SicVoDtoL": "SicilianLanguage/SicVoDtoL.html",
         "SicVoMtoR": "SicilianLanguage/SicVoMtoR.html", "SicVoStoZ": "SicilianLanguage/SicVoStoZ.html",
         "proverbs75": "Proverbs/proverbs75.html"}


def download(raw):
    os.makedirs(raw, exist_ok=True)
    for name, path in PAGES.items():
        f = os.path.join(raw, name + ".html.gz")
        if os.path.exists(f):
            continue
        body = urllib.request.urlopen(urllib.request.Request(BASE + path, headers=UA), timeout=300).read()
        with gzip.open(f, "wb") as g:
            g.write(body)
        time.sleep(1.2)


def page(raw, name):
    return gzip.open(os.path.join(raw, name + ".html.gz")).read().decode("latin-1")


def text(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ")
    return " ".join(s.split())


def vocabulary(t):
    for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t):
        c = [text(x) for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", row)]
        if len(c) != 6 or not c[0] or c[1][:1] != "{":
            continue
        sc, it, en = c[0], c[2], c[4]
        if it:
            yield sc, "it", it
        if en:
            yield sc, "en", en


def proverbs(t):
    for block in re.split(r"(?i)<font class=\"bl\">", t):
        sic = [text(x) for x in re.findall(r"(?is)<font class=\"sic\">(.*?)</font>", block)]
        eng = re.findall(r"(?is)<font class=\"eng\">(.*?)</font>", block)
        if not sic or not eng:
            continue
        s = " ".join(sic)
        versions, cur = [], []
        for e in eng:  # an "Eng." version may run over several lines; "Lit." starts another one
            label = re.search(r"<b>\s*(Eng|Lit)\s*\.?\s*</b>", e)
            e = text(re.sub(r"<b>.*?</b>", " ", e))
            if label and cur:
                versions.append(" ".join(cur))
                cur = []
            cur.append(e)
        versions.append(" ".join(cur))
        for v in versions:
            for part in re.split(r"\s*\bLit\.\s*", v):
                part = part.strip(" .:")
                if part:
                    yield s, "en", part + ("." if v.rstrip().endswith(".") and not part.endswith(("!", "?")) else "")


def rows(raw):
    for name in PAGES:
        t = page(raw, name)
        gen, group = (proverbs(t), "proverbi") if name == "proverbs75" else (vocabulary(t), "lessico-" + name)
        for sc, pivot, ref in gen:
            yield "scn", sc, pivot, ref, "", 0, group


if __name__ == "__main__":
    data = data_dir()
    out = data / "siciliano" / "dieli"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    n = write(out, rows(raw))
    print(sum(n.values()), "pairs ->", out / "pairs.tsv")
