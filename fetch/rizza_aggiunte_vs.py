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
a line ("stra¬ pazzo") are joined, the c that the OCR reads as ^ or q ("^itrolu", "Luqia") is restored, entries
with a garbled headword ("£Ì£Ìara") are skipped, the usage labels ("(fig.)", "(scherz. o iron.)") and a few OCR splits
("A viri" for "Aviri") are mended, and the phrases whose Italian explains rather than translates (more than 2.5
times the words of the Sicilian, or listed in DEFINITIONS) are dropped. clean=0, group = headword. --download fetches the OCR text (gzipped) into raw/.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "aggiunte-vocabolariosiciliano"
POS = r"(?:v\.\s?(?:tr|intr|rifl)\.|n\.pr\.[mf]\.|scherz\.|s\.\s?[mf]\.|agg\.|avv\.|escl\.|inter\.|loc\.|pron\.|nella|\[)"
HEAD = re.compile(r"^([a-zàèéìòù’'^][\wàèéìòù’'^-]*)\s+" + POS)   # the OCR reads Rizza's c before i/e as ^ or q
BADHEAD = re.compile(r"^\S*[£?]\S*\s+" + POS)   # a headword the OCR mangled ("£Ì£Ìara s.f."): its phrases are skipped
Q = r"‘((?:[^‘’]|’(?=[\wàèéìòù]))+)’"      # an apostrophe inside the Italian ("dell’uomo") is not the close
DEFINITIONS = {"Pigghiari a unu sutt’ó novanta", "Ièssiri ó passu", "Parrari a caccarara", "Coddu i buttigghiuni",
               "Era beddu u puddisinu, vinni a latta e cci pisciò", "Testa brillanti o (g)luriusa",
               # the figurative sense with no literal link, an explanation, or a cut Italian
               "Iatta (iè)!", "Nun cci scassavi u patri rè picciriddi", "A pigghiata nun è fuzzusa",
               "Ièssiri coni ’a triricinu ammenz’ó crivu", "Cillitta spanata", "Cuccàrisi na pàgghia",
               "Acchianàri a santagnesa",
               "Ièssiri ró scògghiu", "Assittàrisi o mittìrisi a pignata i stratta", "Aviri u pisciaturi iàutu, vasciu",
               "Renti o rintuzza mandimi"}     # "mandimi": OCR of an unknown word
OCR = {"na picciotto": "na picciotta", "i cannimi": "i cannuni", "Surra !": "Surra!"}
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
            cur = [m.group(1).replace("^", "c"), line]
            ents.append(cur)
        elif BADHEAD.match(line):
            cur = None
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
        sc = re.sub(r"\s*\((?:fig|scherz|iron)[^)]*\)", "", sc)          # usage labels
        sc = re.sub(r"^A viri\b", "Aviri", sc.replace("F arisi", "Farisi").replace("a unii", "a unu"))
        sc = re.sub(r"q(?!u)", "c", sc)       # "Luqia", "piaqiri"
        for a, b in OCR.items():
            sc = sc.replace(a, b)
        sc, tr = sc.replace("Cc ’è", "Cc’è").strip(" .,"), re.sub(r",\s*detto d.*$", "", (lit or it)).strip(" .,")
        if sc in DEFINITIONS or len(tr.split()) > 2.5 * len(sc.split()):   # explained, not translated
            continue
        out.append((sc, tr))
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
