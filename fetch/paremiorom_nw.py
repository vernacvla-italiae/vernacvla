"""Weather proverbs of north-western Italy and Italian Switzerland in ParemioRom (Paremiologia romànica: refranys
meteorològics i territori, Secció de Filologia Romànica, Universitat de Barcelona), each with the gloss of its
sheet when the gloss is Italian or English.

    python fetch/paremiorom_nw.py <data> [--download]

The categories read are Ligurian (lij), Piedmontese (pms), Lombard of Lombardy and Lombard of Switzerland (lmo;
lmo_east when the place is in the provinces of Bergamo, Brescia or Cremona or in Valcamonica), Franco-Provençal
of Italy (frp) and Occitan, of which only the sheets placed in Italy are kept (oci_alp; the Occitan of Guardia
Piemontese in Calabria is left out). The sheets of the Lombard of Switzerland often have a German gloss and
those of Occitan a French one or none: such sheets are left out, since only Italian and English are pivots
here; the Spanish literal translation of every sheet is not used. Sheets whose comment says that the gloss is
not a translation are left out, and the gloss is cleaned as in paremiorom_puglia_calabria.py (whose helper
functions are imported). clean=0; group = place. --download fetches the lists and the sheets (one request a
second) into raw/ as one gzipped JSON line a sheet; it resumes where it stopped.
"""
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from paremiorom_puglia_calabria import BASE, get, text, field, clean, CITE, BAD

CATS = {"ligurian": "lij", "piedmontese": "pms", "lombard-italian-region-lombardy": "lmo",
        "lombard-switzerland": "lmo", "franco-provencal-italy": "frp", "occitan": "oci_alp"}
D = data_dir() / "comuni" / "paremiorom-nw"
RAW = D / "raw" / "sheets.jsonl.gz"
EAST = re.compile(r"\b(Bergamo|Brescia|Cremona|Crema|Valcamonica|Val Camonica|Camonica|Seriana|Brembana)\b")
ITALY = re.compile(r"\bItaly\b|\bItalia\b|Piedmont|Piemonte|Cuneo|Turin|Torino")
IT_WORDS = re.compile(r"(?i)\b(il|la|lo|le|gli|di|del|della|che|non|è|e|in|con|per|un|una|si|se|quando|chi)\b")
EN_WORDS = re.compile(r"(?i)\b(the|of|and|is|when|if|will|to|be|with|there|you|are)\b")
OTHER = re.compile(r"(?i)\b(der|die|das|und|ist|nicht|wenn|le|les|est|du|des|quand|il fait|pas|y|el|los|las|cuando)\b")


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
            done.add(u)


def pivot(gloss):
    """'it', 'en' or None (German, French, Spanish glosses)."""
    it, en, other = (len(r.findall(gloss)) for r in (IT_WORDS, EN_WORDS, OTHER))
    if it > en and it >= other:
        return "it"
    if en >= 2 and en > it and en > other:
        return "en"
    return None


def rows():
    seen = set()
    for l in gzip.open(RAW, "rt", encoding="utf-8"):
        r = json.loads(l)
        if r["url"] in seen:
            continue
        seen.add(r["url"])
        lines = r["lines"]
        try:
            dial = clean(lines[lines.index("Language or variety") - 1])
        except ValueError:
            continue
        comment = field(lines, "Comments") if "Comments" in lines else ""
        if BAD.search(comment) or "Gloss" not in lines:
            continue
        territory = field(lines, "Territory")
        lang = CATS[r["cat"]]
        if lang == "oci_alp" and (not ITALY.search(territory) or "Calabria" in territory or "Guardia" in territory):
            continue
        if lang == "lmo" and EAST.search(territory + " " + comment):
            lang = "lmo_east"
        gloss = clean(CITE.sub("", field(lines, "Gloss")))
        if "(" not in dial:
            gloss = " ".join(re.sub(r"\([^()]*\)", "", gloss).split()).replace(" .", ".").replace(" ,", ",")
        gloss = re.sub(r"\.{2}$", ".", gloss)
        if not gloss or not dial or "añade" in gloss:
            continue
        piv = pivot(gloss)
        if not piv:
            continue
        place = territory.split(",")[0].strip().rstrip(".") or r["cat"]
        yield lang, dial, piv, gloss, "", 0, place


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
