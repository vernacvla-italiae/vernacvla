"""Genoese words and locutions of I. G. Isola, "Voci e maniere genovesi nei classici italiani"
(Rivista ligure di scienze lettere ed arti 23, 1901, public domain), each with the Italian form
that Isola sets beside it, from the OCR of the scan on the Internet Archive.

    python fetch/isola_voci_genovesi.py <data> [--download]

Each entry is a paragraph "Genoese, Italian[, synonym] : « quotation from a classic »", e.g.
"A giornà d' ancheu, Alla giornata d' oggi : « ... »"; when the Genoese and the first Italian form
are separated by a full stop ("Aia. Aria, Aspetto") the stop is read as the comma. Only the first
Italian form is kept (the remark after it is dropped); cross references ("V."), the headings of
quoted verse and the bibliographic lines are left out. The OCR reads the Genoese ü as "ii", which
is restored; pairs with digits, runs of capitals or Isola's remarks on the sense ("Oltre il senso
proprio") are left out, other OCR errors are left, so the pairs are marked as not clean; group = the
Genoese form.
"""
import gzip, os, re, sys, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ligure", "isola-voci-genovesi")
URL = "https://archive.org/download/IsolaVociManiereGenovesi/IsolaVociManiereGenovesi_djvu.txt"
RAW = os.path.join(D, "raw", "isola_djvu.txt.gz")
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    data = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": UA})).read()
    with gzip.open(RAW, "wb") as f:
        f.write(data)

text = gzip.open(RAW, "rt", encoding="utf-8").read()
paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
paras = [re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", p) for p in paras]
HEAD = re.compile(r"([A-ZÀ-Ü][^,:;«»()]{0,70}?),\s*([A-ZÀ-Ü][^:;«»()]{0,90}?)\s*(?::|\.\s|\.$|«)")
# quoted authors and works that open a paragraph like an entry ("Cocchi, Le Pellegrine, IV, 4")
AUTHORS = {"genova", "cocchi", "cecchi", "cecciti", "boccaccio", "ariosto", "ciuo da pistoia", "dante",
           "petrarca", "sacchetti", "lasca", "varchi", "giusti", "firenzuola", "pulci", "berni"}
rows, seen = [], set()
for p in paras:
    m = HEAD.match(p)
    if not m:
        continue
    gen, it = m.group(1).strip(), m.group(2).strip()
    if gen.lower() in AUTHORS or re.search(r"\d|\b[IVX]+\b", it):
        continue
    if ". " in gen:                              # "Aia. Aria, Aspetto": the stop is the comma
        gen, first = gen.split(". ", 1)
        it = first + ", " + it
    it = re.split(r"\s*,\s*", it)[0].strip(" .")
    gen = gen.replace("ii", "ü").strip(" .")
    if len(it) < 3 or not gen or it.lower() == gen.lower() or re.match(r"(?:Nel|Per|Nello) ", gen):
        continue                                 # a cross reference, or Isola's remark on a sense
    if re.search(r"(?:àse|ase)$", it):           # a Genoese form on the Italian side
        continue
    if re.search(r"[^\w\s'’ ]|\d", gen + it) or re.search(r"[a-zà-ù][A-ZÀ-Ü]|[A-ZÀ-Ü]{2}", gen + " " + it):
        continue                                 # OCR noise
    if re.search(r"\bsenso\b|^Oltre\b", it):
        continue                                 # Isola's remark on the sense, not a gloss
    if len(gen.split()) > 8 or len(it.split()) > 10 or (gen, it) in seen:
        continue
    seen.add((gen, it))
    rows.append(["lij", gen, "it", it, "", "0", gen])

with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
