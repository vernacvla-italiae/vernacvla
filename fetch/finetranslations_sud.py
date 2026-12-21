"""FineTranslations (HF HuggingFaceFW/finetranslations, ODC-By 1.0), the Apulian, Salentine and Calabrian documents
of the subsets nap_Latn and scn_Latn: FineWeb-2 web pages that the language identifier took for Neapolitan or
Sicilian but that come from the Tarantino Wikipedia or from sites of Apulia, the Salento and Calabria (dialect
poems, proverbs, local magazines), each translated into English by Gemma 3 27B chunk by chunk. These pages are
the ones finetranslations_nap.py and finetranslations_isole.py skip. Synthetic English side, so clean=0.

    python fetch/finetranslations_sud.py <data> [--download]

The variety comes from the site only: SITES below lists the sites read by eye (with their code), and the other
sites are taken only when their name names a place of the area (DOMAIN below; Lucera, Manfredonia, Canosa, Bari,
Gravina ... apu; Lecce, Brindisi, Mesagne, Gallipoli ... sal; Calabria, Cosenza, Catanzaro, Conflenti ... cal).
Sites whose text is in data/ from its own source with a human translation (Granatiero, Dialettando,
antiwarsongs, pensieriparole, Poeti del Parco, translatewiki, lyricstranslate, Fondazione Terra d'Otranto,
dialettoaltamura, francoartese.com) are skipped, and so are the Griko sites (few lines, Griko and Salentine mixed). A chunk
gives pairs line by line only when the original and the translation have the same number of non-empty
lines, and a line is kept only if it reads as dialect: 4 to 60 words, at most 1 Italian function word per 6
words (il, della, questo, perché, sono ...), at least 2 function words of the dialects of the area (u, 'u,
lu, nu, jè, ca, cu, ccu, nta, chiddu, iddu, cchiù ...), few words ending in -o outside apu (an ending that
the dialects of the Salento and Calabria do not have), no Neapolitan marker ('o, 'e, aggio, songo, nuje ...)
in a sal or cal line, no URL, no line the model copied unchanged and no translation that comments on the
text. Each dialect line is kept once, and the Wikipedia sentences that repeat a pattern ("X jè 'nu comune
...") are kept at most 50 times per pattern. Only the Tarantino Wikipedia is kept: an independent check
found the English of the other sites (poems, proverbs, local magazines) wrong in about 1 line in 3. group = ft:<document id>:<site>.

--download fetches the two parquets (402 and 76 MB; needs polars, e.g. `uv run --with polars`), keeps in
raw/lines.jsonl.gz only the documents of the sites above with their aligned line pairs, and deletes the
parquets.
"""
import gzip, json, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://huggingface.co/datasets/HuggingFaceFW/finetranslations/resolve/main/data/{}/000_00000.parquet"
OUT = data_dir() / "comuni" / "finetranslations-sud"

SITES = {"www.centrostudibaresi.it": "apu", "www.statoquotidiano.it": "apu", "francocandido.wordpress.com": "sal",
         "www.brunda.it": "sal", "www.fichimarano.it": "cal",
         "www.carlettoromeo.com": "cal"}
DOMAIN = [("apu", re.compile(r"roa-tara\.(?:m\.)?wikipedia|lucera|foggia|gargano|manfredon|sipont|canosa|corato|"
                             r"bari(?:live|today|\.)|quotidianodibari|youbari|solobari|telebari|levantebari|gravina|"
                             r"molfetta|bisceglie|\btrani|traniviva|traninews|tranilive|bitonto|barletta|monopoli|"
                             r"martina|taranto", re.I)),
          ("sal", re.compile(r"salent|lecce|brindis|brundis|mesagne|gallipol|galatina|\bnardo|lavocedinardo|"
                             r"\bmaglie\b|otranto|garrisi|torrevado|misciagni|terradelrimorso", re.I)),
          ("cal", re.compile(r"calabr|cosenza|catanzar|crotone|reggio|vibo|conflent|acrinews|curinga|acquaro|"
                             r"lamezia|sila\b|-cs\.|stefanaconi|orsomarso|tarsia|coriglianocal", re.I))]
SKIP = re.compile(r"granatiero|dialettando|antiwarsongs|pensieriparole|poetidelparco|translatewiki|lyricstranslate|"
                  r"fondazioneterradotranto|dialettoaltamura|francoartese|grik|grecanic|roccafortedelgreco|tripadvisor|"
                  r"alessandria|ceglieterrestre|testicanzoni|negapedia", re.I)


# Verse sites where Gemma's English is mostly nonsense (ilsipontino.net, Manfredonian verses: 10 of 12 sampled
# lines wrong; canosaweb.it: about half wrong). Outside the Tarantino Wikipedia, lines of SHORT words or fewer
# (single verses and proverbs) are left out too: about 1 in 4 of them had a wrong English.
POOR = re.compile(r"ilsipontino\.net|canosaweb\.it")
SHORT = 8


def site_of(url):
    return url.split("/")[2].lower() if "//" in url else ""


def variety(site):
    if SKIP.search(site):
        return None
    if site in SITES:
        return SITES[site]
    return next((c for c, rx in DOMAIN if rx.search(site)), None)


def strip(s):
    s = s.replace("\\'", "'").replace('\\"', '"')
    return re.sub(r"^\s*(?:[-*•>]\s+|#+\s+|\d+[.)]\s+)", "", s).replace("**", "").replace("__", "").strip()


def download(raw):
    import polars as pl
    raw.mkdir(parents=True, exist_ok=True)
    with gzip.open(raw / "lines.jsonl.gz", "wt", encoding="utf-8") as f:
        for sub in ("nap_Latn", "scn_Latn"):
            pq = raw / f"{sub}.parquet"
            if not pq.exists():
                req = urllib.request.Request(URL.format(sub), headers=UA)
                with urllib.request.urlopen(req, timeout=120) as r, open(pq, "wb") as g:
                    while b := r.read(1 << 20):
                        g.write(b)
            t = pl.read_parquet(pq, columns=["id", "url", "og_chunks", "translated_chunks"]).to_dicts()
            for r in t:
                code = variety(site_of(r["url"]))
                if not code or len(r["og_chunks"]) != len(r["translated_chunks"]):
                    continue
                keep = []
                for a, b in zip(r["og_chunks"], r["translated_chunks"]):
                    la = [x.strip() for x in a.split("\n") if x.strip()]
                    lb = [x.strip() for x in b.split("\n") if x.strip()]
                    if len(la) == len(lb):
                        keep += [(strip(s), strip(t)) for s, t in zip(la, lb) if 4 <= len(strip(s).split()) <= 60]
                if keep:
                    f.write(json.dumps({"sub": sub, "id": r["id"], "url": r["url"], "lines": keep},
                                       ensure_ascii=False) + "\n")
            pq.unlink()


if __name__ == "__main__" and "--download" in sys.argv:
    download(OUT / "raw")


ITA_WORDS = data_dir() / "comuni" / "granatiero-sud" / "raw" / "italian_words.txt.gz"   # words of the Diodati Bible
A = r"(?:(?<=[\s(«\"“])|^)['’‘]"   # an apostrophe that opens a word
MARK = re.compile(A + r"(?:u|i|a|nu|na|nde|nci|ndi|nta|ntra|ngi|nge|ndo)(?=[\s,.!?;:])|\b(?:u|lu|li|nu|ca|cu|ccu|ppe|"
                  r"pe|jè|iè|je|ji|jì|nge|nde|nci|ndi|nta|ntra|ind|jind|chidd[eiau]|chedd[eiau]|cudd[eiu]|quidd[eiu]|"
                  r"quiddh?[aiu]|iddh?[aiu]|idd[eiau]|jidd[eiu]|jedd[eiu]|ill[aiu]|chir[aiu]|chist[aiu]|chiss[aiu]|"
                  r"quist[aiu]|stu|ste|sti|cchiù|chiù|chjù|cchjù|nan|'un|unn|nenti|nente|nienti|ete|ieu|jeu|cce|"
                  r"ccà|ddà|addò|cumu|cuamu|comu|accome|acchessì|cussì|accussì|quannu|quandu|quanne|picchì|pecchì|"
                  r"piccè|sempri|puru|pure|tutte|mègghie|megghiu|mo|mò|moi|osce|jòsce|sò|sunnu|suntu|sontu|"
                  r"dintra|intra|sutta|sotte|sope|mamme|tata|ttata|sciò|scè|fasce|desce|disse|vole|tene|tène|"
                  r"tinìa|avìa|facìa|dicìa|stannu|stanne|anne|cose|crestiàne|cristiani)\b", re.I)
ITA = re.compile(r"\b(?:il|gli|della|delle|degli|dello|nella|nelle|questo|questa|quello|quella|perché|più|"
                 r"sono|del|nel|anche|così|essere|hanno|molto|sempre|quando|come|uno|mio|mia|che|per|con|"
                 r"dei|alla|alle|sul|sulla|anno|dove|ogni|loro|dopo|stato|stata|ha|è|si|non|io|tu)\b", re.I)
NAP = re.compile(A + r"(?:o|e)(?=[\s,.!?;:])|\b(?:aggio|songo|nuje|vuje|isso|chillo|chella|chisto|guaglion\w*|"
                 r"pecché|nisciuno|'o|er|der|ner)\b", re.I)
URLRE = re.compile(r"https?://|www\.|@|\.(?:com|it|org|eu|net)\b")
JUNK = re.compile(r"(?i)\b(?:letra|lyrics|album|video|cookie|privacy|copyright|newsletter|commenti?|"
                  r"condividi|facebook|twitter|whatsapp|login|password|redazione)\b|read more|continua a leggere|"
                  r"\[…\]|©|\|")


def words(s):
    return re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", s)


def dialect(s, code, vocab):
    w = words(s)
    n = len(w)
    if n < 4 or n > 60:
        return False
    m = MARK.findall(s)
    ita = ITA.findall(s)
    if len(m) < 2 or 6 * len(ita) > n or len(ita) >= len(m):
        return False
    lw = [x.lower().replace("’", "'") for x in w]
    known = sum(x in vocab for x in lw) / n
    if known > 0.6:                                   # mostly Italian words
        return False
    if code in ("sal", "cal"):
        if NAP.search(s) or sum(x.endswith("o") and len(x) > 2 for x in lw) > max(1, n // 8):
            return False
    return True


def similar(a, b):
    wa, wb = set(x.lower() for x in words(a)), set(x.lower() for x in words(b))
    return len(wa & wb) / max(1, min(len(wa), len(wb))) > 0.5


def template(s):
    """The pattern of a Wikipedia sentence: names, numbers and links reduced to placeholders."""
    s = re.sub(r"\d+", "0", s)
    s = re.sub(r"\b[A-ZÀ-Ý][\w'’.-]*", "X", s)
    return " ".join(s.split()[:6])


def rows(raw):
    vocab = {l.strip() for l in gzip.open(ITA_WORDS, "rt", encoding="utf-8")}
    seen, tpl = set(), {}
    for line in gzip.open(raw / "lines.jsonl.gz", "rt", encoding="utf-8"):
        r = json.loads(line)
        site = site_of(r["url"])
        code = variety(site)
        if not code:
            continue
        g = "ft:" + r["id"].strip("<>").split(":")[-1][:8] + ":" + site
        wiki = "wikipedia" in site
        for s, t in r["lines"]:
            s, t = s.lstrip(",;:.)]–- "), t.lstrip(",;:.)]–- ")
            k = re.sub(r"[^\w]+", " ", s.lower()).strip()
            if k in seen or URLRE.search(s) or URLRE.search(t) or JUNK.search(s) or JUNK.search(t):
                continue
            if not wiki:                              # the English of the other sites is wrong in about 1 line in 3
                continue
                continue
            if not dialect(s, code, vocab) or similar(s, t):
                continue
            if re.search(r"(?i)\btranslat|note:|original text|dialect|tarantino|apulian|salentin|calabrian", t) and \
                    not re.search(r"(?i)tradu|dialett|tarant|salent|calabr|pugli", s):
                continue
            if wiki:
                p = template(s)
                if tpl.get(p, 0) >= 50:
                    continue
                tpl[p] = tpl.get(p, 0) + 1
            seen.add(k)
            yield code, s, "en", t, "", 0, g


if __name__ == "__main__":
    if "--download" not in sys.argv:
        write(OUT, rows(OUT / "raw"))
