"""The idioms and proverbs of Sebastiano Rizza, Aggiunte al "Vocabolario siciliano" a cura di G. Piccitto, G. Tropea,
S.C. Trovato (May 2018; Sicilian of Siracusa and its province), each with Rizza's Italian, from the OCR of the PDF
on the Internet Archive (first published on his site digilander.libero.it/sicilia.cultura, now gone)
-> siciliano/rizza-aggiunte-vs.

    python fetch/rizza_aggiunte_vs.py <data> [--download]

An entry is "headword part-of-speech 'gloss'. Phrase 'translation'." with the headword shortened to its initial
inside the phrases ("abbucatu s.m. avvocato. A. ré causi pessi 'avvocaticchio, avvocato da strapazzo'"). A phrase
is a stretch that starts with a capital after a full stop and ends where the Italian in quotes begins; the
initial is expanded to the headword, and when Rizza gives the literal sense first ("[propr. 'fatti comprare da
chi non ti conosce'] 'vai a prendere in giro qualcun altro'") the literal one is taken. Words cut at the end of
a line ("stra¬ pazzo") are joined. clean=0, group = headword. --download fetches the OCR text (gzipped) into raw/.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "aggiunte-vocabolariosiciliano"
POS = r"(?:v\.\s?(?:tr|intr|rifl)\.|s\.\s?[mf]\.|agg\.|avv\.|escl\.|inter\.|loc\.|pron\.|nella|\[)"
HEAD = re.compile(r"^([a-zàèéìòù’'][\wàèéìòù’'-]*)\s+" + POS)
Q = r"‘((?:[^‘’]|’(?=[\wàèéìòù]))+)’"      # an apostrophe inside the Italian ("dell’uomo") is not the close
PHRASE = re.compile(r"(?:(?<=[.’]\s)|^)([A-ZÀ-Ú][^‘\[\]]{2,120}?)\s+(?:\[propr\.\s+" + Q + r"\]\s*)?" + Q)


def download(raw):
    raw.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                                         timeout=120).read()))


def entries(text):
    text = text[text.find("Lessico"):]
    ents, cur = [], None
    for line in text.split("\n"):
        line = " ".join(line.split())
        if not line or re.fullmatch(r"\d+|[A-Z]", line):
            continue
        m = HEAD.match(line)
        if m:
            cur = [m.group(1), line]
            ents.append(cur)
        elif cur:
            cur[1] = cur[1][:-1] + line if cur[1].endswith("¬") else cur[1] + " " + line
    return ents


def pairs(head, body):
    ini = head[0]
    abbr = re.compile(r"(?<![\wàèéìòù])([" + ini + ini.upper() + r"])\.(?=[\s,;?!]|$)")
    out = []
    for m in PHRASE.finditer(body):
        sc, lit, it = m.group(1).strip(), m.group(2), m.group(3)
        if not abbr.search(sc) or re.match(r"(?:Cfr|Anche|Il VS|V\.)\b", sc):
            continue
        sc = abbr.sub(lambda x: head.capitalize() if x.group(1).isupper() else head, sc)
        sc = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", sc))
        if re.search(r"[{}]|\w- \w|\(\w+\.\)", sc):       # OCR leftovers ("Num- màliri", "{iron.)")
            continue
        if re.search(r"\b[A-Z]\.?$", (lit or it).strip()):   # the Italian keeps an initial ("la barca di C.")
            continue
        out.append((sc.strip(" .,"), (lit or it).strip(" .,")))
    return out


if __name__ == "__main__":
    data = data_dir()
    out = data / "siciliano" / "rizza-aggiunte-vs"
    raw = out / "raw" / f"{ID}_djvu.txt.gz"
    if "--download" in sys.argv:
        download(raw)
    text = gzip.decompress(raw.read_bytes()).decode("utf-8")
    rows = [("scn", a, "it", b, "", 0, h) for h, body in entries(text) for a, b in pairs(h, body)]
    write(out, rows)
