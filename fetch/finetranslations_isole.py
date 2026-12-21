"""FineTranslations (HF HuggingFaceFW/finetranslations, ODC-By 1.0), subsets scn_Latn and srd_Latn: FineWeb-2
web documents that the language identifier took for Sicilian or Sardinian, each translated into English by
Gemma 3 27B chunk by chunk. Synthetic English side, so clean=0.

    python fetch/finetranslations_isole.py <data> [--download]

A chunk gives pairs line by line only when the original and the translation have the same number of
non-empty lines. Both subsets are mixtures, so a line is kept only if it passes a test of its variety:

- scn (mostly the Sicilian Wikipedia, then poems, songs and blogs, but also Calabrian, Salentine,
  Neapolitan, Gallurese, Corsican and plain Italian): at least 2 Sicilian markers, one of them strong (nta,
  ntâ, unni, picchì, sugnu, sunnu, iddu, chiddu, chistu, accussì, nenti, havi, esti, the contractions ô, â,
  dû, pâ ...), no Neapolitan, Calabrian, Corsican or Gallurese marker, fewer Italian function words than
  Sicilian markers, and few words ending in -o or -e (the endings of Italian and Neapolitan); sites of
  Calabria, Apulia, Basilicata, Campania, Corsica and Sardinia are skipped;
- srd (the Sardinian Wikipedia, lacanas.it, ilminuto.info, municipal language offices, blogs and
  poems, Logudorese, Campidanese and LSC): at least 2 Sardinian markers, one of them strong (the articles
  su, sa, sos, sas, is, est, sunt, funt, custu, cussu, fintzas, meda, comente, -tzione ...), no article lu
  or li (Sassarese, Gallurese), fewer Italian function words than Sardinian markers.

Both: 4 to 60 words, no URL, no line the model copied unchanged, no translation that comments on the text,
wiki edit links taken out, each line kept once, at most 100 Wikipedia stub sentences ("X è nu cumuni",
"X est unu comunu"). Sites whose text is in data/ from its own source with a human translation
(dialettando, antiwarsongs, pensieriparole, poetidelparco, sardegnacultura.it, the Puddu dictionary
ditzionariu.*, translatewiki, lyricstranslate) and tourist listings are skipped. group = ft:<document
id>:<site>.

--download fetches the two parquets (76 and 167 MB; needs polars), keeps in raw/lines.jsonl.gz of each
folder only the line pairs that pass the variety test, and deletes the parquets.
"""
import gzip, json, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://huggingface.co/datasets/HuggingFaceFW/finetranslations/resolve/main/data/{}/000_00000.parquet"
OUT = {"scn": ("siciliano", "finetranslations-scn", "scn_Latn"), "srd": ("sardo", "finetranslations-srd", "srd_Latn")}

SKIP_ALL = re.compile(r"dialettando|antiwarsongs|pensieriparole|poetidelparco|sardegnacultura|ditzionariu|"
                      r"translatewiki|lyricstranslate|tripadvisor|booking|zhschip|lyrics\.com|wikiplanet", re.I)
SKIP = {"scn": re.compile(r"calabr|conflent|cosenza|catanzar|crotone|reggio|vibo|salent|lecce|mesagne|garrisi|"
                          r"brindisi|taranto|puglia|bari\b|matera|basilicat|lucan|potenza|napol|napul|campania|"
                          r"salern|irpin|corsica|corse|tempiu|gallura|sardegna|sardinia|nanniangeli|digamusic|curinga|acrinews|fabrizia|"
                          r"montanoantica|ateatro|logosquotes|tanogabo|mediawiki|meta\.wikimedia|incubator", re.I),
        "srd": re.compile(r"corsica|corse|tempio|gallur|sassarese|nanniangeli|digamusic", re.I)}

SCN_STRONG = re.compile(r"\b(?:nta|ntô|ntâ|ntê|ntra|unni|picchì|pirchì|pirchi|sugnu|semu|sunnu|iddu|idda|iddi|"
                        r"chiddu|chidda|chiddi|chissu|chissa|chisti|chistu|chista|accussì|nenti|havi|aviri|"
                        r"èssiri|essiri|esti|fari|dû|dâ|dî|pû|pâ|pî|cû|câ|nnû|sì|ccà|ddà|ddocu|nuddu|"
                        r"figghiu|figghia|megghiu|sempri|quannu|mentri|picciriddu|beddu|bedda|granni|cchiù)\b"
                        r"|(?:^|\s)[ôâê](?=\s)", re.I)
SCN_WEAK = re.compile(r"\b(?:lu|li|la|cu|ccu|comu|puru|ca|chi|di|nun|'un|na|un|tutti|tuttu|ancora|ora|"
                      r"poi|ma|nni|ni|si)\b", re.I)
SCN_BAD = re.compile(r"(?:^|\s)['’‘](?:o|e|nu|na)(?=\s)|\b(?:aggio|songo|pecché|nuje|vuje|isso|chillu|chella|"
                     r"jeu|eu|chiru|chira|ppe|illu|hè|ghj\w*|chj\w*|sò|u|i|issu|socu|eddu|edda|"
                     r"illa|nisciuno|guaglion\w*|cumu|mu|pemmu|ppemmu|nu|jè|ngi|cuomu|tiempu|questi|quelli|ognun)\b", re.I)
SRD_STRONG = re.compile(r"\b(?:su|sa|sos|sas|is|est|sunt|funt|sun|custu|custa|cussu|cussa|cust[ao]s|cuss[ao]s|"
                        r"fintzas|finas|meda|comente|comenti|totu|totus|tottu|oe|oi|immoi|como|ite|ita|cale|"
                        r"cali|inue|aundi|tue|deo|deu|nois|bois|issu|issa|issos|issas|nos|bos|dae|de|cun|"
                        r"pro|po|unu|chie|chini|semper|sempri|puru|petzi|bene|fiat|fut|at|ant)\b"
                        r"|\w+tzion[ei]s?\b|\w+tzia\b", re.I)
SRD_WEAK = re.compile(r"\b(?:in|a|e|chi|non|una|si|bi|nde|ndi|ma|o|no|ca|comente)\b", re.I)
SRD_BAD = re.compile(r"\b(?:lu|li|illu|eddu|di|hè|ghj\w*|chj\w*)\b", re.I)
ITA = re.compile(r"\b(?:il|gli|della|delle|degli|dello|nella|nelle|questo|questa|quello|quella|perché|più|"
                 r"sono|del|nel|anche|così|essere|hanno|molto|sempre|quando|come|uno|mio|mia|che|per|con|"
                 r"dei|alla|alle|sul|sulla|anno|dove|ogni|loro|dopo|stato|stata|ha)\b", re.I)
SRD_ITA = re.compile(r"\b(?:il|gli|della|delle|degli|dello|nella|nelle|questo|questa|quello|quella|perché|più|"
                     r"sono|del|nel|anche|così|essere|hanno|molto|quando|uno|che|per|con|dei|alla|alle|sul|"
                     r"sulla|anno|dove|ogni|loro|dopo|stato|stata|ha|è|le|la)\b", re.I)
URLRE = re.compile(r"https?://|www\.|@|\.(?:com|it|org|eu|net)\b")
EDIT = re.compile(r"\[\s*(?:cancia|muda|modìfica|modifica|edit)[^\]]*\]", re.I)
STUB = {"scn": re.compile(r"\bè nu cumuni\b|\bè un cumuni\b", re.I), "srd": re.compile(r"\best unu comunu\b|\best una bidda\b", re.I)}
JUNK = re.compile(r"(?i)\b(?:letra|lyrics|album|video)\b|read more|continua a leggere|\[…\]|cookie|"
                  r"privacy|copyright|©")


def words(s):
    return re.findall(r"[^\W\d_]+", s)


def sicilian(s):
    w = words(s)
    if len(w) < 4 or len(w) > 60 or "|" in s or SCN_BAD.search(s):
        return False
    strong, weak = len(SCN_STRONG.findall(s)), len(SCN_WEAK.findall(s))
    long = [x.lower() for x in w if len(x) >= 3]
    oe = sum(x.endswith(("o", "e")) and x not in ("che", "nne", "ccassione") for x in long)
    return strong >= 1 and strong + weak >= 2 and 2 * len(ITA.findall(s)) <= strong + weak \
        and oe <= 0.15 * max(1, len(long))


def sardinian(s):
    w = words(s)
    if len(w) < 4 or len(w) > 60 or "|" in s or SRD_BAD.search(s):
        return False
    strong, weak = len(SRD_STRONG.findall(s)), len(SRD_WEAK.findall(s))
    return strong >= 2 and 2 * len(SRD_ITA.findall(s)) <= strong + weak


TEST = {"scn": sicilian, "srd": sardinian}


def strip(s):
    s = EDIT.sub("", s.replace("\\'", "'").replace('\\"', '"'))
    return re.sub(r"^\s*(?:[-*•>]\s+|#+\s+|\d+[.)]\s+)", "", s).replace("**", "").replace("__", "").strip()


def download(lang, raw):
    raw.mkdir(parents=True, exist_ok=True)
    pq = raw / (OUT[lang][2] + ".parquet")
    if not pq.exists():
        req = urllib.request.Request(URL.format(OUT[lang][2]), headers=UA)
        with urllib.request.urlopen(req, timeout=120) as r, open(pq, "wb") as f:
            while b := r.read(1 << 20):
                f.write(b)
    import polars as pl
    t = pl.read_parquet(pq, columns=["id", "url", "og_chunks", "translated_chunks"]).to_dicts()
    with gzip.open(raw / "lines.jsonl.gz", "wt", encoding="utf-8") as f:
        for r in t:
            if len(r["og_chunks"]) != len(r["translated_chunks"]):
                continue
            keep = []
            for a, b in zip(r["og_chunks"], r["translated_chunks"]):
                la = [x.strip() for x in a.split("\n") if x.strip()]
                lb = [x.strip() for x in b.split("\n") if x.strip()]
                if len(la) == len(lb):
                    keep += [(strip(s), strip(t)) for s, t in zip(la, lb) if TEST[lang](strip(s))]
            if keep:
                f.write(json.dumps({"id": r["id"], "url": r["url"], "lines": keep}, ensure_ascii=False) + "\n")
    pq.unlink()


def similar(a, b):
    wa, wb = set(w.lower() for w in words(a)), set(w.lower() for w in words(b))
    return len(wa & wb) / max(1, min(len(wa), len(wb))) > 0.5


def rows(lang, raw):
    stubs, seen = 0, set()
    for line in gzip.open(raw / "lines.jsonl.gz", "rt", encoding="utf-8"):
        r = json.loads(line)
        site = r["url"].split("/")[2] if "//" in r["url"] else ""
        if SKIP_ALL.search(site) or SKIP[lang].search(site) or \
                ("wiki" not in site and (SKIP_ALL.search(r["url"]) or SKIP[lang].search(r["url"]))):
            continue
        g = "ft:" + r["id"].strip("<>").split(":")[-1][:8] + ":" + site
        for s, t in r["lines"]:
            k = re.sub(r"[^\w]+", " ", s.lower()).strip()
            if k in seen:
                continue
            stub = bool(STUB[lang].search(s))
            if stub and stubs >= 100:
                continue
            if not TEST[lang](s) or JUNK.search(s) or JUNK.search(t) or URLRE.search(s) or URLRE.search(t) \
                    or similar(s, t) or "[" in s:
                continue
            if re.search(r"(?i)\btranslat|note:|original text|sicilian|sardinian", t) and \
                    not re.search(r"(?i)tradu|sicil|sard", s):
                continue
            seen.add(k)
            stubs += stub
            yield lang, s, "en", t, "", 0, g


if __name__ == "__main__":
    for lang, (folder, name, _) in OUT.items():
        d = data_dir() / folder / name
        if "--download" in sys.argv:
            download(lang, d / "raw")
        write(d, rows(lang, d / "raw"))
