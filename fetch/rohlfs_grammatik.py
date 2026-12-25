"""Italo-Greek examples quoted with their translation in two works of G. Rohlfs published by the BAdW and
distributed as PDF under CC BY: "Historische Grammatik der unteritalienischen Gräzität" (Sitzungsberichte
1949,4, printed 1950) and "Neue Beiträge zur Kenntnis der unteritalienischen Gräzität" (Sitzungsberichte
1962,5), from the text layer of the PDFs.

    python fetch/rohlfs_grammatik.py <data> [--download]

Rohlfs cites the Greek of Bova ("bov.") and of the Terra d'Otranto ("otr.") in his transcription, each form
followed by its meaning in quotes, in Italian or in German: "bov. ipa tu filu 'dissi all'amico', to spiti
ene tu previteru 'la casa appartiene al prete', ... otr. ipe tis gineka 'disse alla donna'". A quoted
meaning is taken when the nearest dialect label before it, in the same sentence, is bov. or otr.; the
form is the text between the previous quote (or the label, or a bracket, colon or semicolon) and the
quote, without the place letters "(co, rf)" and the Greek etymon of the previous form. Pairs of one word
on both sides (the lexicon, which other sources give) are left out; so are forms that keep German words,
capitals other than Rohlfs' δ (read S by the OCR), digits, "<", other Greek letters or "y" (the OCR of
both χ and γ, which cannot be told apart), and alternatives ("oder"). In the German meanings the
letter-spacing of the PDF ("e r weiß", "G eld") is undone when the joined word occurs in the German text
of the books; meanings that keep a stray letter are dropped. pivot = it or de, from the words of the
meaning. The OCR has errors: clean=0, group = work and page.
"""
import collections, gzip, os, re, subprocess, sys, tempfile, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write  # noqa: E402
from _periodvocab import italian_lexicon  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
WORKS = {"005670405": "Rohlfs, Historische Grammatik 1950", "003204827": "Rohlfs, Neue Beiträge 1962"}
d = data_dir() / "griko/rohlfs-grammatik"

TAG = re.compile(r"(?<![\w.])(bov|otr|kal|kalabr|südkal|salent|südapul|lecc|tarent|neugr|griech|agr|altgr|"
                 r"lat|ital|mgr|byz|epir|kret|zak|alb|sizil|siz|neap|nap|ngr|dor|att|ion|kypr|pont|arom|rum|"
                 r"span|frz|prov|kors|sard|tosk|mittelgr|ksl|türk|kal\.-gr|cypr|maked|rhod|thrak|lesb|"
                 r"chiot|kephal|leuk|korf|sav|ven|it|vulg\.-?lat|mlat|alban|kerk)\.\s")
ABBR = set("vgl bzw usw ebd Anm etc bov otr lat ital neugr griech kal S s B z u a d o ib id Bd Jahrh Nr "
           "Aufl Ztschr Mon Morosi Pell Pellegrini Comp Comparetti Cass Cassoni Rohlfs EWUG HGG".split())
GERMAN = set("aber auch und oder wie man sagt sagen heißt heisst nicht noch nur schon sondern sowie "
             "ein eine einen der die das den dem des ist sind wird werden statt neben zu zum zur mit von "
             "im in bei für als so wo daß dass hier dort gegenüber gebraucht vgl ebenso ich du er es wir ihr sie "
             "mir dir mich dich ihn ihm uns euch sich was wer wem wen tun nach bis kein keine".split())
GREEK_OK = set("δθχγ")
LOOK = str.maketrans({"ά": "á", "έ": "é", "ί": "í", "ό": "ó", "ύ": "ú", "ε": "e", "ο": "o", "ι": "i",
                      "τ": "t", "κ": "k", "α": "a", "μ": "m", "ν": "v", "ρ": "p"})
UML = str.maketrans("äöüë", "âôûê")                     # the OCR of Rohlfs' circumflex
NAMES = {"Pètru", "Petru", "Petro", "Maria", "Mmaria", "Rokku", "Vlasi", "Vûa", "Vüa", "Martâna", "Martana",
         "Llucia", "Lucia", "Kristo", "Kristù", "Derento", "Derentô", "Lluppiu", "Roma", "Napuli", "Ntoni",
         "Mikeli", "Pasquale", "Vito", "Ntonio", "Antoni", "Ciccio", "Peppi", "Rocco", "Marina", "Andrea",
         "Andria", "Giuvanni", "Janni", "Sideroni", "Rifuδiu", "Calimera", "Kalimera", "Martano", "Zollino",
         "Sternatia", "Starnaìa", "Bova", "Rochudi", "Kalavrìa"}
ART = set("der die das den dem des ein eine einen einem il lo la le i gli un una uno l’ l'".split())
GER_LEX = collections.Counter()
SHORT = collections.Counter()                            # words of up to 3 letters of the other Griko sources
LEX = None


def raw(id_):
    return d / "raw" / f"{id_}.txt.gz"


def download():
    for id_ in WORKS:
        raw(id_).parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            pdf = os.path.join(tmp, "s.pdf")
            req = urllib.request.Request(f"https://publikationen.badw.de/de/{id_}/{id_}.pdf", headers=UA)
            with urllib.request.urlopen(req) as r, open(pdf, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            txt = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, check=True).stdout
        with gzip.open(raw(id_), "wb") as f:
            f.write(txt)


def pages(text):
    """(page, joined text) per page of the PDF: running heads dropped, words hyphenated at line end rejoined."""
    for n, pg in enumerate(text.split("\f"), 1):
        keep = []
        for l in pg.splitlines():
            s = l.strip()
            if len(s) < 70 and re.search(r"\d", s) and re.fullmatch(
                    r"([0-9oOlI ]{1,5}\s+)?[A-ZÄÖÜ][\w ,.()-]{2,60}?(\s+[0-9oOlI ]{1,5})?", s):
                continue                                 # "Syntax   205", "2 o6   Syntax"
            keep.append(l)
        t = "\n".join(keep)
        t = re.sub(r"(?<=\w)[\u00ad-]\s*\n\s*(?=\w)", "", t)
        t = re.sub(r"\s+", " ", t).replace("‘", "'").replace("’", "’")
        yield n, t


def sentence_end(seg):
    for m in re.finditer(r"(\S+)\. (?=[A-ZÄÖÜ])", seg):
        w = m.group(1).strip("(")
        if w not in ABBR and len(w) > 1 and not re.fullmatch(r"[A-Z][a-z]?", w):
            return True
    return False


def unspace(s):
    """Undoes the letter-spacing of the PDF in a German meaning: "e r weiß" -> "er weiß", "G eld" -> "Geld"."""
    ws = s.split(" ")
    out = []
    i = 0
    while i < len(ws):
        best = None
        for j in range(min(len(ws), i + 8), i + 1, -1):
            cand = "".join(ws[i:j])
            core = re.sub(r"^\W+|\W+$", "", cand)
            if any(len(re.sub(r"\W", "", w)) <= 2 for w in ws[i:j]) and GER_LEX[core] >= 2:
                best = (j, cand)
                break
        if best:
            w = best[1]
            for k in range(2, len(w) - 1):                 # "erwar" -> "er war"
                if GER_LEX[w[:k]] >= 20 and GER_LEX[w[k:]] >= 20 and GER_LEX[w] * 10 < min(GER_LEX[w[:k]], GER_LEX[w[k:]]):
                    w = w[:k] + " " + w[k:]
                    break
            out.append(w)
            i = best[0]
        else:
            out.append(ws[i])
            i += 1
    return " ".join(out)


def gloss(s):
    s = re.sub(r"\s*\u00ad\s*", "", s)
    s = re.sub(r"\s+", " ", s.replace("·", " ")).replace('"', "").replace("'", "’").strip(" ,;")
    s = re.sub(r"\s*(?<=\w)\d+$", "", s)
    ws = re.findall(r"[^\W\d_]+", s)
    if not ws or re.search(r"[\d\u0370-\u03ff<>=|■•£*^]", s):
        return None, None
    lw = [w.lower() for w in ws]
    if re.search(r"\(\w{1,3}(?:,\s?\w{1,3})*\)", s):     # place letters "(co)": a wrong match
        return None, None
    s = re.sub(r"\s+([?!])", r"\1", s)
    it = re.sub(r"[äöü]\b", lambda m: "àòù"["äöü".index(m.group())], s)   # "piü", "verrä": the OCR of à, ò, ù
    it = it.translate(str.maketrans("äöü", "aou"))                      # "quäle"
    iw = [w.lower() for w in re.findall(r"[^\W\d_]+", it)]
    caps = [w for i, w in enumerate(re.findall(r"[^\W\d_]+", it)) if i and w[0].isupper()]
    if not any(w in GERMAN for w in iw) and not any(GER_LEX[w] >= 5 for w in caps) and not any(c in it for c in "äöüßÄÖÜ") and sum(
            LEX[w] >= 3 for w in iw) >= len(iw) * 0.8 and sum(LEX[w] >= GER_LEX[w] for w in iw) >= len(iw) / 2:
        if any(len(w) == 1 and w not in "aeioè" for w in iw):
            return None, None
        return "it", it
    s = unspace(s)
    s = re.sub(r"\b(er|es|sie|ich|du|wir|ihr)(war|hat|ist|wird|würde|hatte|kann|wäre)\b", r"\1 \2", s)
    ws = re.findall(r"[^\W\d_]+", s)
    if any(len(w) == 1 for w in ws) or not (any(c in s for c in "äöüßÄÖÜ") or any(w.lower() in GERMAN for w in ws)
                                             or any(GER_LEX[w] >= 3 and not LEX[w.lower()] for w in ws)):
        return None, None
    return "de", s


def form(s):
    s = re.sub(r"^\s*\([^)]{0,25}\)\s*", "", s)          # place letters "(co, rf)"
    s = re.sub(r"\s*\([^)]{0,25}\)\s*$", "", s)
    s = re.sub(r"^(?:\S*[\u0370-\u03ff]\S*\s*)+", "", s)   # Greek etymon of the previous form
    s = s.strip(" ,;.")
    if not s or not s[0].isalpha() or "," in s or "—" in s or re.search(r"\b(?:bov|otr)\b|\d|[<>=*|■•£^\[\]{}/%'\"]|\boder\b|\bu\.\s|\by\w*|\w*y\b|y", s):
        return None
    if any(w.lower() in GERMAN - {"o", "a", "e"} or re.search(r"sch|ß|(seits|lich|ung|keit|heit)$", w)
           for w in re.findall(r"[^\W\d_]+", s)):
        return None
    s = re.sub(r"-?&-?", "θ", s).translate(LOOK).translate(UML)
    s = re.sub(r"\bS(?=[aeiouâêîôûàèìòùáéíóú])", "δ", s)  # Rohlfs' δ read as S at word start
    s = re.sub(r"(?<=[^\Waeiouâêîôûàèìòùáéíóún])d(?=[^\Waeiouâêîôûàèìòùáéíóúrdzj])", "á", s)   # "krdtima": krátima
    if re.search(r"(?<=[^\Waeiouâêîôûàèìòùáéíóúm])b(?![aeiouâêîôûàèìòùáéíóúrlb])", s):   # "Derentb": b for ò
        return None
    if any("Ͱ" <= c <= "Ͽ" and c not in GREEK_OK for c in s):
        return None
    if any(w[0].isupper() and w not in NAMES for w in re.findall(r"[^\W\d_]+", s)) or re.search(r"\w[A-Z]", s):
        return None
    if re.search(r"ii|cl", s) or any((len(w) == 1 and w not in "aeioèé") or (len(w) <= 3 and SHORT[w.lower()] < 3) for w in re.findall(r"[^\W\d_]+", s)):
        return None                                      # letter-spaced ("na filom m u"), "ii" for û, "cl" for d
    return s


def rows():
    global LEX
    LEX = italian_lexicon(d.parent.parent, [d])
    for f in d.parent.glob("*/pairs.tsv"):
        if f.parent != d:
            for line in open(f, encoding="utf-8"):
                p = line.split("\t")
                if p[0] == "grk":
                    SHORT.update(w for w in re.findall(r"[^\W\d_]+", p[1].lower()) if len(w) <= 3)
    texts = {id_: gzip.open(raw(id_), "rt", encoding="utf-8").read() for id_ in WORKS}
    for t in texts.values():                              # German words of the books' own prose
        GER_LEX.update(w for w in re.findall(r"[^\W\d_]{3,}", t) if not LEX[w.lower()] or w[0].isupper())
    for id_, work in WORKS.items():
        for page, t in pages(texts[id_]):
            for m in re.finditer(r"(?<!\w)'((?:[^'’]|(?<=\w)['’](?=\w)){2,90})’(?!\w)", t):
                pre = t[max(0, m.start() - 400):m.start()]
                tags = list(TAG.finditer(pre))
                if not tags or tags[-1].group(1) not in ("bov", "otr"):
                    continue
                seg = pre[tags[-1].end():]
                if sentence_end(seg):
                    continue
                b = max(max([q.start() for q in re.finditer(r"’(?=[\s,;.:)])", pre)] or [-1]), pre.rfind(":"), pre.rfind(";"), pre.rfind("("), pre.rfind(")"),
                        tags[-1].end() - 1)
                if pre.rfind("(") > b - 1 and pre.rfind("(") > pre.rfind(")") and pre.rfind("(") > tags[-1].end():
                    continue                              # inside an unclosed bracket: a reference
                f = form(pre[b + 1:] if b != pre.rfind(")") else pre[b + 1:])
                if not f:
                    continue
                piv, g = gloss(m.group(1))
                if not g or (len(f.split()) < 2 and len([w for w in g.split() if w.lower() not in ART]) < 2):
                    continue
                place = "Bova" if tags[-1].group(1) == "bov" else "Otranto"
                yield "grk", f, piv, g, "", 0, f"{work} p. {page} ({place})"


if __name__ == "__main__":
    if "--download" in sys.argv or not all(raw(i).exists() for i in WORKS):
        download()
    write(d, rows())
