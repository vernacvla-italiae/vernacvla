"""Piedmontese verse translations of Italian classics on pms.wikisource, aligned with the Italian originals of
it.wikisource: the Divina Commedia of Luigi Riccardo Piovano (Inferno I-IV, Purgatorio I,
Paradiso I; Inferno V is left out, as it skips tercets here and there), poems of
Leopardi, Pascoli and Carducci translated by Rino Serra, and Leopardi's "La sera del dì di festa" translated by
Rino Costa. Originals public domain; translations and transcriptions CC BY-SA 4.0 (pms.wikisource, it.wikisource).

    python fetch/classici_pms_wikisource.py <data> [--download]

Both sides are cut into stanzas (tercets for Dante) and lines. Almost every translation keeps the line count of
the original, and then the lines are paired in order and grouped by the Italian stanzas (stanzas longer than 4
lines are cut into chunks of at most 4 lines that end at a punctuation mark on both sides). Otherwise (the last
lines of Inferno I) the stanzas are
paired in order from the start and from the end, as long as the paired stanzas have as many lines. Lines of
dots, speaker names (Leopardi's dialogue) and the author's signature are dropped. clean=0, group = pms page title.
--download fetches the pms wikitext and the rendered Italian pages into raw/pages.json.gz.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "piemontese" / "classici-wikisource"
RAW = D / "raw" / "pages.json.gz"
DC = "Luigi Riccardo Piovano/La Divin-a Comedia/"
WORKS = {  # pms.wikisource page: it.wikisource page
    DC + "Inferno/Canto01": "Divina Commedia/Inferno/Canto I",
    DC + "Inferno/Canto02": "Divina Commedia/Inferno/Canto II",
    DC + "Inferno/Canto03": "Divina Commedia/Inferno/Canto III",
    DC + "Inferno/Canto04": "Divina Commedia/Inferno/Canto IV",
    DC + "Purgatorio/Canto01": "Divina Commedia/Purgatorio/Canto I",
    DC + "Paradiso/Canto01": "Divina Commedia/Paradiso/Canto I",
    "Rino Serra/L'anfinì": "Canti (Leopardi - Donati)/XII. L'infinito",
    "Rino Serra/Ël Saba dël vilagi": "Canti (Leopardi - Donati)/XXV. Il sabato del villaggio",
    "Rino Serra/Frament": "Canti (Leopardi - Donati)/XXXVII",
    "Rino Costa/La sèira dël dì 'd festa": "Canti (Leopardi - Donati)/XIII. La sera del dì di festa",
    "Rino Serra/Des d'Agost": "Myricae/Elegie/X Agosto",
    "Rino Serra/La cavala giajolà": "Canti di Castelvecchio/Canti di Castelvecchio/La cavalla storna",
    "Rino Serra/La mìa sèiea": "Canti di Castelvecchio/Canti di Castelvecchio/La mia sera",
    "Rino Serra/L'aquilon": "Primi poemetti/L'aquilone",
    "Rino Serra/San Martin": "Rime nuove/Libro III/San Martino",
    "Rino Serra/Pior vej": "Rime nuove/Libro III/Pianto antico",
    "Rino Serra/Piemont": "Rime e ritmi/Piemonte",
}


def api(site, **q):
    time.sleep(1)
    url = f"https://{site}.wikisource.org/w/api.php?" + urllib.parse.urlencode({**q, "format": "json", "formatversion": 2})
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120))


def download():
    got = {"pms": {}, "it": {}}
    for pms, it in WORKS.items():
        p = api("pms", action="query", prop="revisions", rvprop="content", rvslots="main", titles=pms)["query"]["pages"][0]
        got["pms"][pms] = p["revisions"][0]["slots"]["main"]["content"]
        got["it"][it] = api("it", action="parse", page=it, prop="text", redirects=1)["parse"]["text"]
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(got, ensure_ascii=False).encode("utf-8")))


SKIP = re.compile(r"^(?:[.\s…]+|[A-ZÀ-Ý' ]{3,}|G\.\s?\w+\.?|Giosue Carducci.*|\*.*|\d+)$")


def stanzas_pms(wt):
    m = re.search(r"(?s)<poem>(.*?)</poem>", wt)
    body = m.group(1) if m else ""
    body = re.sub(r"'{2,}", "", re.sub(r"<[^>]+>|\{\{[^}]*\}\}", "", body))
    out = []
    for st in re.split(r"\n\s*\n", body):
        ls = [" ".join(l.split()) for l in st.split("\n")]
        ls = [l for l in ls if l and not SKIP.match(l)]
        if ls:
            out.append(ls)
    return out


def stanzas_it(h):
    h = re.sub(r"(?s)<span[^>]*(?:numeropagina|pagenum|ws-pagenum|numeroriga)[^>]*>.*?</span>", "", h)
    h = re.sub(r"(?s)<sup.*?</sup>|<style.*?</style>|<div class=\"mw-references-wrap.*", "", h)
    blocks = re.findall(r"(?s)<div class=\"poem\">(.*?)</div>", h) or [h]
    out = []
    for b in blocks:
        b = re.sub(r"<br\s*/?>[ \t]*\n?", "\n", b)
        b = re.sub(r"</p>", "\n\n", b)
        t = html.unescape(re.sub(r"<[^>]+>", "", b)).replace("\xa0", " ")
        for st in re.split(r"\n\s*\n", t):
            ls = [re.sub(r"\s*\d+$", "", " ".join(l.split())) for l in st.split("\n")]
            ls = [l for l in ls if l and not SKIP.match(l)]
            if ls:
                out.append(ls)
    return out


def chunks(pairs, size=4):
    """Join consecutive linked lines into chunks of at most `size` lines that end at a punctuation mark."""
    xa, xb = [], []
    for a, b in pairs:
        xa.append(a)
        xb.append(b)
        if len(xa) >= size or re.search(r"[.!?;:]['»”\"]?$", a) and re.search(r"[.!?;:]['»”\"]?$", b):
            yield " ".join(xa), " ".join(xb)
            xa, xb = [], []
    if xa:
        yield " ".join(xa), " ".join(xb)


def main():
    if "--download" in sys.argv:
        download()
    raw = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for pms, it in WORKS.items():
        sp, si = stanzas_pms(raw["pms"][pms]), stanzas_it(raw["it"][it])
        lp, li = [l for s in sp for l in s], [l for s in si for l in s]
        out = []
        if len(lp) == len(li):                            # line for line: group by the Italian stanzas
            k = 0
            for st in si:
                pairs = list(zip(lp[k:k + len(st)], st))
                k += len(st)
                out += [(" ".join(a for a, _ in pairs), " ".join(b for _, b in pairs))] if len(st) <= 4 else list(chunks(pairs))
        else:                                             # stanza for stanza, from each end to the first mismatch
            n = 0
            while n < min(len(sp), len(si)) and len(sp[n]) == len(si[n]):
                n += 1
            m = 0
            while m < min(len(sp), len(si)) - n and len(sp[-1 - m]) == len(si[-1 - m]):
                m += 1
            for a, b in list(zip(sp[:n], si[:n])) + list(zip(sp[len(sp) - m:], si[len(si) - m:])):
                out += [(" ".join(a), " ".join(b))] if len(a) <= 4 else list(chunks(list(zip(a, b))))
        rows += [("pms", a, "it", b, "", 0, pms) for a, b in out]
    write(D, rows)


if __name__ == "__main__":
    main()
