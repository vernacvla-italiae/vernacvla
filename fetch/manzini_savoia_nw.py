"""Sentences of Piedmont, Liguria, Lombardy, the Aosta Valley and Ticino in the Manzini & Savoia (2005) corpus, I
dialetti italiani e romanci, as digitized by Mazzaggio, Binazzi et al. (Zenodo 19352290, v2.0): each dialect
example, in IPA, with the authors' Italian gloss. The southern part is in comuni/manzini-savoia-sud.

    python fetch/manzini_savoia_nw.py [<data>] [--download]

--download fetches the flat CSV of the whole corpus (42 MB) and keeps, gzipped, only the rows of these regions.
The gloss is interlinear, so only the examples whose gloss is plain Italian are kept, with the filters of
manzini_savoia_sud.py (no ClS/Neg/Prt tags, slashes, brackets or paradigms, 2 words or more on both sides, the
dialect side at most one word longer, not from the sections whose glosses copy the dialect construction word by
word), plus the northern sections whose glosses do the same (expletive "ci ha venuto tante donne", auxiliary
"ha venuto"). The IPA is turned into a plain northern spelling, the same for every place: ü for /y/, ö for /ø œ/,
ë for /ə ɜ/, ä for /æ/, sc(i) for /ʃ/, c(i) and g(i) for /tʃ dʒ/, ch and gh before e, i and at the end of a word for
/k g/, gn for /ɲ/, n for /ŋ/, and /ʒ/ as j in Piedmont and the Aosta Valley, x in Liguria and sg in Lombardy and
Ticino; examples with sounds that have no usual spelling (/ɕ ʑ ʀ ʌ ɵ ç ɖ/) are left out. Varieties by place: the
Occitan valleys of Cuneo and Turin oci_alp, the Lanzo and Sangone valleys and the Aosta Valley frp, Bergamo and
Brescia lmo_east, the rest of Lombardy, Ticino and the Lombard-speaking Novarese, Ossola and Cusio lmo, Liguria and
the Ligurian Oltregiogo of Alessandria (Arquata and Serravalle Scrivia) lij, the rest of Piedmont pms. Left out as
not of these varieties or uncertain: Mantua (Revere, San Benedetto Po), Casei Gerola (Oltrepò), the Tortonese
(Viguzzolo, Garbagna, San Sebastiano Curone), the Royasc of Olivetta San Michele, the kje dialects of the Monregalese
valleys (Fontane, Val Corsaglia, Pamparato), Garessio, and Martignana di Po (filed under Cuneo, but in the province
of Cremona). clean=0, group = place and CSV row.
"""
import csv, gzip, io, re, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = Path(args[0] if args else Path(__file__).resolve().parents[2] / "data") / "comuni" / "manzini-savoia-nw"
RAW = D / "raw" / "ms_nordovest.csv.gz"
URL = "https://zenodo.org/api/records/19352290/files/MS_corpus_aligned_tagged_v2.0_flat.csv/content"
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
REGIONS = ("Piemonte", "Lombardia", "Liguria", "Canton Ticino", "Val d’Aosta")
SKIP = {"Revere", "San Benedetto Po", "Casei Gerola", "Viguzzolo", "Garbagna", "San Sebastiano Curone",
        "Olivetta San Michele", "Fontane", "Val Corsaglia", "Pamparato", "Garessio", "Martignana Po"}
OCI = {"Acceglio", "Cartignano", "Macra", "Monterosso Grana", "Pradleves", "Stroppo", "Tetti (Dronero)",
       "Pomaretto", "Prali", "Pramollo"}
FRP = {"Ala di Stura", "Cantoira", "Mezzenile", "Traves", "Coazze"}
LMO_PIEM = {"Borgomanero", "Briga Novarese", "Cerano", "Fara Novarese", "Fornero", "Galliate", "Mandello Vitta",
            "Romentino", "San Nazzaro Sesia", "Trecate", "Valstrona", "Druogno", "Quarna Sopra", "Quarna Sotto",
            "Santa Maria Maggiore", "Villette"}
LIJ_PIEM = {"Arquata Scrivia", "Serravalle Scrivia"}
# sections whose glosses copy the dialect construction word by word (those of manzini_savoia_sud.py, and the
# sections on expletives, auxiliaries, subject inversion and relatives, whose northern glosses read "ci ha
# venuto", "è dormito", "quanti bambini viene", "siete voi che ride")
DROP = ("2.7", "2.9", "3.2.1", "3.2.3", "3.5.5", "3.9", "3.10", "3.12", "4.8", "5.1", "5.4", "5.5", "5.6.1", "5.6.2", "5.8.1",
        "5.9", "5.10.3", "7.4.1")
BAD_ITA = re.compile(r"\b(\w+) \1\b|\blo ne\b|\b(?:sto|stai|sta|stiamo|state|stanno) (?:a )?(?:(?:lo|la|li|le|ci|ti|mi|si|ne"
                     r"|gli) )?\w+(?<!nd)[oi]\b|\b(?:ne gli|si gli|gli ne|ci gli|mi ne|ti ne|si ne|ci ne|ti gli|mi gli|si lo"
                     r"|gli lo|gli la|ci lo|mi lo|ti lo|vi lo|ci la|mi la|ti la|vi la)\b"
                     r"|\b(?:ha|hanno|ho|hai|abbiamo|avete) (?:venut|andat|partit|uscit|arrivat|stat|mort|nat|cadut)\w*"
                     r"|\b(?:sono|sei|è|siamo|siete) (?:dormit|lavorat|parlat|mangiat|chiamat|dett|fatt)o\b"
                     r"|\b(?:mica|niente|nulla) \w+(?:ato|uto|ito)\b|\bstate mica\b|\b(?:so|sa|sai) mica\b")

# postverbal negation glossed word by word ("lo chiamo niente", "chiama nessuno", "lo ho mangiato no")
NEG = re.compile(r"^(?!.*\bnon\b)(?!(?:nessuno|niente|nulla|mai)\b).*\b(?:mica|niente|nulla|nessuno|mai|no)\b")
FRONT = "ieɛɪəyøœʏæɜ"
VOW = "aeiouəɛɔɪʊɐɑɒɨʉyøœʏæɜ"
RARE = set("ɕʑʀʁʌɵçɖʂʈθɭʐɤ•") | {chr(c) for c in range(0xE000, 0xF900)}
ACC = {"a": "à", "e": "è", "ɛ": "è", "i": "ì", "o": "ò", "ɔ": "ò", "u": "ù"}
# multi-letter IPA first; each value is (before a front vowel, before another vowel, before a consonant, at the end)
MAP = [("ttʃ", "cc", "cci", "cc", "cc"), ("tʃ", "c", "ci", "c", "c"), ("ddʒ", "gg", "ggi", "gg", "gg"),
       ("dʒ", "g", "gi", "g", "g"), ("ʃʃ", "sc", "sci", "ss", "sc"), ("ʃ", "sc", "sci", "s", "sc"),
       ("ʎʎ", "gl", "gli", "j", "j"), ("ʎ", "gl", "gli", "j", "j"), ("ɲɲ", "gn", "gn", "n", "gn"),
       ("ɲ", "gn", "gn", "n", "gn"), ("kkw", "cqu", "cqu", "cqu", "cqu"), ("kw", "qu", "qu", "qu", "qu"),
       ("kk", "cch", "cc", "cc", "ch"), ("k", "ch", "c", "c", "ch"), ("gg", "ggh", "gg", "gg", "gh"),
       ("g", "gh", "g", "g", "gh"), ("ɡ", "gh", "g", "g", "gh"), ("tts", "zz", "zz", "z", "z"),
       ("ts", "z", "z", "z", "z"), ("ddz", "zz", "zz", "z", "z"), ("dz", "z", "z", "z", "z"),
       ("ɟ", "gh", "ghi", "g", "gh"), ("c", "ch", "chi", "c", "ch")]
SIMPLE = {"ɛ": "e", "ɔ": "o", "ɪ": "i", "ʊ": "u", "ɐ": "a", "ɑ": "a", "ɒ": "o", "ɨ": "i", "ʉ": "ü", "ð": "d",
          "β": "v", "ɣ": "g", "ŋ": "n", "ɱ": "m", "ɾ": "r", "ʋ": "v", "w": "u", "y": "ü", "ʏ": "ü", "ø": "ö",
          "œ": "ö", "ə": "ë", "ɜ": "ë", "æ": "ä", "ü": "ü", "è": "è", "ì": "ì", "ù": "ù"}
ZH = {"pms": "j", "frp": "j", "oci_alp": "j", "lij": "x", "lmo": "sg", "lmo_east": "sg"}


def word(w, lang):
    """One IPA word in the northern spelling."""
    w = w.replace("̃", "").replace("̬", "").replace("ː", "").replace(":", "").replace("ˌ", "")
    stress = w.rfind("ˈ")
    vowels_after = sum(c in VOW for c in w[stress + 1:]) if stress >= 0 else 9
    final_stress = stress >= 0 and vowels_after == 1 and w[-1] in ACC and sum(c in VOW for c in w) > 1
    w = w.replace("ˈ", "")
    out, i = [], 0
    while i < len(w):
        for ipa, front, back, cons, end in MAP:
            if w.startswith(ipa, i):
                nxt = w[i + len(ipa):i + len(ipa) + 1]
                out.append(end if not nxt else front if nxt in FRONT else back if nxt in VOW + "jw" else cons)
                i += len(ipa)
                break
        else:
            out.append(ZH[lang] if w[i] == "ʒ" else SIMPLE.get(w[i], w[i]))
            i += 1
    s = "".join(out)
    if final_stress and s and s[-1] in ACC:
        s = s[:-1] + ACC[s[-1]]
    return s


def spell(ipa, lang):
    """The IPA example in the northern spelling; a word ending in a consonant is elided onto the next word that
    begins with a vowel ("l e" -> "l'e")."""
    ipa = re.sub(r"[()*?!.]", "", ipa).replace("-", "")
    out = [word(t, lang) for t in ipa.split()]
    s = ""
    for i, t in enumerate(out):
        s += t
        if i < len(out) - 1:
            s += "'" if t[-1] not in "aeiouëöüäàèìòùj" and out[i + 1][0] in "aeiouëöüäàèìòùj" else " "
    return s


def lang_of(place, prov, reg):
    if place in OCI:
        return "oci_alp"
    if place in FRP or reg == "Val d’Aosta":
        return "frp"
    if place in LIJ_PIEM or reg == "Liguria":
        return "lij"
    if place in LMO_PIEM or reg == "Canton Ticino":
        return "lmo"
    if reg == "Lombardia":
        return "lmo_east" if prov in ("Bergamo", "Brescia") else "lmo"
    return "pms"


BAD_GLOSS = re.compile(r"[A-Z]{2,}|Cl[A-Z]|\b(?:ClS|Neg|Prt|Loc|Cl|Aux|Pres|Inf)\b|[-/()=\[\]…–—*]|\betc\b|\?\?|\bvs\b")
BAD_TEXT = re.compile(r"[/\[\]…=–—,;]|[A-Z]")


def pairs():
    csv.field_size_limit(10 ** 9)
    with gzip.open(RAW, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            place, prov, reg = r["official_placename"].strip(), r["Provincia"], r["Regione"]
            ipa, gloss = r["text"].strip(), r["gloss"].strip()
            chap = r["chap"].split("\t")[0].strip()
            if any(chap == d or chap.startswith(d + ".") for d in DROP) or BAD_ITA.search(gloss) or NEG.search(gloss):
                continue
            if place in SKIP or not gloss or BAD_GLOSS.search(gloss) or BAD_TEXT.search(ipa):
                continue
            n = len(ipa.replace("-", " ").split())
            if any(c in RARE for c in ipa) or n < 2 or len(gloss.split()) < 2 or n > len(gloss.split()) + 1:
                continue
            lang = lang_of(place, prov, reg)
            gloss = gloss.rstrip(" .,;")
            yield lang, spell(ipa, lang), "it", gloss, "", 0, f"{place} #{r['']}"


if __name__ == "__main__":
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
            w.writerows(r for r in rows if len(r) > reg and r[reg] in REGIONS)
    else:
        write(D, pairs())
