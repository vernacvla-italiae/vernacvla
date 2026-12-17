"""Headwords and locutions of the Greek of Calabria (Bova, Roghudi, Gallicianò...) with their Italian
glosses, from the "Lessico Karanastasis - Lemmario generale (greco-calabro/italiano)", transcription
and translation by Pasquale Casile, PDF published by the Interdisziplinäres Zentrum ITZ of the
University of Trier among the materials of its Greko course.

    python fetch/karanastasis_casile.py <data> [--download]

Each entry gives the headword in Greek letters, its Latin transcription in brackets and the Italian
senses separated by semicolons ("γαλατσίδα ἡ [γalatsíδa i] sonco, cicerbita (...)"). The Latin
transcription is taken (the article after nouns, "tò", "i", "o", is dropped) with the first item of
each of its first 3 senses, without the grammatical label and the remarks in parentheses; locutions
quoted inside an entry with their own transcription ("[katá 'δe cè kataci͂] di qua e di là") give a
pair each. Cross-references ("vd. il l."), affixes and place names are left out. The transcription
keeps the letters γ, δ, θ and ḍḍ of the source.
group = lemma | locuzione. clean=0.

--download fetches the PDF, keeps only its text (pdftotext -raw) gzipped in raw/, and deletes the PDF.
"""
import gzip, os, re, unicodedata, subprocess, sys, tempfile, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "griko", "karanastasis-casile")
RAW = os.path.join(D, "raw", "lemmario.txt.gz")
URL = "https://www.uni-trier.de/fileadmin/forschung/ITZ/IZT_GREKO_Lemmario_Karanastasis.pdf"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "l.pdf")
        with open(pdf, "wb") as f:
            f.write(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
        subprocess.run(["pdftotext", "-raw", pdf, os.path.join(tmp, "l.txt")], check=True)
        with open(os.path.join(tmp, "l.txt"), encoding="utf-8") as f, gzip.open(RAW, "wt", encoding="utf-8") as g:
            g.write(f.read())
    time.sleep(1)

GREEK = re.compile(r"[Ͱ-Ͽἀ-῿]")
HEADER = re.compile(r"Lemmario Karanastasis\s*\(greco-calabro/italiano\)")
LABEL = re.compile(r"^(?:\((?:[^()]*)\)\s*|(?:sost|agg|avv|escl|cons|interiez|iteriez|prep|cong|pron|"
                   r"part|num|pref|art|v|tr|intr|rifl|impers|m|f|n|pl|sing|inv)\.\s*)+")


def entries(text):
    cur = None
    for line in text.split("\n"):
        line = HEADER.sub(" ", line).strip()
        if not line or re.fullmatch(r"\d+", line):
            continue
        head = line.split("[", 1)[0].lstrip("◊ ").strip()
        # a new entry: Greek letters (the source mixes in g, b, d, ḍ) before the first bracket
        if "[" in line and head and GREEK.search(head) and not re.search(r"[a-ce-fh-zA-Z]", head):
            if cur:
                yield cur
            cur = line.lstrip("◊ ")
        elif cur:
            cur += " " + line
    if cur:
        yield cur


def clean_gloss(g):
    g = re.sub(r"\([^()]*\)", " ", g).replace(")", " ").replace("(", " ")
    g = re.sub(r"[“”\"]", "", g).replace("’", "'")
    g = re.split(r"\.\s+(?=[A-ZÀ-Ý])", g)[0]
    g = LABEL.sub("", g.strip())
    return " ".join(g.split()).strip(" ,.:")


def ok_gloss(g):
    return g and not GREEK.search(g) and max(len(w) for w in g.split()) <= 15 and not re.match(r"(?:dal|dalla|dallo|der|cfr|lat|gr)\b", g) and "[" not in g and "vd." not in g and len(g.split()) <= 6 \
        and re.search(r"[a-zà-ù]", g) \
        and not re.search(r"\w\.\w|aplologia|\b(?:agg|sost|avv)\.", g) \
        and not re.search(r"\b(?:il|lo|la|i|gli|le|un|uno|una|di|del|della|a|al|alla|da|in|con|per|su|e|o|che)$", g)


def tr(t):
    return " ".join(unicodedata.normalize("NFC", t).replace("’", "'").split())


rows = []
for e in entries(gzip.open(RAW, "rt", encoding="utf-8").read()):
    m = re.match(r"(?P<gr>[^\[]+?)\s*\[(?P<tr>[^\]]+)\]\s*(?P<rest>.*)$", e)
    if not m:
        continue
    gr, head, rest = m["gr"], tr(m["tr"]), m["rest"]
    heads = [head]
    while rest.startswith("&"):                     # variants: "α"βουρο [ávuro] & α"γρο [ágro] ..."
        v = re.match(r"&\s*[^\[]*\[([^\]]+)\]\s*", rest)
        if not v:
            break
        heads.append(tr(v[1]))
        rest = rest[v.end():]
    if len(gr.split()) >= 2:                        # the article after a noun: "γάλα τὸ [γála tò]"
        heads = [re.sub(r"\s+(?:t[òóo]|t[àáa]|[iìí]|[oòó]|[eèé])$", "", h) for h in heads]
    if (rest.startswith(",") and "vd." in rest[:12]) or re.match(r"\s*(?:pref|suff|desin|protetica)", rest) \
            or any(h.startswith("-") or h.endswith("-") for h in heads) or "topon." in rest.split(";")[0]:
        continue
    senses = rest.split(";")
    first = [clean_gloss(re.split(r"\[|" + GREEK.pattern, s)[0]).split(",")[0].strip() for s in senses[:3]]
    for h in heads:
        rows += [("grk", h, "it", g, "", 0, "lemma") for g in first if ok_gloss(g)]
    for s in senses:                                # locutions quoted with their own transcription
        ms = list(re.finditer(r"\[([^\]]+)\]\s*([^\[]*)", s))
        for lm in ms:
            g = re.split(GREEK.pattern + r"|\(=|vd\.", lm[2])[0]
            if "topon." in g:
                continue
            g = clean_gloss(g).split(",")[0].strip() if len(lm[1].split()) == 1 else clean_gloss(g).strip(" ,")
            loc = re.sub(r"\s+(?:t[òóo]|t[àáa]|[iìí]|[oòó]|[eèé])$", "", tr(lm[1]))
            if ok_gloss(g) and loc not in heads and not re.fullmatch(r"[A-ZÁ-Ú]\S*", loc):
                rows.append(("grk", loc, "it", g, "", 0, "locuzione"))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
