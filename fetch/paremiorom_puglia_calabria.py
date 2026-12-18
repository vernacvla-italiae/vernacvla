"""Weather proverbs of Apulia and Calabria in ParemioRom (Paremiologia romànica: refranys
meteorològics i territori, Secció de Filologia Romànica, Universitat de Barcelona), each with the
Italian gloss of its sheet.

    python fetch/paremiorom_puglia_calabria.py <data> [--download]

Every proverb sheet gives the dialect text, a literal Spanish translation, the Italian "Gloss", the
place ("Territory") and the printed source. The varieties taken are the ParemioRom categories
Calabrian (cal), Pugliese and Salentine; a Pugliese proverb of the provinces of Lecce or Brindisi or
of the Salento is sal, one of Altamura alt (none so far), the others apu. The gloss sometimes gives
the sense rather than the words: sheets whose comment says so, glosses cut short ("[...]"), glosses
that explain ("indica", "nel senso", ...) and the paraphrases listed in PARAPHRASE (checked by hand
among the glosses sharing few word stems with the proverb) are left out; the explanations in
brackets, a trailing moral added as a second sentence and the references to the printed source
that the gloss adds are cut. clean=0; group = place. --download fetches the lists and the sheets (one request a second) into
raw/ as one gzipped JSON line a sheet; it resumes where it stopped.
"""
import gzip, html, json, os, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://stel.ub.edu"
CATS = {"calabrian": "cal", "pugliese": "apu", "salentine": "sal"}
D = data_dir() / "comuni" / "paremiorom-puglia-calabria"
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


def lang_of(cat, where):
    if cat != "pugliese":
        return CATS[cat]
    if re.search(r"\bAltamura\b", where):
        return "alt"
    if re.search(r"\b(Lecce|Brindisi|Salento)\b", where):
        return "sal"
    return "apu"


CITE = re.compile(r"\s*\(?\b(?:Spezzano|Giovine|Lapucci|Schwam+enthal(?:/Straniero)?)\s*,?\s*\(?\d{4}[^)]*\)\)?\.?\s*$")
BAD = re.compile(r"no da una traducción literal|malinterpretar|no incluye glosa")
EXPLAINS = re.compile(r"\[\.\.\.\]|\bindica\b|si prevede|è sempre la benvenuta|possono distruggere")
PARAPHRASE = (   # start of the proverbs whose gloss tells the sense, not the words (checked by hand)
    "'A neglia vascia", "Ce ccamàine a vàele", "Ce merz vol", "L'ecqu a stzzchedd", "Quannu lampa / scampa",
    "Trupji dua o trjia", "La Ngannelóre o che néveche o ce chióve, mèzza vernéte è assute fóre: ou",
    "Aprile acqua senza fine", "Quanne i'èsse u sàole", "Abbrile chiove chiove, Maggie",
    "Cambéne a llunghe", "Natàle da nande", "Marzu, marzicchiu", "Agustu porta littari",
    "Quanne nderlambàesce")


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
        gloss = re.sub(r",?\s*\[sic\]", "", gloss)
        gloss = re.sub(r":\s*nel senso\b.*$", ".", gloss)                    # "...: nel senso che ..."
        gloss = re.sub(r"\.\s*\([^()]*\)\.?$", ".", gloss)                # a final remark in brackets
        if not re.search(r"[./;:]", dial):           # a one-line proverb: drop a moral added after it
            first = re.split(r"(?<!\bS)\.\s+(?=[A-Z])", gloss)
            gloss = first[0] + "." if len(first) > 1 else gloss
        if dial[:1] in "[]" or EXPLAINS.search(gloss) or dial.startswith(PARAPHRASE):
            continue
        territory = field(lines, "Territory")
        if not gloss or not dial or "añade" in gloss:     # a note in Spanish, not a gloss
            continue
        place = territory.split(",")[0].strip()
        if place in ("Italy.", "Apulia [Puglia]", ""):
            place = {"cal": "Calabria", "apu": "Puglia", "sal": "Salento"}[CATS[r["cat"]]]
        yield lang_of(r["cat"], territory + " " + comment), dial, "it", gloss, "", 0, place


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
