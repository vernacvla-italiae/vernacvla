"""Phrases of the Dizionario piemontese, italiano, latino e francese of Casimiro Zalli (2nd edition,
Carmagnola, Pietro Barbiè, 1830, 2 volumes, public domain), from the OCR of the Harvard copies
scanned by Google on the Internet Archive.

    python fetch/zalli.py <data> [--download]

Every entry and every phrase inside it is written "Piedmontese, Italian, Latin, French", the parts
separated by commas, and a phrase opens after the full stop that ends the previous one ("Parè le
mosche, cacciare le mosche, muscas abigere, chasser les mouches"). A sentence of the book is taken
as a phrase when its first comma-separated part has two words or more, at least one of them absent
(or nearly) from the Italian of the other sources in data/ and read at least twice in the book, and
no Latin or French marker; parts that still look Piedmontese join the phrase (commas inside it).
The Italian is the run of parts after it whose words all end in a vowel (Latin ends in -um, -us,
-is, French in a consonant or a mute e with French function words), and the pair keeps the first
part of the run, or the first one of two words or more when that is a single word for a longer
phrase. Headwords (one word), cross references ("V. ..."), labels and phrases with OCR damage are
left out; the OCR misreads some words, so the pairs are marked as not clean.
"""
import gzip, json, os, re, sys, time, urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _periodvocab import italian_lexicon
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IDS = ["dizionariopiemo00zallgoog", "dizionariopiemo01zallgoog"]       # A-L, M-Z
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0] if args else "data")
D = DATA / "piemontese" / "zalli"
RAW = D / "raw"

if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    for i in IDS:
        out = RAW / f"{i}_djvu.txt.gz"
        if out.exists():
            continue
        req = urllib.request.Request(f"https://archive.org/download/{i}/{i}_djvu.txt", headers=UA)
        out.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))
        time.sleep(1)

WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?", re.U)
W = re.compile(r"[^\W\d_]+", re.U)
LATIN_END = re.compile(r"(?:um|us|ae|ibus|orum|arum|tur|unt|am|is|ius|ix)$")
LATIN = set("et ac atque cum ad ab ex sub alicui aliquem aliquid alicujus aliquo aliqua sibi se esse est "
            "sunt quam quod qui quae ut nihil nec neque vel aut seu sive inter per pro super ob apud sine "
            "ipse id hoc eum eam ejus mihi tibi nos vos re res rem dare facere habere".split())
FRENCH = set("le les des du un une est qui que on l'on faire être avoir avec dans pour sur pas ne ou au aux "
             "son ses leur nous vous elle ce cet cette tout tous bien mais mon ton qu'il qu'on c'est d'un "
             "d'une plus fort chose quelque quelqu'un se y en et".split())
# Italian words that end in a consonant, and Italian elisions
IT_CONS = set("il del al dal nel col sul pel per con non in un gran buon mal bel quel san fin cor or ben "
              "mar sol qual tal piè".split())
LABELS = set("sost agg add avv part prep pron cong interj verb att neut pass rifl dim accr pegg fig prov term".split())
IT_SHORT = set("a e o i è il lo la le li di da in un al ai ne ci si mi ti vi se ma ed od ad su tu io me te re fa va sa ha ho no né là fé de co pe".split())
VOWEL = re.compile(r"[aeiouàèéìòóù]$")


def text_of(i):
    f = RAW / f"{i}_djvu.txt.gz"
    t = gzip.decompress(f.read_bytes()).decode("utf-8", "replace")
    start = re.search(r"^A , lettera vocale|^MA\s*$", t, re.M)       # after the Google notice and the front matter
    t = t[start.start():] if start else t
    end = re.search(r"^.*(?:ASSOCIATI|Associati|SOTTOSCRITTORI|ELENCO DE)", t, re.M)
    return t[:end.start()] if end and end.start() > len(t) // 2 else t


def lines(t):
    out = []
    for l in t.splitlines():
        l = " ".join(l.split())
        if not l or re.fullmatch(r"[\W\d]*|[A-Z]{1,3}\W*|\W*[A-Za-z]{1,3}\W*|[A-Z]{1,3} [A-Za-z]{1,4}", l):
            continue                                       # page numbers, running heads
        out.append(l)
    s = "\n".join(out)
    s = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", s)          # words cut at the end of a line
    return s.replace("\n", " ").replace("’", "'").replace("‘", "'")


def is_latin(ws):
    return any(w.lower() in LATIN or (len(w) > 3 and LATIN_END.search(w.lower())) for w in ws)


def is_french(part, ws):
    return any(w.lower() in FRENCH for w in ws) or re.search(r"[çêûâî]|\b\w+(?:eux|oir|ois|ait|ée|ez|eur)\b", part)


def italian_part(part, lex):
    ws = W.findall(part)
    if not ws or len(ws) > 12 or is_latin(ws) or re.search(r"[çêûâîü]", part):
        return False
    if any(not (VOWEL.search(w.lower()) or w.lower() in IT_CONS) for w in ws):
        return False
    if any(len(w) <= 2 and w.lower() not in IT_SHORT for w in ws):
        return False                                       # "ui", "uà": "un" misread
    if any(len(w) >= 4 and lex[w.lower()] < 3 for w in ws):
        return False
    return sum(lex[w.lower()] >= 3 for w in ws) >= max(1, 0.75 * len(ws))


def main():
    lex = italian_lexicon(DATA, [D])
    texts = [lines(text_of(i)) for i in IDS]
    freq = Counter(w.lower() for t in texts for w in W.findall(t))
    rows = []
    for t in texts:
        for sent in re.split(r"(?<=[.!?;:]) (?=[A-Z4ÀÈÉÒÜ])", t):
            sent = re.sub(r"^4 ", "A ", sent).strip()
            if re.match(r"(?:V|Y)\s?\.", sent):
                continue
            parts = [p.strip(" .;:'|") for p in re.split(r"\s*,\s*", sent)]
            if len(parts) < 3:
                continue
            k = 1
            pms = parts[0]
            run = []
            while k < len(parts) and italian_part(parts[k], lex):
                run.append(parts[k])
                k += 1
            if not run:
                continue
            wp = W.findall(pms)
            if not 2 <= len(wp) <= 15 or re.search(r"(?<!^)[A-Z]|^Chi |[^\w\s'-]|\d", pms.rstrip("!?")) or \
                    any(w.lower() in LABELS for w in wp):
                continue
            if is_latin(wp) or is_french(pms, wp):
                continue
            if not any(lex[w.lower()] < 3 and freq[w.lower()] >= 2 and len(w) >= 2 for w in wp):
                continue                                   # Italian prose of the dictionary
            if any(len(w) >= 2 and freq[w.lower()] < 3 for w in wp):
                continue                                   # a word read once: most often misread
            it = run[0]
            if len(W.findall(it)) == 1 and len(wp) >= 3:
                longer = [r for r in run if len(W.findall(r)) >= 2]
                if not longer:
                    continue
                it = longer[0]
            wi = W.findall(it)
            if any(len(w) >= 4 and lex[w.lower()] < 2 and freq[w.lower()] < 3 for w in wi):
                continue
            if re.search(r"\b(?:agg|add|avv|sost|fig|prov|dim|accr|pegg|term|detto|dicesi|vale)\b", it.lower()):
                continue
            if 3 * len(wi) < len(wp) and len(wi) < 4:
                continue
            if re.match(r"(?:o|od|ovvero|ossia|cioè|che|cui|in cui|il quale|la quale|e|ed|ma|dinotante|detto|dicesi|parlandosi|significa|quell[aoie]|sorta|specie|altra|altro|voce|termine|nome|maniera|modo|cio[eè]|si|pianta|erba)\b", it) \
                    or re.search(r"[\]\[{}|<>.;:]", it):
                continue                                   # the rest of a definition, not a rendering
            if re.match(r"(?:il|lo|la|le|gli|i)\b", it) and not re.match(r"(?:la|le|lo|l'|'l|ël|ij|j'|i)\b", pms, re.I):
                continue                                   # a noun phrase defining a verb or an idiom
            if re.search(r"\b(?:di|del|della|il|la|le|lo|e|o|che|per|con|da|in|a|un|una)$", it):
                continue                                   # cut in the middle
            pms = pms[0].upper() + pms[1:]
            rows.append(("pms", pms, "it", it, "", 0, "zalli-1830"))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")


if __name__ == "__main__":
    main()
