"""Questionnaire on bare nouns of Guardiano, Cambria and Stalfieri (2022), the places of Apulia, the Salento,
Calabria and Basilicata: each Italian sentence and its English translation with the version of the dialect.

    python fetch/guardiano_nomi_nudi_sud.py [<data>] [--download]

The supplementary material of C. Guardiano, M. Cambria, V. Stalfieri, "Number Morphology and Bare Nouns in Some
Romance Dialects of Italy", Languages 7 (2022) 255, gives for each place a table of about 60 sentences: Italian
version, English translation, the dialect version (in a broad phonetic transcription) and, when the dialect sentence
says something else, its own English translation. The table is read from the text runs of `pdftohtml -xml`: the
columns are found from the header, a row runs from its number to the next number or section title, the
watermark of the PDF is dropped. The Italian is red when it is ungrammatical (a bare noun that Italian does
not allow): then, and when the dialect sentence has its own English, only the English pivot is kept. In the
dialect "*(lə)" (the article cannot be left out) and "(lə)" become "lə"; sentences with "/" (alternatives) or
with a bare "*" are left out. The transcription is turned into the Italianate spelling of
fetch/manzini_savoia_sud.py ("ajirə lə tsiane" -> "ajirə lə ziane", "kkjatu" -> "cchjatu"). clean=0,
group = place:number. --download fetches the 12 PDFs into raw/ (gzipped).
"""
import gzip, html, re, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write

_argv, sys.argv = sys.argv, sys.argv[:1]  # manzini_savoia_sud reads sys.argv when imported
from manzini_savoia_sud import spell
sys.argv = _argv

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.parametricomparison.unimore.it/wp-content/uploads/2026/05/"
FILES = {"84000031512_Bari_BN_1": ("Bari", "apu"), "84000031713_Barletta_BN_1": ("Barletta", "apu"),
         "84000031814_Taranto_BN_1": ("Taranto", "apu"), "84000034617_Cellino_San_M": ("Cellino San Marco", "sal"),
         "84000032218_Mesagne_BN_1": ("Mesagne", "sal"), "84000032319_Botrugno_BN_1": ("Botrugno", "sal"),
         "84000032016_Verbiaro_BN_1": ("Verbicaro", "cal"), "84000032520_Cutro_BN_1": ("Cutro", "cal"),
         "84000032621_Nicastro_BN_1": ("Nicastro", "cal"), "84000032722_Catanzaro_BN_": ("Catanzaro", "cal"),
         "84000035723_Reggio_Calabr": ("Reggio Calabria", "cal"),
         "84000031915_Francavilla_B": ("Francavilla in Sinni", "luc")}
# checked by hand: the English of the dialect sentence was copied from another place (the dialect says what the
# original says), or the dialect sentence says something else and has no English of its own
EN2_WRONG = {"Bari:34", "Verbicaro:34", "Cellino San Marco:34"}
DROP = {"Catanzaro:25"}

TEXT = re.compile(r'<text top="(\d+)" left="(\d+)" width="(\d+)" height="(\d+)" font="(\d+)">(.*?)</text>')


def runs(pdf):
    """(page, top, left, text, red, estimated) of every text run of the PDF, without the watermark, the header and the footer."""
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "f.pdf"
        p.write_bytes(pdf)
        xml = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", str(p)], capture_output=True, text=True).stdout
    fonts = {m[0]: (m[1], m[2]) for m in re.findall(r'<fontspec id="(\d+)" size="\d+" family="([^"]+)" color="([^"]+)"', xml)}
    out = []
    for n, page in enumerate(xml.split("<page ")[1:]):
        height = int(re.search(r'height="(\d+)"', page).group(1))
        for top, left, width, _, font, t in TEXT.findall(page):
            t = html.unescape(re.sub(r"<[^>]+>", "", t)).rstrip()
            fam, color = fonts.get(font, ("", ""))
            top, left, width = int(top), int(left), int(width)
            if not t.strip() or fam == "Courier" or top < 0.14 * height or top > 0.91 * height:
                continue
            # a run can span two cells ("C'è vino che ...  There's wine that ..."): split it at 2+ spaces,
            # placing each part in proportion to its offset in the run
            for part in re.finditer(r"\S+(?: \S+)*", t):
                out.append((n, top, left + width * part.start() // max(1, len(t)), part.group(),
                            color.lower() == "#ff0000", part.start() > 0))
    return out


def table(pdf):
    """Rows (number, italian, italian_is_red, english, dialect, english_of_dialect)."""
    rs = runs(pdf)
    head = [r for r in rs if r[3].startswith(("Italian version", "English translation"))]
    it_x = min(r[2] for r in head if r[3].startswith("Italian"))
    en_x = sorted(r[2] for r in head if r[3].startswith("English"))
    en_x, en2_x = en_x[0], en_x[-1]
    hrow = [r for r in rs if r[0] == head[0][0] and abs(r[1] - head[0][1]) < 5 and en_x < r[2] < en2_x]
    dl_x = min(r[2] for r in hrow)
    top = max(h[1] for h in head if h[0] == head[0][0]) + 20  # the header ends here, on the first page only
    body = sorted((r for r in rs if r[0] > head[0][0] or r[1] > top), key=lambda r: (r[0], r[1], r[2]))
    y = lambda r: r[0] * 10000 + r[1]
    marks = [r for r in body if r[2] < it_x - 10]  # numbers and section titles
    rows = []
    for i, m in enumerate(marks):
        num = re.match(r"(\d+)\.(?:\s+(.+))?$", m[3])  # the number can share its run with the Italian
        if not num:
            continue
        lo, hi = y(m) - 8, (y(marks[i + 1]) - 8 if i + 1 < len(marks) else 10 ** 9)
        cells = {"it": [num.group(2)] if num.group(2) else [], "en": [], "dl": [], "en2": []}
        red = m[4] and bool(num.group(2))
        for r in body:
            if not lo <= y(r) < hi or r[2] < it_x - 10:
                continue
            x = r[2] + (40 if r[5] else 10)  # the left of a split part is only estimated
            col = "it" if x < en_x else "en" if x < dl_x else "dl" if x < en2_x else "en2"
            cells[col].append(r[3])
            red |= col == "it" and r[4]
        it, en, dl, en2 = (re.sub(r"\s*\(=[^()]*\)", "", " ".join(cells[c])) for c in ("it", "en", "dl", "en2"))
        rows.append((int(num.group(1)), it, red, en, dl, en2))
    return rows


def dialect(s):
    s = re.sub(r"\*?\(([^()]*)\)", r"\1", s)
    # starred or doubtful (? ??) sentences, alternatives, several sentences (a. b.)
    if not s.strip() or re.search(r"[*/]|^\s*\?|(?:^|\s)[a-d]\.(?:\s|$)", s):
        return None
    s = s.replace("ʤ", "dʒ").replace("ʧ", "tʃ")
    end = s.rstrip()[-1] if s.rstrip()[-1] in "?!" else ""
    # kj, gj are the palatal stops that the IPA of Manzini and Savoia writes c, ɟ; å is a plain a
    s = re.sub(r"kkj|kj|ggj|gj", lambda m: {"kkj": "cc", "kj": "c", "ggj": "ɟɟ", "gj": "ɟ"}[m.group()], s).replace("å", "a")
    return spell(s.rstrip(" ?!.")) + end


if __name__ == "__main__":
    data = Path(next((a for a in sys.argv[1:] if not a.startswith("--")),
                     Path(__file__).resolve().parents[2] / "data"))
    out = data / "comuni" / "guardiano-nomi-nudi-sud"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            if not (raw / f"{f}.pdf.gz").exists():
                req = urllib.request.Request(BASE + f + ".pdf", headers=UA)
                (raw / f"{f}.pdf.gz").write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=60).read()))
                time.sleep(1)
    rows = []
    for f, (place, lang) in FILES.items():
        for num, it, red, en, dl, en2 in table(gzip.decompress((raw / f"{f}.pdf.gz").read_bytes())):
            g = f"{place}:{num}"
            d = dialect(dl)
            if not d or g in DROP:
                continue
            if en2 and g not in EN2_WRONG:
                # the English of the dialect sentence; a dialect side much longer than it holds more than one sentence
                if "/" not in en2 and len(d.split()) <= 1.5 * len(en2.split()) + 1:
                    rows.append((lang, d, "en", en2, "", 0, g))
                continue
            if en and "/" not in en:
                rows.append((lang, d, "en", en, "", 0, g))
            if it and not red and "/" not in it:
                rows.append((lang, d, "it", it, "", 0, g))
    write(out, rows)
