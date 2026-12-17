"""Phrases of the Vocabolario parmigiano-italiano of Carlo Malaspina (Parma, Carmignani, 1856-1859, 4 volumes,
public domain), from the OCR of the Google scans on the Internet Archive.

    python fetch/malaspina.py [<data>] [--download]

A phrase of an entry is a paragraph of its own, written "Parmesan phrase. [Label.] Italian rendering. Comment."
("Parer 'na saraca. Esser magro allampanato", "Tirar l'acqua al so molén. Tirar l'acqua al suo mulino"); the pair
kept is the Parmesan phrase with the Italian up to the first full stop, semicolon, colon or bracket, after the
labels ("T. de' Giuoc.", "Fig.", "Prov."). Proverbs printed in small capitals are put in sentence case. Headwords,
cross references, explanations, Parmesan sides with words ending in -o or -e and pairs with misread words are left
out as described in _periodvocab.py: a Parmesan word is taken as misread when read fewer than 3 times in the 4
volumes, an Italian word when also read fewer than 3 times in the Italian side of the other sources of data/. A
one-word Italian that is the cognate of the first Parmesan word, an Italian equal to the Parmesan or with a word
cut by the OCR ("Gam' bo") is dropped too (good() below). On top of that (strict() below) every Italian word must
be in the Italian side of the clean sources of data/, a short word must be a function word, the Italian must not end
on a preposition or an article nor hold a label or an explanation ("Metaf", "come dicevano", "cioè"), a one-word
Italian of a longer Parmesan phrase is dropped (often the head noun, not a translation: "Canon del s'ciàr —
Condotto"), and every Parmesan word must be in the other Emilian sources of data/ or read 20 times in the book, a
short one in a list of Parmesan function words ("db", "Dbl", "puh" are misreadings). The OCR has errors, so the
pairs are not clean; group is the word of the phrase that matches the headword (the headwords in small capitals are
misread too: "RoGiT" for "Rógna"), empty when none does.
"""
import collections, csv, gzip, re, sys, pathlib, time, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon, pairs

# one Google scan per volume: A-C, D-L, M-R, S-Z
IDS = ["vocabolarioparm00malagoog", "vocabolarioparm03malagoog", "vocabolarioparm05malagoog",
       "vocabolarioparm04malagoog"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "malaspina"
OWN = [DATA / "emiliano" / "malaspina", DATA / "emiliano" / "foresti"]   # folders read by _periodvocab
RAW = [D / "raw" / f"{i}_djvu.txt.gz" for i in IDS]

if "--download" in sys.argv:
    RAW[0].parent.mkdir(parents=True, exist_ok=True)
    for i, path in zip(IDS, RAW):
        if path.exists():                             # resumable
            continue
        u = f"https://archive.org/download/{i}/{i}_djvu.txt"
        path.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))
        time.sleep(1)



def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if c.isalpha() and ord(c) < 128)


# words that end in an apostrophe in plain Italian ("d' aria", "all' erta", "de' piedi"); any other word followed
# by an apostrophe and a space is a word cut by the OCR ("Gam' bo", "Racco' gliere", "Sciala' quare")
ELIDED = set("d l s n c m t v un de ne che ch po pò be quest quell bell sant mezz tutt dell all nell sull dall "
             "coll pell tant quant grand a e i co pe da que mo fra su to ve gl tra anch com prim fòss foss accorr "
             "quand senz null alcun buon gran".split())


# a capital inside the Italian, not after a comma, "o", "e" or a preposition of a proper noun ("Acqua d' Aglio",
# "Carta di Londra", "Spennare o Spiumare")
MIDCAP = re.compile(r"(?<![,\s'’])(?<!\bo)(?<!\be)(?<!\bed)(?<!\bdi)(?<!\bdel)(?<!\bdella)(?<!\bla)(?<!\bda)"
                    r"\s+(?!Dio\b)[A-ZÀ-Ý]")


def good(d, i):
    """Drops a one-word Italian that is only the cognate of the first word of a longer phrase ("Testa del fus",
    "Testa"; often the head noun of the entry, not a translation), an Italian equal to the Parmesan, and an Italian
    with a word cut by the OCR at a line break ("Gam' bo", "Racco' gliere") or two renderings run together."""
    dw, iw = d.split(), i.split()
    if len(iw) == 1 and len(dw) >= 2 and plain(iw[0])[:3] == plain(dw[0])[:3]:
        return False
    if plain(d) == plain(i) or re.search(r"\w'$", i):            # "Ceruleo'": a word cut at the end of the line
        return False
    if MIDCAP.search(i):            # pieces of two renderings run together ("Buttar negl Rinfacciare")
        return False
    return not any(a.lower() not in ELIDED for a in re.findall(r"(\w+)' \w", i))


W = re.compile(r"[^\W\d_]+")
FUNC_IT = set("a e i o è ad ed od di da in su al ai il lo la le gli un uno una del dei della delle dello degli dal dai "
              "dalla nel nei nella nelle col coi con per tra fra che chi non ne ci si mi ti vi ma se no sì già più pel "
              "fa va do sa sta può ho ha mo tu io lui noi voi tal qual po me te sé".split())
END_BAD = set("a e i o di da in su con per tra fra il lo la le gli un uno una del dei della delle dello degli dal dalla "
              "nel nella col che al ai alla alle ed ad pel".split())
EXPL = re.compile(r"\b(?:come dic\w*|dett[oa]|cioè|si dice|dicesi|diconsi|vale|chiamasi|sorta|specie|ecc|per lo più|"
                  r"propriamente|metaf|fig|prov|scherz|iron|volg|dimin|accr|pegg|term|vezz)\b", re.I)
# Parmesan words of one or two letters
SHORT_PR = set("a d da la in el na un i il l di su al e dl so zo t an o ca de pe pr n om j ch s ha zò ai né co va "
               "li aj du dì fa è gh u ne do ci lu po pò me dà lì ce te là se ti sa sé ad dò sù mi vi sì".split())


def counts(data, side, keep):
    """Word counts of one side (1 = text, 3 = ref) of the rows that keep(folder, row) accepts, over data/."""
    c = collections.Counter()
    csv.field_size_limit(1 << 30)
    for f in pathlib.Path(data).glob("*/*/pairs.tsv"):
        if f.parent.resolve() in {o.resolve() for o in OWN}:
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            next(h, None)
            for line in h:
                p = line.rstrip("\n").split("\t")
                if len(p) >= 6 and keep(f.parent, p):
                    c.update(w.lower() for w in W.findall(p[side]))
    return c


def strict(d, i, freq, it_clean, emilian):
    """The tighter filter described above: Italian words in the clean sources, no cut or explaining Italian, no
    one-word Italian of a longer phrase, Parmesan words in the other Emilian sources or frequent in the book."""
    if re.search(r"\w[A-ZÀ-Ý]", d + " " + i) or EXPL.search(i):
        return False
    ws = [w.lower() for w in W.findall(i)]
    if not ws or ws[-1] in END_BAD or len(ws[-1]) == 1:
        return False
    if len(ws) == 1 and len(W.findall(d)) >= 2:
        return False

    def known(w):
        return (w in FUNC_IT or it_clean[w] >= 2 or "j" in w and known(w.replace("j", "i"))
                or re.search(r"[aei]r$", w) and it_clean[w + "e"] >= 2)     # "Tirar", "aver"
    if not all(known(w) if len(w) > 2 else w in FUNC_IT for w in ws):
        return False
    return all(w in SHORT_PR if len(w) <= 2 else emilian[w] >= 2 or freq[w] >= 20 for w in W.findall(d.lower()))


def group(d, h):
    """The word of the phrase with the first three letters of the headword as read, capitalized, or ""."""
    k = plain(h)[:3]
    m = [w for w in W.findall(d) if len(k) == 3 and plain(w)[:3] == k]
    return m[0][:1].upper() + m[0][1:] if m else ""


if __name__ == "__main__":
    texts = [gzip.decompress(p.read_bytes()).decode("utf-8", "replace") for p in RAW]
    lex = italian_lexicon(DATA, OWN)
    freq = collections.Counter(w.lower() for t in texts for w in W.findall(re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", t)))
    it_clean = counts(DATA, 3, lambda f, p: p[2] == "it" and p[5] == "1")
    emilian = counts(DATA, 1, lambda f, p: f.parent.name == "emiliano")
    write(D, (("eml", d, "it", i, "", 0, group(d, h)) for d, i, h in pairs(texts, 3, 3, lex)
              if good(d, i) and strict(d, i, freq, it_clean, emilian)))
