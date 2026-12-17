"""Parable of the Prodigal Son (Luke 15:11-32) in four Corsican versions of 1838-1845 (Ajaccio, the countryside of
Ajaccio, Vico, Bastia) from C. Salvioni, Versioni sarde, corse e caprajese della parabola del figliuol prodigo tratte
dalle carte Biondelli (1913), aligned by verse number with the Diodati 1885 and the KJV.

    python fetch/salvioni_prodigo_cos.py [<data>] [--download]

The OCR of the PHAIDRA (Padova) scan on the Internet Archive is too poor to use (it reads final -u as -a, "li" for
"h", and garbles a word or more in most verses), so the verses below were transcribed by hand from the scan (pages
29-34 of the booklet); --download fetches that OCR, kept in raw/ only for reference. The Vico version marks with a
raised v a b sounding between b and v ("aᵛbia"); the mark is dropped ("abia"). Only versions A to D number their
verses (the second Bastia version, the Sartene and the Capraia ones are left out), and of these only the verses that
the first OCR-based version of this converter kept are transcribed. The Bible texts are read from
comuni/biondelli-figliol-prodigo/raw (run fetch/biondelli_figliol_prodigo.py --download first). clean=0, group is the
version.
"""
import gzip, re, sys, pathlib, urllib.request, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

ID = "Versioni-sarde-corse-e-caprajese-della-parabola-del-figliuol-prodigo-tratte-dall-PHAIDRA_o_79974"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "corso" / "salvioni-figliol-prodigo"
RAW = D / "raw" / "salvioni_sarde_corse_djvu.txt.gz"

VERSES = {
    "Ajaccio": {
        12: "Lu chiucu a dittu a lu Babbu: o Bà, dammi la me parti di li beni chi mi tocca. Lu Babbu allora feci li "
            "parti l'istessi tra elli.",
        23: "E circati lu vitellu lu più grassu e tumbetulu, magnemmu e femmu grand aligrezza.",
        25: "Lu figliuolu grandi ch'era in campagna, quandu riturnava, ch'era vicinu a la so casa à intesu chi sunavani "
            "e ballavani.",
        26: "À chiamatu subitu un dili so servi e gh'à dittu cos'era quista cosa.",
        27: "E quillu gh'à rispostu, è vinutu to fratellu, e Babbitu à tumbatu un vitellu lu più grassu parcosa l'à "
            "truvatu sanu e gagliardu.",
        28: "Ellu allora si e astizzatu, e nun vulia più entra in casa. Lu Babbu allora esciutu fora e à cuminciatu a "
            "prigallu d'entra in casa.",
        31: "Ma lu Babbu ghi dissi a lu figliuolu: tu sei sempri cummecu, e tuttu quillu chi aghiu è toiu.",
    },
    "campagna di Ajaccio": {
        11: "Un omu avia due figlioli.",
        12: "E lu più chiucu d'elli dissi au babbu: o bà dammi la parti dili beni chi mi tocca. E feci tra elli la "
            "divisioni dela so eredità.",
        19: "Aval nun sò più degno d'essa chiamatu lu to figliolu; trattami come uno deli tò servi.",
        21: "E lu figliolu li dissi: o ba aghiu peccatu in faccia a Dio e in faccia a te; aval nun sò più degnu d'essa "
            "chiamatu lu to figliolu.",
        26: "E chiamò unu dili servi e li domandò cosa fussi.",
        28: "E ellu si missi in collera e nun vulia entra. Lu babbu dunqua surtì fora e cominciò a falli dili dumandi.",
        32: "Aval bisogna fà ribotta e stà allegri, perchè to fratello ch'era mortu è turnatu in vita; s'era spersu e "
            "s'è ritrovatu.",
    },
    "Vico": {
        11: "E aghiunse: un ómu abia dui figlióli.",
        23: "Andate a piglià u bitellu grassu, e tumbatelu, si magni e si faccia festa.",
        24: "Perchè questu mè figliólu éro mórtu ed è risuscitatu, s'éra persu, e si è trubatu, e cuminciénu a fà "
            "festa.",
        29: "Ma ellu rispose; e disse a u bapu: sonu tant'anni che bi serbu e nu h'achiu mai disubiditu, e un bi sete "
            "mai dignatu di dammi un caprettu per magnallu cui mé amichi.",
        30: "A bà pòi che è binutu questu bostru figliólu che ha consummatu u sóiu in dunnacce, abete tumbatu per ellù "
            "u bitéllu grassu.",
        32: "Ma éra justa di magnà, di bee, di fà fésta, perchè stu to fratéllu éra mórtu, ed è risuscitatu, s'éra "
            "persu e s'è trubatu.",
    },
    "Bastia a": {
        17: "A la fine essendusi messu a pensà, disse in fra se: Ci so tanti servidori a paga in casa du miò vapu "
            "ch'anu tantu da manghià chi li n'avanza e eo mi morgu qui di fame!",
        22: "Allora u vapu disse a i so servidori: Purtate subitu a più bella ropa e bestitelu; e mettiteli un anellu "
            "in ditu, e calzatelu.",
        23: "Purtate ancu u vitellu grassu, e ammazzatelu; e si faccia un bon pranzu.",
        25: "In quellu mentre, u figliolu grende ch'era in campagna, benne; e quandu fu bicinu a casa, intese chi "
            "sunavanu e ballavanu.",
        26: "Chiamò dunque unu di servidori, e li dumandò cosa era.",
        27: "U servidore li rispose: E arrivatu u vostru fratellu, e u vostru vapu avendulu vistu in bona salute ha "
            "fattu ammazzà u vitellu grassu, e face fa festa.",
    },
}

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))


def luke15(bible, v):
    """Luke 15:11-32 of an ebible.org VPL file (as in salvioni_prodigo.py, which runs on import)."""
    out = {}
    with zipfile.ZipFile(bible / f"{v}_vpl.zip") as z:
        for line in z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
            m = re.match(r"LUK 15:(\d+) (.*)", line)
            if m and int(m[1]) >= 11:
                out[int(m[1])] = re.sub(r"^(\W*)([^\W\d_]{2,})", lambda x: x[1] + (x[2].capitalize() if x[2].isupper()
                                        else x[2]), m[2].replace("[", "").replace("]", ""))
    return out


if __name__ == "__main__":
    bible = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"
    it, en = luke15(bible, "ita1885"), luke15(bible, "eng-kjv")
    rows = []
    for name, vs in VERSES.items():
        for k, t in vs.items():
            rows += [("cos", t, "it", it[k], "", 0, name), ("cos", t, "en", en[k].replace("¶ ", ""), "", 0, name)]
    write(D, rows)
