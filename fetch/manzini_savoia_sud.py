"""Sentences of Apulia and Calabria in the Manzini & Savoia (2005) corpus, I dialetti italiani e romanci, as
digitized by Mazzaggio, Binazzi et al. (Zenodo 19352290, v2.0): each dialect example, in IPA, with the authors'
Italian gloss.

    python fetch/manzini_savoia_sud.py [<data>] [--download]

--download fetches the flat CSV of the whole corpus (42 MB) and keeps, gzipped, only the rows of Puglia and
Calabria. The gloss is interlinear (Italian words in the dialect order, "ClS", "Neg", "Prt" for clitics and
particles, "date-me-lo/la" for paradigms), so only the examples whose gloss is plain Italian are kept: no
tags, hyphens, slashes, brackets or "etc.", 2 words or more on both sides, the dialect side at most one word longer
(which leaves out the examples that give the plural and the singular for one Italian gloss), and not from the sections
(DROP) whose glosses follow the dialect construction word by word. The IPA is turned into an Italianate
spelling of the kind used by the other southern sources ("caˈmatə" -> "chjamatə", "ˈfiʎʎu" -> "figliu",
schwa kept as ə, a stressed final vowel accented); the row number of the CSV is kept in group to find the IPA.
Faeto and Celle di San Vito (Francoprovençal) and Guardia Piemontese (Occitan) are left out. Places:
Lecce, Brindisi and the Salentine part of Taranto (Grottaglie, Monteparano) are sal, the rest of Puglia apu,
Calabria cal (the northern Calabrian places of the Lausberg area included). clean=0.
"""
import csv, gzip, io, re, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = Path(args[0] if args else Path(__file__).resolve().parents[2] / "data") / "comuni" / "manzini-savoia-sud"
RAW = D / "raw" / "ms_puglia_calabria.csv.gz"
URL = "https://zenodo.org/api/records/19352290/files/MS_corpus_aligned_tagged_v2.0_flat.csv/content"
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
SKIP = {"Faeto", "Celle di San Vito", "Guardia Piemontese"}
SAL = {"Lecce", "Brindisi"}
SAL_TA = {"Grottaglie", "Monteparano"}
# sections whose glosses copy the dialect construction word by word and are not Italian ("lo sto a faccio",
# "sono parlato", "che che ha fatto?", "ci ci manda", "non lo mai vedo")
DROP = ("2.9", "3.2.1", "3.2.3", "3.5.5", "3.12", "4.8", "5.5", "5.6.1", "5.6.2", "5.8.1", "5.9", "7.4.1")
BAD_ITA = re.compile(r"\b(\w+) \1\b|\blo ne\b|\b(?:sto|stai|sta|stiamo|state|stanno) (?:a )?(?:(?:lo|la|li|le|ci|ti|mi|si|ne"
                     r"|gli) )?\w+(?<!nd)[oi]\b|\b(?:ne gli|si gli|gli ne|ci gli|mi ne|ti ne|si ne|ci ne|ti gli|mi gli|si lo"
                     r"|gli lo|gli la|ci lo|mi lo|ti lo|vi lo|ci la|mi la|ti la|vi la)\b")

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    data = urllib.request.urlopen(req, timeout=600).read().decode("utf-8")
    csv.field_size_limit(10 ** 9)
    rows = csv.reader(io.StringIO(data))
    head = next(rows)
    reg = head.index("Regione")
    with gzip.open(RAW, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(r for r in rows if len(r) > reg and r[reg] in ("Puglia", "Calabria"))

FRONT = "ieɛɪə"
VOW = "aeiouəɛɔɪʊɐɑɒɨʉ"
RARE = set("øʏæɜʁʌʐɭθʒyœɤʂʈ")  # sounds with no usual spelling: the example is left out
ACC = {"a": "à", "e": "è", "ɛ": "è", "i": "ì", "o": "ò", "ɔ": "ò", "u": "ù"}
# multi-letter IPA first; each value is (before a front vowel or schwa, before another vowel, elsewhere)
MAP = [("ttʃ", "cc", "cci", "cc"), ("tʃ", "c", "ci", "c"), ("ddʒ", "gg", "ggi", "gg"), ("dʒ", "g", "gi", "g"),
       ("ʃʃ", "sc", "sci", "ss"), ("ʃ", "sc", "sci", "s"), ("cc", "cch", "cchj", "cchj"), ("c", "ch", "chj", "chj"),
       ("ɟɟ", "ggh", "gghj", "gghj"), ("ɟ", "gh", "ghj", "ghj"), ("ʎʎ", "gl", "gli", "gl"), ("ʎ", "gl", "gli", "gl"),
       ("ɲɲ", "gn", "gn", "n"), ("ɲ", "gn", "gn", "n"), ("kkw", "cqu", "cqu", "cqu"), ("kw", "qu", "qu", "qu"),
       ("kk", "cch", "cc", "cc"), ("k", "ch", "c", "c"), ("gg", "ggh", "gg", "gg"), ("g", "gh", "g", "g"),
       ("tts", "zz", "zz", "zz"), ("ts", "z", "z", "z"), ("ddz", "zz", "zz", "zz"), ("dz", "z", "z", "z"),
       ("ɖɖ", "ddh", "ddh", "ddh"), ("ɖ", "dh", "dh", "dh")]
SIMPLE = {"ɛ": "e", "ɔ": "o", "ɪ": "i", "ʊ": "u", "ɐ": "a", "ɑ": "a", "ɒ": "o", "ɨ": "i", "ʉ": "u", "ð": "d",
          "β": "v", "ɣ": "g", "ŋ": "n", "ɱ": "m", "ř": "r", "w": "u"}


def word(w):
    """One IPA word in Italianate spelling."""
    w = w.replace("ř", "ř").replace("̃", "").replace("ː", "").replace(":", "")
    stress = w.rfind("ˈ")
    vowels_after = sum(c in VOW for c in w[stress + 1:]) if stress >= 0 else 9
    final_stress = stress >= 0 and vowels_after == 1 and w[-1] in VOW and sum(c in VOW for c in w) > 1
    w = w.replace("ˈ", "")
    out, i = [], 0
    while i < len(w):
        for ipa, front, back, cons in MAP:
            if w.startswith(ipa, i):
                nxt = w[i + len(ipa):i + len(ipa) + 1]
                out.append(front if nxt and nxt in FRONT else back if nxt and nxt in VOW + "jw" else cons)
                i += len(ipa)
                break
        else:
            out.append(SIMPLE.get(w[i], w[i]))
            i += 1
    s = "".join(out)
    if final_stress and s and s[-1] in ACC:
        s = s[:-1] + ACC[s[-1]]
    return s


def spell(ipa):
    """The IPA example in Italianate spelling; a word ending in a consonant is elided onto the next word that begins with a vowel ("l anu" -> "l'anu")."""
    ipa = re.sub(r"[()*]", "", ipa).replace("-", "")
    out = ["è" if t == "ɛ" else word(t) for t in ipa.split()]
    s = ""
    for i, t in enumerate(out):
        s += t
        if i < len(out) - 1:
            s += "'" if t[-1] not in "aeiouəàèìòùj" and out[i + 1][0] in "aeiouəàèìòùj" else " "
    return s


BAD_GLOSS = re.compile(r"[A-Z]{2,}|\b(?:ClS|Neg|Prt|Loc|Cl|Aux|Pres|Inf)\b|[-/()=\[\]…–—*]|\betc\b|\?\?|\bvs\b")
BAD_TEXT = re.compile(r"[/\[\]…=–—,;]|[A-Z]")


def pairs():
    csv.field_size_limit(10 ** 9)
    with gzip.open(RAW, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            place, prov, reg = r["official_placename"], r["Provincia"], r["Regione"]
            ipa, gloss = r["text"].strip(), r["gloss"].strip()
            chap = r["chap"].split("\t")[0].strip()
            if any(chap == d or chap.startswith(d + ".") for d in DROP) or BAD_ITA.search(gloss):
                continue
            if place in SKIP or not gloss or BAD_GLOSS.search(gloss) or BAD_TEXT.search(ipa):
                continue
            n = len(ipa.replace("-", " ").split())
            if any(c in RARE for c in ipa) or n < 2 or len(gloss.split()) < 2 or n > len(gloss.split()) + 1:
                continue
            lang = "cal" if reg == "Calabria" else "sal" if prov in SAL or place in SAL_TA else "apu"
            gloss = gloss.rstrip(" .,;")
            yield lang, spell(ipa), "it", gloss, "", 0, f"{place} #{r['']}"


if __name__ == "__main__":
    write(D, pairs())
