"""FineTranslations (HF HuggingFaceFW/finetranslations, ODC-By 1.0): FineWeb-2 web documents in Friulian (fur_Latn)
and Ladin (lld_Latn), each translated into English by Gemma 3 27B chunk by chunk. Synthetic English side, so clean=0.

    python fetch/finetranslations.py <data> [--download]

--download fetches the parquet file of each language (fur 166 MB, lld 8 MB) and keeps only id, url, the original
chunks and the translated chunks as gzipped JSON lines in raw/ of each folder; the parquet is then deleted.
A chunk gives pairs line by line when the original and the translation have the same number of non-empty lines
(the model keeps the line breaks in about 95% of the chunks); other chunks are left out. Lines that are in Italian,
German or English rather than in the variety, that the model copied unchanged, that contain a URL or an e-mail, or
that are shorter than 3 words are dropped. The Ladin variety is guessed per document: the site (Fassa, Ampezzo,
Fodom) first, then the spelling, as in provincia_bz_ladin.py (ü/ö and the article "le" Val Badia, the article "l"
and the verb "ie" Gherdëina); documents that match neither are left out. group = ft:<document id>.
"""
import gzip, json, os, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://huggingface.co/datasets/HuggingFaceFW/finetranslations/resolve/main/data/{}/000_00000.parquet"
SETS = {"fur": ("fur_Latn", "friulano/finetranslations"), "lld": ("lld_Latn", "ladino/finetranslations")}

URLRE = re.compile(r"https?://|www\.|@|\.(?:com|it|org|eu|net)\b")
ITALIAN = re.compile(r"\b(?:gli|della|delle|degli|dello|nella|nelle|sono|questo|questa|anche|perché|però|essere|"
                     r"stato|stata|hanno|viene|quando|molto|tutti|dove|ancora|sempre|loro|fino|alla|alle|dalla|"
                     r"sulla|dei|nei|cui|più|così)\b", re.I)
FRIULIAN = re.compile(r"\b(?:je|jè|al|o|a|lis|dai|dal|des|cun|ancje|ancjemò|parcè|cuant|cemût|nol|no|vê|jessi|"
                      r"son|sin|mi|ti|i|e|ce|cheste|chest|chel|chê|furlan|furlane|une|un|tal|te|tes|tai|sui|su|"
                      r"ma|fin|dut|dutis|ducj|plui|ben|vie|ca|là|nus|us|ur)\b|[âêîôûç]", re.I)
LADIN = re.compile(r"\b(?:y|dl|dla|dles|di|de|da|le|la|les|l|i|por|per|cun|te|tl|tla|ie|chësc|chësta|che|n|na|"
                   r"ence|ël|ëres|nia|ma|plu|bën|sun|sön)\b|[ëüöé]", re.I)
GERMAN = re.compile(r"\b(?:und|der|die|das|des|dem|den|zur|zum|mit|für|ist|sind|wird|werden|von|auf|nicht|sich|"
                    r"bei|eine|einer|im|auch|oder)\b|[äß]")
ENGLISH = re.compile(r"\b(?:the|and|of|with|is|are|was|were|this|that|which|for|from|have|has)\b", re.I)


def get(url, path):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)


def read_parquet(path):
    """(id, url, og_chunks, translated_chunks) rows; pyarrow 19 cannot read these files, polars can."""
    cols = ["id", "url", "og_chunks", "translated_chunks"]
    try:
        import pyarrow.parquet as pq
        t = pq.read_table(path, columns=cols).to_pylist()
    except Exception:
        import polars as pl
        t = pl.read_parquet(path, columns=cols).to_dicts()
    return t


def download(d, subset):
    raw = d / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    pq = raw / f"{subset}.parquet"
    if not (raw / f"{subset}.jsonl.gz").exists():
        if not pq.exists():
            get(BASE.format(subset), pq)
        with gzip.open(raw / f"{subset}.jsonl.gz", "wt", encoding="utf-8") as f:
            for r in read_parquet(pq):
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        pq.unlink()
        time.sleep(1)


def words(s):
    return re.findall(r"[^\W\d_]+", s)


def native(src, lang):
    """The line is in the variety: more of its function words than of Italian, German or English ones."""
    n = len(words(src))
    if n < 3:
        return False
    own = len((FRIULIAN if lang == "fur" else LADIN).findall(src))
    it, de, en = len(ITALIAN.findall(src)), len(GERMAN.findall(src)), len(ENGLISH.findall(src))
    return own >= 1 and own > 1.5 * it and own > 2 * de and own > 2 * en


def similar(a, b):
    wa, wb = set(w.lower() for w in words(a)), set(w.lower() for w in words(b))
    return len(wa & wb) / max(1, min(len(wa), len(wb))) > 0.6


def ladin_variety(url, text):
    host = url.split("/")[2].lower() if "//" in url else ""
    if re.search(r"fassa|fascia|fascegn|istladin|moena|cianacei|canazei|vich|poza|soraga|mazin|ciampedel", host):
        return "lld_fassan"
    if re.search(r"ampezzo|anpezo|cortina|fodom|livinallongo|colle|istitutoladino|cesadejan", host):
        return "lld_misc"
    t = " " + text.lower() + " "
    bad = len(re.findall(r"[üö]", t)) + 2 * len(re.findall(r"\sle\s", t)) + len(re.findall(r"\schësc\s|\sporchi\s", t))
    gar = 2 * len(re.findall(r"\sl\s", t)) + 2 * len(re.findall(r"\sie\s", t)) + len(re.findall(r"\snscë\s|\sl'", t))
    if bad >= 3 and bad > 2 * gar:
        return "lld"
    if gar >= 3 and gar > 2 * bad:
        return "lld_gherd"
    return None


def clean_en(s):
    s = re.sub(r"^\s*(?:[-*•]\s+|#+\s+)", "", s)
    return s.replace("**", "").strip()


def rows(raw, subset, lang):
    with gzip.open(raw / f"{subset}.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if len(r["og_chunks"]) != len(r["translated_chunks"]):
                continue
            code = lang
            if lang == "lld":
                code = ladin_variety(r["url"], "\n".join(r["og_chunks"]))
                if code is None:
                    continue
            g = "ft:" + r["id"].strip("<>").split(":")[-1][:8]
            for a, b in zip(r["og_chunks"], r["translated_chunks"]):
                la = [x.strip() for x in a.split("\n") if x.strip()]
                lb = [x.strip() for x in b.split("\n") if x.strip()]
                if len(la) != len(lb):
                    continue
                for s, t in zip(la, lb):
                    s = re.sub(r"^\s*(?:[-*•]\s+|#+\s+)", "", s).replace("**", "").strip()
                    t = clean_en(t)
                    if URLRE.search(s) or URLRE.search(t) or not native(s, lang) or similar(s, t):
                        continue
                    if re.search(r"(?i)\b(?:translat|note:|original text)", t) and not re.search(r"(?i)translat", s):
                        continue
                    yield code, s, "en", t, "", 0, g


if __name__ == "__main__":
    dd = data_dir() if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else pathlib.Path(__file__).resolve().parents[2] / "data"
    for lang, (subset, folder) in SETS.items():
        d = dd / folder
        if "--download" in sys.argv:
            download(d, subset)
        print(folder, file=sys.stderr)
        write(d, rows(d / "raw", subset, lang))
