"""Phrases of the Dictionnaire du patois valdôtain of Jean-Baptiste Cerlogne (Aoste, Imprimerie
catholique, 1907; Cerlogne died in 1910, public domain), from the OCR of the University of Toronto
scan on the Internet Archive. The dictionary translates into French, so the pivot is fr.

    python fetch/cerlogne_dictionnaire.py <data> [--download]

An entry is "headword, pos. French definition. examples", where an example is "patois phrase,
French phrase" and a long dash stands for the headword ("adeubé, v. Monder. — le tsou, approprier
les choux."). The phrase is the part before the comma that is patois, the French the part after it
that is French; the two are told apart by the vocabulary (the headwords of the dictionary and the
patois of the PatoisVdA tables against the French sides of the corpus) and by the spelling (patois
ts, dz, ë, final -à). Examples whose boundary is unclear, or with a sign of misreading (stray
letters, brackets, digits), are left out; the capital R read as E is restored when the word with R
is French and the word with E is not ("Eendre" -> "Rendre"). Headwords with their first French
equivalent go to lexicon.tsv (not read by the pipeline). The jargon list at the end is skipped.
"""
import collections, glob, gzip, os, re, sys, unicodedata, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
D = os.path.join(DATA, "francoprovenzale", "cerlogne-dictionnaire")
ID = "dictionnairedupa00cerluoft"
RAW = os.path.join(D, "raw", ID + ".txt.gz")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers={"User-Agent": UA})
    with gzip.open(RAW, "wb") as f:
        f.write(urllib.request.urlopen(req, timeout=120).read())

WORD = re.compile(r"[^\W\d_]+")
POS = (r"(?:v|V|sm|sf|s|smp|sfp|snip|adj|a<lj|aclj|adv|pp|prép|prep|conj|int|interj|pron|loc|art|num|sin|sra"
       r"|adj\.\s*et\s*s|v\.\s*n|v\.\s*a|v\.\s*pr|sm\.\s*et\s*f)\.")
HEAD = re.compile(r"^(\*\s*)?([a-zàâäéèêëïîôöüûç'][\wàâäéèêëïîôöüûç'’-]*(?: [\wàâäéèêëïîôöüûç'’-]+)?)"
                  r"(?:\s*=\s*[^,]{1,25})?\s*,?\s*(?:\([^)]{1,6}\)\s*)?(?:\d\.\s*)?" + POS)


def vocab():
    """French words (the French sides of the corpus) and patois words (PatoisVdA, Papanti)."""
    fr, frp = collections.Counter(), collections.Counter()
    for f in glob.glob(os.path.join(DATA, "*", "*", "pairs.tsv")):
        if os.path.dirname(f) == D:
            continue
        own = "patoisvda" in f or "papanti-frp" in f
        for line in open(f, encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) < 4:
                continue
            if p[2] == "fr":
                fr.update(w.lower() for w in WORD.findall(p[3]))
            if own and p[0] == "frp":
                frp.update(w.lower() for w in WORD.findall(p[1]))
    return {w for w, c in fr.items() if c >= 2}, set(frp)


def lines():
    out, on = [], False
    for l in gzip.open(RAW, "rt", encoding="utf-8", errors="replace"):
        l = " ".join(l.split())
        if not on:
            on = l.startswith("a, seconde personne")
        if on:
            if l.startswith("Voici quelques mots du jargon"):
                break
            out.append(l)
    return out


def entries():
    head, star, body, blank = None, False, [], True
    for l in lines():
        if not l or re.fullmatch(r"[—–\-\s\d]*\d[—–\-\s\d]*|\W{1,4}|[A-Z]|\w{1,2}", l):
            blank = True
            continue
        m = HEAD.match(l)
        if m and (blank or not body or re.search(r"[.!?)]\W*$", body[-1])):
            if head:
                yield head, star, " ".join(body)
            head, star, body = m.group(2), bool(m.group(1)), [l[m.end():]]
        elif head:
            body.append(l)
        blank = False
    if head:
        yield head, star, " ".join(body)


FR, PAT = vocab()
FR_FN = set("le la les du des un une il ils elle elles est sont qui que je tu nous vous on ne pas plus "
            "au aux ce cette ces son sa ses mon ma mes ton ta tes leur leurs dans pour par avec sans sur "
            "et ou mais quand comme bien très être avoir fait faire".split())
PAT_FN = set("lo dze te no vo l'est euna eun pà sen son i lé tsi dei avoué apré atò maque comme "
             "ren nen pa mi mè tè sé si sa noutro voutro llieu llie lliu ou dou".split())


def fix(s):
    """Capital R read as E, and a few signs of the OCR."""
    def r(m):
        w = m.group(0)
        alt = "R" + w[1:]
        return alt if alt.lower() in FR and w.lower() not in FR else w
    s = re.sub(r"\bE[a-zéèêàâôûî]+", r, s)
    s = s.replace("’", "'").replace("^", ",")
    return re.sub(r"\s+([,.;:!?])", r"\1", s)


def lang(part, hw):
    """+1 patois, -1 French, 0 unclear."""
    p = f = 0
    words = [w.lower() for w in re.findall(r"[^\W\d_]+(?:'[^\W\d_]*)?", part)]
    for w in words:
        b = w.split("'")[-1] or w
        if w in PAT_FN or w == hw:
            p += 2
        elif w in FR_FN:
            f += 2
        elif re.search(r"ts|dz|ë|[^aeiou]à$|ll[ie]|eu$|[^é]ye$", b):
            p += 1
        elif b in PAT and b not in FR:
            p += 1
        elif b in FR and b not in PAT and b not in HEADS_SET:
            f += 1
        elif b in HEADS_SET and b not in FR:
            p += 1
    if p >= 2 and f == 0:
        return 1
    if f >= 2 and p == 0:
        return -1
    return 0


BAD = re.compile(r"[\[\]{}<>|■•·*«»\"%$&#@~\\/=()°^]|\d|(?<![\w'])[b-zB-Z](?![\w'])|\w[A-ZÀ-Ý]|(?<!\w)[^\Waeiouyàâäéèêëïîôöüûœ\d]{2,}(?!\w)")
OCR = re.compile(r"ii|ç\b|(?<!\w)[BG]z|[^aeiou]s\b|ï|[a-z]{2}[bcdfghjklmnpqrtvwxz]{4}|rr|k|q(?!u)|[•·]", re.I)
ents = list(entries())
HEADS_SET = {unicodedata.normalize("NFC", h.lower()).split("-")[0] for h, _, _ in ents}
phr, lex = [], []
for head, star, body in ents:
    hw = unicodedata.normalize("NFC", head.lower()).replace("’", "'")
    base = hw.split("-")[0] if re.fullmatch(r"[^-]+-(?:a|e|ye|ya|ta|ra|ssa|ouse|eusa|tse|ia|ina)", hw) else hw
    body = re.sub(r"(\w)[-¬]\s+(\w)", r"\1\2", body)         # words cut at a line end
    body = unicodedata.normalize("NFC", fix(body))
    sents = [s.strip() for s in re.split(r"(?<=[.;!?])\s+(?=[—A-ZÀ-Ýa-zàâéèêëîôûç'])", body) if s.strip()]
    if not sents:
        continue
    # the definition: the first sentence; its first comma item is the equivalent of the headword
    d0 = sents[0].rstrip(".;").split(",")[0].strip()
    if (not star and "-" not in base and " " not in base and 1 <= len(d0.split()) <= 3
            and not BAD.search(d0) and not BAD.search(base) and not OCR.search(base)
            and not re.search(r"(?<!^)\b[A-ZÀ-Ý]", d0) and not re.match(r"(?i)(?:de|du|des|a|à|la|le|les|un|une)\b", d0)
            and all(w.lower() in FR for w in WORD.findall(d0))):
        lex.append(("frp", base, "fr", d0[0].upper() + d0[1:], "", 0, "cerlogne-voce"))
    for s in sents[1:]:
        s = s.rstrip(".;").strip()
        s = re.sub(r"^—\s*", base + " ", s)
        s = re.sub(r"(?<!\w)—\s*(?=,)", base, s)                # "... — , French"
        s = re.sub(r"(?<!\w)—\s*", base + " ", s)
        if s.count(",") < 1 or BAD.search(s) or re.search(r"\b(?:V|Prov|Ex|Syn)\b\.?", s):
            continue
        parts = [x.strip() for x in s.split(",")]
        k = 0
        while k < len(parts) - 1 and lang(parts[k], base) > 0:
            k += 1
        if k == 0 or k > 2 or lang(parts[k], base) >= 0:
            continue
        if any(lang(x, base) > 0 for x in parts[k:]):
            continue                                        # patois again after the French
        pat, fre = ", ".join(parts[:k]).strip(" .,:"), ", ".join(parts[k:]).strip(" .,:")
        pw, fw = WORD.findall(pat), WORD.findall(fre)
        if not (2 <= len(pw) <= 25 and 1 <= len(fw) <= 30) or pat.lower() == fre.lower():
            continue
        if len(fw) == 1 and len(pw) >= 3:
            continue                                        # one French word: a gloss, not the phrase
        if any(w.lower() not in FR for w in fw if len(w) > 2):
            continue                                        # French with a misread (or rare) word
        if re.search(r"(?<!^)\b[A-ZÀ-Ý]", pat):
            continue                                        # a capital inside the patois: misread
        if OCR.search(pat):
            continue                                        # u or n read as ii, dz as bz, ...
        stem = base[:3]
        if not any(w.lower().startswith(stem) for w in pw) and not any(
                w.lower()[:3] == stem for w in WORD.findall(s.split(",")[0])):
            continue                                        # the headword is not in the phrase: a dash lost
        phr.append(("frp", pat[0].upper() + pat[1:], "fr", fre[0].upper() + fre[1:], "", 0,
                    "cerlogne-" + (base[:1] or "x")))

write(D, phr)
os.replace(os.path.join(D, "pairs.tsv"), os.path.join(D, "pairs.tmp"))
write(D, lex)
os.replace(os.path.join(D, "pairs.tsv"), os.path.join(D, "lexicon.tsv"))
os.replace(os.path.join(D, "pairs.tmp"), os.path.join(D, "pairs.tsv"))
print(len(ents), "entries", len(phr), "phrases", len(lex), "headwords", file=sys.stderr)
