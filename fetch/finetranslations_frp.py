"""FineTranslations (HF HuggingFaceFW/finetranslations, ODC-By 1.0), Francoprovençal subset (frp_Latn): FineWeb-2 web
documents translated into English by Gemma 3 27B chunk by chunk, as in finetranslations.py for Friulian and Ladin.

    python fetch/finetranslations_frp.py <data> [--download]

Most documents of the subset are French pages mislabelled by the language identifier (shops, IPTV, dictionaries)
or Savoyard, Swiss and Lyonnais patois, so only two kinds of documents are used: the pages of PatoisVdA (the
Guichet linguistique of the Aosta Valley, prose not in the tables of francoprovenzale/patoisvda) and of the Centre
d'études francoprovençales of Saint-Nicolas, which are Valdôtain, and the articles of the Arpitan Wikipedia, which
are mostly in the supradialectal ORB spelling (as the frp of mediawiki-frp and pontoon-frp); a document must have
a language score of at least 0.8. The Piedmontese sites (Chambra d'Òc, the regional portal) already have their
human Italian in other folders and are left out. Pairs are taken line by line as in finetranslations.py, and a
line is kept only if it has more Francoprovençal than French function words, few Italian ones, at least 4 words,
and its English is not a copy; the teasers of the PatoisVdA blog ("... Lli tot") and the Wikipedia template
documentation are left out. The English is synthetic and Gemma misreads rarer patois: on the PatoisVdA and Centre
d'études pages about 40% of the lines came out as nonsense, so those pages are kept in raw/ but not paired, and only
the Wikipedia lines are written; lines with '||' (tables, navigation) are dropped and each line is kept once.
clean=0; group = ft-wp:<document id>.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write, norm, ok
from finetranslations import BASE, get, words, similar, clean_en, URLRE, ITALIAN, ENGLISH

SUBSET, FOLDER = "frp_Latn", "francoprovenzale/finetranslations-frp"
HOSTS = re.compile(r"(?:^|\.)(?:patoisvda\.org|centre-etudes-francoprovencales\.eu|frp\.(?:m\.)?wikipedia\.org)$")
FRP = re.compile(r"\b(?:lo|los|dens|dedens|avouéc|avouec|por|pe|pé|pè|eun|dé|lé|at|cél|cet|ceta|ceti|cetes|étot|"
                 r"tot|totes|toté|sot|lor|nen|pas|noutro|noutra|vouéi|ëntre|aprés|apréi|dza|dzen|tsi|tsé|quét|"
                 r"son|sa|y|o|u|des|dou|eugn|ren|fére|fâre|étre|avêr|ére|èye|ègz|et|est)\b|[êâôû]|ts|dz", re.I)
FRENCH = re.compile(r"\b(?:le|dans|avec|pour|une|sont|ces|leur|leurs|été|être|aussi|mais|nous|vous|aux|cette|"
                    r"qui|pendant|depuis|selon|alors|très|plus|où|lui|ils|elles|sur|par|comme|il|elle|ce)\b", re.I)
FRP_ONLY = re.compile(r"\b(?:lo|los|dens|avouéc|avouec|por|pe|pé|eun|dé|lé|cél|ceta|ceti|étot|totes|sot|lor|dza|"
                      r"dzen|tsi|quét|noutro|noutra|dou|ren|fére|fâre|avêr)\b|[âû]|\bts|\bdz", re.I)


def frp_line(s):
    n = len(words(s))
    if n < 4:
        return False
    own, fr = len(FRP_ONLY.findall(s)), len(FRENCH.findall(s))
    it, en = len(ITALIAN.findall(s)), len(ENGLISH.findall(s))
    return own >= 1 and own > fr and it <= own / 2 and en <= own / 2


def download(d):
    """The parquet (32 MB) is reduced to the rows of the sites and the columns used here, gzipped JSON lines in
    raw/, and deleted."""
    raw = d / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    pq = raw / f"{SUBSET}.parquet"
    if not pq.exists():
        get(BASE.format(SUBSET), pq)
    cols = ["id", "url", "og_language_score", "og_chunks", "translated_chunks"]
    try:
        import pyarrow.parquet as pa
        t = pa.read_table(pq, columns=cols).to_pylist()
    except Exception:
        import polars as pl
        t = pl.read_parquet(pq, columns=cols).to_dicts()
    with gzip.open(raw / f"{SUBSET}.jsonl.gz", "wt", encoding="utf-8") as f:
        for r in t:                                   # only the sites used below, to keep raw/ small
            if HOSTS.search(urllib.parse.urlparse(r["url"]).netloc.lower()):
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    pq.unlink()
    time.sleep(1)


def rows(raw):
    seen = set()
    with gzip.open(raw / f"{SUBSET}.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            host = urllib.parse.urlparse(r["url"]).netloc.lower()
            if not HOSTS.search(host) or (r.get("og_language_score") or 0) < 0.8:
                continue
            if "wikipedia" not in host:               # Gemma garbles about 40% of the Valdôtain lines
                continue
            if len(r["og_chunks"]) != len(r["translated_chunks"]):
                continue
            g = "ft-wp:" + r["id"].strip("<>").split(":")[-1][:8]
            for a, b in zip(r["og_chunks"], r["translated_chunks"]):
                la = [x.strip() for x in a.split("\n") if x.strip()]
                lb = [x.strip() for x in b.split("\n") if x.strip()]
                if len(la) != len(lb):
                    continue
                for s, t in zip(la, lb):
                    s = re.sub(r"^\s*(?:[-*•|]\s*|#+\s+)", "", s).replace("**", "").strip(" |")
                    t = clean_en(t).strip(" |")
                    if re.search(r"\s?Changiér$", s):        # Wikipedia section titles with their [edit] link
                        s, t = re.sub(r"\s?Changiér$", "", s), re.sub(r"\s?(?:Edit|Change)$", "", t)
                    if re.search(r"^\.\.\.|Lli tot|Leggi tutto|\[changi|\{\{|\}\}|modèlo|documentacion|^\W*$", s):
                        continue                      # teasers of the PatoisVdA blog, Wikipedia templates
                    if "||" in s or "||" in t or norm(s) in seen or not ok(norm(s), norm(t)):
                        continue                      # Wikipedia tables and navigation, repeated lines
                    if URLRE.search(s) or URLRE.search(t) or not frp_line(s) or similar(s, t):
                        continue
                    if re.search(r"(?i)\b(?:translat|note:|original text|dialect)", t) and not re.search(
                            r"(?i)translat|patoi", s):
                        continue
                    seen.add(norm(s))
                    yield "frp", s, "en", t, "", 0, g


if __name__ == "__main__":
    d = data_dir() / FOLDER
    if "--download" in sys.argv:
        download(d)
    write(d, rows(d / "raw"))
