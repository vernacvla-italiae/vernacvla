"""Texts in Alpine Occitan and Francoprovençal with their Italian, from the "testi" section of the
portal of the historical linguistic minorities of the Regione Piemonte
(minoranzelinguistiche.regione.piemonte.it): articles of "100 Paraulas dal Tresòr" and of "Il
Francoprovenzale: Quèi q'ét?", short essays on Occitania, the poems of Giacomo Bellone, Mario Fantino
Griét and Marco Mastrocola, and the descriptions of books and booklets, each item giving the Italian
text and, under "Traduzione", the text in the language of the valley. The audio and video sections
of the same portal are in fetch/minoranze_piemonte.py, whose reading and alignment this converter
reuses unchanged (verse by line, prose by paragraph and sentence, misaligned pairs dropped).

    python fetch/minoranze_piemonte_testi.py <data> [--download]

--download reads the item lists of the two "testi" sections and saves each item's two text fields
to raw/items.jsonl.gz (one request per 1.1 s; a later run fetches only the missing items). The PDF
attachments of the items are not read. Several essays on Occitania are the same pages as the
Portal d'Occitània of the Chambra d'Òc, and one is also an audio item: a pair whose Occitan side is
already in comuni/chambradoc or comuni/minoranze-piemonte-oci (case and punctuation ignored) is left
out, and so is a pair whose sides differ in length by more than a factor 1.6 (the Italian
introduction of an item paired with an Occitan sentence). clean=0, group = item path.
"""
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from chambradoc import foreign, overlap, related
from minoranze_piemonte import field, get, lines, pairs

D = data_dir()
OUT = {"occitano": ("oci_alp", D / "comuni" / "minoranze-piemonte-oci-testi"),
       "francoprovenzale": ("frp", D / "francoprovenzale" / "minoranze-piemonte-testi")}
RAW = OUT["occitano"][1] / "raw" / "items.jsonl.gz"
SEEN = [D / "comuni" / "chambradoc", D / "comuni" / "minoranze-piemonte-oci",
        D / "francoprovenzale" / "chambradoc", D / "francoprovenzale" / "minoranze-piemonte"]


def key(s):
    return re.sub(r"\W+", "", s.lower())


def seen():
    out = set()
    for d in SEEN:
        if (d / "pairs.tsv").exists():
            out |= {key(l.split("\t")[1]) for l in open(d / "pairs.tsv", encoding="utf-8")}
    return out


def records():
    try:
        for l in gzip.open(RAW, "rt"):
            yield json.loads(l)
    except (EOFError, json.JSONDecodeError, OSError):
        pass


def download():
    old = list(records()) if RAW.exists() else []
    RAW.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(RAW, "wt") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in old)
    done = {r["path"] for r in old}
    with gzip.open(RAW, "at") as f:
        for lang in OUT:
            items = []
            for n in range(50):
                found = re.findall(r'href="(/(?:index\.php/)?contenuti/%s/testi/[^"#?]+)"' % lang,
                                   get(f"/contenuti/{lang}/testi?page={n}"))
                new = [p for p in dict.fromkeys(p.replace("/index.php", "") for p in found) if p not in items]
                if not new:
                    break
                items += new
            for path in items:
                if path in done:
                    continue
                page = get(path)
                f.write(json.dumps({"path": path, "lang": lang, "it": field(page, "descrizione"),
                                    "other": field(page, "traduzione")}, ensure_ascii=False) + "\n")
                f.flush()
                done.add(path)


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    rows, old = {k: [] for k in OUT}, seen()
    for r in records():
        it, other = lines(r["it"]), lines(r["other"])
        if not it or not other:
            continue
        if foreign(other) and not foreign(it):            # the Italian is in the second field
            it, other = other, it
        lang = OUT[r["lang"]][0]
        for t, ref in pairs(it, other, abbr=lang == "frp"):
            if foreign(t) or len(t) > 600 or len(ref) > 600 or not related(t, ref):
                continue
            if key(t) in old:
                continue                                  # already taken from the Chambra d'Òc or the audio items
            if lang == "frp" and (not 0.7 <= len(ref) / len(t) <= 1.4 or overlap(t, ref) == 0):
                continue
            if not 0.6 <= len(ref) / len(t) <= 1.6 or ref.startswith("Tratto da"):
                continue                                  # the Italian introduction of the item paired with a sentence
            rows[r["lang"]].append((lang, t, "it", ref, "", 0, r["path"].split("/")[-1]))
    for k, (lang, out) in OUT.items():
        out.mkdir(parents=True, exist_ok=True)
        write(out, rows[k])
