"""Sentences of Sicily and Sardinia in the Manzini & Savoia (2005) corpus, I dialetti italiani e romanci, as
digitized by Mazzaggio, Binazzi et al. (Zenodo 19352290, v2.0): each dialect example, in IPA, with the
authors' Italian gloss -> comuni/manzini-savoia-isole.

    python fetch/manzini_savoia_isole.py [<data>] [--download]

--download fetches the flat CSV of the whole corpus (42 MB) and keeps, gzipped, only the rows of Sicilia and
Sardegna. The examples are selected as in manzini_savoia_sud.py (plain Italian glosses only, 2 words or more on
both sides, the dialect side at most one word longer, the sections whose glosses copy the dialect construction
left out), whose filters this converter reuses. Left out by place: the Gallo-Italic towns of Sicily (Aidone,
Nicosia, San Fratello, Sperlinga), and the Gallurese, Sassarese and Tabarchino towns of Sardinia (Arzachena,
Luras, Santa Teresa di Gallura, Tempio Pausania, Trinità d'Agultu e Vignola, Sassari, Sennori, Sorso, Castelsardo,
Calasetta), which have no code yet. The IPA is turned into the usual spelling of each language, not the
southern one of manzini_savoia_sud.py: in Sicilian "ˈmɛɟɟu" -> "megghiu", "ˈbɛɖɖu" -> "beddu", "ʈʂ" -> "tr"; in
Sardinian the lenited ð, β, ɣ are written d, b, g, /ts/ tz, /dz/ z, /ʒ/ x, /θ/ th, the glottal stop of Gavoi c/ch,
ɬ l, ɳ n; an example with any other IPA sign left is dropped, and so are glosses that copy the dialect auxiliary or
clitic order ("ci ha venuto", "sei facendo", "senza me lo dire"); the initial geminates of
syntactic doubling ("a ppapˈparɛ") are written single in both. clean=0; group = place and CSV row.
"""
import csv, gzip, io, re, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = Path(args[0] if args else Path(__file__).resolve().parents[2] / "data") / "comuni" / "manzini-savoia-isole"
RAW = D / "raw" / "ms_sicilia_sardegna.csv.gz"
URL = "https://zenodo.org/api/records/19352290/files/MS_corpus_aligned_tagged_v2.0_flat.csv/content"
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
SKIP = {"Aidone", "Nicosia", "San Fratello", "Sperlinga", "Arzachena", "Luras", "Santa Teresa di Gallura",
        "Tempio Pausania", "Trinità d'Agultu e Vignola", "Sassari", "Sennori", "Sorso", "Castelsardo", "Calasetta"}
DROP = ("2.9", "3.2.1", "3.2.3", "3.5.5", "3.12", "4.8", "5.5", "5.6.1", "5.6.2", "5.8.1", "5.9", "7.4.1")
BAD_ITA = re.compile(r"\b(\w+) \1\b|\blo ne\b|\b(?:sto|stai|sta|stiamo|state|stanno) (?:a )?(?:(?:lo|la|li|le|ci|ti|mi|si|ne"
                     r"|gli) )?\w+(?<!nd)[oi]\b|\b(?:ne gli|si gli|gli ne|ci gli|mi ne|ti ne|si ne|ci ne|ti gli|mi gli|si lo"
                     r"|gli lo|gli la|ci lo|mi lo|ti lo|vi lo|ci la|mi la|ti la|vi la)\b"
                     r"|\b(?:ci|ne|gli|si|mi|ti|vi|lo|la|li|le) loro\b|\bho a \w+re\b"
                     r"|\b(?:per|a|di|da|senza) (?:non )?(?:(?:me|te|se|ce|ve) (?:lo|la|li|le|ne) |(?:lo|la|li|le|ti|mi|ci"
                     r"|vi|si|gli) )\w+re\b|\b(?:era|eri|sono|sei|è|siamo|siete) \w+ndo\b"
                     r"|\b(?:ho|hai|ha|abbiamo|avete|hanno|aveva|avevano) (?:venut|cadut|andat|partit|arrivat|uscit"
                     r"|entrat|mort|nat|rimast|salit|sces|tornat)[oaie]\b"       # dialect calques: "ci ha venuto"
                     r"|\bci (?:ha|hanno|aveva|avevano) (?!(?!tant|molt|poch)\w+[ts][oaie]\b)"   # "ci ha bambini"
                     r"|\b(?:viene|dorme|arriva|esce|entra) (?:\w+ )?(?:bambin|donne|uomini|ragazz)"  # "viene bambini"
                     r"|\b(?:lui|lei) vengono\b|\bne l[oaie]\b|\bche \w+re (?:io|tu|lui|lei)\b")
BAD_GLOSS = re.compile(r"[A-Z]{2,}|\b(?:ClS|Neg|Prt|Loc|Cl|Aux|Pres|Inf)\b|[-/()=\[\]…–—*]|\betc\b|\?\?|\bvs\b")
BAD_TEXT = re.compile(r"[/\[\]…=–—,;]|[A-Z]")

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
        w.writerows(r for r in rows if len(r) > reg and r[reg] in ("Sicilia", "Sardegna"))

FRONT = "ieɛɪə"
VOW = "aeiouəɛɔɪʊɐɑɒɨʉ"
ACC = {"a": "à", "e": "è", "ɛ": "è", "i": "ì", "o": "ò", "ɔ": "ò", "u": "ù"}
# multi-letter IPA first; each value is (before a front vowel, before another vowel, elsewhere)
COMMON = [("ttʃ", "cc", "cci", "cc"), ("tʃ", "c", "ci", "c"), ("ddʒ", "gg", "ggi", "gg"), ("dʒ", "g", "gi", "g"),
          ("ʎʎ", "gl", "gli", "gl"), ("ʎ", "gl", "gli", "gl"), ("ɲɲ", "gn", "gn", "n"), ("ɲ", "gn", "gn", "n"),
          ("kkw", "cqu", "cqu", "cqu"), ("kw", "qu", "qu", "qu"), ("kk", "cch", "cc", "cc"), ("k", "ch", "c", "c"),
          ("gg", "ggh", "gg", "gg"), ("g", "gh", "g", "g"), ("čč", "cc", "cci", "cc"), ("č", "c", "ci", "c")]
MAP = {
    "scn": [("ʈʈʂ", "ttr", "ttr", "ttr"), ("ʈʂ", "tr", "tr", "tr"), ("ɖɖʐ", "ddr", "ddr", "ddr"), ("ɖʐ", "dr", "dr", "dr"),
            ("ʂʈʂ", "str", "str", "str"), ("ʃʃ", "sc", "sci", "s"), ("ʃ", "sc", "sci", "s"),
            ("cc", "cch", "cchi", "cchi"), ("c", "ch", "chi", "chi"), ("ɟɟ", "ggh", "gghi", "gghi"),
            ("ɟ", "gh", "ghi", "ghi"), ("tts", "zz", "zz", "zz"), ("ts", "z", "z", "z"), ("ddz", "zz", "zz", "zz"),
            ("dz", "z", "z", "z"), ("ɖɖ", "dd", "dd", "dd"), ("ɖ", "d", "d", "d")] + COMMON,
    "srd": [("ʃʃ", "sc", "sci", "sc"), ("ʃ", "sc", "sci", "sc"), ("ʒʒ", "x", "x", "x"), ("ʒ", "x", "x", "x"),
            ("θθ", "th", "th", "th"), ("θ", "th", "th", "th"), ("tts", "tz", "tz", "tz"), ("ts", "tz", "tz", "tz"),
            ("ddz", "z", "z", "z"), ("dz", "z", "z", "z"), ("ɖɖ", "dd", "dd", "dd"), ("ɖ", "d", "d", "d"),
            # the glottal stop of Gavoi for /k/ ("ʔie" -> "chie"), the lateral fricative of Ittiri and Bosa, the
            # retroflex nasal of Galtellì, the palatal stop
            ("ʔʔ", "cch", "cc", "cc"), ("ʔ", "ch", "c", "c"), ("ɬɬ", "ll", "ll", "ll"), ("ɬ", "l", "l", "l"),
            ("ɳɳ", "nn", "nn", "nn"), ("ɳ", "n", "n", "n"), ("ɟɟ", "ggh", "gg", "gg"), ("ɟ", "gh", "g", "g")] + COMMON,
}
SIMPLE = {"scn": {"ð": "d", "β": "v", "ɣ": "g", "ʂ": "s"},
          "srd": {"ð": "d", "β": "b", "ɣ": "g", "z": "s", "ʂ": "s"}}
for _s in SIMPLE.values():
    _s.update({"ɛ": "e", "ɔ": "o", "ɪ": "i", "ʊ": "u", "ɐ": "a", "ɑ": "a", "ɒ": "o", "ɨ": "i", "ʉ": "u", "ŋ": "n",
               "ɱ": "m", "ř": "r", "w": "u", "ɾ": "r", "ɹ": "r"})
RARE = set("øʏæɜʁʌʐɭyœɤʈɸχɕʑ")      # sounds with no usual spelling (once the clusters above are read): left out


def word(w, lang):
    """One IPA word in the spelling of lang."""
    w = w.replace("̃", "").replace("̬", "").replace("ː", "").replace(":", "")
    stress = w.rfind("ˈ")
    vowels_after = sum(c in VOW for c in w[stress + 1:]) if stress >= 0 else 9
    final_stress = stress >= 0 and vowels_after == 1 and w[-1] in VOW and sum(c in VOW for c in w) > 1
    w = w.replace("ˈ", "")
    if len(w) > 2 and w[0] == w[1] and w[0] not in VOW + "ɖ":     # syntactic doubling: "ppapˈparɛ" -> "pappare"
        w = w[1:]
    out, i = [], 0
    while i < len(w):
        for ipa, front, back, cons in MAP[lang]:
            if w.startswith(ipa, i):
                nxt = w[i + len(ipa):i + len(ipa) + 1]
                out.append(front if nxt and nxt in FRONT else back if nxt and nxt in VOW + "jw" else cons)
                i += len(ipa)
                break
        else:
            out.append(SIMPLE[lang].get(w[i], w[i]))
            i += 1
    s = "".join(out)
    s = re.sub(r"(chi|ghi|gli|sci|ci|gi)i", r"\1", s)             # "chii" from a front glide
    if lang == "scn":                                             # the diphthongs of Modica, Leonforte: "miəgghiu"
        s = s.replace("iə", "ie").replace("uə", "uo")
    if final_stress and s and s[-1] in ACC:
        s = s[:-1] + ACC[s[-1]]
    return s


def spell(ipa, lang):
    ipa = re.sub(r"[()*]", "", ipa).replace("-", "")
    out = ["è" if t == "ɛ" else word(t, lang) for t in ipa.split()]
    s = ""
    for i, t in enumerate(out):
        s += t
        if i < len(out) - 1:
            s += "'" if t[-1] not in "aeiouəàèìòùj" and out[i + 1][0] in "aeiouəàèìòùj" else " "
    return s


def pairs():
    csv.field_size_limit(10 ** 9)
    with gzip.open(RAW, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            place, reg = r["official_placename"], r["Regione"]
            ipa, gloss = r["text"].strip(), r["gloss"].strip()
            chap = r["chap"].split("\t")[0].strip()
            if any(chap == d or chap.startswith(d + ".") for d in DROP) or BAD_ITA.search(gloss):
                continue
            if place in SKIP or not gloss or BAD_GLOSS.search(gloss) or BAD_TEXT.search(ipa):
                continue
            n = len(ipa.replace("-", " ").split())
            lang = "scn" if reg == "Sicilia" else "srd"
            text = spell(ipa, lang)
            if any(c in RARE for c in text) or n < 2 or len(gloss.split()) < 2 or n > len(gloss.split()) + 1:
                continue
            if re.search(r"[^a-zàèìòù' ]", text):                    # an IPA sign the maps do not cover
                continue
            yield lang, text, "it", gloss.rstrip(" .,;"), "", 0, f"{place} #{r['']}"


if __name__ == "__main__":
    write(D, pairs())
