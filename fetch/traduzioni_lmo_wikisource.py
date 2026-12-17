"""Lombard verse translations of Dante and Tasso on the multilingual wikisource.org (category Lumbaart), aligned with
the Italian of it.wikisource: Inferno I in Milanese by Giacomo Rotondi (1861) and Inferno XXXIII 1-75 in Milanese by
Alfonso Porro-Schiaffinati, both by tercet; Ugolino (Inferno XXXIII 1-78) in the Ticinese of Cavergno by Emilio
Zanini, by tercet; the argument and the first 11 octaves of Gerusalemme liberata I in rustic Bergamasque by Carlo
Assonega (1660s), by octave (he leaves out Tasso's stanzas I 4-5, so his stanza n >= 4 is Tasso's n + 2). A text is
used only if its line count matches the Italian passage. Run with --download first."""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
# name: (lang, wikisource.org page, Italian page on it.wikisource, first Italian line, unit)
TEXTS = {
    "rotondi-inf1": ("lmo", "Inferno, cant I", "Divina Commedia/Inferno/Canto I", 1, 3),
    "porro-inf33": ("lmo", "Framment del cant XXXIII dell'Inferno del Dant", "Divina Commedia/Inferno/Canto XXXIII", 1, 3),
    "zanini-inf33": ("lmo", "Lu cont Ugulign in dialett da Cavergn", "Divina Commedia/Inferno/Canto XXXIII", 1, 3),
    "assonega-ger1": ("lmo_east", "Goffredo, cant 1", None, 0, 8),
}


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def wikitext(host, page):
    q = dict(action="parse", page=page, prop="wikitext", format="json", formatversion=2)
    return json.loads(get(f"https://{host}/w/api.php?" + urllib.parse.urlencode(q)))["parse"]["wikitext"]


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    pages = {}
    for name, (_, page, it, _, _) in TEXTS.items():
        pages[name] = wikitext("wikisource.org", page)
        if it and it not in pages:
            pages[it] = wikitext("it.wikisource.org", it)
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def verse_lines(w):
    """The non-empty lines of the <poem> blocks, without line numbers, templates, refs and markup."""
    w = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", w, flags=re.S)
    w = re.sub(r"(?i)\{\{r\|\d+\}\}|\{\{§\|[^|}]*\}\}", "", w)
    w = re.sub(r"\{\{(?:§|AutoreCitato)\|[^|}]*\|", "", w).replace("}}", "")
    poems = re.findall(r"<poem>(.*?)</poem>", w, flags=re.S)
    out = []
    for l in "\n".join(poems).split("\n"):
        l = html.unescape(re.sub(r"<[^>]+>|'{2,}", "", l)).strip()
        l = re.sub(r"^\d+\s+", "", l)
        if re.search(r"[^\W\d]", l) and not re.fullmatch(r"(?i)cant\w* \w+\.?", l):
            out.append(l)
    return out


def main():
    d = DATA / "lombardo/traduzioni-wikisource"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
        return
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    rows = []
    for name, (lang, _, it, first, unit) in TEXTS.items():
        dia = verse_lines(pages[name])
        if it:
            ita = verse_lines(pages[it])[first - 1:first - 1 + len(dia)]
            print(name, len(dia), "lines, Italian", len(ita), file=sys.stderr)
            if len(ita) != len(dia):
                print(name, "line counts differ: skipped", file=sys.stderr)
                continue
            pairs = [(dia[i:i + unit], " ".join(ita[i:i + unit]), f"{name}-{i + first}") for i in range(0, len(dia), unit)]
        else:  # Tasso: the argument (0) and the stanzas, as read by the converter of the Genoese Gerusalemme
            from gerusalemme_zeneize import stanzas
            st = stanzas(DATA / "ligure/gerusalemme-zeneize/raw/it01.html.gz")
            print(name, len(dia), "lines", file=sys.stderr)
            # Assonega skips Tasso's two stanzas to Alfonso (I 4-5): his stanza n >= 4 is Tasso's n + 2
            pairs = [(dia[i:i + unit], st.get(i // unit + (2 if i // unit >= 4 else 0)), f"{name}-{i // unit}")
                     for i in range(0, len(dia), unit)]
        for a, b, g in pairs:
            if b and len(a) == unit:
                rows.append((lang, " ".join(a), "it", b, "", 0, g))
    write(d, rows)


main()
