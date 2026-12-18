"""Sentences of Veneto, Friuli and Trentino-Alto Adige in the Manzini & Savoia (2005) corpus, I dialetti italiani e
romanci, as digitized by Mazzaggio, Binazzi et al. (Zenodo 19352290, v2.0): each dialect example, in IPA, with the
authors' Italian gloss. The north-west is in comuni/manzini-savoia-nw, whose filters and spelling are imported here.

    python fetch/manzini_savoia_ne.py [<data>] [--download]

--download fetches the flat CSV of the whole corpus (42 MB) and keeps, gzipped, only the rows of these regions.
Varieties by place: Livinallongo (Corte, Sief, Andraz), Colle Santa Lucia, Selva di Cadore, Val di Zoldo and the
Val di Non (Livo, Tuenno) lld_misc; Corvara, Badia and Marebbe lld; Selva di Val Gardena lld_gherd; Moena
lld_fassan; Friuli (Carnia, Forni, the Valcellina and the Pordenone plain) fur; the rest of Veneto and Molina di
Ledro vec. Vermiglio (Val di Sole, 20 rows) is left out as uncertain. Unlike the north-west, the subject clitic tag "ClS" of
the gloss is dropped instead of the example ("a ˈklamiŋ co ˈfradi", "ClS chiamano suo fratello"). The spelling is the northern one of
manzini_savoia_nw.py, with /ʒ/ as j in Ladin and Friulian, word-initial /z/ as x in Venetian ("xe"), and for
Friulian the palatal stops /c ɟ/ as cj and gj, /tʃ/ before a back vowel as ç and long vowels with a circumflex
(â ê î ô û). clean=0, group = place and CSV row.
"""
import csv, gzip, io, re, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
_argv, sys.argv = sys.argv, [a for a in sys.argv if a != "--download"]
import manzini_savoia_nw as ms  # noqa: E402  (its own --download runs only under __main__)
sys.argv = _argv
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = Path(args[0] if args else Path(__file__).resolve().parents[2] / "data") / "comuni" / "manzini-savoia-ne"
RAW = D / "raw" / "ms_nordest.csv.gz"
REGIONS = ("Veneto", "Friuli-Venezia Giulia", "Trentino-Alto Adige", "Trentino Alto-Adige")
PLACE = {"Andraz (Livinallongo del Col di Lana)": "lld_misc", "Corte (Livinallongo del Col di Lana)": "lld_misc",
         "Sief (Livinallongo del Col di Lana)": "lld_misc", "Colle Santa Lucia": "lld_misc",
         "Selva di Cadore": "lld_misc", "Val di Zoldo": "lld_misc", "Livo": "lld_misc", "Tuenno": "lld_misc",
         "Badia": "lld", "Corvara in Badia": "lld", "Marebbe": "lld", "Selva di Val Gardena": "lld_gherd",
         "Moena": "lld_fassan", "Molina di Ledro": "vec"}
SKIP = {"Vermiglio"}
LONG = {"a": "â", "e": "ê", "ɛ": "ê", "i": "î", "o": "ô", "ɔ": "ô", "u": "û"}
ms.ZH.update({"vec": "x", "fur": "j", "lld": "j", "lld_gherd": "j", "lld_fassan": "j", "lld_misc": "j"})
FUR_MAP = [("cc", "cj", "cj", "cj", "cj"), ("c", "cj", "cj", "cj", "cj"), ("ɟɟ", "gj", "gj", "gj", "gj"),
           ("ɟ", "gj", "gj", "gj", "gj"), ("ttʃ", "cc", "zz", "c", "c"), ("tʃ", "c", "ç", "c", "c")]
NW_MAP = list(ms.MAP)
# the subject clitic, which Italian lacks, is glossed "ClS" ("ClS chiamano suo fratello"): the tag, an empty "()"
# and a final "etc." are dropped from the gloss, and the rest goes through the filters
# glosses that copy the dialect order or auxiliary: a clitic before an infinitive ("di lo chiamare", "vorrei lo
# fare"), a reflexive or impersonal with avere ("mi avevo lavato", "si ha dormito")
LIT = re.compile(r"\b(?:lo|la|li|le|ne|mi|ti|ci|vi|si|gli) \w+(?:are|ere|ire)\b|\b(?:mi|ti|si|ci|vi) (?:ho|hai|ha|abbiamo"
                 r"|avete|hanno|avevo|avevi|aveva|avevamo|avevate|avevano)\b")
CLS = re.compile(r"\bClS(?:-\w+)?\b\s*|\(\)\s*|,?\s*\betc\.?\s*$")


def lang_of(place, reg):
    if place in PLACE:
        return PLACE[place]
    return "fur" if reg == "Friuli-Venezia Giulia" else "vec"


def word(w, lang):
    if lang == "fur":
        # long vowels: keep the length as a circumflex, which word() would drop
        w = re.sub(r"([aeiouɛɔ])(ˈ?)[ːː:]", lambda m: m.group(2) + "\0" + m.group(1), w)
        ms.MAP[:] = FUR_MAP + [m for m in NW_MAP if m[0] not in {x[0] for x in FUR_MAP}]
        try:
            s = ms.word(w, lang)
        finally:
            ms.MAP[:] = NW_MAP
        return re.sub("\0(.)", lambda m: LONG.get(m.group(1), m.group(1)), s).replace("\0", "")
    s = ms.word(w, lang)
    if lang == "vec" and s.startswith("z") and not w.startswith(("dz", "ts", "ˈdz", "ˈts")):
        s = "x" + s[1:]
    return s


def spell(ipa, lang):
    ipa = re.sub(r"[()*?!.]", "", ipa).replace("-", "")
    out = [word(t, lang) for t in ipa.split()]
    s = ""
    for i, t in enumerate(out):
        s += t
        if i < len(out) - 1:
            s += "'" if t[-1] not in "aeiouëöüäàèìòùâêîôûj" and out[i + 1][0] in "aeiouëöüäàèìòùâêîôûj" else " "
    return s


def pairs():
    csv.field_size_limit(10 ** 9)
    with gzip.open(RAW, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            place, reg = r["official_placename"].strip(), r["Regione"]
            ipa, gloss = r["text"].strip(), CLS.sub("", r["gloss"]).strip()
            chap = r["chap"].split("\t")[0].strip()
            if reg not in REGIONS or place in SKIP:
                continue
            if any(chap == d or chap.startswith(d + ".") for d in ms.DROP) or ms.BAD_ITA.search(gloss) or ms.NEG.search(gloss) \
                    or LIT.search(gloss):
                continue
            if not gloss or ms.BAD_GLOSS.search(gloss) or ms.BAD_TEXT.search(ipa):
                continue
            n = len(ipa.replace("-", " ").split())
            if any(c in ms.RARE for c in ipa) or n < 2 or len(gloss.split()) < 2 or n > len(gloss.split()) + 1:
                continue
            lang = lang_of(place, reg)
            yield lang, spell(ipa, lang), "it", gloss.rstrip(" .,;"), "", 0, f"{place} #{r['']}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(ms.URL, headers={"User-Agent": ms.UA})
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
