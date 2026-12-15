"""Shared reader of the 19th-century dictionaries that write a phrase as a paragraph "Dialect phrase. Italian
rendering. Comment." (Malaspina, Foresti, Cherubini), from the OCR of the Internet Archive scans.

pairs(texts, ...) yields (dialect phrase, first Italian rendering, headword). The Italian goes up to the first full
stop, semicolon, colon or bracket, after the labels ("T. de' Giuoc.", "Fig.", "Prov."). Headwords (one word, or a
part of speech after the first full stop), cross references ("V. ..."), explanations ("Si dice", "Vale"), dialect
sides with words ending in -o or -e (Emilian drops them: such a side is Italian) and pairs with misread words are
left out. A dialect word of 3 letters or more is taken as misread when read fewer than `dial_min` times in the
book(s); an Italian word when read fewer than `it_min` times in the book(s) and, if `lexicon` is given, fewer than 3
times in the Italian side of the other sources (one such word is allowed in an Italian side of 4 words or more). The lexicon of the
other sources leaves out the folders of these dictionaries, so the result does not depend on the order of the runs.
"""
import collections, csv, re
from pathlib import Path

WORD = re.compile(r"[^\W\d_]+")
JOIN = re.compile(r"(\w)[-¬]\s*\n\s*(\w)")            # words cut at the end of a line
POS = re.compile(r"^[^.]{1,30}\.\s+(?:s\.|add\.|v\.|avv\.|n\.|prep\.|interj|cong|pron|part|art|m\.\s*avv|p\.\s*pass)",
                 re.I)
LABEL = re.compile(r"^(?:T\.\s+(?:de[l'i]*|d'|di|dei|degli)\s*[^.]{1,12}\.(?:\s+di\s+[^.]{1,10}\.)?|Fig\.|Prov\.|"
                   r"Met\.|Scherz\.|Iron\.|Detto\s+fig\.|Basso|Volg\.|Modo\s+basso\.?|Furb\.|Contad\.|Ant\.|"
                   r"\(T\.[^)]{1,20}\)\.?)\s*", re.I)
NOT_IT = re.compile(r"(?:V|Y|Vale|Vedi|Si dice|Dicesi|Detto|Lo stesso|Cioè|Sorta|Specie|Per|Modo|Così|Cosi|Art|"
                    r"Esclam|Frase|Verb|Add|Basta|Term|Figurat|Fig)\b|T'")


def italian_lexicon(data, exclude=()):
    """Word counts of the Italian side (pivot it) of every pairs.tsv under data/ but those of the folders exclude
    (the source being built, so that its own earlier output does not vouch for its words)."""
    exclude = {Path(e).resolve() for e in exclude}
    c = collections.Counter()
    csv.field_size_limit(1 << 30)
    for f in Path(data).glob("*/*/pairs.tsv"):
        if f.parent.resolve() in exclude:
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            next(h, None)
            for line in h:
                p = line.rstrip("\n").split("\t")
                if len(p) >= 4 and p[2] == "it":
                    c.update(w.lower() for w in WORD.findall(p[3]))
    return c


def units(text):
    """Paragraphs: a line opening with a capital after a line ending a sentence starts a new one."""
    text = JOIN.sub(r"\1\2", text).replace("*", "'")
    cur = ""
    for l in text.splitlines():
        l = " ".join(l.split())
        if not l or re.fullmatch(r"\W*\d*\W*|[A-Z]{1,3}|\W*[A-Za-z]{1,3}\W*", l):    # page numbers, running heads
            if cur:
                yield cur
            cur = ""
            continue
        if re.match(r"^[A-ZÀ-Ý]", l) and (not cur or re.search(r"[.!?]$", cur)):
            if cur:
                yield cur
            cur = l
        else:
            cur = (cur + " " + l).strip()
    if cur:
        yield cur


def pairs(texts, dial_min=3, it_min=3, lexicon=None):
    freq = collections.Counter(w.lower() for t in texts for w in WORD.findall(JOIN.sub(r"\1\2", t)))

    def misread(s, italian=False):
        ws = [w.lower() for w in WORD.findall(s) if len(w) >= 3]
        if italian:
            unk = sum(freq[w] < it_min and (lexicon is None or lexicon[w] < 3) for w in ws)
            return unk > (1 if len(ws) >= 4 else 0)
        return any(freq[w] < dial_min for w in ws)

    for t in texts:
        head = ""
        for u in units(t):
            if POS.match(u):
                head = u.split(".")[0]
                continue
            m = re.match(r"^([^.!?;:()]{3,80}?[.!?])\s+(.*)$", u)
            if not m:
                continue
            d, rest = m[1].rstrip(".").strip(" ,"), m[2]
            if len(WORD.findall(d)) == 1:
                head = d
                continue
            while LABEL.match(rest):
                rest = LABEL.sub("", rest, count=1)
            it = re.split(r"(?<=[^A-Z])\.\s|;|\(|:", rest + " ")[0].strip(" .,")
            it = re.sub(r"(?:,?\s+(?:Fig|ecc|Prov|Met))+$", "", it)
            if d.isupper():
                d = d.capitalize()                   # proverbs in small capitals
            if not d[:1].isupper() or re.search(r",\s*[^\W\d_]{1,4}$|\b(?:Add|Sost|fem|masc|Verb|Yerb|metaf|Fig|Term)\b", d):
                continue
            if not it[:1].isupper() or NOT_IT.match(it):
                continue
            nd, ni = len(WORD.findall(d)), len(WORD.findall(it))
            if not (2 <= nd <= 20 and 1 <= ni <= 25) or ni == 1 and len(it) < 4:
                continue
            if any(len(w) >= 4 and w[-1] in "oe" for w in WORD.findall(d.lower())):
                continue
            both = d + " " + it
            if re.search(r"[^\w\s'’!?,]|\d|_|\w[A-Z]|\b(?![AEIOUaeiouòàè])\w\b(?!['’])", both):
                continue
            if re.search(r"\s(?:in|di|a|da|con|per|il|la|lo|e|o|del|della|che|non)$", it):
                continue
            if misread(d) or misread(it, True):
                continue
            yield d, it, head
