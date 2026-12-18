"""The Nou dizionariu universali sardu-italianu of Vincenzo Raimondo Porru (Casteddu, Tipografia Arciobispali,
1832; Campidanese), from the PDF with native text of the Ilisso reprint (Bibliotheca sarda 74-76, Nuoro, 2002,
edited by Marinella Lőrinczi) that the Regione Sardegna published on SardegnaCultura, now kept by the Wayback
Machine -> sardo/porru-ilisso.

    python fetch/porru_ilisso.py <data> [--download]

An entry starts with the headword and its part of speech ("Paùra s. f. paura, tema, timore, ..."); its first
Italian gloss gives one pair (headword, gloss) when the gloss is a plain Italian word, and every later sentence
of the entry that reads "<Campidanese phrase>, <Italian>." gives one more ("Teniri paura, mangiar bietole,
aver paura"; "Pattu claru amicizia longa, patto chiaro, amico caro"). The phrase and its rendering are told
apart word by word: a word is Campidanese if it is a headword of the dictionary and never a first Italian
gloss, Italian in the opposite case, and otherwise by its ending (-u, -us, -is, -at, -ant, -ai, -iri are
Campidanese; -o, -are, -ere, -ezza are Italian). A sentence is kept only if it opens with a run of comma-
separated chunks with Campidanese words and no Italian one, containing the stem of the headword, followed by
chunks with Italian words and no Campidanese one; the Italian is the first chunk, or the whole run for proverbs and sentences of four words or more.
Labels ("prov.", "M." cross references, "(t. sp.)", "(T. Med.)") are dropped. clean=0, group = volume/headword.
--download fetches the PDFs into raw/ (each about 3.5 MB; Wayback, one request every 4.5 s).
"""
import re, subprocess, sys, time, unicodedata, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VOLS = {  # volume -> Wayback capture of the PDF on SardegnaCultura
    "P-Z": "https://web.archive.org/web/20071030000346id_/http://www.sardegnacultura.it/documenti/"
           "7_49_20060414122136.pdf",
}
POS = (r"(?:s\. [mf]\.(?: pl\.)?|s\. m\. e f\.|v\. [an]\.(?: e n\.)?(?: p\.)?|v\. n\. p\.|v\. m\.|v\. agg\.|"
       r"agg\.|avv\.|part\.|prep\.|cong\.|interj\.|pron\.|art\.|n\. p\.)")
ENTRY = re.compile(r"^([A-ZÀ-ÚÇ][\wàèéìòùáíóúçÇ’'-]*(?:,? (?:o|e) [\wàèéìòùç’'-]+)?(?:, [a-zà-ù]{1,4})?) "
                   + POS + r"\s*(.*)$")
LABELS = re.compile(r"\((?:[tT]\.[^)]*|dd pron\. ingl\.|[^)]{0,12})\)|\bprov\.\s*|\bfig\.\s*|\bM\. [\wàèéìòù]+")
SARD_END = re.compile(r"(?:u|us|is|os|at|it|ant|int|unt|ai|ei|iri|adu|idu|eddu|edda|xi|menti|zioni)$")
IT_END = re.compile(r"(?:o|are|ere|ire|ar|er|ezza|zione|gli|che|ato|ito)$")   # -ar, -er: "pigliar", "far"
SARD_FUN = {"su", "sa", "is", "sos", "sas", "unu", "po", "cun", "de", "di", "chi", "chini", "aundi", "hat", "est",
            "sunt", "cudda", "cuddu", "custu", "custa", "nai", "fai", "ddu", "dda", "ddi", "nci", "nd", "s", "d"}
IT_FUN = {"il", "lo", "gli", "le", "della", "dello", "delle", "degli", "del", "dei", "che", "per", "con", "da",
          "dal", "dalla", "nel", "nella", "uno", "far", "dar", "essere", "avere", "fare", "dire", "ha", "è"}


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for vol, url in VOLS.items():
        path = raw / f"porru-{vol}.pdf"
        if path.exists():
            continue
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read())
        time.sleep(4.5)


def entries(pdf):
    text = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    lines = text.split("\n")
    out, cur = [], None
    for k, line in enumerate(lines):
        line = line.strip()
        alone = (k == 0 or not lines[k - 1].strip()) and (k + 1 == len(lines) or not lines[k + 1].strip())
        if not line or re.fullmatch(r"\d+", line) or (alone and re.fullmatch(r"[A-ZÀ-Ú][\wàèéìòù’'-]*", line)):
            continue
        m = ENTRY.match(line)
        if m:
            cur = [m.group(1), m.group(2)]
            out.append(cur)
        elif cur:
            if cur[1].endswith("-") and line[:1].islower():
                cur[1] = cur[1][:-1] + line
            else:
                cur[1] += " " + line
    return [(h, " ".join(b.split())) for h, b in out]


def vocab(ents):
    sard, ital = set(), set()
    for head, body in ents:
        sard.update(fold(w) for w in re.findall(r"[\wàèéìòù]+", head))
        first = re.split(r"[,.;]", LABELS.sub(" ", body), maxsplit=1)[0]
        ital.update(fold(w) for w in re.findall(r"[\wàèéìòù]+", first))
    # a first gloss is sometimes a Campidanese definition ("Paùli s. m. logu, aundi stagnat s'aqua, palude")
    return sard, {w for w in ital if w not in sard and not SARD_END.search(w) and w not in SARD_FUN}


def score(chunk, sard, ital):
    """(Campidanese evidence, Italian evidence) of a chunk."""
    s = i = 0
    for w in re.findall(r"[\wàèéìòùç]+", chunk):
        f = fold(w)
        if f in SARD_FUN:
            s += 1
        elif f in IT_FUN:
            i += 1
        elif f in sard and f not in ital:
            s += 1
        elif f in ital and f not in sard:
            i += 1
        elif len(f) > 2 and SARD_END.search(f):
            s += 1
        elif len(f) > 2 and IT_END.search(f):
            i += 1
    return s, i


def sentences(body):
    body = LABELS.sub(" ", body)
    body = re.sub(r"\b(ec|cioè|ecc|ant|sp|lat|ital|dim|accr|pegg|v|s|m|f|n|a|p)\.", r"\1§", body)
    return [x.replace("§", ".").strip(" ,;") for x in re.split(r"(?<=[.;])\s+(?=[A-ZÀ-Ú])", body) if x.strip()]


def pairs(head, body, sard, ital):
    out = []
    sents = sentences(body)
    if not sents:
        return out
    first = re.split(r"[,;.]", sents[0], maxsplit=1)[0].strip()
    s, i = score(first, sard, ital)
    word = head.split(",")[0]
    if (first and " " not in first and i > 0 and s == 0 and fold(first) != fold(word)
            and first not in ("dim", "accr", "pegg", "ec", "plur")):
        out.append((word, first))
    stem = fold(head.split(",")[0])[:4]
    for sent in sents[1:]:
        chunks = [c.strip() for c in sent.rstrip(".").split(",") if c.strip()]
        sc = [score(c, sard, ital) for c in chunks]
        k = 0
        while k < len(chunks) and sc[k][0] > 0 and sc[k][1] == 0:
            k += 1
        if k == 0 or k == len(chunks):
            continue
        j = k
        while j < len(chunks) and sc[j][1] > 0 and sc[j][0] == 0:
            j += 1
        if j == k:
            continue
        sa = ", ".join(chunks[:k])
        if len(sa.split()) < 2 or stem not in fold(sa):
            continue
        it = ", ".join(chunks[k:j]) if len(sa.split()) >= 4 else chunks[k]
        out.append((sa, re.split(r"\.\s", it)[0]))
    return out


if __name__ == "__main__":
    data = data_dir()
    out = data / "sardo" / "porru-ilisso"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    vols = {v: entries(raw / f"porru-{v}.pdf") for v in VOLS if (raw / f"porru-{v}.pdf").exists()}
    sard, ital = vocab([e for ents in vols.values() for e in ents])
    rows = []
    for vol, ents in vols.items():
        for head, body in ents:
            for a, b in pairs(head, body, sard, ital):
                rows.append(("srd", a, "it", b, "", 0, f"{vol}/{head}"))
    write(out, rows)
