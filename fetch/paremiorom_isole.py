"""Weather proverbs of Sicily and Sardinia in ParemioRom (Paremiologia romànica: refranys meteorològics i
territori, Secció de Filologia Romànica, Universitat de Barcelona), each with the Italian gloss of its sheet
-> comuni/paremiorom-isole.

    python fetch/paremiorom_isole.py <data> [--download]

Read as in paremiorom_puglia_calabria.py: every sheet gives the dialect text, a literal Spanish translation, the
Italian "Gloss", the place ("Territory") and the printed source. The ParemioRom category Sicilian is scn, Sard is
srd. Left out: glosses that explain the proverb or quote the source ("Prov. che dicono i pastori ...", "[...]
chiamato fici-fici ...", two sentences for a one-sentence proverb), sheets whose comment says that the gloss is not
a translation, and Sardinian sheets of Gallura, Sassari, Alghero or Carloforte (no code yet); a leading "Cioè:" is
cut. clean=0; group = place. --download fetches the
lists and the sheets (one request a second) into raw/ as one gzipped JSON line a sheet; it resumes where it
stopped.
"""
import gzip, html, json, os, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://stel.ub.edu"
CATS = {"sicilian": "scn", "sard": "srd"}
D = data_dir() / "comuni" / "paremiorom-isole"
RAW = D / "raw" / "sheets.jsonl.gz"


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")


def text(s):
    s = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", s)
    s = re.sub(r"<br\s*/?>|</(?:p|div|li|td|tr|h\d)>", "\n", s)
    return [" ".join(html.unescape(l).split()) for l in re.sub(r"<[^>]+>", "\n", s).split("\n")]


def field(lines, name):
    """The first non-empty line after the label `name`."""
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
            new = [u for u in dict.fromkeys(re.findall(r'href="(/paremio-rom/en/proverbs/[^"#?]+)"', t))
                   if u not in urls]
            if not new:
                break
            urls += new
            page += 1
        for u in urls:
            if u in done:
                continue
            lines = text(get(BASE + u))
            body = lines[next(i for i, l in enumerate(lines) if l == "Proverb Files"):]
            rec = {"url": u, "cat": cat, "lines": [l for l in body if l]}
            with gzip.open(RAW, "at", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")


OTHER = re.compile(r"\b(?:Gallura|Gallurese|Tempio|Sassari(?!, Sardinia)|Sassarese|Alghero|Algherese|Carloforte|Tabarchino)\b")


EXPLAIN = re.compile(r"\b(?:[Pp]rov\.|proverbio|[Dd]ice così|[Dd]icono|chiamat[oa]|intes[ao] come|si dice)\b|^Che l'")


def lang_of(cat, where):
    return None if OTHER.search(where) else CATS[cat]


CITE = re.compile(r"\s*\(?\b(?:Spezzano|Giovine|Lapucci|Schwam+enthal(?:/Straniero)?)\s*,?\s*\(?\d{4}[^)]*\)\)?\.?\s*$")
BAD = re.compile(r"no da una traducción literal|malinterpretar|no incluye glosa")


def clean(s):
    s = re.sub(r"\s*\[REVISAR[^\]]*\]", "", s)
    s = s.replace("[/]", " / ")
    s = re.sub(r"\[([,;.:])\]", r"\1", s)
    return " ".join(s.split())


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
        if "(" not in dial:                          # explanations the gloss adds in brackets
            gloss = " ".join(re.sub(r"\([^()]*\)", "", gloss).split()).replace(" .", ".").replace(" ,", ",")
        gloss = re.sub(r"\.{2}$", ".", gloss)
        territory = field(lines, "Territory")
        if not gloss or not dial or "añade" in gloss:     # a note in Spanish, not a gloss
            continue
        place = territory.split(",")[0].strip()
        gloss = re.sub(r"^(?:Cioè|Ossia|Vale a dire)\s*:?\s*", "", gloss).rstrip(" [")
        gloss = gloss[:1].upper() + gloss[1:]
        two = lambda x: len(re.findall(r"[.!?] +[A-Z]", x))
        if "[" in dial + gloss or EXPLAIN.search(gloss) or two(gloss) > two(dial):     # a note or a quotation of the source, not a gloss
            continue
        lang = lang_of(r["cat"], territory + " " + comment)
        if lang:
            yield lang, dial, "it", gloss, "", 0, place or {"scn": "Sicily", "srd": "Sardinia"}[lang]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
