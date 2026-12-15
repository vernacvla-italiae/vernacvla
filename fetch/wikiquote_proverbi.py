"""Proverbs of the varieties of Italy on it.wikiquote (pages "Proverbi <demonym>", CC BY-SA 4.0), each
with the Italian translation given by the page. These pages are also the source of DiPRomIt (Errico,
Ramponi, Tonelli, Jezek, CLiC-it 2026), which is distributed only on request.

    python fetch/wikiquote_proverbi.py <data> [--download]

A proverb is a list item "*'''dialect'''" and its translation the first following line ":''Italian''"
or "::''Italian''" before the next item; variants (":Variante: '''...'''"), explanations
({{spiegazione|...}}) and proverbs without a translation are left out. --download fetches the wikitext
of every page (one request a second) into raw/. Pages of Tuscan, of non-Romance minorities (arbëreshe,
walser) and of varieties outside Italy (cannois, romanci) are not used; "Proverbi veneziani" has no
translations and "Proverbi palermitani" gives the Italian first, so both yield nothing.
"""
import os, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = {  # page: code (the place, when the demonym is not obvious, in the comment)
    "abruzzesi": "abr", "alatrensi": "cit",  # Alatri (Frosinone)
    "aliminusani": "scn",  # Aliminusa (Palermo)
    "bergamaschi": "lmo_east", "bisiachi": "vec", "bolognesi": "eml",
    "bonifacini": "lij",  # Bonifacio, the Ligurian enclave of Corsica
    "bresciani": "lmo_east", "brianzoli": "lmo", "caggianesi": "nap",  # Caggiano (Salerno)
    "calabresi": "cal", "calitrani": "nap",  # Calitri (Avellino)
    "campani": "nap", "camuni": "lmo_east", "catanzaresi": "cal", "corsi": "cos", "ferraresi": "eml",
    "filadelfiesi": "cal",  # Filadelfia (Vibo Valentia)
    "friulani": "fur", "gaetani": "nap", "genovesi": "lij", "gravinesi": "apu", "grecanici": "grk",
    "griki": "grk", "istriani": "vec", "leccesi": "sal", "liguri": "lij", "lodigiani": "lmo",
    "lombardi": "lmo", "lucani": "luc", "mantovani": "eml", "marchigiani": "cit", "milanesi": "lmo",
    "modenesi": "eml", "molisani": "mol", "monferrini": "pms", "napoletani": "nap", "palermitani": "scn",
    "paretesi": "nap",  # Parete (Caserta)
    "parmigiani": "eml", "pazzanesi": "cal",  # Pazzano (Reggio Calabria)
    "piemontesi": "pms", "procidani": "nap", "pugliesi": "apu", "reggini": "cal", "romagnoli": "eml",
    "romani": "cit", "salentini": "sal", "sangiorgesi": "lmo",  # San Giorgio su Legnano
    "sardi": "srd", "siciliani": "scn", "spezzini": "lij", "tarantini": "apu",
    "teggianesi": "nap",  # Teggiano (Salerno)
    "umbri": "cit", "valtellinesi": "lmo", "veneti": "vec", "veneziani": "vec",
}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()


def plain(s):
    s = re.sub(r"(?s)<ref[^>/]*/>|<ref[^>]*>.*?</ref>", "", s)
    s = re.sub(r"\{\{spiegazione\|[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^{}|]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]*>|'''?", "", s)
    s = s.replace(" | ", " / ")
    return " ".join(s.split()).strip(" .,;:").strip()


def pairs(text):
    """(dialect, Italian) of a page."""
    dial = None
    for line in text.split("\n"):
        line = line.strip()
        if line.startswith("*"):
            m = re.match(r"\*+\s*'''(.+?)'''", line)
            dial = plain(m.group(1)) if m else None
        elif dial and re.match(r":+\s*''[^']", line):
            yield dial, plain(re.sub(r"^:+\s*", "", line))
            dial = None
        elif not line.startswith(":"):
            dial = None


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "wikiquote-proverbi"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for p in PAGES:
            t = urllib.parse.quote(f"Proverbi_{p}")
            (raw / f"Proverbi {p}.txt").write_bytes(get(f"https://it.wikiquote.org/w/index.php?title={t}&action=raw"))
            time.sleep(1)
    rows = []
    for p, code in PAGES.items():
        f = raw / f"Proverbi {p}.txt"
        if not f.exists():
            continue
        for d, i in pairs(f.read_text(encoding="utf-8")):
            if re.search("[Ͱ-Ͽ]", d):  # Griko or Grecanico in Greek script
                continue
            rows.append((code, d, "it", i, "", 0, p))
    n = write(out, rows)
    print(sum(n.values()), "pairs ->", out / "pairs.tsv")
