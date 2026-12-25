"""Parable of the Prodigal Son (Luke 15:11-32) in the dialects of the provinces of Novara and of the Lomellina (and of
Vercelli, Biella, Locarno and Pavia) from A. Rusconi, I parlari del Novarese e della Lomellina (Novara, 1878), the
versions that the wikisource.org transcription in comuni/biondelli-figliol-prodigo does not have, aligned by verse
number with the Diodati 1885 and the KJV.

    python fetch/rusconi_prodigo.py [<data>] [--download]

Rusconi prints, after Diodati's Italian, one version per place, each sent to him by a local priest, teacher or
doctor, with numbered verses. The OCR is that of the copy uploaded to the Internet Archive with a Public Domain Mark
(the Padua copy has a worse OCR and a CC BY-NC-ND label on the scan); it reads the verse numbers badly ("42" for 12,
"4%" for 14, "#5" for 15, "96" for 26), so a version is located by the first words of its verse 11 and a line opens
verse n when its first token agrees with n digit by digit, allowing the letters and marks the OCR puts for a digit (as
in fetch/stalder_prodigo.py); a token that agrees with n + 1 opens n + 1, and verse n, which then ran into n - 1, is
lost with it. Footnotes, translators' signatures and verses with a stray digit or symbol or a length outside 0.4-1.8
times the Italian are left out. Left out are also: the Valsesia versions (Borgosesia, Agnona, Foresto, Varallo, Riva
Valdobbia: Piedmontese or Lombard, as in comuni/biondelli-figliol-prodigo), the Walser one of Rimella, Breme
(Lomellina, strongly Piedmontese), the two-column Groppello and the free retellings of Borgovercelli, Arona and
Milan, and the retellings of Vespolate and Semiana (first version), whose verses do not follow Luke; and every version whose verses mostly match one of comuni/biondelli-figliol-prodigo (letter trigrams), which
already has some of Rusconi's. Vercelli and Biella are pms, the rest lmo. The Bible texts are read from the
ebible.org files of comuni/biondelli-figliol-prodigo/raw. OCR errors are left: clean=0, group = rusconi-<place>.
"""
import csv, gzip, re, sys, pathlib, urllib.request, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "i-parlari-del-novarese-e-della-lomellina"
FILE = "I_parlari_del_Novarese_e_della_Lomellina_djvu.txt"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "comuni" / "rusconi-prodigo"
RAW = D / "raw" / (FILE + ".gz")
OLD = data_dir() / "comuni" / "biondelli-figliol-prodigo"
BIBLE = OLD / "raw"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{FILE}"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA)).read()))

# in book order: (first words of verse 11 in the OCR, place, lang); each is searched after the previous one
VERSIONS = [
    ("On om leva du mite", "Trecate", "lmo"), ("Un òmu leva du matali", "Galliate", "lmo"),
    ("Al gh'era na botta un òmu", "Borgomanero", "lmo"), ("On om g'heva du mattai", "Oleggio", "lmo"),
    ("Un'om ha gha bieu du matt", "Marano Ticino", "lmo"), ("Un om l'eva du mattai,", "Cameri", "lmo"),
    ("Un om l'eva du mattai.", "Romentino", "lmo"), ("On om leva du fioui", "Cerano", "lmo"),
    ("Oùn òm l'iva duu fieù", "Vigevano", "lmo"), ("Un om al gheva du matai;", "Bellinzago", "lmo"),
    ("Un om gh'eva dui mataj", "Fara", "lmo"), ("Un om al gheva dui mattai.", "Ghemme", "lmo"),
    ("Nom al gheva dùi matai", "Carpignano", "lmo"), ("Oun om al gheva dui mattai", "Maggiora", "lmo"),
    ("Ona vota gh'era on om con duj", "Romagnano Sesia", "lmo"),
    ("N'a vota gh'era on om con dui", "Romagnano Sesia 2", "lmo"),
    ("Al gh'era un scior ch'al gh'eva", "Grignasco", "lmo"), ("Un omail gheva doi maltai", "Grignasco 2", "lmo"),
    ("Un om al gheva dui matai;", "Gozzano", "lmo"), ("Oun cim l'ha vu dui fieuj", "Ameno", "lmo"),
    ("Alghera un om ch' al gheva dui", "Orta", "lmo"), ("Oun òomm al gh'eva dui fiveui", "Nonio", "lmo"),
    ("Alghera una vuota un om chal", "Omegna", "lmo"), ("Un omm al gheva dui mattai;", "Massiola", "lmo"),
    ("Gh'éva un omm ca gà vi dù", "Castelletto Ticino", "lmo"), ("Un omal g'aveva du fieui", "Belgirate", "lmo"),
    ("Un om u gh'eva du fici", "Intra", "lmo"), ("Un omm u gh'aveva du ficeu", "Cannobio", "lmo"),
    ("In omo gheva dui fiji", "Vanzone", "lmo"), ("Ona volta è gh' era òn omm", "Domodossola", "lmo"),
    ("Na volta gheva n' òomm", "Novara", "lmo"), ("Un om ai gheva du matai", "Cameriano", "lmo"),
    ("Un òma gheva du matài", "Momo", "lmo"), ("Un om al gheva di ficu", "Cassolnovo", "lmo"),
    ("Un om gheva «ddu fieu", "Gravellona Lomellina", "lmo"), ("Ouna volta gh' eva oun om", "Vespolate", "lmo"),
    ("Na volta gh 'eva jun", "Terdobbiate", "lmo"), ("Una volta a gheva un om che", "Borgolavezzaro", "lmo"),
    ("A jéva un om cléèva", "Cilavegna", "lmo"), ("Un om 'l gaveva du fieu", "Mortara", "lmo"),
    ("Un omal gàva du fioì", "Robbio", "lmo"), ("Un om al gh'ava du fieù", "Gambolò", "lmo"),
    ("Oùn om acl ghiva du fieu", "Garlasco", "lmo"), ("Un om gava du fieu,", "Cambiò", "lmo"),
    ("Una volia al ghera un om", "Semiana", "lmo"), ("Un om al gava du fieu;", "Semiana 2", "lmo"),
    ("Un 'om al gava du fieu", "Lomello", "lmo"), ("Una votta al ghera un om cal", "Mede", "lmo"),
    ("Un omm al ghiva du fieu", "Mede 2", "lmo"), ("Un padaer al gava du fieu", "Sannazzaro de' Burgondi", "lmo"),
    ("Gh'era un om con du fieu", "Sannazzaro de' Burgondi 2", "lmo"), ("Un òm l'ava doi fidi", "Vercelli", "pms"),
    ("Un òma Veja dui fidi", "Biella", "pms"), ("On um Và avut du fiò", "Locarno", "lmo"),
    ("Gh'era ona volta on òm, chal", "Pavia", "lmo"),
]
# free retellings whose verse numbers do not follow Luke (Semiana 1 runs one or two verses ahead from verse 17)
RETOLD = {"Vespolate", "Semiana"}
LOOK = {"1": "1il|!It4f#${}T", "2": "2a9%?", "0": "0oO", "5": "5§S", "9": "9g", "7": '7"', "3": "3$", "4": "4%",
        "6": "6", "8": "8"}
NUM = re.compile(r"[^\s]{1,4}")
SIGN = re.compile(r"\b(?:[A-Z]{3,}|Avv|Sac|Sacerd|Prof|Dott|Arcipr|Prev|Parr|Teol|Rusconi)\b|Tratt|volt[aà] da")
JUNK = re.compile(r"[—-]\s*\d+\s*[—-]|[IVXLC]+|.{0,4}")


def luke15(v):
    out = {}
    with zipfile.ZipFile(BIBLE / f"{v}_vpl.zip") as z:
        for line in z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
            m = re.match(r"LUK 15:(\d+) (.*)", line)
            if m and int(m[1]) >= 11:
                out[int(m[1])] = m[2].replace("[", "").replace("]", "")
    return out


def opens(tok, n):
    """Does the token ("42.", "4%", "#5", "96,", "260.") stand for verse number n?"""
    dot = tok[-1:] in ".,"
    tok = tok.rstrip(".,:;")
    s = str(n)
    if len(tok) == 1:                   # the tens digit lost ("5." for 25)
        return dot and tok == s[1]
    for t in ([tok] if len(tok) == 2 else [tok[:2], tok[1:]] if len(tok) == 3 else []):
        if all(a == b or a in LOOK[b] for a, b in zip(t, s)) and (dot or t == s):
            return True
    return False


def versions(lines):
    starts, pos = [], next(i for i, l in enumerate(lines) if l.startswith("ii. Un uomo aveva due"))
    for first, place, lang in VERSIONS:
        pos = next(i for i in range(pos + 1, len(lines)) if re.match(r"^\S{1,4}[.,] " + re.escape(first), lines[i]))
        starts.append((pos, place, lang))
    for k, (a, place, lang) in enumerate(starts):
        b = starts[k + 1][0] if k + 1 < len(starts) else a + 200
        cur, nxt, skip = {11: lines[a].split(" ", 1)[1]}, 12, False
        for l in lines[a + 1:b]:
            if not l or JUNK.fullmatch(l):
                continue
            tok = l.split(" ", 1)
            if len(tok) == 2 and nxt <= 32 and NUM.fullmatch(tok[0]) and opens(tok[0], nxt):
                cur[nxt], nxt, skip = tok[1], nxt + 1, False
            elif len(tok) == 2 and nxt <= 31 and NUM.fullmatch(tok[0]) and opens(tok[0], nxt + 1):
                cur[nxt] = "#"                 # verse nxt lost its number: it ran into nxt - 1, which is spoiled
                cur[nxt - 1] += " #"
                cur[nxt + 1], nxt, skip = tok[1], nxt + 2, False
            elif skip:
                continue
            elif re.match(r"\(\w{1,3}\)\s", l):     # a footnote: the verse it interrupts is spoiled
                cur[nxt - 1] += " #"
                skip = True
            elif SIGN.search(l) and nxt > 32:   # the translator's signature closes the version
                break
            elif SIGN.search(l) and len(l.split()) <= 4 and re.search(r"[A-Z]{3,}", l):
                cur[nxt - 1] += " #"
                skip = True
            else:
                cur[nxt - 1] += " " + l
        yield place, lang, cur


def grams(t):
    t = re.sub(r"[^a-zàèéìòóù]", "", t.lower())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def known():
    """Letter trigrams of every verse already in comuni/biondelli-figliol-prodigo, by group and Italian verse."""
    out = {}
    with open(OLD / "pairs.tsv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["pivot"] == "it":
                out.setdefault(r["group"], {})[r["ref"]] = grams(r["text"])
    return out


def seen(good, old):
    """The highest mean similarity (Jaccard of letter trigrams) of a version's verses to the same verses of an old
    version: about 0.15 between different places, 0.35-0.55 for a version also on Wikisource in respelled form."""
    best = 0
    for vs in old.values():
        sims = [len(grams(t) & vs[it[k]]) / max(1, len(grams(t) | vs[it[k]])) for k, t in good.items() if it[k] in vs]
        if sims:
            best = max(best, sum(sims) / len(sims))
    return best


def clean(t):
    t = re.sub(r"\(\w{1,3}\)", "", t)                                   # footnote calls
    t = re.sub(r"(\w)[-¬] (\w)", r"\1\2", t)
    t = re.sub(r"\s+([,.;:!?])", r"\1", " ".join(t.replace("’", "'").replace("‘", "'").split())).strip()
    t = re.sub(r"['\"]1\b", "'l", t)                                    # the article 'l read as '1
    t = re.sub(r"(?<!\w)[1|](?=' ?\w)", "l", t)                          # and l' as 1' or |'
    t = t.replace("°", "'")                                             # the apostrophe read as a degree sign
    t = re.sub(r"(?<!\S)[PV](?=(?:era|e|è|é|ha|à|eva|ava|iva|an|andà|andai)\b)", "l'", t)   # l' read as P, V
    return t


lines = [" ".join(l.replace("’", "'").split()) for l in gzip.open(RAW, "rt", encoding="utf-8", errors="replace")]
it, en = luke15("ita1885"), luke15("eng-kjv")
old = known()
rows = []
for place, lang, vs in versions(lines):
    if place in RETOLD:
        continue
    good = {}
    for k, t in vs.items():
        t = clean(t)
        if "#" in t or re.search(r"\d|[\\{}<>|*»«„$§@^~/£©®€%°■•]|\w[A-Z]|[a-z]-\s", t) \
                or t.endswith("-") or len(t) > 1.8 * len(it[k]) or len(t) < 0.4 * len(it[k]):
            continue
        good[k] = t
    dup = seen(good, old)
    if dup > 0.28:
        print(f"{place}: already in biondelli-figliol-prodigo (similarity {dup:.2f})", file=sys.stderr)
        continue
    g = "rusconi-" + place.lower().replace("'", "").replace(" ", "-")
    for k, t in good.items():
        i = re.sub(r"^Disse ancora: (\w)", lambda m: m[1].upper(), it[k], flags=re.I)
        e = re.sub(r"^And he said, (\w)", lambda m: m[1].upper(), en[k].lstrip("¶ "))
        rows += [(lang, t, "it", i, "", 0, g), (lang, t, "en", e, "", 0, g)]
    print(f"{place}: {len(vs)} verses read, {len(good)} kept", file=sys.stderr)
print(write(D, rows), file=sys.stderr)
