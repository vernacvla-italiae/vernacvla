"""Protest and folk songs of Apulia, the Salento and Calabria (and one Greek song of Calabria) on ilDeposito.org,
each with the Italian translation the site publishes for it -> comuni/ildeposito-sud.

    python fetch/ildeposito_sud.py <data> [--download]

ilDeposito.org (archive of Italian protest songs) keeps the translations of a song as separate pages under
/traduzioni/; every page carries in its JSON-LD the translated lyrics, their language and the original song
("translationOfWork", with its language), whose own page carries the original lyrics. --download reads the
sitemap, fetches every translation page (one request a second; robots.txt allows them), keeps those into Italian
of a song in salentino, pugliese, calabrese or grecanico, fetches the original songs and stores both lyrics,
gzipped, in raw/songs.json.gz.

The two lyrics are cut into stanzas at blank lines; when the stanzas have the same number of lines the songs are
paired line by line, otherwise stanza by stanza, and songs whose stanza counts differ are left out. A trailing
source note in brackets ("(Laterradelrimorso.it)"), refrain cues ("Lariro..."), repetition marks ("(2)") and
repeated pairs are dropped. The site gives the language
as a region; the code is taken from it (pugliese = apu, salentino = sal, calabrese = cal, grecanico = grk), with
the exceptions in PLACE; the songs in SKIP are left out. clean=0, group = song slug.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://www.ildeposito.org"
D = data_dir() / "comuni" / "ildeposito-sud"
RAW = D / "raw" / "songs.json.gz"
LANGS = {"salentino": "sal", "pugliese": "apu", "calabrese": "cal", "grecanico": "grk"}
# slug of the original song -> code, when the region given by the site is not the variety of the text
PLACE = {"carcire-ca-mi-tiniti-carciratu": "sal"}  # Salentine (fiju, m'ene, pjara), filed under "pugliese"
SKIP = {"tarantella-della-maestra-unica"}  # a modern song mostly in Italian


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")


def jsonld(html):
    """The JSON-LD objects of a page, flattened (top level and @graph)."""
    out = []
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
        for x in d if isinstance(d, list) else [d]:
            out.extend(x.get("@graph", [x]))
    return out


def lyrics(html):
    for x in jsonld(html):
        ly = x.get("lyrics")
        if isinstance(ly, dict) and ly.get("text"):
            return x, ly["text"]
    return None, None


def download():
    (D / "raw").mkdir(parents=True, exist_ok=True)
    sm = get(SITE + "/sitemap-0.xml")
    urls = re.findall(r"<loc>(" + re.escape(SITE) + r"/traduzioni/[^<]+)</loc>", sm)
    songs = []
    for u in urls:
        x, tr = lyrics(get(u))
        if not x or x.get("inLanguage") != "it":
            continue
        orig = x.get("translationOfWork") or {}
        if orig.get("inLanguage") not in LANGS:
            continue
        _, src = lyrics(get(orig["url"]))
        if src:
            songs.append({"slug": orig["url"].rsplit("/", 1)[1], "lang": orig["inLanguage"],
                          "title": orig.get("name"), "url": orig["url"], "translation_url": u,
                          "text": src, "it": tr})
        print(len(songs), u, file=sys.stderr)
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        json.dump(songs, f, ensure_ascii=False, indent=0)


def stanzas(text):
    text = re.sub(r"\n\s*\([^()\n]*\)\s*$", "", text.strip())  # source note at the end
    out = []
    for st in re.split(r"\n\s*\n", text):
        lines = [re.sub(r"\s*\((?:x\s*)?\d\)|[\u200e\u200f]|\s*(?:…|\.\.+)$", "", l).strip() for l in st.split("\n")]
        lines = [l for l in lines if l]
        lines = [l for l in lines if not re.fullmatch(r"[^\w]*\w*[.…]{2,}|\(.*\)|\[.*\]", l)]  # "Lariro..." refrain cues
        if lines:
            out.append(lines)
    return out


def rows():
    for s in json.load(gzip.open(RAW, "rt", encoding="utf-8")):
        if s["slug"] in SKIP:
            continue
        code = PLACE.get(s["slug"], LANGS[s["lang"]])
        a, b = stanzas(s["text"]), stanzas(s["it"])
        if len(a) != len(b):
            print("skipped (stanzas %d/%d): %s" % (len(a), len(b), s["slug"]), file=sys.stderr)
            continue
        seen = set()
        for x, y in zip(a, b):
            if len(x) == len(y):
                units = zip(x, y)
            else:
                units = [(" / ".join(x), " / ".join(y))]
            for t, r in units:
                if (t, r) in seen:  # repeated refrains
                    continue
                seen.add((t, r))
                yield code, t, "it", r, "", 0, s["slug"]


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(D, rows())
