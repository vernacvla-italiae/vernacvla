"""Ladin verse quoted with its German translation in Rut Bernardi and Paul Videsott, Geschichte der
ladinischen Literatur (Bozen-Bolzano University Press, Scripta Ladina Brixinensia III, 2013-2014;
CC BY-SA 4.0), from the OCR of the two copies on the Internet Archive (volume I and volume II).

    python fetch/geschichte_ladin.py <data> [--download]

The history quotes the poems of every author in the original, stanza by stanza ("13." ... "[..]"),
with the German translation in the right column; the OCR gives first the Ladin column, then the
German one, with the stanza breaks of the German often lost. A Ladin run (short lines, Ladin words,
stanza numbers and "[..]" allowed between them) followed by a German run (short lines, German words)
with the same number of lines is aligned line by line, and the lines are put back together stanza by
stanza as in the Ladin; runs whose counts differ are left out, and so are runs whose "Ladin" reads as
Italian (the book also quotes Italian), and runs whose lines differ in length or in closing
punctuation line by line (a run shifted by one line, a page break, a quotation). The variety is the one of the running head of the chapter
("Val Badia/Gadertal" lld, "Gherdëina/Gröden" lld_gherd, "Fascia/Fassa(tal)" lld_fassan,
"Fodom/Buchenstein" and "Anpezo/Ampezzo" lld_misc). Footnotes in place of the German, fragments of one
or two words and pairs of very different length are dropped, and the sure OCR errors of the German are
corrected (ocr_de, ocr_lad); runs found misaligned by hand (BAD) and German sides without a
German function word are dropped. Pivot de. Verse translations and OCR: clean=0;
group = volume and line of the stanza.
"""
import gzip, os, re, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ladino", "geschichte-leteratura")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VOLS = {"I": "https://archive.org/download/ladinischen/9788860461063_djvu.txt",
        "II": "https://archive.org/download/geschichte-der-ladinischen-literatur-ii/"
              "Geschichte%20der%20ladinischen%20Literatur%20II_djvu.txt"}


def raw(v):
    return os.path.join(D, "raw", f"geschichte-{v}.txt.gz")


if "--download" in sys.argv:
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    for v, url in VOLS.items():
        t = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
        with gzip.open(raw(v), "wb") as f:
            f.write(t)

HEAD = [(re.compile(r"^(Val Badia|Weitere Autoren aus Val Badia)/Gad"), "lld"),
        (re.compile(r"^(Gherd\S*|Weitere Autoren aus Gherd\S*)/Gr"), "lld_gherd"),
        (re.compile(r"^(Fascia|Weitere Autoren aus Fascia)/Fass"), "lld_fassan"),
        (re.compile(r"^(Fodom|Weitere Autoren aus Fodom)/Buch"), "lld_misc"),
        (re.compile(r"^(An ?pezo|Weitere Autoren aus An ?pezo)/Am ?pezzo"), "lld_misc")]
W = re.compile(r"[^\W\d_]+(?:[’'][^\W\d_]+)?", re.U)
DE = set("der die das und ist nicht ein eine einen einem einer dem den des mit auf zu sich ich du er sie "
         "wir ihr wenn als auch noch wie was wer wo nur doch schon jetzt hat haben hast habe wird werden "
         "wurde sein seine seinen ihre ihren bei aus von für im am zum zur nach über unter vor dass daß mein "
         "meine dein deine unser euch uns mich dich mir dir ihm ihn sind bist bin kann will soll muss "
         "oder aber denn weil dann hier dort heute immer nie kein keine alle alles viel mehr sehr gut "
         "wieder hinter durch gegen ohne um bis".split())
LAD = set("l la le les dl dla dles di de da che ch y é ie al ai n na un te tl tla ne no nia ël ëla chël "
          "chëst chësc cun con por sun sö mo pa co coche ince ence encie inće dut duc dutes duta dutc "
          "iö jo tö tu ti me se si ma ara el ra ruoda ciasa cësa sciöche sce ascé dal dai dala dei fora "
          "nos vos ëi ëres él dij disc fej fesc ul vel ven vëgn nët sëgn sën ades adess inće pò".split())
IT = set("il della delle dello degli gli nel nella sono questo questa essere perché più cosa anche "
         "così sempre mio mia suo sua tutto tutti come quando dove ogni egli ella".split())
NUM = re.compile(r"^\s*(?:\d{1,3}\s?\.|\[\s?\.\.\.?\s?\]|\[\s?…\s?\])\s*$")


def lang(line):
    ws = W.findall(line)
    low = [w.lower() for w in ws]
    de = sum(w in DE for w in low) + sum(1 for i, w in enumerate(ws) if i > 0 and w[0].isupper()) \
        + len(re.findall(r"[äß]", line))
    lad = sum(w in LAD for w in low) + len(re.findall(r"[ëçćśž]", line))
    it = sum(w in IT for w in low)
    return de, lad, it


AUTHOR = re.compile(r"\((?:\*|†)?\s?1[6-9]\d\d(?:\s?[-–]\s?(?:1[6-9]|20)\d\d)?\)")


def verse(line):
    s = line.strip()
    return (0 < len(s) <= 60 and not re.search(r"\w-$", s) and not re.fullmatch(r"[\d\W]+", s)
            and not AUTHOR.search(s) and not any(rx.match(s) for rx, _ in HEAD) and "/" not in s)


def runs(lines):
    """Yield (variety, line number, ladin stanzas, german lines) for each Ladin run followed by a German run."""
    variety, i, n = None, 0, len(lines)
    while i < n:
        s = lines[i].strip()
        for rx, v in HEAD:
            if rx.match(s):
                variety = v
        if not verse(s) or variety is None:
            i += 1
            continue
        # Ladin run: verse lines, blanks, stanza numbers, "[..]"; stops at the first German line
        start, stanzas, cur, score, j = i, [], [], [0, 0, 0], i
        while j < n:
            t = lines[j].strip()
            if not t or NUM.match(t):
                if cur:
                    stanzas.append(cur)
                    cur = []
                j += 1
                continue
            if not verse(t):
                break
            de, lad, it = lang(t)
            if de > lad:
                break
            cur.append(t)
            score = [score[0] + de, score[1] + lad, score[2] + it]
            j += 1
        if cur:
            stanzas.append(cur)
        nl = sum(len(x) for x in stanzas)
        # German run: verse lines and blanks, up to a line that is not verse or reads as Ladin
        ger, k, gde, glad = [], j, 0, 0
        while k < n and nl:
            t = lines[k].strip()
            if not t:
                k += 1
                continue
            if not verse(t) or NUM.match(t):
                break
            de, lad, _ = lang(t)
            if lad > de:
                break
            ger.append(t)
            gde, glad = gde + de, glad + lad
            k += 1
            if len(ger) == nl:
                break
        if nl >= 2 and len(ger) == nl and score[1] >= nl / 2 and score[1] > 2 * score[2] \
                and score[1] > score[0] and gde > 2 * glad:
            yield variety, start + 1, stanzas, ger
            i = k
        else:
            i = max(j, i + 1)


def end(s):
    s = s.rstrip(" »“”\"'")
    return {"!": "!", "?": "?", ".": ".", ",": ",", ";": ",", ":": ","}.get(s[-1:], "") if s else ""


def parallel(lad, ger):
    """Line-aligned runs look alike: similar lengths and the same closing punctuation line by line (a run
    shifted by a line, or a quotation in another language, does not)."""
    ratios = sorted(len(a) / max(len(b), 1) for a, b in zip(lad, ger))
    if not 0.6 <= ratios[len(ratios) // 2] <= 1.6:
        return False
    if sum(0.5 <= r <= 2 for r in ratios) < 0.8 * len(ratios):
        return False
    same = sum(end(a) == end(b) for a, b in zip(lad, ger))
    return same >= 0.7 * len(lad)


def fix(s):
    s = re.sub(r"\s\d{1,4}$", "", s.strip())                         # page or footnote number
    s = re.sub(r"(\w)- (\w)", r"\1\2", s)
    return re.sub(r"\s+([,.;:!?])", r"\1", s)


def ocr_de(de, lad):
    """Sure fixes of the German OCR: ä read as à or â (ö, ü as ò, ù), ß as "f?>", "f>" or "fi", ü as "ii", ll as "U".
    A word with a grave accent that is also in the Ladin stanza is a name and is kept ("Casàn")."""
    keep = set(W.findall(lad))
    de = re.sub(r"\w*[àòùâ]\w+", lambda m: m.group() if m.group() in keep else
                m.group().translate(str.maketrans("àòùâÀÒÙÂ", "äöüäÄÖÜÄ")), de)
    de = re.sub(r"f\??>", "ß", de)
    de = re.sub(r"(?<=\w)[fil]\?[.»]", "ß", de)                     # "grof?.e", "Strai?.en", "weif»"
    de = re.sub(r"(?<=ß)\?[.»]", "", de)                            # "weiß?»"
    de = re.sub(r"(?<=wei)f(?=»)", "ß", de)                         # "Edelweif»"
    de = re.sub(r"\bfur\b", "für", de)
    de = re.sub(r"\bweiterzichen\b", "weiterziehen", de)
    de = re.sub(r"\bweii\b", "weiß", de)
    de = re.sub(r"(?<=\w)ii(?=\w)", "ü", de)
    de = re.sub(r"\b(gro|grö|hei|wei)f (?=e[nrs]?\b)", r"\1ß", de, flags=re.I)
    de = re.sub(r"\b(gro|Gro|hei|wei|Wei|Fü|fü|Genie)(?:ft|f\.(?=[a-z])|f(?=[\s.,;:!?»-]|$))",
                r"\1ß", de)                                         # "grofte", "Füften", "weift", "grof.es", "weif."
    de = re.sub(r"\b(Groß|groß) (?=mutter|vater|eltern)", r"\1", de)
    de = re.sub(r"\w*[aeiouäöü]fi(?:[eglt]\w*|s?\b)", lambda m: m.group() if re.search(
        r"(?i)profi|grafi", m.group()) else re.sub(r"(?<=[aeiouäöü])fi(?=[eglt]|s?$)", "ß", m.group()), de)
    return re.sub(r"(?<=[a-zäöüß])U(?=[a-zäöüß])", "ll", de)


def ocr_lad(lad, variety):
    """Sure fixes of the Ladin OCR: the article l read as "7" or "1", the vocative O read as "0", and the
    s or j with a diacritic read as "$" or "§" (ś in Ampezzo, j elsewhere)."""
    lad = re.sub(r"(?<!\S)7(?=\s)", "l", lad)
    lad = re.sub(r"(?<=[^\W\d_] )1(?= [^\W\d_])", "l", lad)
    lad = re.sub(r"(?<![\S])0(?= [^\W\d_])", "O", lad)
    return re.sub(r"[$§](?=[^\W\d_])", "ś" if variety == "lld_misc" else "j", lad)


# Runs checked by hand and found misaligned: the Ampezzo place-name lists (I:40473, II:6136), the index
# (I:125647), poem titles taken as lines (I:58293, II:25275), a Tyrolean translation (I:97235), "Ah ah"
# (I:106785), Ladin or shifted lines in place of the German (I:19836, I:20120, I:22266, I:15723,
# II:32873, I:113650, I:15405).
BAD = set("I:40473 II:6136 I:125647 I:58293 II:25275 I:97235 I:106785 I:19836 I:20120 I:22266 I:15723 "
          "II:32873 I:113650 I:15405".split())
FW = DE | set("in es so oh ach diese dieser dieses deinem deiner meiner meinem unsere eines seit zwischen "
              "welche solange gibt".split())
NOTE = re.compile(r"^\d|Aus dem Heft|T\. ?d\. ?V\.")


def good(lad, de):
    """A footnote in place of the translation, a fragment of one or two words, or a pair whose lengths
    differ too much is not a stanza and its translation."""
    if NOTE.search(de) or len(lad.split()) <= 2 or len(de.split()) <= 2:
        return False
    if not any(w.lower() in FW for w in W.findall(de)):            # no German function word
        return False
    return 0.55 <= len(lad) / len(de) <= 1.8


def pairs():
    for v in VOLS:
        with gzip.open(raw(v), "rt", encoding="utf-8", errors="replace") as f:
            lines = f.read().split("\n")
        for variety, ln, stanzas, ger in runs(lines):
            if not parallel([l for st in stanzas for l in st], ger):
                continue
            k = 0
            for st in stanzas:
                de = ger[k:k + len(st)]
                k += len(st)
                dd, dl, _ = lang(" ".join(de))
                if dd <= dl:                                    # the "German" stanza is not German
                    continue
                lad, de = ocr_lad(fix(" ".join(st)), variety), fix(" ".join(de))
                de = ocr_de(de, lad)
                if f"{v}:{ln}" not in BAD and good(lad, de):
                    yield [variety, lad, "de", de, "", "0", f"{v}:{ln}"]


if __name__ == "__main__":
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))
