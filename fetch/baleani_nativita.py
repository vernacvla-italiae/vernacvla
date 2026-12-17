"""Gospel passages of the Nativity in the dialects of Apulia and Calabria from Manlio Baleani (ed.),
"A Betlemme giunsero solo pastori, re magi, soldati. La Natività nei dialetti italiani" (Quaderni del
Consiglio regionale delle Marche 338, Ancona, 2020), aligned by verse with the Italian Diodati 1885
and the English KJV (ebible.org, public domain).

    python fetch/baleani_nativita.py <data> [--download]

Two versions are taken: Matthew 2:1-12 in the Cosentino of Raffaele Maria Lucente (Lu Vancieliu
secunnu Mattio, London, L. L. Bonaparte, 1862), printed with its verse numbers, and Luke 2:8-20 in
the Barese of Luigi Canonico (U Vangèle chendate da le quatte evangeliste, Roma, 2014), printed as
running text and cut into verses at the openings listed in BARI_VERSES. The Crotonese passage
(Paonessa 2003) retells Matthew 2:13-18 too freely to be aligned and is left out. --download fetches
the PDF (the server omits the intermediate certificate, which is fetched from the URL its
certificate names and added to the trusted ones) and keeps only its text, gzipped, in raw/.
"""
import gzip, io, re, ssl, subprocess, sys, tempfile, time, zipfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.consiglio.marche.it/informazione_e_comunicazione/pubblicazioni/quaderni/pdf/338.pdf"
INTERMEDIATE = "http://crt.sectigo.com/SectigoPublicServerAuthenticationCADVR36.crt"
D = data_dir() / "comuni" / "baleani-nativita"
RAW = D / "raw"
BARI_VERSES = [  # opening words of Luke 2:8-20 in the Barese text
    "A ccudde paiise", "E a l’ambrevise u u-angeue", "Ma u u-angeue", "percè iosce iè",
    "E ccusse iè pe vvu", "E a l’ambrevise nzìime", "«Ghelorie a Ddì", "E quanne l’angeue",
    "E scèrene fescènne", "Doppe ca u vedèrene", "E ttutte le chidde", "ma Marì se tenève",
    "Quinde le pasture"]


def get(url, ctx=None):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300, context=ctx).read()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    pem = ssl.DER_cert_to_PEM_cert(get(INTERMEDIATE))
    ctx = ssl.create_default_context()
    ctx.load_verify_locations(cadata=pem)
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(get(URL, ctx))
        f.flush()
        txt = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
    with gzip.open(RAW / "338.txt.gz", "wt", encoding="utf-8") as g:
        g.write(txt)
    for v in ("ita1885", "eng-kjv"):
        z = zipfile.ZipFile(io.BytesIO(get(f"https://ebible.org/Scriptures/{v}_vpl.zip")))
        keep = [l for l in z.read(f"{v}_vpl.txt").decode("utf-8").splitlines(True)
                if l.startswith(("MAT 2:", "LUK 2:"))]
        with gzip.open(RAW / f"{v}_mat2_luk2.txt.gz", "wt", encoding="utf-8") as g:
            g.writelines(keep)


def bible(v):
    out = {}
    for l in gzip.open(RAW / f"{v}_mat2_luk2.txt.gz", "rt", encoding="utf-8"):
        book, cv, t = l.rstrip("\n").split(" ", 2)
        out[f"{book} {cv}"] = re.sub(r"[\[\]]", "", t).strip()
    return out


def section(txt, head, end):
    """The prose of the section starting at `head`, up to the footnote marker or `end`."""
    s = txt[txt.index(head):]
    s = s[:min(i for i in (s.find("\n*\n"), s.find(end)) if i > 0)]
    lines = [l.strip() for l in s.split("\n")[1:]]
    lines = [l for l in lines if l and not re.fullmatch(r"[–-]\s*\d+\s*[–-]", l)]
    s = " ".join(lines)
    s = re.sub(r"(\w)- (\w)", r"\1\2", s)              # words hyphenated at the line end
    return " ".join(s.replace("\ufb01", "fi").replace("\ufb02", "fl").split())


def rows():
    txt = gzip.open(RAW / "338.txt.gz", "rt", encoding="utf-8").read()
    ita, eng = bible("ita1885"), bible("eng-kjv")
    # Cosenza: "Essiennu ... 2 Diciennu: ..." with the number of each verse from 2 on
    cos = txt[txt.index("S. Mattio 2, 1-12"):txt.index("GEMONA")]
    cos = re.sub(r"(?s)\n\s*\*\s*\n.*?1862\.", "\n", cos)         # the footnote on the source
    cos = section(cos + "\n*\n", "S. Mattio", "\n*\n")
    parts = re.split(r"(?<=\s)(\d{1,2}) (?=[A-Z«’'])", "1 " + cos)
    verses = {1: parts[0][2:].strip()}
    verses.update({int(parts[i]): parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)})
    for n in range(1, 13):
        v = verses.get(n, "")
        v = re.sub(r"\s*\d+\s*$", "", v).replace(" 1’", " l’").replace(" 1'", " l'")  # OCR-like "1" for "l"
        for piv, b in (("it", ita), ("en", eng)):
            yield "cal", v, piv, b[f"MAT 2:{n}"], "", 0, f"Cosenza, Matteo 2:{n}"
    # Bari: running text cut at the opening of each verse
    bari = section(txt, "BARI (Barese)", "FANO")
    bari = bari[bari.index("A ccudde"):]
    starts = [bari.index(o) for o in BARI_VERSES] + [len(bari)]
    for k in range(13):
        v = bari[starts[k]:starts[k + 1]].strip()
        for piv, b in (("it", ita), ("en", eng)):
            yield "apu", v, piv, b[f"LUK 2:{k + 8}"], "", 0, f"Bari, Luca 2:{k + 8}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
