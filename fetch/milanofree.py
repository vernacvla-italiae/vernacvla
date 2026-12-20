"""Milanese and Lombard proverbs and sayings with their Italian translation, from the "tradizioni"
pages of MilanoFree.it (Redazione MilanoFree.it and Oliviero Spada).

    python fetch/milanofree.py <data> [--download]

--download saves the pages below (one request per 1.1 s) to raw/<page>.html.gz. Each page has its
own markup, read by the pattern given for it: a term and its definition (<dt>/<dd>), the proverb in
bold followed by "Traduzione:" or by a line break, the proverb followed by a dash and the Italian in
italics, or a table row (proverb, translation, note). Notes in parentheses are dropped and the
Italian is cut at the first ". " or at a colon the proverb does not have (what follows is an
explanation), a definition ("Insulto volgare") is left out, and a pair is kept only if the two sides share some word stems
or are both short, so that explanations given instead of a translation are left out. The page of
Lombard proverbs names the dialect of each in parentheses: Milanese, Brianzolo, Comasco, Lodigiano,
Pavese and Valtellinese are coded lmo, Bergamasque, Brescian, Camuno, Cremasco and Cremonese
lmo_east, Mantuan and unnamed ones are left out; the other pages are Milanese (lmo). The pages of
the months and of the farmers' weather proverbs explain rather than translate, the slang page is
prose, and the page "Proverbi in dialetto milanese" prints proverb and translation with no mark
between them: they are not read. clean=0, group = page.
"""
import gzip, html, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from chambradoc import overlap, stems

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.milanofree.it/milano/tradizioni/"
PAGES = {   # page -> pattern of (proverb, Italian)
    "detti-milanesi-espressioni-proverbi-e-modi-di-dire-di-milano": r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>",
    "detti-e-proverbi-lombardi-32-modi-di-dire-e-il-loro-significato":
        r"<p>\s*<strong>(.*?)</strong>\s*Traduzione:\s*(.*?)</p>",
    "proverbi-milanesi-sugli-uomini": r"<li>\s*<strong>(.*?)</strong>\s*<br\s*/?>(.*?)</li>",
    "proverbi-milanesi-sulle-donne-traduzione-significato-e-contesto": r"<li>([^<]*?)\s+—\s*<em>(.*?)</em>",
    "parolacce-in-dialetto-milanese-significato-traduzione-e-quando-non-usarle":
        r"<td>\s*<strong>(.*?)</strong>\s*</td>\s*<td>(.*?)</td>",
}
OUT = data_dir() / "lombardo" / "milanofree"
WEST = ("milanese", "brianzolo", "comasco", "lodigiano", "pavese", "valtellinese")
EAST = ("bergamasco", "bresciano", "camuno", "cremasco", "cremonese")


def download():
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    for p in PAGES:
        time.sleep(1.1)
        page = urllib.request.urlopen(urllib.request.Request(BASE + p + ".html", headers=UA), timeout=60).read()
        (OUT / "raw" / f"{p}.html.gz").write_bytes(gzip.compress(page))


def text(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ").split()).strip()


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    rows = []
    for page, pattern in PAGES.items():
        h = gzip.decompress((OUT / "raw" / f"{page}.html.gz").read_bytes()).decode("utf-8")
        for a, b in re.findall(pattern, h, re.S):
            dia, it = text(a), text(b)
            lang = "lmo"
            if page.startswith("detti-e-proverbi-lombardi"):
                m = re.search(r"\((?:proverbio|detto|modo di dire)(?: del)? (\w+)[^)]*\)\.?$", it)
                if not m or not m.group(1).startswith(WEST + EAST):
                    continue                              # Mantuan, or no dialect named
                lang = "lmo" if m.group(1).startswith(WEST) else "lmo_east"
            dia = re.sub(r"\s*\([^)]*\)", "", dia).strip(" .;,")
            it = re.sub(r"\s*\([^)]*\)", "", it)          # notes in parentheses
            it = re.split(r"\.\s|\s—\s", it)[0]
            it = ":".join(it.split(":")[:dia.count(":") + 1]).strip(" .;,")   # the explanation after a colon
            it = it[:1].upper() + it[1:]
            if re.match(r"(Insulto|Espressione|Detto|Modo|Si dice|Usato|Riferito)\b", it):
                continue
            if not dia or not it or len(dia.split()) < 2 or re.search(r"[“”\"]", it):
                continue                                  # a single word, or a quoted explanation
            if not 0.5 <= len(it) / len(dia) <= 2:
                continue
            short = len(stems(dia)) < 4 and len(stems(it)) < 4
            if overlap(dia, it) < 0.2 and not short:
                continue                                  # a paraphrase or an explanation
            rows.append((lang, dia, "it", it, "", 0, page))
    write(OUT, rows)
