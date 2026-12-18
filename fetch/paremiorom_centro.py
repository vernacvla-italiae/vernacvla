"""Weather proverbs of Emilia, Romagna, the Marche, Lazio, Rome, Tuscany and Corsica in ParemioRom (Paremiologia
romànica: refranys meteorològics i territori, Secció de Filologia Romànica, Universitat de Barcelona), each with the
Italian gloss of its sheet -> comuni/paremiorom-centro.

    python fetch/paremiorom_centro.py <data> [--download]

Read as in paremiorom_puglia_calabria.py: every sheet gives the dialect text, a literal Spanish translation, the
Italian "Gloss", the place ("Territory") and the printed source. Emilian and Romagnol are eml, Marchigiano,
Laziale, Romanesco and Tuscan cit, Corsican cos. Sheets whose comment says that the gloss is not a translation are
left out, and so are the explanations in brackets and the references to the source added to the gloss.
clean=0; group = place. --download fetches the lists and the sheets (one request a second) into raw/ as one
gzipped JSON line a sheet; it resumes where it stopped.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://stel.ub.edu"
CATS = {"variety-spoken-italian-region-emilia": "eml", "variety-romagna": "eml", "marchigiano-marsian": "cit",
        "laziale-variety-spoken-italian-region-lazio": "cit", "romanesco": "cit", "tuscanian": "cit",
        "corsican": "cos"}
NAMES = {"variety-spoken-italian-region-emilia": "Emilia", "variety-romagna": "Romagna",
         "marchigiano-marsian": "Marche", "laziale-variety-spoken-italian-region-lazio": "Lazio",
         "romanesco": "Roma", "tuscanian": "Toscana", "corsican": "Corsica"}
D = data_dir() / "comuni" / "paremiorom-centro"
RAW = D / "raw" / "sheets.jsonl.gz"
BAD = re.compile(r"no da una traducción literal|malinterpretar|no incluye glosa|no es una traducción")


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")


def text(s):
    s = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", s)
    s = re.sub(r"<br\s*/?>|</(?:p|div|li|td|tr|h\d)>", "\n", s)
    return [" ".join(html.unescape(l).split()) for l in re.sub(r"<[^>]+>", "\n", s).split("\n")]


def field(lines, name):
    for i, l in enumerate(lines):
        if l == name:
            return next((m for m in lines[i + 1:] if m), "")
    return ""


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if RAW.exists():
        done = {json.loads(l)["url"] for l in gzip.open(RAW, "rt", encoding="utf-8")}
    for cat in CATS:
        urls, page = [], 0
        while True:
            t = get(f"{BASE}/paremio-rom/en/languages/subcategories/{cat}?page={page}")
            new = [u for u in dict.fromkeys(re.findall(r'href="(/paremio-rom/en/proverbs/[^"#?]+)"', t)) if u not in urls]
            if not new:
                break
            urls += new
            page += 1
        print(cat, len(urls), file=sys.stderr)
        for u in urls:
            if u in done:
                continue
            lines = text(get(BASE + u))
            body = lines[next(i for i, l in enumerate(lines) if l == "Proverb Files"):]
            with gzip.open(RAW, "at", encoding="utf-8") as f:
                f.write(json.dumps({"url": u, "cat": cat, "lines": [l for l in body if l]}, ensure_ascii=False) + "\n")
            done.add(u)


def clean(s):
    s = re.sub(r"\s*\[REVISAR[^\]]*\]", "", s)
    s = s.replace("[/]", " / ")
    s = re.sub(r"\[([,;.:])\]", r"\1", s)
    return " ".join(s.split())


CITE = re.compile(r"\s*\(?\b[A-Z][a-zà]+(?:/[A-Z][a-z]+)?\s*,?\s*\(?\d{4}[^)]*\)\)?\.?\s*$")


def rows():
    for l in gzip.open(RAW, "rt", encoding="utf-8"):
        r = json.loads(l)
        lines = r["lines"]
        try:
            dial = clean(lines[lines.index("Language or variety") - 1])
        except ValueError:
            continue
        comment = field(lines, "Comments") if "Comments" in lines else ""
        if BAD.search(comment):
            continue
        gloss = clean(CITE.sub("", field(lines, "Gloss")))
        if "(" not in dial:
            gloss = " ".join(re.sub(r"\([^()]*\)", "", gloss).split()).replace(" .", ".").replace(" ,", ",")
        gloss = re.sub(r"\.{2}$", ".", gloss)
        if not gloss or not dial or "añade" in gloss or field(lines, "Gloss") == "Categorization":
            continue
        place = field(lines, "Territory").split(",")[0].strip(" .")
        if place in ("Italy", "France", ""):
            place = NAMES[r["cat"]]
        yield CATS[r["cat"]], dial, "it", gloss, "", 0, place


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
