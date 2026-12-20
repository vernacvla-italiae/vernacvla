"""Léngua Mêdra (lenguamedra.it), the site of the Reggio Emilia association for the Reggiano dialect: its idioms,
its word lists and the online Vocabolario dialettale della Valle del Tassobio of Savino Rabotti.
-> emiliano/lenguamedra.

    python fetch/lenguamedra.py [<data>] [--download]

--download reads the pages of the site through the WordPress REST API (wp-json/wp/v2/pages, 100 a request, one
request a second) and keeps the HTML of the pages used below gzipped in raw/. Three kinds of pairs:
  - "Tîn bôta!": idioms by theme (paroli-arsani/tin-bota/...), in two-column tables Dialetto | Italiano
    ("A gh ò la tirlindèina indal gâmb." / "Ho la tremarella nelle gambe."); an explanation after the first sentence
    of the Italian and the parentheses on both sides (variants, glosses) are dropped. group = tinbota-<theme>.
  - the Vocabolario of Rabotti (paroli-arsani/vocabolario-<letter>), where a phrase of an entry is in italics
    followed by "=" and its Italian ("<em>Rušgâr la cadêna</em> = mordere il freno"); the Latin and Greek of the
    etymologies are in bold italics and are not taken. The headword and its first sense ("Cadnàs Sm Catenaccio.")
    also give a pair when the sense is a word or a short phrase. group = rabotti-<letter>.
  - "Al bavôl dal paròli arşâni" and "Al scrègn in dal bavôl", lists of words and short expressions of the city
    dialect with their Italian and an audio file ("acsé" / "proprio così"); the Italian is cut at the first
    semicolon. group = bavol.
Pairs whose two sides are the same, Italian sides longer than 12 words for a headword, and grammatical labels are
left out; clean=0.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://lenguamedra.it/wp-json/wp/v2/pages?per_page=100&_fields=link,content&page={}"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "lenguamedra"
RAW = D / "raw"
USED = re.compile(r"/(paroli-arsani/tin-bota/[^/]+|paroli-arsani/vocabolario-[a-z]|al-bavol-dal-paroli-arsani[^/]*"
                  r"|al-scregn-in-dal-bavol)/$")


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    n = 1
    while True:
        try:
            pages = json.load(urllib.request.urlopen(urllib.request.Request(API.format(n), headers=UA), timeout=60))
        except urllib.error.HTTPError:
            break
        if not pages:
            break
        for p in pages:
            m = USED.search(p["link"])
            if m:
                (RAW / (m.group(1).replace("/", "__") + ".html.gz")).write_bytes(
                    gzip.compress(p["content"]["rendered"].encode("utf-8")))
        n += 1
        time.sleep(1)


def text(s):
    s = re.sub(r"</?(?:strong|em|b|i|u|span|a)\b[^>]*>", "", s)   # inline tags can split a word
    s = re.sub(r"<[^>]+>", " ", s)
    return " ".join(html.unescape(s).replace("ʼ", "’").split()).strip()


def nopar(s):
    return " ".join(re.sub(r"\([^()]*\)|\[[^\[\]]*\]", " ", s).split()).strip(" ,;:")


def first_sentence(s):
    m = re.match(r"(.+?[.!?…])\s+[A-ZÀ-Ý]", s)
    return m.group(1) if m else s


def tinbota(name, h):
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        c = [text(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(c) != 2 or c[0].lower() == "dialetto":
            continue
        if first_sentence(c[0]) != c[0]:     # two sentences in the dialect: the Italian is kept whole
            dial, ita = nopar(c[0]), nopar(c[1])
        else:
            dial, ita = nopar(c[0]), nopar(re.split(r";|:\s", first_sentence(c[1]))[0])
        if dial and ita:
            yield dial, ita, "tinbota-" + name.split("__")[-1]


HEAD = re.compile(r"\s*([^\d§()=]+?)\s+(?:\d\s+)?(?:S[mf]|Agg|Avv|V|Pp|Locuz|Inter|Prep|Pron|Cong|Art|Escl)\b"
                  r"[^A-ZÀ-Ý(]*(.*)")
LABELS = {"agg", "sm", "sf", "avv", "v", "pp", "locuz", "inter", "prep", "pron", "cong", "art", "escl"}
NOTWORD = re.compile(r"(?i)\b(?:vedi|anche|dal|dalla|latino|greco|deriva|variante|sinonim|raro|plur)\b|=")


def vocabolario(name, h):
    group = "rabotti-" + name[-1]
    for par in re.findall(r"<p[^>]*>(.*?)</p>", h, re.S):
        par = re.sub(r"</?(?:u|span)[^>]*>", "", par)
        # etymologies (bold italics) are not dialect: blank them before looking for "<em>phrase</em> = Italian"
        par = re.sub(r"<strong>\s*<em>(.*?)</em>\s*</strong>|<em>\s*<strong>(.*?)</strong>\s*</em>", " § ", par)
        if re.match(r"\s*<strong>", par):   # headword (up to its grammatical label) and first sense
            m = HEAD.match(text(par))
            if m:
                hw, rest = re.sub(r"\s*\braro\b", "", m.group(1).split(",")[0]).strip(), m.group(2)
                rest = re.sub(r"^\s*1[).]\s*", "", rest)
                sense = re.split(r"[.;]|\s2[).]\s", rest)[0]
                sense = nopar(sense.split(",")[0])
                if (len(hw.split()) <= 2 and sense and len(sense.split()) <= 4 and not NOTWORD.search(sense)
                        and sense.lower() not in LABELS
                        and "§" not in sense and re.match(r"[A-Za-zÀ-ÿ]", sense)):
                    yield hw[0].lower() + hw[1:], sense[0].lower() + sense[1:], group
        for em, it in re.findall(r"<em>((?:(?!</?em>).)*)</em>\s*(?:</?[a-z]+[^>]*>\s*)*=\s*([^<§]*)", par, re.S):
            dial = re.split(r"[.;:]\s", text(em))[-1]
            dial = nopar(dial).strip(" .,;:")
            ita = re.split(r"\.\s|;", text(it))[0]
            ita = nopar(ita).strip(" .,;:")
            if dial and ita and not re.search(r"(?i)\b(latino|greco|dal|deriva)\b", ita):
                yield dial, ita, group


def bavol(name, h):
    for sec in h.split("<section")[1:]:
        cols = [text(x) for x in re.split(r'<div class="elementor-column ', sec)[1:]]
        cols = [re.sub(r"^[^>]*>\s*", "", c).strip() for c in cols]
        if len(cols) < 2 or cols[0].startswith("Termine") or "http" in cols[0]:
            continue
        dial, ita = nopar(cols[0]), nopar(cols[1].split(";")[0])
        m = re.fullmatch(r"([^,]+),\s*(\S{1,3}|\S+ \S{1,3})", dial)   # "bêda, fêr la" is "fêr la bêda"
        if m:
            dial = m.group(2) + " " + m.group(1)
        if dial.lower() in ita.lower() or "http" in ita or len(ita.split()) > 12:
            continue
        yield dial, ita, "bavol"


def main():
    if "--download" in sys.argv:
        download()
    rows = []
    for f in sorted(RAW.glob("*.html.gz")):
        name = f.name[:-8]
        h = gzip.decompress(f.read_bytes()).decode("utf-8")
        gen = tinbota if "tin-bota" in name else vocabolario if "vocabolario-" in name else bavol
        for dial, ita, group in gen(name, h):
            dial = dial.strip(" .,;:–-")
            if dial.lower() == ita.lower() or dial.startswith("/") or "modo di dire" in dial.lower():
                continue
            dial, ita = (re.sub(r"\s+([.,;:!?])", r"\1", x) for x in (dial, ita))
            rows.append(("eml", dial, "it", ita, "", 0, group))
    write(D, rows)


if __name__ == "__main__":
    main()
