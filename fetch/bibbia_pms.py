"""La Bibia piemontèisa (pms.wikisource, CC BY-SA 4.0) aligned by verse with the Italian Riveduta 1927 (eBible.org VPL book codes, public domain)."""
import html, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

BOOKS = dict(x.split("=") for x in (
    "Genesi=GEN Surtia=EXO Levitich=LEV Levìtich=LEV Numeri=NUM Deuteronomi=DEU Deuteronòmi=DEU Giosue=JOS "
    "Giudes=JDG Rut=RUT 1Samuel=1SA 2Samuel=2SA 1Re=1KI 2Re=2KI 1Cronache=1CH 2Cronache=2CH Esdra=EZR "
    "Neemia=NEH Ester=EST Giob=JOB Salm=PSA Proverbi=PRO Coelet=ECC Cantich=SOL Isaia=ISA Geremia=JER "
    "Complente=LAM Esechiel=EZE Daniel=DAN Osea=HOS Gioel=JOE Amos=AMO Abdìa=OBA Giona=JON Michea=MIC "
    "Naum=NAH Abacuc=HAB Sofonia=ZEP Age=HAG Sacaria=ZEC Zacarìa=ZEC Malachia=MAL Maté=MAT Matè=MAT March=MAR Luca=LUK "
    "Gioann=JOH At=ACT Roman=ROM 1Corint=1CO 2Corint=2CO Galat=GAL Efesin=EPH Filipeis=PHI Colosseis=COL "
    "1Tessaloniceis=1TH 2Tessaloniceis=2TH 1Timot=1TI 2Timot=2TI Tito=TIT Filemon=PHM Ebreo=HEB Giaco=JAM "
    "1Pero=1PE 2Pero=2PE 1Gioann=1JO 2Gioann=2JO 3Gioann=3JO Giuda=JUD Arvelassion=REV").split())
VERSE = re.compile(r"\{\{\s*[Vv]erse\s*\|([^}]*)\}\}")


def book(title):
    parts = title.split("/")
    for p in (parts[-1], parts[-2] if len(parts) > 3 else ""):
        k = re.sub(r"\s+", "", re.sub(r"\s*\d+$", "", p)) if re.search(r"\D\s*\d+$", p) else p.replace(" ", "")
        if k in BOOKS:
            return BOOKS[k]


def plain(s):
    s = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"^=+.*?=+\s*$", "", s, flags=re.M)           # section headings
    s = re.sub(r"\[\[(?:File|Image|Category|Categoria):[^\]]*\]\]", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'{2,}", "", s)
    return html.unescape(s)


def pms_verses(pages):
    for title, p in pages.items():
        b = book(title)
        if not b:
            continue
        chunks = VERSE.split(p["text"])
        for params, body in zip(chunks[1::2], chunks[2::2]):
            kv = dict(x.split("=", 1) for x in params.split("|") if "=" in x)
            pos = [x for x in params.split("|") if "=" not in x]
            c, v = kv.get("chapter", pos[0] if pos else ""), kv.get("verse", pos[1] if len(pos) > 1 else "")
            if c.strip().isdigit() and v.strip().isdigit():
                yield (b, int(c), int(v)), plain(body)


d = data_dir() / "piemontese/bibbia"
ita = {}
for line in open(d / "raw/ita1927/ita1927_vpl.txt", encoding="utf-8"):
    m = re.match(r"(\w{3}) (\d+):(\d+) (.*)", line)
    if m:
        ita[(m[1], int(m[2]), int(m[3]))] = m[4]
pms = dict(pms_verses(json.load(open(d / "raw/pms_wikisource_bibia.json", encoding="utf-8"))))
print(len(pms), "pms verses,", sum(k in ita for k in pms), "matched", file=sys.stderr)
write(d, (("pms", t, "it", ita[k], "", 1, k[0]) for k, t in sorted(pms.items()) if k in ita))
