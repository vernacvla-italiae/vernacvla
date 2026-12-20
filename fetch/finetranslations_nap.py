"""FineTranslations (HF HuggingFaceFW/finetranslations, ODC-By 1.0), subset nap_Latn: FineWeb-2 web documents
that the language identifier took for Neapolitan, each translated into English by Gemma 3 27B chunk by chunk.
Synthetic English side, so clean=0.

    python fetch/finetranslations_nap.py <data> [--download]

The subset is a mixture (Neapolitan Wikipedia and Wikisource, song lyrics, plays, poems, but also Romanesco,
Tarantino, Apulian, Marchigiano, Sicilian and plain Italian), so a line is kept only if it is plainly
Neapolitan-like: at least 2 Neapolitan markers, one of them strong (the articles 'o, 'e, 'nu, 'na,
chistu/chella..., addò, aggio, pecché, cchiù, nuje, vuje, isso, songo, simmo, accussì, guaglione...), no
Romanesco marker (er, der, ner, je, sto, semo, mejo, fijo ...), no Apulian, Tarantino or Sicilian one (the
article u or 'u, jè, chidde, chiddu, idda, 'nta, sugnu ...), fewer Italian function words (il, gli, della,
questo, più, perché ...) than Neapolitan markers, 4 to 60 words, no chord names (song sites). A chunk gives
pairs line by line only when the original and the translation have the same number of non-empty lines.
The variety is nap unless the site is plainly from Abruzzo (abr: Vasto, Chieti, Francavilla ...), Molise
(mol: altosannio.it, Agnone, Termoli ...; the Capracotta literature site is mostly Neapolitan dialogue, so nap) or Basilicata (luc: albinopierro.it ...), by the site or, outside the wikis, by the page address
("dialetto-abruzzese", "proverbi/basilicata"); sites of the Marche, Rome,
Apulia, Calabria and Sicily, the Tarantino Wikipedia and translatewiki.net (in data/ from its own source) are
skipped, and so is www.ateatro.info (play scripts with the speaker's name and much Italian). Lines with a URL,
lines the model copied unchanged, translations that comment on the text ("Note:", "translation"), lyrics-site
metadata ("Letra", "Album", "Video") and wiki boilerplate are dropped, each dialect line is kept once, and at
most 100 Wikipedia stubs "X è nu comune ..." are kept. group = ft:<document id>:<site>.

--download fetches the parquet (402 MB; pyarrow 19 cannot read it, polars can), keeps in raw/lines.jsonl.gz
only the line pairs whose dialect side passes the marker test above (with the site and junk filters left to
the conversion), and deletes the parquet.
"""
import gzip, json, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://huggingface.co/datasets/HuggingFaceFW/finetranslations/resolve/main/data/nap_Latn/000_00000.parquet"
SKIP = re.compile(r"roa-tara|translatewiki|wikiplanet|ancona|fermo|fermani|larucola|marche|lucera|foggia|granatiero|"
                  r"gargano|manfredon|sipont|canosa|corato|gravina|bari|taranto|salent|lecce|otranto|pizzica|"
                  r"calabr|cosenza|corigliano|reggio|sicil|palermo|catania|rugantino|vignaclara|romasegreta|"
                  r"romasparita|roma-o-matic|poesieromanesche|trastevere|ceglie|lufaitare|centumcellae|accademiadellacrusca|"
                  r"lascienzacoatta|ellagadda|ateatro", re.I)
SITES = [("abr", re.compile(r"vasto|chieti|lanciano|pescara|teramo|abruzz|aquila|sulmona|ortona|francavilla|"
                            r"guardiagrele|atessa|majella|maiella", re.I)),
         ("mol", re.compile(r"molis|campobasso|isernia|altosannio|agnone|termoli|larino", re.I)),
         ("luc", re.compile(r"basilicat|lucania|talentilucani|potenza|matera|melfi|venosa|albinopierro|tursi|pignola", re.I))]
URLRE = re.compile(r"https?://|www\.|@|\.(?:com|it|org|eu|net)\b")
CHORD = re.compile(r"\b[A-G](?:m|7|m7|m6|6|9|#|b|maj7|dim|sus4?)+\b|\b(?:Do|Re|Mi|Fa|Sol|La|Si)(?:m|7|-)\b")
A = r"(?:(?<=[\s(«\"“])|^)['’‘]"   # an apostrophe that opens a word
NAP = re.compile(A + r"(?:o|e|a|nu|na|nce|stu|sta|sti|ste)(?=[\s,.!?;:])|\b(?:chist[aeiou]|chest[aeiou]|chill[aeiou]|"
                 r"chell[aeiou]|addò|aggio|pecché|cchiù|nuje|vuje|isso|songo|simmo|jamme|jammo|accussì|guagliò|"
                 r"guaglion[ei]|tenimmo|facimmo|putimmo|vulimmo|sapimmo|ammore|nisciuno|niente|sempe|quanno|"
                 r"comme|pure|mo|nun|ca)\b", re.I)
WEAK = {"niente", "sempe", "quanno", "comme", "pure", "mo", "nun", "ca", "ammore", "a"}  # also elsewhere
ROM = re.compile(r"(?:(?<=\s)|^)r(?=\s)|\b(?:er|der|ner|cor|sur|je|sto|'sto|semo|stamo|annamo|mejo|fijo|fija|fijio|vojo|quer|daje|"
                 r"mannaggia|ammazza|dàje|propio|un|dar|ar|ber|famo|noiartri|bbòno|bbòni)\b", re.I)
SOUTH = re.compile(r"(?:(?<=\s)|^)['’‘]?[uU](?=\s)|\b(?:jè|jndr\w*|chidd[eiu]|chedd[eiu]|jidd[eiu]|idd[aiu]|nta|"
                   r"nni|ccu|sugnu|semu|unni|picchì|nenti|ijə|jə|stonne|uagnò|addà)\b", re.I)
ITA = re.compile(r"\b(?:il|gli|della|delle|degli|dello|nella|nelle|questo|questa|quello|quella|perché|più|sono|non|"
                 r"del|nel|anche|così|essere|hanno|molto|sempre|quando|come|uno|una|mio|mia)\b", re.I)


def words(s):
    return re.findall(r"[^\W\d_]+", s)


def neapolitan(s):
    n = len(words(s))
    if n < 4 or n > 60:
        return False
    m = [x.lower().strip("'’‘") for x in NAP.findall(s)]
    strong = [x for x in m if x not in WEAK]
    return len(m) >= 2 and len(strong) >= 1 and not ROM.search(s) and not SOUTH.search(s) \
        and 2 * len(ITA.findall(s)) <= len(m) and "|" not in s


def strip(s):
    s = s.replace("\\'", "'").replace('\\"', '"')
    return re.sub(r"^\s*(?:[-*•>]\s+|#+\s+|\d+[.)]\s+)", "", s).replace("**", "").replace("__", "").strip()


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    pq = raw / "nap_Latn.parquet"
    if not pq.exists():
        req = urllib.request.Request(URL, headers=UA)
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
                    keep += [(strip(s), strip(t)) for s, t in zip(la, lb) if neapolitan(strip(s))]
            if keep:
                f.write(json.dumps({"id": r["id"], "url": r["url"], "lines": keep}, ensure_ascii=False) + "\n")
    pq.unlink()


def similar(a, b):
    wa, wb = set(w.lower() for w in words(a)), set(w.lower() for w in words(b))
    return len(wa & wb) / max(1, min(len(wa), len(wb))) > 0.5


JUNK = re.compile(r"(?i)\b(?:letra|lyrics|video|album|singole|test[oi])\b|read more|continua a leggere|\[…\]|"
                  r"categoria cuntiene|paggene ca se cullegano|chello ca verite ncopp|ndirizzo ip|utente anonim|"
                  r"paggena d'utente|\bconf\.")
STUB = re.compile(r"è nu comune\b")


def rows(raw):
    town = 0
    seen = set()
    for line in gzip.open(raw / "lines.jsonl.gz", "rt", encoding="utf-8"):
        r = json.loads(line)
        site = r["url"].split("/")[2] if "//" in r["url"] else ""
        if SKIP.search(site):
            continue
        where = site if re.search(r"wiki", site) else r["url"]     # the page path too ("proverbi/abruzzo")
        lang = next((c for c, rx in SITES if rx.search(where)), "nap")
        g = "ft:" + r["id"].strip("<>").split(":")[-1][:8] + ":" + site
        for s, t in r["lines"]:
            k = re.sub(r"[^\w]+", " ", s.lower()).strip()
            if k in seen:                            # boilerplate and lines repeated across pages, once
                continue
            if STUB.search(s):
                if town >= 100:                      # hundreds of Wikipedia stubs with the same sentence
                    continue
            if JUNK.search(s) or JUNK.search(t) or not neapolitan(s) or URLRE.search(s) or URLRE.search(t) or CHORD.search(s) or similar(s, t):
                continue
            if re.search(r"(?i)\btranslat|note:|original text|neapolitan", t) and \
                    not re.search(r"(?i)traduc|traduz|napul|napol", s):
                continue
            seen.add(k)
            town += bool(STUB.search(s))
            yield lang, s, "en", t, "", 0, g


if __name__ == "__main__":
    d = data_dir() / "napoletano" / "finetranslations-nap"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))
