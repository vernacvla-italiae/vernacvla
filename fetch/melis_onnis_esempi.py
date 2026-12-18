"""The phrases and idioms of Giovanni Melis Onnis, Fueddariu sardu campidanesu-italianu (Selargius, Domus de Janas,
2004), from the PDF with native text that the Sardegna Digital Library published and the Wayback Machine keeps
-> sardo/melis-onnis-esempi. The headwords of the same dictionary, from a partial transcription on GitHub, are
in sardo/melis-onnis; this converter takes only what that one lacks, the phrases.

    python fetch/melis_onnis_esempi.py <data> [--download]

An entry starts with a bullet ("•Ananti davanti – a. de is ogus: davanti agli occhi; a. miu: davanti a me");
inside it the blocks are separated by " – " and the phrases of a block by ";", each "Campidanese: Italian",
with the headword shortened to its initial. The pages are read with pdftotext -layout and split into their two
columns at the start of the right column; words cut at the end of a line are joined. Each phrase gives one pair,
with the initial expanded to the headword ("a. de is ogus" -> "ananti de is ogus"; "s'a." -> "s'anca"); entries
whose headword is more than one word ("Anda e beni") keep only the phrases without an initial. Cross references
("v. anche", "(v.)", "da Pandela"), etymologies ("dal lat."), figurative glosses, glosses on usage ("di persona ...",
"parlando di ...") and blocks without ":" are not pairs; labels and alternatives in brackets are removed, nor phrases
whose two sides lean the wrong way by their endings (Campidanese -u, -us, -is, -ai; Italian -o, -are, -zione). clean=0, group = headword.
--download fetches the PDF into raw/.
"""
import re, subprocess, sys, unicodedata, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = ("https://web.archive.org/web/20160307035917id_/https://www.sardegnadigitallibrary.it/mmt/fullsize/"
       "2010011412215600003.pdf")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    data = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()
    (raw / "melis-onnis.pdf").write_bytes(data)


def columns(pdf):
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True,
                          check=True).stdout
    out = []
    for page in text.split("\f"):
        lines = [l.rstrip() for l in page.split("\n") if l.strip()]
        if sum("•" in l for l in lines) < 3:
            continue
        lines = lines[1:] if re.search(r"^\s*\d+\s+fueddariu|fueddariu\s+\d+\s*$", lines[0]) else lines
        width = max(len(l) for l in lines)
        best, bestn = None, 0
        for p in range(width // 3, width - 10):
            n = sum(1 for l in lines if len(l) > p and l[p] != " " and l[p - 2:p] == "  ")
            if n > bestn:
                best, bestn = p, n
        if not best:
            continue
        for cand in range(best - 6, best + 1):
            if all(len(l) < cand or l[cand - 1] == " " for l in lines):
                best = cand
                break
        for part in (slice(0, best), slice(best, None)):
            out += [l[part].strip() for l in lines if l[part].strip()]
    return out


def entries(lines):
    ents, cur = [], None
    for line in lines:
        if line.startswith("•"):
            cur = [line[1:].strip()]
            ents.append(cur)
        elif cur:
            if cur[-1].endswith("-") and line[:1].islower():
                cur[-1] = cur[-1][:-1] + line
            else:
                cur.append(line)
    return [" ".join(" ".join(e).split()) for e in ents]


GLOSS = re.compile(r"^(?:di persona|parlando di|detto di|riferito|si dice|di colui|di chi\b|di [a-zàèéìòù]+ che)\b"
                   r"|, (?:detto|parlando) di\b", re.I)
LONE = re.compile(r"(?<![\wàèéìòù’'])(?:(?:[b-df-hj-np-tv-z]|tz|ch|gh|sc)\.?|[aeiou]\.)(?=\s|$)", re.I)


def lean(s):
    """(Campidanese endings, Italian endings) of the words of s."""
    ws = [w.lower() for w in re.findall(r"[\wàáèéìíòóùúç]+", s) if len(w) > 2]
    sard = sum(1 for w in ws if re.search(r"(?:u|us|is|ai|iri|ei|ant|int|unt)$", w) or w in ("sa", "su", "is", "de"))
    ital = sum(1 for w in ws if re.search(r"(?:o|are|ere|ire|zione|mente|ezza)$", w) or w in ("il", "della", "che", "del"))
    return sard, ital


def pairs(entry):
    m = re.match(r"([A-ZÀ-Ú][\wàáèéìíòóùúç’']*)(\s+(?:e|de|’e|a)\s+[\wàáèéìíòóùúç’']+)?", entry)
    if not m:
        return []
    head, multi = m.group(1), bool(m.group(2))
    ini = head[0].lower() + unicodedata.normalize("NFD", head[0].lower())[0]   # "Àncora" -> "a."
    abbr = re.compile(r"(?<![\wàèéìòù])([" + ini + ini.upper() + r"])\.(?=[\s,;:?!]|$)")
    out = []
    for block in re.split(r"\s+–\s+", entry)[1:]:
        if re.match(r"(?:v\.|dal |dallo |dalla |anche )", block):
            continue
        for item in re.split(r";\s*", block):
            if item.count(":") != 1:
                continue
            sa, it = (x.strip(" ,") for x in item.split(":"))
            if abbr.search(sa):
                if multi:
                    continue
                sa = abbr.sub(lambda x: head if x.group(1).isupper() else head.lower(), sa)
            sa, it = re.sub(r"^prov\.\s*", "", sa).strip(" .,"), it.strip(" .,")
            if "(v.)" in sa or GLOSS.search(it) or re.match(r"da [A-ZÀ-Ú]|per |di donna ", sa):
                continue                    # a cross reference or derivation, a gloss on usage, Italian on the left
            sa = re.sub(r"\s*\([^)]*(?:\)|$)", "", sa)            # labels and alternatives, closed or not
            sa = re.sub(r"\s+([,;?!.])", r"\1", sa).strip(" .,")
            if LONE.search(sa) or LONE.search(it):   # an initial left unexpanded ("tz. a guturu abertu")
                continue
            if not sa or not it or abbr.search(it) or len(sa.split()) < 2:
                continue
            if re.match(r"(?:fig\.|lat\.|dal\b|anche\b)", sa) or re.search(r"[A-Z]{3}|[“”\"]", sa + it):
                continue
            ss, si = lean(sa)
            ts, ti = lean(it)
            if ss < si or ts > ti:          # the two sides the wrong way round ("Estrema Unzione: Ollu Santu")
                continue
            out.append((sa, re.sub(r"\s+([,;?!.])", r"\1", re.sub(r"\s*\([^)]*\)\s*", " ", it)).strip(" .,")))
    return [(a, b, head) for a, b in out]


if __name__ == "__main__":
    data = data_dir()
    out = data / "sardo" / "melis-onnis-esempi"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    rows = []
    for e in entries(columns(raw / "melis-onnis.pdf")):
        rows += [("srd", a, "it", b, "", 0, head) for a, b, head in pairs(e)]
    write(out, rows)
