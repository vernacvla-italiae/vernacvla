"""Proverbs of Campania, Basilicata, Molise and Abruzzo in the articles of the magazine Donnaglamour.it
("Proverbi molisani in dialetto con traduzione in italiano" and the others), each list item written as
"dialect. (Italian)".

    python fetch/donnaglamour.py <data> [--download]

Only list items of the article body ending in a parenthesis are taken; the translation is what is inside it,
cut before a trailing explanation (", per dire / indicare / significare ...", ", cioè ...", ", un altro modo per
dire ..."). The Basilicata translations often give only the sense, so a luc item is kept only if a fifth of the
3-letter word stems of the shorter side recur on the other; the items checked by hand that still give only the
sense are dropped (DROP), and the one truncated translation is completed (FIX); clean=0; group = article.
--download fetches the pages (one request a second) into raw/ (gzipped).
"""
import gzip, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = {"proverbi-napoletani-campani": "nap", "scioglilingua-napoletani": "nap", "proverbi-basilicata": "luc",
         "proverbi-molisani": "mol", "proverbi-abruzzesi": "abr"}

# checked by hand: the translation gives only the sense of the proverb
DROP = ("Quann lu ciucc non vol viv", "Com nash s mèt", "Megghj ric d’sangue", "Scarta frusce", "Fa male e penza",
        "Marzu marzegghja", "La fatia de la fèmmena", "A’ fatte ‘nu strusce", "Le sparagne a ‘mmojeme")
# checked by hand: the article truncates the translation of this tongue twister
FIX = {"Su un muro, raccogliendo cocomeri; andando, venendo, cocomeri raccogliendo":
       "Su un muro, raccogliendo cocomeri; andando, venendo, cocomeri raccogliendo, il padrone venendo e io fuggendo"}
CYR = str.maketrans("аеорсхп", "aeopcxn")  # Cyrillic look-alikes in the pages


def pairs(page):
    body = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", page)
    for li in re.findall(r"(?s)<li[^>]*>(.*?)</li>", body):
        s = " ".join(html.unescape(re.sub(r"<[^>]+>", "", li)).split()).translate(CYR)
        m = re.match(r"^(.+?)\s*\(([^()]+)\)\.?$", s)
        if m and len(m.group(1)) > 3:
            it = re.split(r",\s*(?:per (?:dire|indicare|significare)|cioè|un altro modo per dire)\b", m.group(2))[0]
            yield m.group(1).strip(" .:"), it.strip(" .")


def shared(a, b):
    """Share of the 3-letter word stems of the shorter side found on the other side."""
    pa, pb = ({w[:3] for w in re.findall(r"\w+", t.lower()) if len(w) >= 3} for t in (a, b))
    return len(pa & pb) / max(1, min(len(pa), len(pb)))


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "donnaglamour"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for p in PAGES:
            if not (raw / f"{p}.html.gz").exists():
                url = f"https://www.donnaglamour.it/{p}/lifestyle/"
                (raw / f"{p}.html.gz").write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()))
                time.sleep(1)
    rows = []
    for p, lang in PAGES.items():
        for d, it in pairs(gzip.decompress((raw / f"{p}.html.gz").read_bytes()).decode("utf-8")):
            if lang == "luc" and shared(d, it) < 0.2:  # the sense only, not a translation
                continue
            if d.startswith(DROP):
                continue
            it = FIX.get(it, it).replace("malettie", "malattie")
            rows.append((lang, d, "it", it, "", 0, p))
    write(out, rows)
