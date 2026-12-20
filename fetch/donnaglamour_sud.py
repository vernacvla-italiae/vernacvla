"""Proverbs of Apulia and Calabria in the articles of the magazine Donnaglamour.it ("Proverbi pugliesi in dialetto
con traduzione in italiano", "Proverbi calabresi ..."), each list item written as "dialect. (Italian)"; the reader
of the items is the one of fetch/donnaglamour.py.

    python fetch/donnaglamour_sud.py <data> [--download]

The Calabrian items are cal; the Apulian article mixes Barese, Tarantino and Gargano proverbs (apu) with a few
Salentine ones, which are listed by hand in SAL. The items checked by hand whose translation gives only the sense
(DROP) are left out, a trailing explanation after the translation is cut, and a few typos of the article are fixed
(FIX); clean=0; group = article. --download fetches the pages (one request a second) into raw/ (gzipped).
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from donnaglamour import UA, pairs

PAGES = {"proverbi-pugliesi": "apu", "proverbi-calabresi": "cal"}

# checked by hand: Salentine proverbs of the Apulian article
SAL = ("Comu mànci, pàchi", "Ventre china riposu", "Bivite lu mieru", "Li cuai de la pignata", "Ddu nc’è ffumu")
# checked by hand: the translation gives only the sense
DROP = ("Viàte a cchèdda case", "Vaele cchièu a ssapà", "U mèste d’àssce", "Chine ha salute ha dinari",
        "Cu non m’boli", "Chi sta dintru o te")
FIX = {"Ungi lasse che la ruota cammina": "Ungi l’asse che la ruota cammina",
       "Chi pecora di fa, il lupo se lo mangia": "Chi pecora si fa, il lupo se lo mangia",
       "Ci tardi arriva, male alloggia": "Chi tardi arriva, male alloggia",
       "Fai quello che dicono io e non quello che faccio io": "Fai quello che dico io e non quello che faccio io",
       "Il cazolaio “ticche e tticche” sempre lavora e mai è ricco":
       "Il calzolaio “ticche e tticche” sempre lavora e mai è ricco"}


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "donnaglamour-sud"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for p in PAGES:
            if not (raw / f"{p}.html.gz").exists():
                url = f"https://www.donnaglamour.it/{p}/lifestyle/"
                (raw / f"{p}.html.gz").write_bytes(gzip.compress(urllib.request.urlopen(
                    urllib.request.Request(url, headers=UA), timeout=60).read()))
                time.sleep(1)
    rows = []
    for p, lang in PAGES.items():
        for d, it in pairs(gzip.decompress((raw / f"{p}.html.gz").read_bytes()).decode("utf-8")):
            if d.startswith(DROP):
                continue
            it = FIX.get(it, re.split(r",\s*è una specie di\b", it)[0])
            rows.append(("sal" if d.startswith(SAL) else lang, d, "it", it, "", 0, p))
    write(out, rows)
