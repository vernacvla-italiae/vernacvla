"""Vocabolario delle parole del dialetto napoletano, che più si scostano dal dialetto toscano (Napoli, Porcelli,
1789, 2 volumes; begun by Ferdinando Galiani and completed by the Accademici Filopatridi): each headword with its
first Italian equivalent ("Ammennola, mandorla", "Ammentecà, dimenticare"), from the OCR of two Google scans on the
Internet Archive (bub_gb_NxcJAAAAQAAJ, both volumes, and bub_gb_K7wRj7gjanMC, volume 2, read better).

    python fetch/galiani_vocabolario.py <data> [--download]

An entry is a line opening with the capitalised headword, a comma and the Italian ("Ammascare, comprendere,
v. annasare."); the Italian is cut at the first comma, full stop, semicolon, colon or bracket and must be 1 to 4
words, each found 3 times in the Italian side of the other sources. The entries then give etymologies and verses of
Cortese, Fasano, Capasso and the others without a translation, which are not used. A headword is kept only when its
first letter is the letter of the section (the most frequent first letter of the 15 candidates around it: a line
of the commentary can look like an entry) and each of its words (3 letters or more, accents ignored) occurs in the
Neapolitan side of the other nap sources or twice in the two scans: the OCR reads the long s as f ("Meffa") and
misreads many headwords; an f before c, p, q, t or a double f is read as s when only that
reading is a known Neapolitan word ("Pefcare", "Pescare"). Glosses cut before their end ("andar a") and
multi-word headwords not all found in the other sources are dropped. Cross references ("v. ...") and explanations ("dicesi", "voce", "lo stesso") are left
out. clean=0, group = headword.
"""
import collections, csv, gzip, os, re, sys, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
D = os.path.join(DATA, "napoletano", "galiani-vocabolario")
IDS = ("bub_gb_NxcJAAAAQAAJ", "bub_gb_K7wRj7gjanMC")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ENTRY = re.compile(r"^([A-Z][a-zàèéìòùáíóú']{2,20}(?: [a-zàèéìòùáíóú']{1,15}){0,2}) ?, ?([^,.;:(\n]{2,60})")
NOT_IT = re.compile(r"(?i)^(?:v\b|vedi|dicesi|dice|si dice|voce|lo stesso|detto|vale|val\b|e\b|o\b|ed\b|che\b|"
                    r"come\b|cioè|sorta|specie|nome|termine|frase|modo|aggiunto|add\b|verbo|del\b|della\b|dal\b|"
                    r"di\b|da\b|in\b|per\b|il\b|la\b|lo\b|le\b|gli\b|un\b|una\b|uno\b|quasi|forse|anche|ma\b)")


# headwords (and glosses) that the OCR misreads beyond the rule of longs(), as printed in bub_gb_NxcJAAAAQAAJ and
# bub_gb_K7wRj7gjanMC (checked on the page images, 25/12/2026): the long s inside a word (Quarajeſima), ſſ read as
# fl (Preſſa), and a few letters (Refuto, Sbanì, Storzare, the gloss fetta read as festa)
READ = {(h, i): (H, I) for h, i, H, I in [
    ("Quarajefima", "quaresima", "Quarajesima", "quaresima"), ("Spertofare", "bucare", "Spertosare", "bucare"),
    ("Rofecare", "rodere", "Rosecare", "rodere"), ("Mofa", "milza", "Mosa", "milza"), ("Fella", "festa", "Fella", "fetta"),
    ("Sbafa", "svanire", "Sbanì", "svanire"), ("Tellecufo", "risentito", "Tellecuso", "risentito"),
    ("Sanetufo", "salubre", "Sanetuso", "salubre"), ("Regnolufo", "piagnone", "Regnoluso", "piagnone"),
    ("Scofamente", "nascostamente", "Scosamente", "nascostamente"), ("Smeforato", "smisurato", "Smesorato", "smisurato"),
    ("Rèforvere", "risolvere", "Resorvere", "risolvere"), ("Sprefonare", "sprigionare", "Spresonare", "sprigionare"),
    ("Ssobbeflare", "rovinare", "Ssobbessare", "rovinare"), ("Prefla", "prescia", "Pressa", "prescia"),
    ("Refia", "arista", "Resta", "arista"), ("Refato", "rifiuto", "Refuto", "rifiuto"),
    ("Vefenterio", "dissenteria", "Vesenterio", "dissenteria"), ("Sforzare", "sgonfiare", "Storzare", "sgonfiare"),
    ("Serra ferra", "rumore", "Serra serra", "rumore")]}


def fold(w):
    return "".join(c for c in unicodedata.normalize("NFD", w.lower()) if unicodedata.category(c) != "Mn")


def longs(w):
    """The OCR reads the long s as f: "Pefcare" is "Pescare" when only the second is a known Neapolitan word."""
    if "f" not in w or NAP[fold(w)]:
        return w
    alt = re.sub(r"f(?=[cpqt])|ff", lambda m: "s" if m.group() == "f" else "ss", w)
    return alt if NAP[fold(alt)] else w


def nap_lexicon():
    c = collections.Counter()
    csv.field_size_limit(1 << 30)
    for f in sorted(os.listdir(os.path.join(DATA, "napoletano"))):
        p = os.path.join(DATA, "napoletano", f, "pairs.tsv")
        if f == "galiani-vocabolario" or not os.path.exists(p):
            continue
        with open(p, encoding="utf-8", errors="replace") as h:
            next(h, None)
            for line in h:
                c.update(fold(w) for w in WORD.findall(line.split("\t")[1]))
    return c


if "--download" in sys.argv:
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    for i in IDS:
        req = urllib.request.Request(f"https://archive.org/download/{i}/{i}_djvu.txt", headers=UA)
        gzip.open(os.path.join(D, "raw", i + ".txt.gz"), "wb").write(urllib.request.urlopen(req, timeout=300).read())

texts = [gzip.open(os.path.join(D, "raw", i + ".txt.gz"), "rt", encoding="utf-8", errors="replace").read()
         for i in IDS]
BOOK = collections.Counter(fold(w) for t in texts for w in WORD.findall(t))
NAP = nap_lexicon()
ITLEX = italian_lexicon(DATA, exclude=[D])

rows, seen = [], set()
for t in texts:
    cands = []
    for ln in t.splitlines():
        ln = " ".join(ln.replace("’", "'").split())
        m = ENTRY.match(ln)
        if m:
            cands.append((m.group(1), m.group(2).strip()))
    for k, (head, it) in enumerate(cands):
        window = collections.Counter(h[0] for h, _ in cands[max(0, k - 7):k + 8])
        if head[0] != window.most_common(1)[0][0]:
            continue
        if NOT_IT.match(it) or not 1 <= len(it.split()) <= 4 or not re.fullmatch(r"[a-zàèéìòù' ]+", it):
            continue
        if any(ITLEX[w.lower()] < 3 for w in WORD.findall(it)):
            continue
        if re.search(r"\b(?:a|al|alla|allo|ai|agli|di|da|dal|dai|de|del|della|in|con|colla|coll|per|e|o|nota|noto)$", it) or \
                re.search(r"^coll|\b[b-df-np-z]\b|\bdì\b|accento|coll\b|epiteto|\b(?:avv|add|agg|som|forra)\b", it):
            continue
        head = " ".join(longs(w) for w in head.split())
        words = [w for w in WORD.findall(head) if len(w) >= 3]
        if len(head.split()) > 1 and any(NAP[fold(w)] < 1 for w in words):
            continue
        if any(NAP[fold(w)] < 1 and BOOK[fold(w)] < 2 for w in words) or re.match(r"[A-Z][A-Z]|Uu|Vv", head):
            continue
        head, it = READ.get((head, it), (head, it))
        if fold(head) == fold(it) or head in seen:
            continue
        seen.add(head)
        rows.append(("nap", head, "it", it, "", 0, head.lower()))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
