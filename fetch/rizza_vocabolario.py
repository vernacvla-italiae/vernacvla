"""Headwords of the Vocabolario del dialetto di Pignola (PZ) of Sebastiano Rizza (Comune di Pignola, 2007), each
with its first Italian equivalent ("appannà", "socchiudere"; "apparecchié", "aeroplano"), from the OCR of the
scan on the Internet Archive. The examples, locutions and proverbs of the same dictionary are fetch/rizza.py;
Pignola speaks a Gallo-Italic dialect of Basilicata, which has no code of its own: it goes under luc.

    python fetch/rizza_vocabolario.py <data> [--download]

An entry is a paragraph of the OCR "headword part-of-speech Italian, synonyms. - Example ‘...’. [Etymology]".
The labels (s. m., v. tr., agg., rifl., pron., fig., the sense numbers, and their misreadings "72." for "m.",
"fr." and "#r." for "tr.") are skipped, and the Italian is read up to the first full stop, semicolon,
bracket or " - ", then cut at the first comma. It is kept only when every word of 3 letters or more occurs 3
times or more in the Italian side of the other sources (so OCR debris and dialect words are left out), its words
of 1-2 letters are Italian function words, it has a word of 4 letters or more, it has at most 5 words it holds no misread label ("tre intr") and it differs from the headword; headwords with digits, capitals or more than 3 words, headwords that are common Italian words ending in -a, -i, -o, -u, and
definitions that are comments ("v.", "cfr.", "var. di", "lo stesso che") are left out too. clean=0, group =
"rizza-<n>" (order in the book).
"""
import collections, gzip, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
D = os.path.join(DATA, "lucano", "rizza-vocabolario")
ID = "s.rizza-voc.dial.pign"
RAW = os.path.join(D, "raw", "rizza.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())
    time.sleep(1)

# one label: a part of speech or a usage mark, with the OCR's misreadings, or a sense number
LABEL = (r"(?:s\.|m\.|f\.|72\.|n\.|v\.|tr\.|fr\.|#r\.|#\.|ir\.|intr\.|rifl\.|riff\.|rif\.|pron\.|rec\.|agg\.|avv\.|"
         r"prep\.|cong\.|inter\.|escl\.|art\.|num\.|pl\.|sing\.|inv\.|indecl\.|dimostr\.|poss\.|pers\.|indef\.|"
         r"interr\.|rel\.|loc\.|fig\.|scherz\.|spreg\.|ant\.|ve\.|vc\.|dim\.|accr\.|pegg\.|vezz\.|ass\.|"
         r"impers\.|aus\.|sost\.|card\.|ord\.|f|m|e|o|\d\.)")
ENTRY = re.compile(r"^([a-zàáèéìíòóùú’'][a-zàáèéìíòóùúë’' ]{0,30}?)\s+((?:" + LABEL + r"\s*){1,8})(.+)$", re.S)
SHORT = set("a e i o di da in il lo la le gli un al ai su ne ci si mi ti ad ed".split())   # short Italian words
COMMENT = re.compile(r"^(?:v\.|cfr\.|var\.|lo stesso|come |vedi|detto|anche|usato|forma|voce|nella loc|nel|nella|"
                     r"in |sin\.|solo|term|tipo|specie|sorta|modo|di |da |dal |dalla |che |chi )", re.I)


def strip(w):
    return w.lower().translate(str.maketrans("àáèéìíòóùú", "aaeeiioouu"))


def pairs(text, itlex):
    text = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", text)          # words cut at the end of a line
    for n, block in enumerate(re.split(r"\n\s*\n", text)):
        para = " ".join(block.split())
        m = ENTRY.match(para)
        if not m:
            continue
        head, body = m.group(1).strip(), m.group(3)
        if len(head) < 2 or len(head.split()) > 3 or head.endswith(("'", "’")) and len(head) < 3:
            continue
        it = re.split(r"\.\s|\.$|;|\[|\s-\s|\s--\s|\(|\*|‘|“|:", body)[0].split(",")[0].strip(" .")
        it = re.sub(r"\s+(?:e\s+)?-\w{1,3}$", "", it)                    # "abbracciare -rsi", "sprecone -a"
        ws = [strip(w) for w in WORD.findall(it)]
        if (not ws or len(ws) > 5 or COMMENT.match(it) or re.search(r"[^a-zàáèéìíòóùú’' -]", it)
                or not all(itlex[w] >= 3 for w in ws if len(w) >= 3) or strip(it) == strip(head)
                or not all(w in SHORT for w in ws if len(w) < 3) or max(map(len, ws)) < 4
                or re.search(r"\b(?:tre|intr|rifl|pron|agg|avv|sost)\b", it)    # labels misread ("tre intr")
                or itlex[strip(head)] >= 200 and head[-1] in "aiou"):            # an Italian word ("nomi")
            continue
        yield head, it, n


if __name__ == "__main__":
    itlex = collections.Counter()
    for w, c in italian_lexicon(DATA, exclude=[D]).items():
        itlex[strip(w)] += c
    text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
    start = text.find("\na v.")
    text = text[start if start > 0 else 0:]
    rows = [("luc", h, "it", it, "", 0, f"rizza-{n}") for h, it, n in pairs(text, itlex)]
    counts = write(D, rows)
    print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
